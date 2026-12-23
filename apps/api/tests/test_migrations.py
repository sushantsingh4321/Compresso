"""The Alembic migration history must produce exactly the ORM schema."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect

from app import models  # noqa: F401
from app.core.db import Base

API_ROOT = Path(__file__).resolve().parents[1]


def test_migrations_match_models(tmp_path: Path) -> None:
    db = tmp_path / "migrated.db"
    env = {"COMPRESSO_DATABASE_URL": f"sqlite+aiosqlite:///{db}", "PATH": ""}
    for args in (["upgrade", "head"], ["downgrade", "base"], ["upgrade", "head"]):
        subprocess.run(
            [sys.executable, "-m", "alembic", *args],
            cwd=API_ROOT,
            env=env,
            check=True,
            capture_output=True,
        )
    inspector = inspect(create_engine(f"sqlite:///{db}"))
    migrated = set(inspector.get_table_names()) - {"alembic_version"}
    assert migrated == set(Base.metadata.tables)
    for name, table in Base.metadata.tables.items():
        assert {c["name"] for c in inspector.get_columns(name)} == set(table.columns.keys())
