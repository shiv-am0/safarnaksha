"""P0 → P4 with recorded real LLM replies (tests/fixtures/llm; no network).

The replies were recorded from the configured models against our fake places
(`uv run python -m scripts.record_llm_fixtures --yes`). If a prompt or the fake data changes,
these tests fail with "No recorded LLM reply": re-record.
"""

from decimal import Decimal

from app.services.critics.rules import check_trip, hard_violations
from app.services.planner.destination import resolve_destination
from app.services.planner.skeleton import build_skeleton
from tests.fixtures.pipeline_scenarios import manali_family_brief, shortlist_brief
from tests.llm_replay import load_recording, replay_model
from tests.planner_helpers import make_deps


async def test_recorded_family_trip_builds_a_valid_skeleton() -> None:
    model = replay_model(load_recording("manali_family"))
    deps, recorder = make_deps(model, model)
    brief = manali_family_brief()

    skeleton = await build_skeleton(brief, deps)

    assert len(skeleton.days) == brief.dates.num_days
    assert len(skeleton.strategy.queries) >= 8
    assert skeleton.stays[0].stay is not None
    days = [(d.constraints, d.pool, d.schedule) for d in skeleton.days]
    assert hard_violations(check_trip(days)) == []
    for day in skeleton.days:
        for visit in day.schedule.visits:
            assert visit.place_id is None or visit.place_id in skeleton.candidates  # grounded
        assert any(v.kind == "activity" for v in day.schedule.visits)
    meals = [
        skeleton.candidates[v.place_id].purpose
        for d in skeleton.days
        for v in d.schedule.visits
        if v.kind == "meal" and v.place_id
    ]
    assert meals and set(meals) == {"meal"}  # restaurants sit in meal slots
    steps = [call.step for call in recorder.calls]
    assert steps.count("strategy") == 1 and steps.count("score") >= 1
    assert sum((c.cost_usd for c in recorder.calls), Decimal(0)) < Decimal("0.25")


async def test_recorded_shortlist_pick_is_one_of_the_options() -> None:
    model = replay_model(load_recording("shortlist_pick"))
    deps, _ = make_deps(model, model)
    destination = await resolve_destination(shortlist_brief(), deps)
    assert destination.place_id in {"fake:manali", "fake:shimla", "fake:kasol"}
    assert destination.chosen_reason
