import pytest

from app.services.places.base import MAX_SUGGESTIONS, PlaceKind
from app.services.places.errors import PlaceNotFoundError
from app.services.places.fake import FakePlacesProvider
from app.services.places.known import load_known_places, normalise


@pytest.fixture
def provider() -> FakePlacesProvider:
    return FakePlacesProvider()


async def _names(
    provider: FakePlacesProvider, query: str, kind: PlaceKind = "destination"
) -> list[str]:
    results = await provider.autocomplete(query, kind, None)
    return [suggestion.main_text for suggestion in results]


def test_data_file_is_valid_and_ids_are_unique_and_fake() -> None:
    places = load_known_places()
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


async def test_at_most_five_suggestions_like_google(provider: FakePlacesProvider) -> None:
    assert len(await provider.autocomplete("a", "destination", None)) <= MAX_SUGGESTIONS
    assert await _names(provider, "zzzz") == []
    assert await _names(provider, "   ") == []


async def test_suggestion_shows_region_and_country(provider: FakePlacesProvider) -> None:
    (manali, *_) = await provider.autocomplete("manali", "destination", "session-123")
    assert manali.place_id == "fake:manali"
    assert manali.secondary_text == "Himachal Pradesh, IN"


async def test_resolve_returns_the_curated_place(provider: FakePlacesProvider) -> None:
    leh = await provider.resolve("fake:leh", "Leh", "session-123")
    assert leh.country_code == "IN"
    assert "high_altitude" in leh.tags


async def test_resolve_unknown_id_is_not_found(provider: FakePlacesProvider) -> None:
    with pytest.raises(PlaceNotFoundError):
        await provider.resolve("fake:atlantis", "Atlantis", None)


def test_fake_has_no_attribution(provider: FakePlacesProvider) -> None:
    assert provider.attribution is None


def test_normalise() -> None:
    assert normalise("  ÎLE-de-France ") == "ile-de-france"
