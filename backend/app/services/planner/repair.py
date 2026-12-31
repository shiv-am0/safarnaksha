"""P6 critics + P7 repair (PRD §6; max 2 repair rounds).

P6 runs the solver's critics (opening hours, meals, pace, travel, budget per day, grounding
against retrieved places, no repeats) and the plan checks (services/validation).
P7 fixes what it can:
- text that mentions clock times: the fast model rewrites that day's text (round 1 and 2);
  if times remain after that, they're removed from the text in code (last resort);
- schedule problems shouldn't happen (the solver already relaxes rules itself); if any
  hard problem is left, the plan isn't saved and generation fails with a clear message.
"""

import re
from collections.abc import Callable

from app.schemas.pipeline import BlockText, DayText
from app.schemas.plan import TripPlan, Validation, ValidationWarning
from app.schemas.trip_brief import TripBrief
from app.services.critics.rules import check_trip
from app.services.planner.compose import compose_day
from app.services.planner.context import PipelineDeps, PlannerError, Skeleton
from app.services.validation.plan import CLOCK_TIME, PlanIssue, validate_plan

MAX_REPAIR_ROUNDS = 2

Assemble = Callable[[list[DayText]], TripPlan]


def critique(plan: TripPlan, brief: TripBrief, skeleton: Skeleton) -> list[PlanIssue]:
    solver_issues = [
        PlanIssue(
            rule=v.rule,
            severity=v.severity,
            section_path=f"days[{v.day}]" + (f".place[{v.place_id}]" if v.place_id else ""),
            message=v.message,
            day=v.day,
        )
        for v in check_trip([(d.constraints, d.pool, d.schedule) for d in skeleton.days])
    ]
    return solver_issues + validate_plan(plan, brief, skeleton.destination.tags)


def strip_times(text: DayText) -> DayText:
    def clean(value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = re.sub(r"\s{2,}", " ", CLOCK_TIME.sub("", value)).strip(" ,;")
        return cleaned or None

    blocks = [
        BlockText(
            ref=b.ref,
            title=clean(b.title) or "Visit",
            description=clean(b.description) or b.title,
            tip=clean(b.tip),
            booking_needed=b.booking_needed,
            booking_tip=clean(b.booking_tip),
        )
        for b in text.blocks
    ]
    return DayText(area=text.area, blocks=blocks)


async def critique_and_repair(
    brief: TripBrief,
    skeleton: Skeleton,
    day_texts: list[DayText],
    assemble: Assemble,
    deps: PipelineDeps,
) -> TripPlan:
    texts = list(day_texts)
    for round_number in range(MAX_REPAIR_ROUNDS + 1):
        plan = assemble(texts)
        issues = critique(plan, brief, skeleton)
        text_days = {i.day for i in issues if i.rule == "text_times" and i.day}
        if not text_days or round_number == MAX_REPAIR_ROUNDS:
            break
        for number in sorted(text_days):
            day = skeleton.days[number - 1]
            texts[number - 1] = await compose_day(brief, skeleton, day, deps.llms["fast"], deps)

    if any(i.rule == "text_times" for i in issues):
        texts = [strip_times(text) for text in texts]
        plan = assemble(texts)
        issues = critique(plan, brief, skeleton)

    hard = [i for i in issues if i.severity == "hard"]
    if hard:
        rules = ", ".join(sorted({i.rule for i in hard}))
        raise PlannerError(f"We couldn't build a plan that passes our checks ({rules}).")
    warnings = [
        ValidationWarning(rule=i.rule, section_path=i.section_path, message=i.message)
        for i in issues
    ]
    return plan.model_copy(update={"validation": Validation(passed=True, warnings=warnings)})
