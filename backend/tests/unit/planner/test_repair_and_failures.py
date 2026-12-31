"""P7 repair and how the pipeline fails (programmed fake models, no network)."""

from decimal import Decimal

import pytest
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo
from pydantic_ai.usage import RequestUsage

from app.schemas.pipeline import BlockText, DayText
from app.services.llm.budget import CostBudget
from app.services.planner import pipeline
from app.services.planner.context import PlannerError
from app.services.planner.pipeline import generate_plan
from app.services.planner.repair import strip_times
from tests.fixtures.pipeline_scenarios import manali_family_brief
from tests.llm_replay import load_recording, prompt_key, replay_model
from tests.planner_helpers import Respond, make_deps


def test_strip_times_removes_clock_times_only() -> None:
    text = DayText(
        area="x",
        blocks=[
            BlockText(ref="b1", title="Temple at 9:30", description="Go at 7 pm, it's calm."),
            BlockText(ref="b2", title="Lunch", description="Thali."),
        ],
    )
    cleaned = strip_times(text)
    assert cleaned.blocks[0].title == "Temple at"
    assert "7 pm" not in cleaned.blocks[0].description
    assert cleaned.blocks[1] == text.blocks[1]


def _timed_compose_day(times_rounds: int) -> Respond:
    """Answers like the recording, but adds "9:30" to the first `times_rounds` day texts
    (so P7 has something to repair)."""
    recording = load_recording("manali_family")
    timed = {"count": 0}

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        saved = recording[prompt_key(messages)]
        args = saved["output"]
        if "blocks" in args and timed["count"] < times_rounds:
            timed["count"] += 1
            blocks = [
                dict(b, description=f"{b['description']} Be there by 9:30.") for b in args["blocks"]
            ]
            args = dict(args, blocks=blocks)
        usage = RequestUsage(
            input_tokens=saved["input_tokens"], output_tokens=saved["output_tokens"]
        )
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)], usage=usage)

    return respond


async def test_times_in_text_are_repaired_by_rewriting_the_day() -> None:
    from pydantic_ai.models.function import FunctionModel

    model = FunctionModel(_timed_compose_day(times_rounds=1))
    deps, recorder = make_deps(model, model)
    plan = await generate_plan(manali_family_brief(), deps)
    assert plan.validation.passed
    assert not any("9:30" in b.description for d in plan.days for b in d.blocks)
    assert sum(1 for c in recorder.calls if c.step == "compose_day") == 6  # 5 days + 1 repair


async def test_times_that_survive_repair_are_removed_in_code() -> None:
    from pydantic_ai.models.function import FunctionModel

    model = FunctionModel(_timed_compose_day(times_rounds=99))
    deps, _ = make_deps(model, model)
    plan = await generate_plan(manali_family_brief(), deps)
    assert plan.validation.passed
    assert not any("9:30" in b.description for d in plan.days for b in d.blocks)


async def test_cost_cap_ends_the_run_with_a_readable_error() -> None:
    model = replay_model(load_recording("manali_family"))
    deps, recorder = make_deps(model, model)
    deps.calls.budget = CostBudget(Decimal("0.000001"))
    with pytest.raises(PlannerError, match="cost limit"):
        await generate_plan(manali_family_brief(), deps)
    assert len(recorder.calls) >= 1


async def test_timeout_ends_the_run_with_a_readable_error(monkeypatch: pytest.MonkeyPatch) -> None:
    model = replay_model(load_recording("manali_family"))
    deps, _ = make_deps(model, model)
    monkeypatch.setattr(pipeline, "PIPELINE_TIMEOUT_S", 0)
    with pytest.raises(PlannerError, match="too long"):
        await generate_plan(manali_family_brief(), deps)
