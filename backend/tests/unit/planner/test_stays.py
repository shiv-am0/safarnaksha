from app.schemas.places import PlaceRecord
from app.services.planner.context import Candidate
from app.services.planner.stays import pick_stay
from app.services.solver.models import GeoPoint

CENTER = GeoPoint(lat=32.2432, lng=77.1892)


def stay(pid: str, rating: float, price: str | None, lat: float = 32.245) -> Candidate:
    record = PlaceRecord(
        place_id=pid,
        name=pid,
        lat=lat,
        lng=77.19,
        types=["lodging"],
        rating=rating,
        rating_count=1000,
        price_level=price,
    )
    return Candidate(record=record, purpose="stay")


def test_price_level_matching_comfort_wins_over_a_slightly_better_rating() -> None:
    stays = [
        stay("lux", 4.7, "PRICE_LEVEL_VERY_EXPENSIVE"),
        stay("mid", 4.4, "PRICE_LEVEL_MODERATE"),
    ]
    assert pick_stay(stays, CENTER, "mid").place_id == "mid"  # type: ignore[union-attr]
    assert pick_stay(stays, CENTER, "luxury").place_id == "lux"  # type: ignore[union-attr]


def test_far_away_or_non_stay_places_are_ignored() -> None:
    far = stay("far", 5.0, "PRICE_LEVEL_MODERATE", lat=33.0)  # ~80 km away
    restaurant = Candidate(record=stay("cafe", 5.0, None).record, purpose="meal")
    assert pick_stay([far, restaurant], CENTER, "mid") is None


def test_ties_go_to_the_smaller_place_id() -> None:
    stays = [stay("b", 4.5, "PRICE_LEVEL_MODERATE"), stay("a", 4.5, "PRICE_LEVEL_MODERATE")]
    assert pick_stay(stays, CENTER, "mid").place_id == "a"  # type: ignore[union-attr]
