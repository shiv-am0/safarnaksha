"""Hand-made places around Manali for solver tests (coordinates are approximately real)."""

from app.services.solver.models import Candidate, CostRange, DayConstraints, GeoPoint, Window

MOUNTAIN = ("mountain",)
STAY = GeoPoint(lat=32.2432, lng=77.1892, tags=MOUNTAIN)  # Mall Road


def hm(clock: str) -> int:
    """'13:30' → minutes since midnight."""
    hours, minutes = clock.split(":")
    return int(hours) * 60 + int(minutes)


def window(open_: str, close: str) -> Window:
    return (hm(open_), hm(close))


def activity(
    place_id: str,
    lat: float,
    lng: float,
    *,
    score: float = 0.7,
    minutes: int = 60,
    cost: int = 0,
    windows: tuple[Window, ...] | None = None,
) -> Candidate:
    return Candidate(
        place_id=place_id,
        lat=lat,
        lng=lng,
        preference_score=score,
        visit_minutes=minutes,
        cost=CostRange(low=cost, high=cost),
        tags=MOUNTAIN,
        open_windows=windows,
    )


def restaurant(
    place_id: str, lat: float, lng: float, *, windows: tuple[Window, ...] | None = None
) -> Candidate:
    return Candidate(
        place_id=place_id,
        lat=lat,
        lng=lng,
        kind="meal",
        preference_score=0.6,
        visit_minutes=60,
        cost=CostRange(low=400, high=700),
        tags=MOUNTAIN,
        open_windows=windows,
    )


HADIMBA = activity("hadimba", 32.2484, 77.1806, score=0.9, minutes=60, cost=50)
VASHISHT = activity("vashisht", 32.2653, 77.1874, score=0.8, minutes=90)
MUSEUM = activity("museum", 32.2441, 77.1857, score=0.6, minutes=90, cost=100)
OLD_MANALI = activity("old_manali", 32.2532, 77.1778, score=0.7, minutes=120)
JOGINI = activity("jogini_falls", 32.2735, 77.1965, score=0.75, minutes=150)
SOLANG = activity("solang", 32.3166, 77.1576, score=0.85, minutes=180, cost=1500)  # ~13 km
CAFE_1947 = restaurant("cafe_1947", 32.2540, 77.1770, windows=(window("09:00", "23:00"),))
JOHNSONS = restaurant("johnsons", 32.2470, 77.1830, windows=(window("18:00", "23:00"),))


def day(**overrides: object) -> DayConstraints:
    base: dict[str, object] = {
        "day_number": 1,
        "start": STAY,
        "day_start": hm("09:00"),
        "day_end": hm("20:30"),
        "lunch_window": window("12:30", "14:30"),
        "dinner_window": window("19:00", "21:30"),
        "max_stops": 4,
        "max_travel_minutes": 180,
    }
    base.update(overrides)
    if base["dinner_window"] is not None and base["day_end"] == hm("20:30"):
        base["day_end"] = hm("21:30")  # leave room for dinner by default
    return DayConstraints.model_validate(base)
