"""Turn the TripBrief into the solver's daily rules (Assumptions; D-025).

- Day starts with the traveller's morning rhythm; it ends back at the stay after dinner.
- Lunch 12:30 to 14:30, dinner 19:30 to 21:30 (night owls: dinner 20:00 to 22:30, back by 23:00).
- Stops per day come from the effective pace; travel per day from the brief.
- The daily activities budget is a share of the per-person daily budget, in the trip's
  currency (candidates' costs use the same currency).
"""

from collections.abc import Sequence

from app.schemas.trip_brief import TripBrief
from app.services.solver.models import DayConstraints, GeoPoint, LockedVisit

DAY_START = {"early": 7 * 60, "normal": 9 * 60, "late": 10 * 60 + 30}
DAY_END = 21 * 60 + 30
NIGHT_OWL_DAY_END = 23 * 60
LUNCH_WINDOW = (12 * 60 + 30, 14 * 60 + 30)
DINNER_WINDOW = (19 * 60 + 30, 21 * 60 + 30)
NIGHT_OWL_DINNER_WINDOW = (20 * 60, 22 * 60 + 30)
NO_TRAVEL_LIMIT_MINUTES = 8 * 60  # "no limit" still means a day isn't spent in a car
ACTIVITIES_BUDGET_SHARE = 0.35  # of the per-person daily budget (stays, food, transport: rest)


def activities_budget_per_day(brief: TripBrief) -> int | None:
    """None when the traveller's budget doesn't cover activities (no cap then)."""
    if "activities" not in brief.budget.covers:
        return None
    return round(brief.budget.per_person_per_day * ACTIVITIES_BUDGET_SHARE)


def day_constraints(
    brief: TripBrief,
    day_number: int,
    stay: GeoPoint,
    *,
    locked: Sequence[LockedVisit] = (),
    must_visit: Sequence[str] = (),
) -> DayConstraints:
    night_owl = brief.day_rhythm.night_owl
    return DayConstraints(
        day_number=day_number,
        start=stay,
        day_start=DAY_START[brief.day_rhythm.start],
        day_end=NIGHT_OWL_DAY_END if night_owl else DAY_END,
        lunch_window=LUNCH_WINDOW,
        dinner_window=NIGHT_OWL_DINNER_WINDOW if night_owl else DINNER_WINDOW,
        max_stops=brief.pace.max_blocks_per_day,
        max_travel_minutes=brief.transport.max_travel_minutes_per_day or NO_TRAVEL_LIMIT_MINUTES,
        budget_cap=activities_budget_per_day(brief),
        locked=tuple(locked),
        must_visit=tuple(must_visit),
    )
