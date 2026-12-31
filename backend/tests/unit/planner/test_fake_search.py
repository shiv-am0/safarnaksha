import pytest

from app.services.places.errors import PlaceNotFoundError
from app.services.places.fake import FakePlacesProvider
from app.services.solver.models import GeoPoint

MANALI = GeoPoint(lat=32.2432, lng=77.1892)


async def test_search_matches_words_and_prefers_better_ratings() -> None:
    results = await FakePlacesProvider().search_text("easy waterfall hike", MANALI, 25_000, 5)
    assert results[0].name == "Jogini Waterfall"


async def test_search_respects_the_radius_and_limit() -> None:
    provider = FakePlacesProvider()
    nearby = await provider.search_text("castle heritage", MANALI, 5_000, 20)
    assert all("Naggar" not in r.name for r in nearby)  # Naggar is ~14 km away
    assert len(await provider.search_text("restaurant food", MANALI, 25_000, 3)) == 3


async def test_search_with_no_matching_words_finds_nothing() -> None:
    assert await FakePlacesProvider().search_text("scuba diving", MANALI, 25_000, 20) == []


async def test_locate_destinations_and_places() -> None:
    provider = FakePlacesProvider()
    assert (await provider.locate("fake:manali")).lat == pytest.approx(32.2432)
    assert (await provider.locate("fake:poi:hadimba")).lng == pytest.approx(77.1806)
    with pytest.raises(PlaceNotFoundError):
        await provider.locate("fake:atlantis")
