"""Critics: a solved day passes; breaking one thing triggers exactly the matching rule."""

import pytest

from app.services.critics.rules import LockedSlot, check_day, check_trip, hard_violations
from app.services.solver.day_scheduler import solve_day
from app.services.solver.models import DaySchedule, LockedVisit, Visit
from tests.fixtures.solver.places import (
    CAFE_1947,
    HADIMBA,
    MUSEUM,
    VASHISHT,
    activity,
    day,
    hm,
    window,
)

DAY = day(budget_cap=1000)
CANDIDATES = [HADIMBA, VASHISHT, MUSEUM, CAFE_1947]


@pytest.fixture(scope="module")
def solved() -> DaySchedule:
    return solve_day(DAY, CANDIDATES)


def rules(schedule: DaySchedule, day_constraints=DAY, candidates=CANDIDATES) -> set[str]:  # type: ignore[no-untyped-def]
    return {v.rule for v in hard_violations(check_day(day_constraints, candidates, schedule))}


def with_visits(schedule: DaySchedule, visits: list[Visit]) -> DaySchedule:
    return schedule.model_copy(update={"visits": tuple(visits)})


def test_a_solved_day_has_no_hard_violations(solved: DaySchedule) -> None:
    assert rules(solved) == set()
    assert solved.relaxed == ()  # nothing needed loosening: both meals fit


def test_unknown_hours_are_a_warning_not_an_error(solved: DaySchedule) -> None:
    warnings = [v for v in check_day(DAY, CANDIDATES, solved) if v.severity == "warn"]
    assert all(v.rule == "opening_hours" for v in warnings)
    assert warnings  # HADIMBA etc. have unknown hours


def test_overlap_is_caught(solved: DaySchedule) -> None:
    visits = list(solved.visits)
    visits[1] = visits[1].model_copy(update={"start": visits[0].start, "end": visits[0].start + 30})
    assert "no_overlap" in rules(with_visits(solved, visits))


def test_place_not_in_candidates_is_ungrounded(solved: DaySchedule) -> None:
    visits = list(solved.visits)
    first = next(i for i, v in enumerate(visits) if v.kind == "activity")
    visits[first] = visits[first].model_copy(update={"place_id": "invented_place"})
    assert "grounding" in rules(with_visits(solved, visits))


def test_visit_outside_opening_hours_is_caught() -> None:
    morning_only = activity("morning_temple", 32.2450, 77.1880, windows=(window("06:00", "11:00"),))
    schedule = DaySchedule(
        day_number=1,
        status="feasible",
        visits=(
            Visit(place_id="morning_temple", kind="activity", start=hm("15:00"), end=hm("16:00")),
        ),
    )
    found = check_day(day(lunch_window=None, dinner_window=None), [morning_only], schedule)
    assert [(v.rule, v.severity) for v in found] == [("opening_hours", "hard")]


def test_missing_meal_is_caught_unless_skipped_on_purpose(solved: DaySchedule) -> None:
    no_lunch = with_visits(solved, [v for v in solved.visits if v.meal != "lunch"])
    assert "meals" in rules(no_lunch)

    skipped = no_lunch.model_copy(
        update={"status": "relaxed", "relaxed": ({"code": "meal_skipped", "reason": "x"},)}
    )
    assert "meals" not in rules(DaySchedule.model_validate(skipped.model_dump()))


def test_too_many_stops_is_caught(solved: DaySchedule) -> None:
    assert "pace" in rules(solved, day(budget_cap=1000, max_stops=1))


def test_over_budget_is_caught(solved: DaySchedule) -> None:
    assert "budget" in rules(solved, day(budget_cap=10))


def test_travel_over_limit_is_caught(solved: DaySchedule) -> None:
    assert "travel" in rules(solved, day(budget_cap=1000, max_travel_minutes=5))


def test_day_bounds_are_checked(solved: DaySchedule) -> None:
    assert "day_bounds" in rules(solved, day(budget_cap=1000, day_start=hm("11:00")))


def test_moved_locked_visit_is_caught() -> None:
    locked_day = day(locked=(LockedVisit(place_id="vashisht", start=hm("10:00")),))
    schedule = solve_day(locked_day, CANDIDATES)
    visits = [
        v.model_copy(update={"start": v.start + 15, "end": v.end + 15})
        if v.place_id == "vashisht"
        else v
        for v in schedule.visits
    ]
    assert "locked" in rules(with_visits(schedule, visits), locked_day)


def test_infeasible_day_is_reported() -> None:
    schedule = DaySchedule(
        day_number=1, status="infeasible", infeasible_reason="Fixed stops overlap."
    )
    assert [v.message for v in check_day(DAY, CANDIDATES, schedule)] == ["Fixed stops overlap."]


def test_trip_catches_repeats_and_changed_locks(solved: DaySchedule) -> None:
    day2 = solved.model_copy(update={"day_number": 2})
    found = check_trip(
        [(DAY, CANDIDATES, solved), (day(day_number=2, budget_cap=1000), CANDIDATES, day2)]
    )
    assert "repeat" in {v.rule for v in found}

    hadimba = next(v for v in solved.visits if v.place_id == "hadimba")
    unchanged = {"hadimba": LockedSlot(day=1, start=hadimba.start, end=hadimba.end)}
    moved = {"hadimba": LockedSlot(day=1, start=hadimba.start + 30, end=hadimba.end + 30)}
    assert "locked" not in {v.rule for v in check_trip([(DAY, CANDIDATES, solved)], unchanged)}
    assert "locked" in {v.rule for v in check_trip([(DAY, CANDIDATES, solved)], moved)}
