from app.services.planner.day_constraints import (
    DINNER_WINDOW,
    NIGHT_OWL_DAY_END,
    day_constraints,
)
from app.services.solver.models import GeoPoint, LockedVisit
from app.services.trip_brief import derive_trip_brief
from tests.factories import raw_answers

STAY = GeoPoint(lat=32.2432, lng=77.1892, tags=("mountain",))


def test_family_trip_defaults() -> None:
    brief = derive_trip_brief(raw_answers())  # packed → balanced (child), quick defaults
    day = day_constraints(brief, 1, STAY)

    assert day.day_start == 9 * 60
    assert day.dinner_window == DINNER_WINDOW
    assert day.max_stops == 4  # balanced
    assert day.max_travel_minutes == 240  # quick-mode default "4h"
    # ₹6,000 per person per day x 35% for activities.
    assert day.budget_cap == 2100


def test_rhythm_and_night_owls() -> None:
    brief = derive_trip_brief(
        raw_answers(mode="deep", day_rhythm={"start": "early", "night_owl": True})
    )
    day = day_constraints(brief, 2, STAY)

    assert day.day_start == 7 * 60
    assert day.day_end == NIGHT_OWL_DAY_END
    assert day.dinner_window == (20 * 60, 22 * 60 + 30)


def test_no_travel_limit_and_budget_without_activities() -> None:
    brief = derive_trip_brief(
        raw_answers(mode="deep", max_travel_time="no_limit", budget_covers=["stays", "food"])
    )
    day = day_constraints(brief, 1, STAY)

    assert day.max_travel_minutes == 8 * 60
    assert day.budget_cap is None


def test_locks_and_must_visits_pass_through() -> None:
    brief = derive_trip_brief(raw_answers())
    day = day_constraints(
        brief, 3, STAY, locked=[LockedVisit(place_id="fake:hadimba", start=600)], must_visit=["x"]
    )

    assert day.day_number == 3
    assert day.locked[0].place_id == "fake:hadimba"
    assert day.must_visit == ("x",)
