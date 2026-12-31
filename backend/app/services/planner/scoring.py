"""P3: score places to visit and eat against the brief (fast model, batched; PRD §6).

Places go to the model in batches of BATCH_SIZE with short refs ("c1"…), never their Google
IDs, so the model can't invent or mangle an ID: an answer for an unknown ref is ignored.
Place names and addresses come from Google, so they travel inside a <data> block.
Places the model excludes (must-avoid, diet, accessibility, safety) are dropped here, in code.
Stays aren't scored by the model; P4 picks them by rating and price level.
"""

import asyncio
import json
import logging

from app.schemas.pipeline import Strategy
from app.schemas.trip_brief import TripBrief
from app.services.llm.agents import SCORE
from app.services.llm.prompts import data_block
from app.services.llm.runner import run_step
from app.services.planner.context import Candidate, PipelineDeps, ResolvedDestination
from app.services.planner.prompt_inputs import brief_prompt

logger = logging.getLogger(__name__)

BATCH_SIZE = 25
SCORE_CONCURRENCY = 3


def _batch_prompt(
    brief: TripBrief,
    destination: ResolvedDestination,
    strategy: Strategy,
    batch: dict[str, Candidate],
) -> str:
    listing = [
        {
            "ref": ref,
            "name": c.record.name,
            "purpose": c.purpose,
            "types": c.record.types[:5],
            "rating": c.record.rating,
            "ratings": c.record.rating_count,
            "price_level": c.record.price_level,
            "our_tags": c.enrichment or None,
        }
        for ref, c in batch.items()
    ]
    weights = {w.tag: w.weight for w in strategy.weights}
    return "\n".join(
        [
            brief_prompt(brief, destination.name),
            f"Strategy weights: {json.dumps(weights)}",
            "Candidates:",
            data_block("candidates", json.dumps(listing, ensure_ascii=False)),
        ]
    )


async def score_candidates(
    brief: TripBrief,
    destination: ResolvedDestination,
    strategy: Strategy,
    candidates: dict[str, Candidate],
    deps: PipelineDeps,
) -> dict[str, Candidate]:
    """The scored places to visit and eat, plus every stay (unscored), by place_id."""
    to_score = [c for c in candidates.values() if c.purpose != "stay"]
    refs = {f"c{i}": c for i, c in enumerate(to_score, start=1)}
    batches = [
        dict(list(refs.items())[start : start + BATCH_SIZE])
        for start in range(0, len(refs), BATCH_SIZE)
    ]
    limit = asyncio.Semaphore(SCORE_CONCURRENCY)

    async def score(batch: dict[str, Candidate]) -> None:
        async with limit:
            prompt = _batch_prompt(brief, destination, strategy, batch)
            result = await run_step(SCORE, deps.llms["fast"], prompt, deps.calls)
        for item in result.scores:
            candidate = batch.get(item.ref)
            if candidate is None or item.exclude:
                continue
            candidate.preference_score = item.preference_score
            candidate.visit_minutes = item.visit_minutes
            candidate.intensity = item.intensity
            candidate.cost_low = item.cost_low
            candidate.cost_high = max(item.cost_high, item.cost_low)
            candidate.match_reasons = item.match_reasons
            scored.add(candidate.record.place_id)

    scored: set[str] = set()
    await asyncio.gather(*(score(batch) for batch in batches))
    dropped = len(to_score) - len(scored)
    if dropped:
        logger.info("candidates excluded or unscored", extra={"count": dropped})
    return {
        place_id: c
        for place_id, c in candidates.items()
        if c.purpose == "stay" or place_id in scored
    }
