"""Shared pytest fixtures.

Tests build their own Settings (ignoring any .env file) so results never depend on
the developer's local configuration.
"""

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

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
