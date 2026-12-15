"""Schedule a whole trip: solve the days in order, never repeating a place."""

from collections.abc import Sequence

from app.services.solver.day_scheduler import DEFAULT_TRAVEL, solve_day
from app.services.solver.models import Candidate, DayConstraints, DaySchedule, TravelModel


def solve_trip(
    days: Sequence[tuple[DayConstraints, Sequence[Candidate]]],
    travel: TravelModel = DEFAULT_TRAVEL,
) -> list[DaySchedule]:
    """Each day gets its own candidates (the planner groups them by area). A place scheduled
    on an earlier day is removed from later days, unless a later day has it locked or as a
    must-visit (the traveller asked for it there)."""
    used: set[str] = set()
    schedules: list[DaySchedule] = []
    for day, candidates in days:
        keep = {v.place_id for v in day.locked} | set(day.must_visit)
        available = [c for c in candidates if c.place_id not in used or c.place_id in keep]
        schedule = solve_day(day, available, travel)
        schedules.append(schedule)
        used |= {v.place_id for v in schedule.visits if v.place_id}
    return schedules
