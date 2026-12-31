"""P5 text handling and the assembled TripPlan (recorded replies, no network)."""

import json
import re

from app.schemas.pipeline import BlockText, DayText
from app.schemas.plan import TripPlan
from app.services.planner.compose import complete_day_text, day_prompt, part_of_day
from app.services.planner.pipeline import PROMPT_VERSIONS
from app.services.validation.plan import CLOCK_TIME
from tests.fixtures.pipeline_scenarios import manali_family_brief


def test_part_of_day() -> None:
    assert [part_of_day(m) for m in (540, 780, 1200)] == ["morning", "afternoon", "evening"]


async def test_day_prompt_has_no_clock_times_and_wraps_place_names(recorded_plan: TripPlan) -> None:
    from app.services.planner.skeleton import build_skeleton
    from tests.llm_replay import load_recording, replay_model
    from tests.planner_helpers import make_deps

    model = replay_model(load_recording("manali_family"))
    deps, _ = make_deps(model, model)
    skeleton = await build_skeleton(manali_family_brief(), deps)
    prompt = day_prompt(manali_family_brief(), skeleton, skeleton.days[1])
    stops = prompt[prompt.index("Stops in order:") :]
    assert not CLOCK_TIME.search(stops)
    assert re.search(r'b1: .*<data kind="place">', stops)

    text = DayText(
        area="Old Manali",
        blocks=[
            BlockText(ref="b1", title="Kept", description="From the model."),
            BlockText(ref="b99", title="Unknown", description="Ignored."),
        ],
    )
    completed = complete_day_text(text, skeleton, skeleton.days[1])
    refs = [b.ref for b in completed.blocks]
    assert refs == [f"b{i}" for i in range(1, len(skeleton.days[1].schedule.visits) + 1)]
    assert completed.blocks[0].title == "Kept"
    assert all(b.title for b in completed.blocks)


def test_plan_is_complete_and_valid(recorded_plan: TripPlan) -> None:
    plan = recorded_plan
    assert plan.validation.passed
    assert len(plan.days) == 5 and plan.summary.num_days == 5
    assert plan.meta.prompt_versions == PROMPT_VERSIONS
    assert plan.meta.model_main == "openai:main"
    assert plan.summary.title and plan.summary.why_this_plan
    assert 0 <= plan.summary.match_score.overall <= 100
    for day in plan.days:
        assert day.blocks
        for block in day.blocks:
            assert block.place_id is None or block.place_id in plan.places
            assert not CLOCK_TIME.search(block.description)


def test_budget_adds_up(recorded_plan: TripPlan) -> None:
    budget = recorded_plan.budget
    assert budget.currency == "INR"
    assert budget.estimated_total.low == sum(c.low for c in budget.by_category)
    assert budget.estimated_total.high == sum(c.high for c in budget.by_category)
    assert {c.category for c in budget.by_category} == {
        "stay",
        "food",
        "activities",
        "local_transport",
        "intercity_transport",
        "misc",
    }
    nights = sum(len(stay.nights) for stay in recorded_plan.stays)
    assert nights == 4  # 5 days, 4 nights


def test_plan_stores_no_google_content(recorded_plan: TripPlan) -> None:
    """D-027: places keep only our fields; no ratings, addresses or hours anywhere."""
    for info in recorded_plan.places.values():
        assert set(info.model_dump()) == {"maps_url", "enrichment_tags"}
        assert info.maps_url.startswith("https://www.google.com/maps/search/?api=1&query=")
    dumped = json.dumps(recorded_plan.model_dump(mode="json"))
    for google_field in ('"rating"', '"userRatingCount"', '"formattedAddress"', '"periods"'):
        assert google_field not in dumped


def test_missing_intercity_estimate_is_called_out() -> None:
    from app.services.planner.assemble import _travel_note

    brief = manali_family_brief()
    assert _travel_note(brief, 0) == ["Travel to and from Delhi isn't included in this estimate."]
    assert _travel_note(brief, 12_000) == []


def test_recorded_plan_estimates_the_journey(recorded_plan: TripPlan) -> None:
    intercity = next(
        c for c in recorded_plan.budget.by_category if c.category == "intercity_transport"
    )
    assert intercity.high > 0
