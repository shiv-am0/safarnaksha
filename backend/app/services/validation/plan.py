"""Plan-level checks (PRD §6.3; CLAUDE.md rule 6: every plan is validated before saving).

These need only the plan and its brief, so they apply equally to AI plans and to plans the
traveller edits by hand (Phase 6). The solver's own critics (critics/rules.py) run too for
AI plans, where the solver's inputs are known.
"""

import re
from dataclasses import dataclass
from datetime import timedelta
from typing import Literal

from app.schemas.plan import Block, TripPlan
from app.schemas.trip_brief import TripBrief
from app.services.critics.altitude import sleeps_high

Severity = Literal["hard", "warn"]

# Clock times in text ("9:30", "at 7 pm"): text must not repeat or contradict the schedule.
CLOCK_TIME = re.compile(
    r"\b(?:[01]?\d|2[0-3]):[0-5]\d\b|\b(?:1[0-2]|0?[1-9])\s?(?:am|pm|a\.m\.|p\.m\.)(?!\w)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class PlanIssue:
    rule: str
    severity: Severity
    section_path: str
    message: str
    day: int | None = None


def _block_path(day: int, block: Block) -> str:
    return f"days[{day}].blocks[{block.id}]"


def check_dates(plan: TripPlan, brief: TripBrief) -> list[PlanIssue]:
    issues = []
    if len(plan.days) != brief.dates.num_days:
        issues.append(
            PlanIssue(
                "dates", "hard", "days", f"{len(plan.days)} days, expected {brief.dates.num_days}."
            )
        )
    for offset, day in enumerate(plan.days):
        expected = plan.summary.start_date + timedelta(days=offset)
        if day.day_number != offset + 1 or day.date != expected:
            issues.append(
                PlanIssue("dates", "hard", f"days[{offset + 1}]", "Days aren't consecutive.")
            )
    return issues


def check_blocks(plan: TripPlan, brief: TripBrief) -> list[PlanIssue]:
    issues = []
    for day in plan.days:
        previous: Block | None = None
        for block in day.blocks:
            path = _block_path(day.day_number, block)
            if block.end_time <= block.start_time:
                issues.append(
                    PlanIssue(
                        "chronological", "hard", path, "Ends before it starts.", day.day_number
                    )
                )
            if previous is not None:
                travel = previous.travel_to_next.duration_min if previous.travel_to_next else 0
                if _minutes(previous.end_time) + travel > _minutes(block.start_time):
                    issues.append(
                        PlanIssue(
                            "no_overlap", "hard", path, "Overlaps the stop before.", day.day_number
                        )
                    )
            if block.place_id is not None and block.place_id not in plan.places:
                issues.append(
                    PlanIssue("grounding", "hard", path, "Unknown place.", day.day_number)
                )
            for field, text in (
                ("title", block.title),
                ("description", block.description),
                ("tip", block.tip or ""),
            ):
                if CLOCK_TIME.search(text):
                    issues.append(
                        PlanIssue(
                            "text_times",
                            "hard",
                            f"{path}.{field}",
                            "Text mentions a clock time; the schedule owns times.",
                            day.day_number,
                        )
                    )
            previous = block
        activities = sum(1 for block in day.blocks if block.type == "activity")
        allowed = 1 if day.rest_day else brief.pace.max_blocks_per_day
        if activities > allowed:
            issues.append(
                PlanIssue(
                    "pace",
                    "hard",
                    f"days[{day.day_number}]",
                    f"{activities} stops, more than {allowed}.",
                    day.day_number,
                )
            )
        meals = sum(1 for block in day.blocks if block.type == "meal")
        if meals < 2:
            issues.append(
                PlanIssue(
                    "meals",
                    "warn",
                    f"days[{day.day_number}]",
                    "Fewer than two meals planned.",
                    day.day_number,
                )
            )
    for stay in plan.stays:
        if stay.place_id is not None and stay.place_id not in plan.places:
            issues.append(PlanIssue("grounding", "hard", f"stays[{stay.id}]", "Unknown place."))
    return issues


def check_budget(plan: TripPlan) -> list[PlanIssue]:
    budget = plan.budget
    limit = budget.user_budget_total * (100 + budget.flexibility_pct) / 100
    if budget.estimated_total.high > limit:
        return [
            PlanIssue(
                "budget",
                "warn",
                "budget",
                f"Could cost up to {budget.estimated_total.high:,} {budget.currency}, above your "
                f"{round(limit):,} limit.",
            )
        ]
    return []


def check_altitude(plan: TripPlan, destination_tags: tuple[str, ...]) -> list[PlanIssue]:
    """The first night at a high base (≥ 2,750 m) follows a rest day (D-031)."""
    issues = []
    rest_days = {day.day_number for day in plan.days if day.rest_day}
    destination = plan.summary.destination.name
    for stay in plan.stays:
        if stay.nights and sleeps_high(stay.area, destination, destination_tags):
            first = min(stay.nights)
            if first not in rest_days:
                issues.append(
                    PlanIssue(
                        "altitude",
                        "hard",
                        f"days[{first}]",
                        "First day at high altitude must be a rest day.",
                        first,
                    )
                )
    return issues


def check_locked(plan: TripPlan, previous: TripPlan | None) -> list[PlanIssue]:
    """Locked blocks are identical to the previous version (CLAUDE.md rule 7)."""
    if previous is None:
        return []
    now = {block.id: block for day in plan.days for block in day.blocks}
    issues = []
    for day in previous.days:
        for block in day.blocks:
            if block.locked and now.get(block.id) != block:
                issues.append(
                    PlanIssue(
                        "locked",
                        "hard",
                        _block_path(day.day_number, block),
                        "A locked stop changed.",
                        day.day_number,
                    )
                )
    return issues


def validate_plan(
    plan: TripPlan,
    brief: TripBrief,
    destination_tags: tuple[str, ...] = (),
    previous: TripPlan | None = None,
) -> list[PlanIssue]:
    return [
        *check_dates(plan, brief),
        *check_blocks(plan, brief),
        *check_budget(plan),
        *check_altitude(plan, destination_tags),
        *check_locked(plan, previous),
    ]


def _minutes(clock: str) -> int:
    hours, minutes = clock.split(":")
    return int(hours) * 60 + int(minutes)
