"""Choose the places provider from settings at app startup."""

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.services.places.base import PlacesProvider
from app.services.places.errors import MissingPlacesKeyError
from app.services.places.fake import FakePlacesProvider
from app.services.places.geo_cache import GeoCache
from app.services.places.google import BASE_URL, PROVIDER, GooglePlacesProvider
from app.services.places.usage import UsageCounter


def check_places_settings(settings: Settings) -> None:
    """Fail at startup, not on the first request, if real providers lack their key."""
    if not settings.use_fake_providers and settings.google_places_api_key is None:
        raise MissingPlacesKeyError(
            "USE_FAKE_PROVIDERS=false needs GOOGLE_PLACES_API_KEY (see .env.example)."
        )


def build_places_http_client(settings: Settings) -> httpx.AsyncClient:
    # One client per app: it keeps connections to Google open between requests.
    return httpx.AsyncClient(base_url=BASE_URL, timeout=settings.places_timeout_s)


def build_places_provider(
    settings: Settings,
    sessionmaker: async_sessionmaker[AsyncSession],
    http: httpx.AsyncClient,
) -> PlacesProvider:
    check_places_settings(settings)
    if settings.use_fake_providers or settings.google_places_api_key is None:
        return FakePlacesProvider()
    usage = UsageCounter(sessionmaker, PROVIDER, settings.places_daily_limits)
    return GooglePlacesProvider(
        http,
        settings.google_places_api_key.get_secret_value(),
        usage,
        geo_cache=GeoCache(sessionmaker, PROVIDER),
    )
