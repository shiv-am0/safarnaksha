"""Migrations: they apply cleanly both ways, and they match the models."""

import asyncio

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect

from alembic import command
from app.db.base import Base
from app.db.session import create_engine
from tests.conftest import alembic_config

pytestmark = pytest.mark.db

EXPECTED_TABLES = {
    "trips",
    "trip_inputs",
    "provider_usage",
    "llm_calls",
    "places_cache",
    "poi_enrichment",
    "plans",
    "generation_jobs",
    "destination_suggestions",
}


async def _table_names(database_url: str) -> set[str]:
    engine = create_engine(database_url)
    async with engine.connect() as connection:
        names = await connection.run_sync(lambda conn: set(inspect(conn).get_table_names()))
    await engine.dispose()
    return names - {"alembic_version"}


async def _schema_drift(database_url: str) -> list[object]:
    engine = create_engine(database_url)
    async with engine.connect() as connection:
        diff = await connection.run_sync(
            lambda conn: compare_metadata(MigrationContext.configure(conn), Base.metadata)
        )
    await engine.dispose()
    return list(diff)


def test_downgrade_to_base_and_upgrade_to_head(migrated_database_url: str) -> None:
    config = alembic_config(migrated_database_url)

    command.downgrade(config, "base")
    assert asyncio.run(_table_names(migrated_database_url)) == set()

    command.upgrade(config, "head")
    assert asyncio.run(_table_names(migrated_database_url)) == EXPECTED_TABLES


def test_models_match_migrations(migrated_database_url: str) -> None:
    """Fails if a model was changed without a matching migration (run alembic autogenerate)."""
    assert asyncio.run(_schema_drift(migrated_database_url)) == []
