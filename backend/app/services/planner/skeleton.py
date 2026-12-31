"""P0 → P4: from a TripBrief to solved days (the "skeleton" that P5 writes text for).

Each step reports when it starts and finishes, in the traveller's words; slice 4 streams
these to the browser as live progress (D-013).
"""

from app.schemas.trip_brief import TripBrief
from app.services.critics.altitude import apply_altitude_rule
from app.services.planner.context import PipelineDeps, Skeleton, StayChoice
from app.services.planner.destination import resolve_destination
from app.services.planner.retrieve import locate_bases, retrieve_candidates
from app.services.planner.schedule import schedule_days
from app.services.planner.scoring import score_candidates
from app.services.planner.stays import pick_stay
from app.services.planner.strategy import plan_strategy


async def build_skeleton(brief: TripBrief, deps: PipelineDeps) -> Skeleton:
    report = deps.report

    await report("destination", "started", "Checking your destination")
    destination = await resolve_destination(brief, deps)
    await report("destination", "finished", f"Planning {destination.name}")

    await report("strategy", "started", "Shaping your days")
    strategy = await plan_strategy(brief, destination, deps)
    strategy = apply_altitude_rule(strategy, destination.name, destination.tags)
    await report(
        "strategy", "finished", f"{len(strategy.days)} days, {len(strategy.queries)} ideas"
    )

    await report("retrieve", "started", f"Finding real places in {destination.name}")
    centers = await locate_bases(strategy, destination, deps)
    candidates = await retrieve_candidates(strategy, destination, centers, deps)
    await report("retrieve", "finished", f"Found {len(candidates)} places")

    await report("score", "started", f"Matching {len(candidates)} places to your trip")
    scored = await score_candidates(brief, destination, strategy, candidates, deps)
    await report("score", "finished", f"{len(scored)} places fit")

    await report("schedule", "started", "Fitting it all into your days")
    pool = list(scored.values())
    stays = [
        StayChoice(
            base_number=number,
            area=base.area,
            center=center,
            stay=pick_stay(pool, center, brief.stay.comfort_level),
        )
        for number, (base, center) in enumerate(zip(strategy.bases, centers, strict=True), 1)
    ]
    days = schedule_days(brief, destination, strategy, stays, scored)
    await report("schedule", "finished", "Your days are planned")

    return Skeleton(
        destination=destination, strategy=strategy, stays=stays, days=days, candidates=scored
    )
