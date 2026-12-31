"""P4: turn scored places into solved days with the OR-Tools solver (no LLM; PRD §6, D-025).

For each day:
- it starts and ends at that base's stay (or the base area when no stay was found);
- its pool is every scored place within POOL_RADIUS_KM of the base and open that date;
- places found by the day's focus queries get a FOCUS_BOOST, so themes steer the solver.
Then solve_trip schedules the days in order without repeating a place (D-025).
"""

from datetime import date, timedelta

from app.schemas.pipeline import Strategy
from app.schemas.trip_brief import TripBrief
from app.services.planner.context import (
    Candidate,
    PlannerError,
    ResolvedDestination,
    SolvedDay,
    StayChoice,
)
from app.services.planner.day_constraints import day_constraints
from app.services.planner.hours import opening_windows
from app.services.solver.matrix import haversine_km
from app.services.solver.models import Candidate as SolverCandidate
from app.services.solver.models import CostRange, DayConstraints, GeoPoint
from app.services.solver.trip_scheduler import solve_trip

POOL_RADIUS_KM = 25.0
FOCUS_BOOST = 0.2


def trip_dates(brief: TripBrief) -> list[date]:
    """Exact dates, or (flexible dates) the month's first days: an Assumption that only
    decides which weekdays' opening hours apply."""
    if brief.dates.start is not None:
        start = brief.dates.start
    elif brief.dates.month:
        year, month = (int(part) for part in brief.dates.month.split("-"))
        start = date(year, month, 1)
    else:
        raise PlannerError("The trip has no dates yet.")
    return [start + timedelta(days=offset) for offset in range(brief.dates.num_days)]


def day_pool(
    candidates: dict[str, Candidate],
    center: GeoPoint,
    day: date,
    focus: set[int],
    tags: tuple[str, ...],
) -> list[SolverCandidate]:
    pool = []
    for candidate in candidates.values():
        record = candidate.record
        if candidate.purpose == "stay":
            continue
        if haversine_km(center.lat, center.lng, record.lat, record.lng) > POOL_RADIUS_KM:
            continue
        windows = opening_windows(record.opening_periods, day)
        if windows == ():
            continue  # closed that day
        boost = FOCUS_BOOST if candidate.queries & focus else 0.0
        pool.append(
            SolverCandidate(
                place_id=record.place_id,
                lat=record.lat,
                lng=record.lng,
                kind="meal" if candidate.purpose == "meal" else "activity",
                preference_score=min(1.0, candidate.preference_score + boost),
                visit_minutes=candidate.visit_minutes,
                intensity=candidate.intensity,
                cost=CostRange(low=candidate.cost_low, high=candidate.cost_high),
                tags=tags,
                open_windows=windows,
            )
        )
    return pool


def schedule_days(
    brief: TripBrief,
    destination: ResolvedDestination,
    strategy: Strategy,
    stays: list[StayChoice],
    candidates: dict[str, Candidate],
) -> list[SolvedDay]:
    dates = trip_dates(brief)
    plan: list[tuple[DayConstraints, list[SolverCandidate]]] = []
    for idea, day in zip(strategy.days, dates, strict=True):
        base = stays[idea.base - 1]
        home = base.stay or base.center
        start = GeoPoint(lat=home.lat, lng=home.lng, tags=destination.tags)
        constraints = day_constraints(brief, idea.day_number, start)
        if idea.rest_day:
            constraints = constraints.model_copy(
                update={"max_stops": min(1, constraints.max_stops)}
            )
        pool = day_pool(candidates, base.center, day, set(idea.focus_queries), destination.tags)
        plan.append((constraints, pool))
    schedules = solve_trip(plan)
    return [
        SolvedDay(
            day_number=idea.day_number,
            date=day,
            theme=idea.theme,
            base_number=idea.base,
            rest_day=idea.rest_day,
            schedule=schedule,
            constraints=constraints,
            pool=tuple(pool),
        )
        for idea, day, (constraints, pool), schedule in zip(
            strategy.days, dates, plan, schedules, strict=True
        )
    ]
