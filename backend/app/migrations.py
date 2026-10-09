"""Safely upgrade fresh, Alembic-managed, and known legacy CryptoEdge databases."""

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.engine import Engine

from .db import Base, engine
from . import models  # Ensure every mapped table is registered on Base.metadata.

logger = logging.getLogger(__name__)


def _legacy_schemas() -> dict[str, dict[str, set[str]]]:
    """Column snapshots corresponding to the repository's historical revisions."""
    latest = {
        table.name: {column.name for column in table.columns}
        for table in Base.metadata.sorted_tables
    }
    v3 = {name: set(columns) for name, columns in latest.items()}
    v3["trades"] -= {"status", "actual_exit_price", "realized_pnl"}

    v2 = {name: set(columns) for name, columns in v3.items() if name != "users"}
    v2["trades"] -= {"user_id"}

    v1 = {name: set(columns) for name, columns in v2.items()}
    v1["trades"] -= {"exchange", "margin_mode", "risk_amount"}
    return {
        "0001_initial": v1,
        "0002_trade_risk_exchange": v2,
        "0003_auth": v3,
        "0004_journal_result": latest,
    }


def _columns_by_table(database: Engine) -> dict[str, set[str]]:
    inspector = inspect(database)
    return {
        table: {column["name"] for column in inspector.get_columns(table)}
        for table in inspector.get_table_names()
        if table != "alembic_version"
    }


def detect_legacy_revision(table_columns: dict[str, set[str]]) -> str | None:
    """Return a known revision only when all managed table/column sets match exactly."""
    for revision, expected in reversed(list(_legacy_schemas().items())):
        if table_columns == expected:
            return revision
    return None


def _config() -> Config:
    repository_root = Path(__file__).resolve().parents[2]
    config = Config(str(repository_root / "alembic.ini"))
    config.set_main_option("script_location", str(repository_root / "alembic"))
    return config


def upgrade_database(database: Engine = engine) -> None:
    """Apply Alembic migrations, adopting only exact schemas from known old releases."""
    config = _config()
    table_columns = _columns_by_table(database)
    if "alembic_version" not in inspect(database).get_table_names() and table_columns:
        legacy_revision = detect_legacy_revision(table_columns)
        if legacy_revision is None:
            raise RuntimeError(
                "Database has tables but no Alembic revision, and its schema does not "
                "match a known CryptoEdge revision. Back it up and inspect it before upgrading."
            )
        logger.info("Adopting recognized legacy database schema at %s", legacy_revision)
        command.stamp(config, legacy_revision)

    command.upgrade(config, "head")
    logger.info("Database migrations are at Alembic head")


if __name__ == "__main__":
    upgrade_database()
