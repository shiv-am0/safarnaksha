"""Shared pytest fixtures.

Tests build their own Settings (ignoring any .env file) so results never depend on
the developer's local configuration. Database tests (marked `db`) use TEST_DATABASE_URL.
"""

from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from alembic import command
from app.core.clock import today_anywhere
from app.core.config import Settings
from app.db.session import create_engine
from app.main import create_app
from app.schemas.plan import TripPlan
from app.services.planner.pipeline import generate_plan
from tests.factories import TODAY
from tests.fixtures.pipeline_scenarios import manali_family_brief
from tests.llm_replay import load_recording, replay_model
from tests.planner_helpers import make_deps

BACKEND_DIR = Path(__file__).resolve().parents[1]

UNUSED_DB_URL = "postgresql+asyncpg://unused:unused@localhost:1/unused"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,  # pydantic-settings option: ignore .env files
        env="test",
        database_url=UNUSED_DB_URL,
        cors_origins=["http://localhost:3000"],
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    # Using TestClient as a context manager also runs the app's startup/shutdown (lifespan).
    with TestClient(app) as test_client:
        yield test_client


# --- Database fixtures ---------------------------------------------------------------


class _TestDatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR.parent / ".env", BACKEND_DIR / ".env"), extra="ignore"
    )
    test_database_url: str | None = None


def alembic_config(database_url: str) -> Config:
    config = Config(BACKEND_DIR / "alembic.ini")
    config.attributes["database_url"] = database_url
    config.attributes["configure_logger"] = False
    return config


@pytest.fixture(scope="session")
def test_database_url() -> str:
    url = _TestDatabaseSettings().test_database_url
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set (see .env.example)")
    database = make_url(url).database or ""
    if not database.endswith("_test"):
        # Guard: these fixtures drop and recreate tables; never point them at real data.
        pytest.fail(f"Refusing to run DB tests against '{database}': name must end in _test")
    return url


@pytest.fixture(scope="session")
def migrated_database_url(test_database_url: str) -> str:
    """Rebuild the test schema from migrations once per test run."""
    config = alembic_config(test_database_url)
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    return test_database_url


@pytest.fixture
async def db_session(migrated_database_url: str) -> AsyncIterator[AsyncSession]:
    """A session whose changes are rolled back after each test.

    The outer transaction is never committed; the session works inside SAVEPOINTs, so even
    code that calls session.commit() leaves nothing behind.
    """
    engine = create_engine(migrated_database_url)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(
            bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
        )
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()
    await engine.dispose()


@pytest.fixture
def db_client(migrated_database_url: str) -> Iterator[TestClient]:
    """An API client whose app talks to the test database."""
    settings = Settings(
        _env_file=None,  # pydantic-settings option: ignore .env files
        env="test",
        database_url=migrated_database_url,
    )
    app = create_app(settings)
    # Freeze "today" so date checks don't depend on when the tests run.
    app.dependency_overrides[today_anywhere] = lambda: TODAY
    with TestClient(app) as test_client:
        yield test_client


# --- Planner fixtures ----------------------------------------------------------------


@pytest.fixture(scope="module")
async def recorded_plan() -> TripPlan:
    """The family trip planned end to end from recorded real replies (no network)."""
    model = replay_model(load_recording("manali_family"))
    deps, _ = make_deps(model, model)
    return await generate_plan(manali_family_brief(), deps)
