from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import Settings
from app.main import create_app
from app.services.places.errors import MissingPlacesKeyError
from app.services.places.factory import build_places_provider
from app.services.places.fake import FakePlacesProvider
from app.services.places.google import GooglePlacesProvider
from tests.conftest import UNUSED_DB_URL


def _settings(**values: Any) -> Settings:
    return Settings(_env_file=None, database_url=UNUSED_DB_URL, **values)


def test_fake_mode_builds_the_fake() -> None:
    provider = build_places_provider(
        _settings(use_fake_providers=True), async_sessionmaker(), httpx.AsyncClient()
    )
    assert isinstance(provider, FakePlacesProvider)


def test_real_mode_with_a_key_builds_google() -> None:
    settings = _settings(use_fake_providers=False, google_places_api_key=SecretStr("k"))
    provider = build_places_provider(settings, async_sessionmaker(), httpx.AsyncClient())
    assert isinstance(provider, GooglePlacesProvider)
    assert provider.attribution == "Google Maps"


def test_real_mode_without_a_key_refuses_to_start() -> None:
    with pytest.raises(MissingPlacesKeyError):
        create_app(_settings(use_fake_providers=False))
