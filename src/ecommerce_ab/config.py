"""Centralized configuration for paths, seeds, dates, and experiment parameters."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[2]


def load_database_url(project_dir: Path = PACKAGE_ROOT) -> str | None:
    """Read DATABASE_URL from environment (loading .env when python-dotenv is installed).

    Returns None when DATABASE_URL is not configured. Never falls back to hardcoded credentials.
    """
    env_file = project_dir / ".env"
    if env_file.is_file():
        try:
            from dotenv import load_dotenv

            load_dotenv(env_file)
        except ImportError:
            pass
    url = os.getenv("DATABASE_URL")
    return url.strip() if url and url.strip() else None


@dataclass(frozen=True)
class ProjectConfig:
    """Single source of truth for pipeline paths, dates, and statistical settings."""

    project_dir: Path = PACKAGE_ROOT
    seed: int = 42
    snapshot_date: str = "2026-12-29"
    date_start: str = "2025-01-01"
    date_end: str = "2026-12-31"
    ab_start_date: str = "2026-11-01"
    ab_alpha: float = 0.05
    srm_alpha: float = 0.01
    bootstrap_iterations: int = 5000
    use_postgres: bool = False
    database_url: str | None = None

    @property
    def data_dir(self) -> Path:
        return self.project_dir / "data"

    @property
    def clean_dir(self) -> Path:
        return self.data_dir / "clean"

    @property
    def images_dir(self) -> Path:
        return self.project_dir / "images"

    def resolved_database_url(self) -> str | None:
        if self.database_url:
            return self.database_url
        return load_database_url(self.project_dir)
