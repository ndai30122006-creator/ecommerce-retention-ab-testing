"""Storage adapter supporting CSV-only (default) and optional PostgreSQL."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pandas as pd

from ecommerce_ab.config import ProjectConfig

if TYPE_CHECKING:
    from sqlalchemy.engine import Engine

RAW_TABLES: dict[str, str] = {
    "users": "users.csv",
    "orders": "orders.csv",
    "ab_test_events": "ab_test_events.csv",
}

CLEAN_TABLES: dict[str, str] = {
    "dim_users": "dim_users.csv",
    "dim_date": "dim_date.csv",
    "rfm_segments": "rfm_segments.csv",
    "fact_orders_all": "fact_orders_all.csv",
    "fact_orders_completed": "fact_orders_completed.csv",
    "fact_ab_test": "fact_ab_test.csv",
}


class DatabaseConfigError(RuntimeError):
    """Raised when PostgreSQL mode is enabled without required config or drivers."""


class DataStore:
    """Unified I/O layer: always writes CSVs for portability; optionally syncs PostgreSQL."""

    def __init__(self, config: ProjectConfig | None = None) -> None:
        self.config = config or ProjectConfig()
        self._engine: Engine | None = None

    @property
    def engine(self) -> Engine:
        """Lazily create and cache the SQLAlchemy Engine (fail-fast when Postgres is enabled)."""
        if not self.config.use_postgres:
            raise DatabaseConfigError(
                "PostgreSQL engine requested while `use_postgres=False`."
            )
        if self._engine is not None:
            return self._engine

        db_url = self.config.resolved_database_url()
        if not db_url:
            raise DatabaseConfigError(
                "PostgreSQL mode requires DATABASE_URL in environment or .env "
                "(see .env.example)."
            )

        try:
            from sqlalchemy import create_engine
        except ImportError as exc:
            raise DatabaseConfigError(
                "PostgreSQL mode requires optional dependencies: "
                "`pip install -e '.[postgres]'`."
            ) from exc

        self._engine = create_engine(
            db_url,
            future=True,
            connect_args={"connect_timeout": 5},
        )
        return self._engine

    def ensure_schemas(self) -> None:
        """Create `raw` and `clean` schemas in PostgreSQL if they do not exist."""
        from sqlalchemy import text

        with self.engine.begin() as conn:
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS raw;"))
            conn.execute(text("CREATE SCHEMA IF NOT EXISTS clean;"))

    def raw_path(self, table: str) -> Path:
        if table not in RAW_TABLES:
            raise KeyError(f"Unknown raw table {table!r}. Expected one of {sorted(RAW_TABLES)}.")
        return self.config.data_dir / RAW_TABLES[table]

    def clean_path(self, table: str) -> Path:
        if table not in CLEAN_TABLES:
            raise KeyError(
                f"Unknown clean table {table!r}. Expected one of {sorted(CLEAN_TABLES)}."
            )
        return self.config.clean_dir / CLEAN_TABLES[table]

    def read_raw(
        self,
        table: str,
        parse_dates: Sequence[str] | None = None,
    ) -> pd.DataFrame:
        if self.config.use_postgres:
            if table not in RAW_TABLES:
                raise KeyError(
                    f"Unknown raw table {table!r}. Expected one of {sorted(RAW_TABLES)}."
                )
            df = pd.read_sql_query(f"SELECT * FROM raw.{table}", self.engine)
            return self._coerce_dates(df, parse_dates)
        return pd.read_csv(self.raw_path(table), parse_dates=list(parse_dates or ()))

    def write_raw(self, table: str, df: pd.DataFrame) -> Path:
        path = self.raw_path(table)
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path, index=False)

        if self.config.use_postgres:
            self.ensure_schemas()
            df.to_sql(
                table,
                self.engine,
                schema="raw",
                if_exists="replace",
                index=False,
                chunksize=1000,
            )
        return path

    def read_clean(
        self,
        table: str,
        parse_dates: Sequence[str] | None = None,
    ) -> pd.DataFrame:
        if self.config.use_postgres:
            if table not in CLEAN_TABLES:
                raise KeyError(
                    f"Unknown clean table {table!r}. Expected one of {sorted(CLEAN_TABLES)}."
                )
            df = pd.read_sql_query(f"SELECT * FROM clean.{table}", self.engine)
            return self._coerce_dates(df, parse_dates)
        return pd.read_csv(self.clean_path(table), parse_dates=list(parse_dates or ()))

    def write_clean(
        self,
        table: str,
        df: pd.DataFrame,
        sql_dtype: dict[str, Any] | None = None,
    ) -> Path:
        path = self.clean_path(table)
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(path, index=False)

        if self.config.use_postgres:
            self.ensure_schemas()
            df.to_sql(
                table,
                self.engine,
                schema="clean",
                if_exists="replace",
                index=False,
                chunksize=1000,
                dtype=sql_dtype,
            )
        return path

    @staticmethod
    def _coerce_dates(df: pd.DataFrame, parse_dates: Sequence[str] | None) -> pd.DataFrame:
        if not parse_dates:
            return df
        result = df.copy()
        for col in parse_dates:
            if col in result.columns:
                result[col] = pd.to_datetime(result[col])
        return result
