"""Inputs and outputs of the day scheduler (PRD §6 P4). Pure data, no I/O.

Units: times are whole minutes since midnight (9:30 am = 570); money is whole units of the
trip's currency, per person (rupees for most trips). The planner (Phase 4b) converts
places, hours and prices into these.
"""

import itertools
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

MINUTES_PER_DAY = 24 * 60

Minute = Annotated[int, Field(ge=0, le=MINUTES_PER_DAY)]
Window = tuple[Minute, Minute]


class FrozenModel(BaseModel):
    """Immutable, strict models: the solver never changes its inputs."""

    model_config = ConfigDict(frozen=True, extra="forbid")


def _check_window(window: Window, label: str) -> None:
    if window[0] >= window[1]:
        raise ValueError(f"{label} must open before it closes: {window}")


class GeoPoint(FrozenModel):
    lat: Annotated[float, Field(ge=-90, le=90)]
    lng: Annotated[float, Field(ge=-180, le=180)]
    tags: tuple[str, ...] = ()


class CostRange(FrozenModel):
    """Estimated cost per person, in rupees. `high` defaults to `low` (a fixed price)."""

    low: Annotated[int, Field(ge=0)] = 0
    high: Annotated[int, Field(ge=0)] = 0

    @model_validator(mode="before")
    @classmethod
    def _high_defaults_to_low(cls, data: object) -> object:
        if isinstance(data, dict) and "high" not in data and "low" in data:
            return {**data, "high": data["low"]}
        return data

    @model_validator(mode="after")
    def _ordered(self) -> "CostRange":
        if self.high < self.low:
            raise ValueError("cost high must be >= low")
        return self


class Candidate(FrozenModel):
    """A scored place that may be scheduled."""

    place_id: Annotated[str, Field(min_length=1)]
    lat: Annotated[float, Field(ge=-90, le=90)]
    lng: Annotated[float, Field(ge=-180, le=180)]
    kind: Literal["activity", "meal"] = "activity"
    preference_score: Annotated[float, Field(ge=0, le=1)]
    visit_minutes: Annotated[int, Field(ge=10, le=600)]
    intensity: Annotated[int, Field(ge=1, le=5)] = 2
    cost: CostRange = CostRange()
    tags: tuple[str, ...] = ()
    # Opening hours on this date. None = unknown (treated as open; critics warn).
    # Empty tuple = closed all day.
    open_windows: tuple[Window, ...] | None = None

    @model_validator(mode="after")
    def _valid_windows(self) -> "Candidate":
        if self.open_windows:
            for window in self.open_windows:
                _check_window(window, f"{self.place_id} opening window")
            ordered = sorted(self.open_windows)
            for earlier, later in itertools.pairwise(ordered):
                if later[0] < earlier[1]:
                    raise ValueError(f"{self.place_id} opening windows overlap")
        return self


class LockedVisit(FrozenModel):
    """The traveller fixed this place at this start time; the solver must keep it."""

    place_id: str
    start: Minute


class DayConstraints(FrozenModel):
    day_number: Annotated[int, Field(ge=1)]
    start: GeoPoint  # where the day starts (usually the stay)
    end: GeoPoint | None = None  # where it ends; None = back to `start`
    day_start: Minute
    day_end: Minute
    lunch_window: Window | None = None  # when lunch may happen (start and finish inside)
    dinner_window: Window | None = None
    meal_minutes: Annotated[int, Field(ge=20, le=180)] = 60
    max_stops: Annotated[int, Field(ge=0, le=12)]  # activities only; meals don't count
    max_travel_minutes: Annotated[int, Field(ge=0)] | None = None
    # Activities' share of the budget: rupees per person, this day (meals not included).
    budget_cap: Annotated[int, Field(ge=0)] | None = None
    locked: tuple[LockedVisit, ...] = ()
    must_visit: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _valid(self) -> "DayConstraints":
        _check_window((self.day_start, self.day_end), "day")
        for label, window in (("lunch", self.lunch_window), ("dinner", self.dinner_window)):
            if window is not None:
                _check_window(window, label)
                if window[1] - window[0] < self.meal_minutes:
                    raise ValueError(f"{label} window is shorter than a meal")
        locked_ids = [visit.place_id for visit in self.locked]
        if len(set(locked_ids)) != len(locked_ids):
            raise ValueError("a place can only be locked once per day")
        return self

    @property
    def end_point(self) -> GeoPoint:
        return self.end or self.start


class TravelModel(FrozenModel):
    """Straight-line travel estimate (D-023: no routing API in the MVP). Assumptions."""

    detour_factor: float = 1.35  # roads are longer than a straight line
    speed_kmh_mountain: float = 22.0  # winding hill roads
    speed_kmh_city: float = 18.0  # traffic
    speed_kmh_default: float = 35.0
    buffer_minutes: int = 5  # parking, finding the entrance
    same_spot_km: float = 0.15  # closer than this = walk over
    same_spot_minutes: int = 3


VisitKind = Literal["activity", "meal", "meal_break"]
MealSlot = Literal["lunch", "dinner"]


class Visit(FrozenModel):
    # None for a meal break placeholder (a restaurant is chosen later, near the route).
    place_id: str | None
    kind: VisitKind
    meal: MealSlot | None = None
    start: Minute
    end: Minute
    travel_to_next_minutes: int = 0  # 0 for the last visit before heading back
    travel_to_next_km: float = 0.0


class Relaxation(FrozenModel):
    code: Literal[
        "travel_limit_raised",
        "day_extended",
        "budget_cap_removed",
        "must_visit_dropped",
        "meal_skipped",
    ]
    reason: str  # in the traveller's terms, shown in the plan


SolveStatus = Literal["optimal", "feasible", "relaxed", "infeasible"]


class DaySchedule(FrozenModel):
    day_number: int
    status: SolveStatus
    visits: tuple[Visit, ...] = ()
    travel_from_start_minutes: int = 0  # stay → first visit
    travel_to_end_minutes: int = 0  # last visit → stay
    dropped: tuple[str, ...] = ()  # candidates not scheduled
    relaxed: tuple[Relaxation, ...] = ()
    infeasible_reason: str | None = None
    objective: int | None = None
    runtime_ms: int = 0

    @property
    def total_travel_minutes(self) -> int:
        legs = sum(visit.travel_to_next_minutes for visit in self.visits)
        return self.travel_from_start_minutes + legs + self.travel_to_end_minutes
