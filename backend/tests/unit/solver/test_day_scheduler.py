"""Day scheduler: hand-made cases with known right answers (PRD §16 Phase 4a)."""

from app.services.solver.day_scheduler import solve_day
from app.services.solver.models import DaySchedule, LockedVisit
from tests.fixtures.solver.places import (
    CAFE_1947,
    HADIMBA,
    JOGINI,
    JOHNSONS,
    MUSEUM,
    OLD_MANALI,
    SOLANG,
    VASHISHT,
    activity,
    day,
    hm,
    window,
)


def activities(schedule: DaySchedule) -> list[str]:
    return [v.place_id for v in schedule.visits if v.kind == "activity" and v.place_id]


def assert_well_formed(schedule: DaySchedule) -> None:
    """Chronological, no overlaps, travel time fits between visits."""
    for earlier, later in zip(schedule.visits, schedule.visits[1:], strict=False):
        assert earlier.end + earlier.travel_to_next_minutes <= later.start, (earlier, later)


def test_a_normal_day_visits_places_in_order_with_meals() -> None:
    schedule = solve_day(day(), [HADIMBA, VASHISHT, MUSEUM, OLD_MANALI])

    assert schedule.status in ("optimal", "feasible")
    assert sorted(activities(schedule)) == ["hadimba", "museum", "old_manali", "vashisht"]
    meals = [v for v in schedule.visits if v.meal]
    assert [m.meal for m in meals] == ["lunch", "dinner"]
    assert all(m.kind == "meal_break" for m in meals)  # no restaurants given
    lunch = meals[0]
    assert hm("12:30") <= lunch.start and lunch.end <= hm("14:30")
    assert schedule.visits[0].start >= hm("09:00")
    assert_well_formed(schedule)


def test_pace_limits_stops_and_keeps_the_favourites() -> None:
    schedule = solve_day(day(max_stops=2), [HADIMBA, VASHISHT, MUSEUM, OLD_MANALI])

    assert sorted(activities(schedule)) == ["hadimba", "vashisht"]  # scores 0.9 and 0.8
    assert set(schedule.dropped) == {"museum", "old_manali"}


def test_museum_closed_for_lunch_is_visited_in_one_opening() -> None:
    museum = activity(
        "museum",
        32.2441,
        77.1857,
        minutes=90,
        windows=(window("10:00", "13:00"), window("14:00", "18:00")),
    )
    schedule = solve_day(day(max_stops=1), [museum])

    (visit,) = [v for v in schedule.visits if v.place_id == "museum"]
    in_morning = hm("10:00") <= visit.start and visit.end <= hm("13:00")
    in_afternoon = hm("14:00") <= visit.start and visit.end <= hm("18:00")
    assert in_morning or in_afternoon


def test_evening_only_viewpoint_is_visited_in_the_evening() -> None:
    sunset = activity(
        "sunset_point", 32.2500, 77.1900, minutes=45, windows=(window("17:30", "19:30"),)
    )
    schedule = solve_day(day(), [sunset, HADIMBA])

    (visit,) = [v for v in schedule.visits if v.place_id == "sunset_point"]
    assert hm("17:30") <= visit.start and visit.end <= hm("19:30")


def test_a_place_closed_that_day_is_dropped() -> None:
    closed = activity("closed_temple", 32.2450, 77.1880, score=1.0, windows=())
    schedule = solve_day(day(), [closed, HADIMBA])

    assert "closed_temple" not in activities(schedule)
    assert "closed_temple" in schedule.dropped


def test_a_visit_too_long_for_its_opening_is_dropped() -> None:
    short_window = activity(
        "short", 32.2450, 77.1880, minutes=120, windows=(window("10:00", "11:00"),)
    )
    assert "short" in solve_day(day(), [short_window]).dropped


def test_locked_visit_keeps_its_exact_time() -> None:
    schedule = solve_day(
        day(locked=(LockedVisit(place_id="vashisht", start=hm("10:00")),)),
        [HADIMBA, VASHISHT, MUSEUM],
    )

    (visit,) = [v for v in schedule.visits if v.place_id == "vashisht"]
    assert visit.start == hm("10:00")
    assert schedule.status in ("optimal", "feasible")


def test_overlapping_locks_are_infeasible_with_an_explanation() -> None:
    schedule = solve_day(
        day(
            locked=(
                LockedVisit(place_id="old_manali", start=hm("10:00")),  # 120 minutes
                LockedVisit(place_id="museum", start=hm("10:30")),
            )
        ),
        [OLD_MANALI, MUSEUM],
    )

    assert schedule.status == "infeasible"
    assert schedule.relaxed == ()  # nothing was relaxed into a working day
    assert schedule.infeasible_reason is not None
    assert "can't all fit" in schedule.infeasible_reason
    assert schedule.visits == ()


def test_no_candidates_still_holds_meal_times() -> None:
    schedule = solve_day(day(), [])

    assert activities(schedule) == []
    assert [v.meal for v in schedule.visits] == ["lunch", "dinner"]


def test_one_restaurant_serves_one_meal_and_a_placeholder_holds_the_other() -> None:
    schedule = solve_day(day(), [CAFE_1947])

    meals = {v.meal: v for v in schedule.visits if v.meal}
    assert set(meals) == {"lunch", "dinner"}
    assert sum(m.place_id == "cafe_1947" for m in meals.values()) == 1
    assert sum(m.kind == "meal_break" for m in meals.values()) == 1
    assert schedule.relaxed == ()


def test_restaurants_fill_meals_and_are_not_repeated() -> None:
    schedule = solve_day(day(), [CAFE_1947, JOHNSONS])

    meals = {v.meal: v.place_id for v in schedule.visits if v.meal}
    assert meals["dinner"] in ("cafe_1947", "johnsons")
    assert meals["lunch"] == "cafe_1947"  # Johnson's only opens at 18:00
    assert meals["lunch"] != meals["dinner"]


def test_travel_limit_drops_far_places() -> None:
    schedule = solve_day(day(max_travel_minutes=40), [SOLANG, HADIMBA])

    assert "solang" not in activities(schedule)
    assert schedule.total_travel_minutes <= 40 + 4 * 10  # meal-break legs are estimates


def test_budget_cap_drops_expensive_places() -> None:
    schedule = solve_day(day(budget_cap=500, max_travel_minutes=None), [SOLANG, HADIMBA, MUSEUM])

    assert "solang" not in activities(schedule)  # ₹1,500 per person
    assert {"hadimba", "museum"} <= set(activities(schedule))


def test_must_visit_is_included_even_with_a_low_score() -> None:
    low = activity("low_score_shop", 32.2440, 77.1890, score=0.05, minutes=30)
    schedule = solve_day(day(max_stops=2, must_visit=("low_score_shop",)), [HADIMBA, VASHISHT, low])

    assert "low_score_shop" in activities(schedule)
    assert len(activities(schedule)) == 2


def test_far_locked_visit_raises_only_the_travel_limit() -> None:
    schedule = solve_day(
        day(max_travel_minutes=30, locked=(LockedVisit(place_id="solang", start=hm("15:00")),)),
        [SOLANG, HADIMBA],
    )

    assert schedule.status == "relaxed"
    assert [r.code for r in schedule.relaxed] == ["travel_limit_raised"]
    (visit,) = [v for v in schedule.visits if v.place_id == "solang"]
    assert visit.start == hm("15:00")


def test_late_locked_visit_extends_the_day_and_nothing_else() -> None:
    schedule = solve_day(
        day(
            day_end=hm("20:30"),
            dinner_window=None,
            locked=(LockedVisit(place_id="jogini_falls", start=hm("18:30")),),
        ),
        [JOGINI],
    )

    assert [r.code for r in schedule.relaxed] == ["day_extended"]
    assert "ends later" in schedule.relaxed[0].reason


def test_must_visit_that_is_closed_is_dropped_with_a_reason() -> None:
    closed = activity("closed_monastery", 32.2450, 77.1880, windows=())
    schedule = solve_day(day(must_visit=("closed_monastery",)), [closed, HADIMBA])

    assert [r.code for r in schedule.relaxed] == ["must_visit_dropped"]
    assert "closed_monastery" not in activities(schedule)


def test_lunch_is_skipped_only_when_fixed_plans_leave_no_time() -> None:
    long_trek = activity("hampta_trek", 32.2600, 77.1900, minutes=420)
    schedule = solve_day(
        day(locked=(LockedVisit(place_id="hampta_trek", start=hm("09:30")),)),
        [long_trek],
    )

    assert "meal_skipped" in [r.code for r in schedule.relaxed]
    assert "lunch" in schedule.relaxed[0].reason


def test_same_input_gives_the_same_day() -> None:
    inputs = (
        day(max_stops=3),
        [HADIMBA, VASHISHT, MUSEUM, OLD_MANALI, JOGINI, CAFE_1947, JOHNSONS],
    )
    first, second = solve_day(*inputs), solve_day(*inputs)

    assert first.visits == second.visits
    assert first.objective == second.objective
