"""Bring the database schema up to date.

Called when the API starts (and by the seed scripts), so a fresh database gets the
full schema and an existing one gets whatever migrations it is missing. Migrations
live in `migrations/versions`; create one after changing `app/models.py` with
`alembic revision --autogenerate -m "what changed"` and review it before committing.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect

from app.database import engine

BASELINE = "0001"
_ROOT = Path(__file__).resolve().parent.parent


def _config() -> Config:
    config = Config(str(_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(_ROOT / "migrations"))
    return config


def upgrade_database(bind: Engine = engine) -> None:
    config = _config()
    tables = set(inspect(bind).get_table_names())
    # A database made before migrations existed (by create_all, plus the hand-applied
    # changes in schema_changes.sql) already has the baseline schema: record that
    # instead of trying to create the tables again.
    with bind.begin() as connection:
        config.attributes["connection"] = connection  # picked up by migrations/env.py
        if "alembic_version" not in tables and "users" in tables:
            command.stamp(config, BASELINE)
        command.upgrade(config, "head")
