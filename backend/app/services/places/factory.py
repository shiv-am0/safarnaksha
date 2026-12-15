"""Choose the places provider from settings, once, at app startup."""

from app.core.config import Settings
from app.services.places.base import PlacesProvider
from app.services.places.fake import FakePlacesProvider


class NoRealProviderError(RuntimeError):
    pass


def build_places_provider(settings: Settings) -> PlacesProvider:
    if settings.use_fake_providers:
        return FakePlacesProvider()
    # Fail at startup, not on the first request (D-020).
    raise NoRealProviderError(
        "USE_FAKE_PROVIDERS=false, but no real places provider exists yet (arrives in Phase 4b)."
    )
