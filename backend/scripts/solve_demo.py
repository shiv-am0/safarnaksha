"""Print a solved sample day as a timetable, for a quick manual check of the solver.

Usage (from backend/): uv run python -m scripts.solve_demo
The sample: BUILD_PLAN's family trip, a day in Manali (2 adults + a 7-year-old, balanced pace).
"""

from app.services.critics.rules import check_day
from app.services.planner.day_constraints import day_constraints
from app.services.solver.day_scheduler import solve_day
from app.services.solver.models import Candidate, CostRange, DaySchedule, GeoPoint
from app.services.trip_brief import derive_trip_brief
from tests.factories import raw_answers

MOUNTAIN = ("mountain",)
STAY = GeoPoint(lat=32.2432, lng=77.1892, tags=MOUNTAIN)


def place(
    pid: str,
    lat: float,
    lng: float,
    score: float,
    minutes: int,
    cost: int = 0,
    hours: tuple[tuple[int, int], ...] | None = None,
    kind: str = "activity",
) -> Candidate:
    return Candidate.model_validate(
        {
            "place_id": pid,
            "lat": lat,
            "lng": lng,
            "kind": kind,
            "preference_score": score,
            "visit_minutes": minutes,
            "cost": CostRange(low=cost),
            "tags": MOUNTAIN,
            "open_windows": hours,
        }
    )


CANDIDATES = [
    place("Hadimba Temple", 32.2484, 77.1806, 0.9, 60, 50, ((8 * 60, 18 * 60),)),
    place("Vashisht hot springs", 32.2653, 77.1874, 0.8, 90),
    place(
        "Himachal Culture Museum",
        32.2441,
        77.1857,
        0.55,
        90,
        100,
        ((10 * 60, 13 * 60), (14 * 60, 17 * 60)),
    ),
    place("Old Manali walk", 32.2532, 77.1778, 0.7, 120),
    place("Jogini Falls", 32.2735, 77.1965, 0.75, 150),
    place("Solang Valley", 32.3166, 77.1576, 0.85, 180, 1500),
    place("Van Vihar", 32.2420, 77.1880, 0.5, 45, 30, ((9 * 60, 19 * 60),)),
    place("Cafe 1947", 32.2540, 77.1770, 0.6, 60, 500, ((9 * 60, 23 * 60),), "meal"),
    place("Johnson's Cafe", 32.2470, 77.1830, 0.7, 60, 700, ((18 * 60, 23 * 60),), "meal"),
]


def clock(minute: int) -> str:
    hours, minutes = divmod(minute, 60)
    return f"{(hours % 12) or 12}:{minutes:02d} {'am' if hours < 12 else 'pm'}"


def show(schedule: DaySchedule) -> None:
    print(f"Day {schedule.day_number}: {schedule.status} in {schedule.runtime_ms} ms")
    print(f"  leave the stay, {schedule.travel_from_start_minutes} min")
    for visit in schedule.visits:
        name = visit.place_id or f"{visit.meal} near the route"
        print(f"  {clock(visit.start):>8} to {clock(visit.end):>8}  {name}")
        if visit.travel_to_next_minutes:
            print(f"{'':22}then {visit.travel_to_next_minutes} min travel")
    print(
        f"  back to the stay, {schedule.travel_to_end_minutes} min; "
        f"total travel {schedule.total_travel_minutes} min"
    )
    print(f"  not today: {', '.join(schedule.dropped) or 'nothing'}")
    for relaxation in schedule.relaxed:
        print(f"  note: {relaxation.reason}")


if __name__ == "__main__":
    brief = derive_trip_brief(raw_answers())
    day = day_constraints(brief, 1, STAY)
    schedule = solve_day(day, CANDIDATES)
    show(schedule)
    issues = check_day(day, CANDIDATES, schedule)
    print(
        f"  critics: {len([v for v in issues if v.severity == 'hard'])} problems, "
        f"{len([v for v in issues if v.severity == 'warn'])} warnings"
    )
