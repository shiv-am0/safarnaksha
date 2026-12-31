"""The whole planner, P0 → P7 (PRD §6): TripBrief in, validated TripPlan out.

Saving (P8, persist.py) is separate, so callers decide when (the generation job in slice 4,
or not at all in the demo). A whole run is bounded by PIPELINE_TIMEOUT_S and by the per-plan
LLM cost cap (D-028); both end it with a PlannerError the traveller can read.
"""

import asyncio

from app.schemas.pipeline import DayText
from app.schemas.plan import TripPlan
from app.schemas.trip_brief import TripBrief
from app.services.llm.agents import (
    COMPOSE_DAY,
    COMPOSE_TRIP,
    DESTINATION_PICK,
    SCORE,
    STRATEGY,
)
from app.services.llm.budget import CostCapExceededError
from app.services.planner.assemble import assemble_plan
from app.services.planner.compose import compose
from app.services.planner.context import PipelineDeps, PlannerError
from app.services.planner.repair import critique_and_repair
from app.services.planner.skeleton import build_skeleton

PIPELINE_TIMEOUT_S = 120

PROMPT_VERSIONS = {
    agent.step: agent.prompt.label
    for agent in (DESTINATION_PICK, STRATEGY, SCORE, COMPOSE_DAY, COMPOSE_TRIP)
}


async def generate_plan(brief: TripBrief, deps: PipelineDeps) -> TripPlan:
    try:
        async with asyncio.timeout(PIPELINE_TIMEOUT_S):
            return await _run(brief, deps)
    except TimeoutError as exc:
        raise PlannerError("Planning took too long. Please try again.") from exc
    except CostCapExceededError as exc:
        raise PlannerError("This plan hit our AI cost limit. Please try again.") from exc


async def _run(brief: TripBrief, deps: PipelineDeps) -> TripPlan:
    skeleton = await build_skeleton(brief, deps)

    await deps.report("compose", "started", "Writing your plan")
    day_texts, trip_text = await compose(brief, skeleton, deps)
    await deps.report("compose", "finished", "Your plan is written")

    models: dict[str, str] = {role: llm.ref.key for role, llm in deps.llms.items()}

    def assemble(texts: list[DayText]) -> TripPlan:
        return assemble_plan(
            brief, skeleton, texts, trip_text, models=models, prompt_versions=PROMPT_VERSIONS
        )

    await deps.report("critics", "started", "Checking every detail")
    plan = await critique_and_repair(brief, skeleton, day_texts, assemble, deps)
    await deps.report("critics", "finished", "All checks passed")
    return plan
