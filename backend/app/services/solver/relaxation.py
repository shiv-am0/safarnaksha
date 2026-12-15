"""What the scheduler may loosen when a day can't fit, and in which order (PRD §17).

All visits are optional except locked and must-visit ones, so a day only becomes
impossible when those can't fit. The steps below are tried one after another, each
on top of the previous ones. Locked visits are never loosened: the traveller chose them.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace

from app.services.solver.models import MINUTES_PER_DAY, DayConstraints, Relaxation

EXTRA_DAY_MINUTES = 60


@dataclass(frozen=True)
class Limits:
    """The parts of a day's constraints that relaxation may change."""

    day_end: int
    max_travel_minutes: int | None
    budget_cap: int | None
    must_visit: tuple[str, ...]

    @classmethod
    def from_day(cls, day: DayConstraints) -> "Limits":
        return cls(day.day_end, day.max_travel_minutes, day.budget_cap, day.must_visit)


def _clock(minute: int) -> str:
    hours, minutes = divmod(minute, 60)
    suffix = "am" if hours < 12 or hours == 24 else "pm"
    return f"{(hours % 12) or 12}:{minutes:02d} {suffix}"


def raise_travel_limit(day: DayConstraints, limits: Limits) -> tuple[Limits, Relaxation] | None:
    """Lift the travel cap: a fixed stop that's far away can only be kept this way."""
    if limits.max_travel_minutes is None:
        return None
    return replace(limits, max_travel_minutes=None), Relaxation(
        code="travel_limit_raised",
        reason=f"Day {day.day_number} has more travel than you asked for, to fit the stops "
        "you fixed.",
    )


def extend_day(day: DayConstraints, limits: Limits) -> tuple[Limits, Relaxation] | None:
    if limits.day_end >= MINUTES_PER_DAY:
        return None
    later = min(MINUTES_PER_DAY, limits.day_end + EXTRA_DAY_MINUTES)
    return replace(limits, day_end=later), Relaxation(
        code="day_extended",
        reason=f"Day {day.day_number} ends later than usual (around {_clock(later)}), to fit "
        "the stops you fixed.",
    )


def remove_budget_cap(day: DayConstraints, limits: Limits) -> tuple[Limits, Relaxation] | None:
    if limits.budget_cap is None:
        return None
    return replace(limits, budget_cap=None), Relaxation(
        code="budget_cap_removed",
        reason=f"Day {day.day_number} costs more than its share of the budget, because of the "
        "stops you fixed.",
    )


def drop_must_visits(day: DayConstraints, limits: Limits) -> tuple[Limits, Relaxation] | None:
    if not limits.must_visit:
        return None
    return replace(limits, must_visit=()), Relaxation(
        code="must_visit_dropped",
        reason=f"Some places you wanted couldn't fit on day {day.day_number}; they may fit "
        "another day.",
    )


RelaxationStep = Callable[[DayConstraints, Limits], tuple[Limits, Relaxation] | None]

RELAXATION_ORDER: tuple[RelaxationStep, ...] = (
    raise_travel_limit,
    extend_day,
    remove_budget_cap,
    drop_must_visits,
)
