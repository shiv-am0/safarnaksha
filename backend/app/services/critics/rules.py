"""Critics: independent checks of a scheduled trip (PRD §6.3, P6).

They don't trust the solver: every plan, AI-made or user-edited, is re-checked here
before it's stored (CLAUDE.md rule 6). Rules the solver relaxed on purpose (recorded in
`DaySchedule.relaxed`) are not reported again. Pure functions, no I/O.

Severity: "hard" = the plan is wrong and must be repaired; "warn" = worth showing, not wrong
(e.g. opening hours unknown, or the traveller locked a visit outside opening hours).
"""

import itertools
from collections.abc import Mapping, Sequence
from typing import Literal

from app.services.solver.models import (
    Candidate,
    DayConstraints,
    DaySchedule,
    FrozenModel,
    MealSlot,
    Visit,
)
from app.services.solver.relaxation import EXTRA_DAY_MINUTES

Severity = Literal["hard", "warn"]


class Violation(FrozenModel):
    rule: str
    day: int
    severity: Severity
    message: str
    place_id: str | None = None


class LockedSlot(FrozenModel):
    """Where a locked visit was in the previous version: it must not move."""

    day: int
    start: int
    end: int


def _clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def _inside(visit: Visit, windows: Sequence[tuple[int, int]]) -> bool:
    return any(open_ <= visit.start and visit.end <= close for open_, close in windows)


def check_day(
    day: DayConstraints, candidates: Sequence[Candidate], schedule: DaySchedule
) -> list[Violation]:
    n = day.day_number
    if schedule.status == "infeasible":
        return [
            Violation(
                rule="infeasible",
                day=n,
                severity="hard",
                message=schedule.infeasible_reason or "This day couldn't be planned.",
            )
        ]

    by_id = {c.place_id: c for c in candidates}
    relaxed = {r.code for r in schedule.relaxed}
    locked = {v.place_id: v.start for v in day.locked}
    visits = schedule.visits
    found: list[Violation] = []

    def add(
        rule: str, message: str, place_id: str | None = None, severity: Severity = "hard"
    ) -> None:
        found.append(
            Violation(rule=rule, day=n, severity=severity, message=message, place_id=place_id)
        )

    # Order and timing.
    for visit in visits:
        if visit.end <= visit.start:
            add(
                "chronological",
                f"A visit ends before it starts at {_clock(visit.start)}.",
                visit.place_id,
            )
    for earlier, later in itertools.pairwise(visits):
        if earlier.end + earlier.travel_to_next_minutes > later.start:
            add(
                "no_overlap",
                f"Not enough time to get from one stop to the next at {_clock(later.start)}.",
                later.place_id,
            )

    # Day bounds.
    day_end = day.day_end + (EXTRA_DAY_MINUTES if "day_extended" in relaxed else 0)
    if visits:
        if visits[0].start - schedule.travel_from_start_minutes < day.day_start:
            add("day_bounds", f"The day starts before {_clock(day.day_start)}.", visits[0].place_id)
        if visits[-1].end + schedule.travel_to_end_minutes > day_end:
            add("day_bounds", f"The day ends after {_clock(day_end)}.", visits[-1].place_id)

    # Grounding and opening hours.
    for visit in visits:
        if visit.place_id is None:
            continue
        candidate = by_id.get(visit.place_id)
        if candidate is None:
            add("grounding", "A stop isn't one of the places we found.", visit.place_id)
            continue
        if candidate.open_windows is None:
            add(
                "opening_hours",
                "Opening hours unknown; check before going.",
                visit.place_id,
                "warn",
            )
        elif not _inside(visit, candidate.open_windows):
            severity: Severity = "warn" if visit.place_id in locked else "hard"
            add("opening_hours", f"Closed at {_clock(visit.start)}.", visit.place_id, severity)

    # Meals.
    windows: dict[MealSlot, tuple[int, int] | None] = {
        "lunch": day.lunch_window,
        "dinner": day.dinner_window,
    }
    for slot, window in windows.items():
        if window is None:
            continue
        meals = [v for v in visits if v.meal == slot]
        if not meals and "meal_skipped" not in relaxed:
            add("meals", f"No {slot} planned.")
        for meal in meals:
            if not (window[0] <= meal.start and meal.end <= window[1]):
                add(
                    "meals",
                    f"{slot.capitalize()} at {_clock(meal.start)} is outside meal time.",
                    meal.place_id,
                )

    # Pace, travel, budget.
    activities = [v for v in visits if v.kind == "activity"]
    allowed_stops = max(day.max_stops, len(day.locked) + len(day.must_visit))
    if len(activities) > allowed_stops:
        add("pace", f"{len(activities)} stops, more than the {allowed_stops} your pace allows.")
    travel_capped = day.max_travel_minutes is not None and "travel_limit_raised" not in relaxed
    if travel_capped and schedule.total_travel_minutes > (day.max_travel_minutes or 0):
        add(
            "travel",
            f"{schedule.total_travel_minutes} minutes of travel, over the "
            f"{day.max_travel_minutes} limit.",
        )
    if day.budget_cap is not None and "budget_cap_removed" not in relaxed:
        # The cap covers activities; meals are budgeted separately (as in the solver).
        spend = sum(
            by_id[v.place_id].cost.low
            for v in visits
            if v.kind == "activity" and v.place_id in by_id
        )
        if spend > day.budget_cap:
            add("budget", f"At least ₹{spend:,} per person, over this day's ₹{day.budget_cap:,}.")

    # Locked visits keep their time.
    for place_id, start in locked.items():
        if not any(v.place_id == place_id and v.start == start for v in visits):
            add("locked", f"A locked stop isn't at {_clock(start)} any more.", place_id)
    return found


def check_trip(
    days: Sequence[tuple[DayConstraints, Sequence[Candidate], DaySchedule]],
    previous_locked: Mapping[str, LockedSlot] | None = None,
) -> list[Violation]:
    """All day checks, plus rules across days: no repeats, locked stops unchanged."""
    found = [v for day, candidates, schedule in days for v in check_day(day, candidates, schedule)]

    seen: dict[str, int] = {}
    for day, _, schedule in days:
        keep = {v.place_id for v in day.locked} | set(day.must_visit)
        for visit in schedule.visits:
            if visit.place_id is None or visit.place_id in keep:
                continue
            if visit.place_id in seen and seen[visit.place_id] != day.day_number:
                found.append(
                    Violation(
                        rule="repeat",
                        day=day.day_number,
                        severity="hard",
                        place_id=visit.place_id,
                        message=f"Already on day {seen[visit.place_id]}.",
                    )
                )
            seen.setdefault(visit.place_id, day.day_number)

    for place_id, slot in (previous_locked or {}).items():
        same = any(
            schedule.day_number == slot.day
            and any(
                v.place_id == place_id and v.start == slot.start and v.end == slot.end
                for v in schedule.visits
            )
            for _, _, schedule in days
        )
        if not same:
            found.append(
                Violation(
                    rule="locked",
                    day=slot.day,
                    severity="hard",
                    place_id=place_id,
                    message="A locked stop changed; locked stops must stay exactly as they were.",
                )
            )
    return found


def hard_violations(violations: Sequence[Violation]) -> list[Violation]:
    return [v for v in violations if v.severity == "hard"]
