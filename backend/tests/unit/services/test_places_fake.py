import pytest

from app.core.config import Settings
from app.services.places.base import PlaceKind
from app.services.places.factory import NoRealProviderError, build_places_provider
from app.services.places.fake import FakePlacesProvider, load_places, normalise
from tests.conftest import UNUSED_DB_URL


@pytest.fixture
def provider() -> FakePlacesProvider:
    return FakePlacesProvider()


async def _names(
    provider: FakePlacesProvider, query: str, kind: PlaceKind = "destination"
) -> list[str]:
    results = await provider.autocomplete(query, kind, 8)
    return [place.name for place in results]


def test_data_file_is_valid_and_ids_are_unique_and_fake() -> None:
    places = load_places()
    ids = [place.ref.place_id for place in places]

    assert len(places) >= 80
    assert len(set(ids)) == len(ids)
    assert all(place_id.startswith("fake:") for place_id in ids)
    assert all(place.kinds <= {"destination", "city"} and place.kinds for place in places)


async def test_name_prefix_matches_come_first(provider: FakePlacesProvider) -> None:
    names = await _names(provider, "man")
    assert names[0] == "Manali"


async def test_aliases_and_accents(provider: FakePlacesProvider) -> None:
    assert "Mumbai" in await _names(provider, "bombay", kind="city")
    assert "Bengaluru" in await _names(provider, "Bangal", kind="city")
    assert "Malé" in await _names(provider, "male")
    assert "Swaraj Dweep (Havelock)" in await _names(provider, "havelock")


async def test_kind_filters_results(provider: FakePlacesProvider) -> None:
    assert "Gurugram" in await _names(provider, "gurg", kind="city")
    assert "Gurugram" not in await _names(provider, "gurg", kind="destination")
    assert "Spiti Valley" not in await _names(provider, "spiti", kind="city")


async def test_results_are_limited_and_unknown_text_finds_nothing(
    provider: FakePlacesProvider,
) -> None:
    assert len(await provider.autocomplete("a", "destination", 3)) <= 3
    assert await _names(provider, "zzzz") == []
    assert await _names(provider, "   ") == []


async def test_results_carry_country_and_tags(provider: FakePlacesProvider) -> None:
    (leh,) = await provider.autocomplete("leh", "destination", 1)
    assert leh.country_code == "IN"
    assert "high_altitude" in leh.tags


def test_normalise() -> None:
    assert normalise("  ÎLE-de-France ") == "ile-de-france"


def test_factory_refuses_real_providers_until_one_exists() -> None:
    fake = Settings(_env_file=None, database_url=UNUSED_DB_URL, use_fake_providers=True)
    real = Settings(_env_file=None, database_url=UNUSED_DB_URL, use_fake_providers=False)

    assert isinstance(build_places_provider(fake), FakePlacesProvider)
    with pytest.raises(NoRealProviderError):
        build_places_provider(real)
