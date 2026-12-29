"""Shared PostgreSQL connection helper for the ShopVN DA project."""

import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

PROJECT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE_URL = "postgresql+psycopg2://da_user:da_password@localhost:5432/shopvn_da"


def get_database_url() -> str:
    load_dotenv(PROJECT_DIR / ".env")
    return os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)


def get_engine() -> Engine:
    """Create a SQLAlchemy Engine connected to PostgreSQL (with 5s connect timeout)."""
    return create_engine(
        get_database_url(),
        future=True,
        connect_args={"connect_timeout": 5},
    )


def ensure_schemas(engine: Engine) -> None:
    """Ensure `raw` and `clean` schemas exist in PostgreSQL."""
    with engine.begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS raw;"))
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS clean;"))
