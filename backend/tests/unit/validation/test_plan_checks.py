"""Plan-level checks on the recorded family plan, changed one way at a time."""

from datetime import timedelta

from app.schemas.plan import TripPlan
from app.services.validation.plan import CLOCK_TIME, validate_plan
from tests.fixtures.pipeline_scenarios import manali_family_brief


def _rules(plan: TripPlan, **kwargs: object) -> set[str]:
    return {
        i.rule
        for i in validate_plan(plan, manali_family_brief(), **kwargs)  # type: ignore[arg-type]
        if i.severity == "hard"
    }


def _with_block(plan: TripPlan, day: int, index: int, **changes: object) -> TripPlan:
    days = [d.model_copy(deep=True) for d in plan.days]
    blocks = list(days[day].blocks)
    blocks[index] = blocks[index].model_copy(update=changes)
    days[day] = days[day].model_copy(update={"blocks": blocks})
    return plan.model_copy(update={"days": days})


def test_the_recorded_plan_passes(recorded_plan: TripPlan) -> None:
    assert _rules(recorded_plan) == set()


def test_clock_times_in_text_are_caught() -> None:
    for text in ("Arrive by 9:30 for the view.", "Leave at 7 pm.", "Open till 6 a.m. only"):
        assert CLOCK_TIME.search(text), text
    for text in ("A 2.5 km walk.", "Budget ₹1,500 per person.", "Day 3 is calm."):
        assert not CLOCK_TIME.search(text), text


def test_text_with_a_clock_time_is_a_hard_issue(recorded_plan: TripPlan) -> None:
    plan = _with_block(recorded_plan, 1, 0, description="Start at 9:30 sharp.")
    assert "text_times" in _rules(plan)


def test_unknown_place_and_overlap_are_hard(recorded_plan: TripPlan) -> None:
    assert "grounding" in _rules(_with_block(recorded_plan, 1, 0, place_id="made-up"))
    first, second = recorded_plan.days[1].blocks[:2]
    overlapping = _with_block(recorded_plan, 1, 1, start_time=first.start_time)
    assert "no_overlap" in _rules(overlapping) or second.start_time == first.start_time


def test_missing_or_shifted_days_are_hard(recorded_plan: TripPlan) -> None:
    short = recorded_plan.model_copy(update={"days": recorded_plan.days[:-1]})
    assert "dates" in _rules(short)
    days = list(recorded_plan.days)
    days[2] = days[2].model_copy(update={"date": days[2].date + timedelta(days=1)})
    assert "dates" in _rules(recorded_plan.model_copy(update={"days": days}))


def test_too_many_stops_on_a_rest_day(recorded_plan: TripPlan) -> None:
    days = list(recorded_plan.days)
    days[1] = days[1].model_copy(update={"rest_day": True})  # day 2 has several stops
    assert "pace" in _rules(recorded_plan.model_copy(update={"days": days}))


def test_altitude_needs_a_rest_day_first(recorded_plan: TripPlan) -> None:
    stays = [s.model_copy(update={"area": "Leh"}) for s in recorded_plan.stays]
    days = [d.model_copy(update={"rest_day": False}) for d in recorded_plan.days]
    plan = recorded_plan.model_copy(update={"stays": stays, "days": days})
    assert "altitude" in _rules(plan)


def test_locked_blocks_must_not_change(recorded_plan: TripPlan) -> None:
    locked = _with_block(recorded_plan, 1, 0, locked=True)
    moved = _with_block(locked, 1, 0, title="Something else")
    assert "locked" in _rules(moved, previous=locked)
    assert "locked" not in _rules(locked, previous=locked)


def test_going_over_budget_is_a_warning_not_a_failure(recorded_plan: TripPlan) -> None:
    budget = recorded_plan.budget.model_copy(update={"user_budget_total": 1000})
    plan = recorded_plan.model_copy(update={"budget": budget})
    issues = validate_plan(plan, manali_family_brief())
    assert any(i.rule == "budget" and i.severity == "warn" for i in issues)
    assert "budget" not in _rules(plan)
