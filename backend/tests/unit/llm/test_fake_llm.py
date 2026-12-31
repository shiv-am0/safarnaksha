"""The offline fake planner (USE_FAKE_PROVIDERS=true) must drive the whole pipeline to a
valid plan on the fake places, for any trip the questionnaire can make there."""

from decimal import Decimal

import pytest

from app.services.llm.budget import CostBudget
from app.services.llm.fake import SAMPLE, fake_llms
from app.services.llm.runner import CallContext
from app.services.places.fake import FakePlacesProvider
from app.services.planner.context import PipelineDeps
from app.services.planner.destination import resolve_destination
from app.services.planner.pipeline import generate_plan
from app.services.trip_brief import derive_trip_brief
from tests.factories import raw_answers
from tests.fixtures.pipeline_scenarios import manali_family_brief, shortlist_brief
from tests.planner_helpers import ListRecorder


def _deps() -> tuple[PipelineDeps, ListRecorder]:
    recorder = ListRecorder()
    calls = CallContext(budget=CostBudget(Decimal("0.25")), recorder=recorder, timeout_s=10)
    return PipelineDeps(places=FakePlacesProvider(), llms=fake_llms(), calls=calls), recorder


async def test_fake_planner_makes_a_valid_grounded_plan_for_free() -> None:
    deps, recorder = _deps()

    plan = await generate_plan(manali_family_brief(), deps)

    assert plan.validation.passed
    assert len(plan.days) == 5
    blocks = [block for day in plan.days for block in day.blocks]
    assert sum(block.type == "activity" for block in blocks) >= 5
    assert all(block.place_id in plan.places for block in blocks if block.place_id)
    assert plan.summary.why_this_plan.startswith(SAMPLE)  # plainly marked as sample text
    assert plan.meta.model_main == "fake:planner"
    assert recorder.calls and all(call.cost_usd == 0 for call in recorder.calls)


async def test_fake_planner_picks_the_first_shortlisted_place() -> None:
    deps, _ = _deps()

    picked = await resolve_destination(shortlist_brief(), deps)

    assert picked.place_id == "fake:manali"


@pytest.mark.parametrize("pace", ["relaxed", "balanced", "packed"])
async def test_fake_planner_handles_every_pace(pace: str) -> None:
    deps, _ = _deps()
    plan = await generate_plan(derive_trip_brief(raw_answers(pace=pace)), deps)

    assert plan.validation.passed
