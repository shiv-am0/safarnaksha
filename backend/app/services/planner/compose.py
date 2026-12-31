"""P5: write the plan's words around the solved skeleton (main model; PRD §6).

The skeleton is read-only input (CLAUDE.md rule 1): the model sees each stop as a ref
("b3") with its part of the day, never clock times, and returns text keyed by ref, so it
can't move, add or retime anything. One call per day (in parallel) plus one for the whole
trip. Missing text falls back to plain defaults, so the plan never has holes.
"""

import asyncio
import json

from app.schemas.pipeline import BlockText, DayText, TripText
from app.schemas.trip_brief import TripBrief
from app.services.llm.agents import COMPOSE_DAY, COMPOSE_TRIP
from app.services.llm.models import LLM
from app.services.llm.prompts import data_block
from app.services.llm.runner import run_step
from app.services.planner.context import PipelineDeps, Skeleton, SolvedDay
from app.services.planner.prompt_inputs import brief_prompt
from app.services.solver.models import Visit

COMPOSE_CONCURRENCY = 3


def part_of_day(minute: int) -> str:
    if minute < 12 * 60:
        return "morning"
    if minute < 17 * 60:
        return "afternoon"
    return "evening"


def block_refs(day: SolvedDay) -> dict[str, Visit]:
    return {f"b{i}": visit for i, visit in enumerate(day.schedule.visits, start=1)}


def _stop_line(ref: str, visit: Visit, skeleton: Skeleton) -> str:
    when = part_of_day(visit.start)
    if visit.kind == "meal_break":
        return f"{ref}: {visit.meal} break, {when} (no restaurant chosen nearby)"
    assert visit.place_id is not None  # noqa: S101  # only meal breaks have no place
    candidate = skeleton.candidates[visit.place_id]
    what = f"{visit.meal} at" if visit.kind == "meal" else "visit"
    facts = {
        "types": candidate.record.types[:4],
        "fits": candidate.match_reasons,
        "effort_1_to_5": candidate.intensity,
    }
    return (
        f"{ref}: {what}, {when}: {data_block('place', candidate.record.name)} "
        f"{json.dumps(facts, ensure_ascii=False)}"
    )


def day_prompt(brief: TripBrief, skeleton: Skeleton, day: SolvedDay) -> str:
    refs = block_refs(day)
    lines = [_stop_line(ref, visit, skeleton) for ref, visit in refs.items()]
    rest = " It's a rest day: keep the tone easy." if day.rest_day else ""
    return "\n".join(
        [
            brief_prompt(brief, skeleton.destination.name),
            f"Day {day.day_number} of {len(skeleton.days)}. Theme: {day.theme}.{rest}",
            "Stops in order:",
            *lines,
        ]
    )


def trip_prompt(brief: TripBrief, skeleton: Skeleton) -> str:
    meal_refs = meal_place_refs(skeleton)
    stays = []
    for stay in skeleton.stays:
        found = data_block("stay", stay.stay.name) if stay.stay else "(none found)"
        stays.append(f"Base {stay.base_number}, {stay.area}: {found}")
    days = [
        f"Day {d.day_number}: {d.theme}{' (rest day)' if d.rest_day else ''}" for d in skeleton.days
    ]
    meals = [
        f"{ref}: " + data_block("place", skeleton.candidates[place_id].record.name)
        for ref, place_id in meal_refs.items()
    ]
    return "\n".join(
        [
            brief_prompt(brief, skeleton.destination.name),
            "Stays:",
            *stays,
            "Days:",
            *days,
            "Meal places in the plan:",
            *(meals or ["(none)"]),
        ]
    )


def meal_place_refs(skeleton: Skeleton) -> dict[str, str]:
    """Refs ("m1"…) for the restaurants in the plan, for the food guide."""
    place_ids: list[str] = []
    for day in skeleton.days:
        for visit in day.schedule.visits:
            if visit.kind == "meal" and visit.place_id and visit.place_id not in place_ids:
                place_ids.append(visit.place_id)
    return {f"m{i}": place_id for i, place_id in enumerate(place_ids, start=1)}


async def compose_day(
    brief: TripBrief, skeleton: Skeleton, day: SolvedDay, llm: LLM, deps: PipelineDeps
) -> DayText:
    text = await run_step(COMPOSE_DAY, llm, day_prompt(brief, skeleton, day), deps.calls)
    return complete_day_text(text, skeleton, day)


def complete_day_text(text: DayText, skeleton: Skeleton, day: SolvedDay) -> DayText:
    """Keep the model's text for known refs only, and fill any stop it skipped."""
    refs = block_refs(day)
    given = {block.ref: block for block in text.blocks if block.ref in refs}
    blocks = [
        given.get(ref) or default_block_text(ref, visit, skeleton) for ref, visit in refs.items()
    ]
    return DayText(area=text.area, blocks=blocks)


def default_block_text(ref: str, visit: Visit, skeleton: Skeleton) -> BlockText:
    if visit.place_id is None:
        meal = (visit.meal or "meal").capitalize()
        return BlockText(ref=ref, title=f"{meal} break", description=f"{meal} at a place nearby.")
    name = skeleton.candidates[visit.place_id].record.name[:70]
    what = "A meal" if visit.kind == "meal" else "Time"
    return BlockText(ref=ref, title=name, description=f"{what} at {name}.")


async def compose(
    brief: TripBrief, skeleton: Skeleton, deps: PipelineDeps
) -> tuple[list[DayText], TripText]:
    limit = asyncio.Semaphore(COMPOSE_CONCURRENCY)
    main = deps.llms["main"]

    async def one_day(day: SolvedDay) -> DayText:
        async with limit:
            return await compose_day(brief, skeleton, day, main, deps)

    async def whole_trip() -> TripText:
        async with limit:
            return await run_step(COMPOSE_TRIP, main, trip_prompt(brief, skeleton), deps.calls)

    trip_task = asyncio.create_task(whole_trip())
    try:
        days = await asyncio.gather(*(one_day(day) for day in skeleton.days))
    except BaseException:
        trip_task.cancel()  # don't leave the trip text running (and spending) on failure
        raise
    return list(days), await trip_task
