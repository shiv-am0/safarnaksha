"""Seeded generator of realistic synthetic days for the solver's exit-criteria suite.

Same seed → same day, so failures are reproducible: `synthetic_day(17)` is always day 17.
"""

import random

from app.services.solver.models import (
    Candidate,
    CostRange,
    DayConstraints,
    GeoPoint,
    LockedVisit,
    Window,
)

AREAS = {
    "mountain": (32.2432, 77.1892, ("mountain",)),  # Manali
    "city": (26.9124, 75.7873, ("city",)),  # Jaipur
}

OPENING_PATTERNS: list[tuple[Window, ...] | None] = [
    None,  # unknown
    ((9 * 60, 18 * 60),),  # office hours
    ((10 * 60, 13 * 60), (14 * 60, 18 * 60)),  # closed for lunch
    ((16 * 60 + 30, 20 * 60),),  # evening only
    ((6 * 60, 11 * 60),),  # early morning (temples, viewpoints)
    ((0, 24 * 60),),  # always open
    (),  # closed this day
]
PATTERN_WEIGHTS = [3, 4, 2, 1, 1, 2, 1]
RESTAURANT_HOURS: list[tuple[Window, ...] | None] = [
    ((11 * 60, 23 * 60),),
    ((18 * 60, 23 * 60),),
    ((8 * 60, 16 * 60),),
    None,
]


def synthetic_day(seed: int) -> tuple[DayConstraints, list[Candidate]]:
    rng = random.Random(seed)  # noqa: S311  # test data, not security
    area = rng.choice(sorted(AREAS))
    lat0, lng0, tags = AREAS[area]
    spread = 0.03 if area == "city" else 0.06  # mountain spots are further apart

    candidates: list[Candidate] = []
    for i in range(rng.randint(8, 25)):
        is_meal = rng.random() < 0.2
        candidates.append(
            Candidate(
                place_id=f"s{seed}_{'r' if is_meal else 'a'}{i}",
                lat=lat0 + rng.uniform(-spread, spread),
                lng=lng0 + rng.uniform(-spread, spread),
                kind="meal" if is_meal else "activity",
                preference_score=round(rng.random(), 2),
                visit_minutes=60 if is_meal else rng.choice([30, 45, 60, 90, 120, 150]),
                intensity=rng.randint(1, 5),
                cost=CostRange(low=rng.choice([0, 0, 50, 100, 300, 800, 1500])),
                tags=tags,
                open_windows=rng.choice(RESTAURANT_HOURS)
                if is_meal
                else rng.choices(OPENING_PATTERNS, PATTERN_WEIGHTS)[0],
            )
        )

    day_start = rng.choice([7 * 60, 9 * 60, 10 * 60 + 30])
    day_end = rng.choice([21 * 60 + 30, 23 * 60])
    locked: list[LockedVisit] = []
    must_visit: list[str] = []
    activities = [c for c in candidates if c.kind == "activity" and c.open_windows != ()]
    if activities and rng.random() < 0.3:  # lock one activity at a time it can really happen
        choice = rng.choice(activities)
        open_, close = (choice.open_windows or ((day_start, day_end),))[0]
        latest = min(close, day_end) - choice.visit_minutes - 60
        earliest = max(open_, day_start) + 30
        if earliest <= latest:
            locked.append(
                LockedVisit(place_id=choice.place_id, start=rng.randint(earliest, latest))
            )
    remaining = [c for c in activities if c.place_id not in {v.place_id for v in locked}]
    if remaining and rng.random() < 0.2:
        must_visit.append(rng.choice(remaining).place_id)

    day = DayConstraints(
        day_number=seed + 1,
        start=GeoPoint(lat=lat0, lng=lng0, tags=tags),
        day_start=day_start,
        day_end=day_end,
        lunch_window=(12 * 60 + 30, 14 * 60 + 30),
        dinner_window=(19 * 60 + 30, 21 * 60 + 30),
        max_stops=rng.choice([3, 4, 6]),
        max_travel_minutes=rng.choice([120, 240, 480]),
        budget_cap=rng.choice([None, 800, 2000]),
        locked=tuple(locked),
        must_visit=tuple(must_visit),
    )
    return day, candidates
