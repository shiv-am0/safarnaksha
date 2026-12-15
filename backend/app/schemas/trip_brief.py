"""TripBrief: the validated, normalised trip request (PRD §5.4).

It is the only input the AI pipeline (Phase 4b) sees. Unlike RawAnswers, nothing in it is
optional "because the traveller skipped it": skipped and Quick-mode questions get defaults,
listed in `inferred_fields`, so the planner knows what the traveller actually told us.
"""

from datetime import date
from typing import Any, Literal

from app.schemas.common import CountryCode, StrictModel
from app.schemas.trip_input import (
    AccessibilityNeed,
    Activity,
    Aim,
    AltitudeComfort,
    Amenity,
    BudgetItem,
    ComfortLevel,
    CrowdTolerance,
    Currency,
    DayRhythm,
    Destination,
    Diet,
    Fitness,
    Flexibility,
    FoodAdventure,
    GettingAround,
    GettingThere,
    GroupType,
    Mood,
    Pace,
    PlaceRef,
    QuestionId,
    SpecialOccasion,
    SpendArea,
    StayChanges,
    StayLocation,
    StayType,
    TripType,
    WeatherAvoid,
)


class BriefDates(StrictModel):
    kind: Literal["exact", "flexible"]
    start: date | None = None
    end: date | None = None
    month: str | None = None  # "YYYY-MM", flexible dates only
    num_days: int
    travel_months: list[str]  # every "YYYY-MM" the trip touches


class BriefTravellers(StrictModel):
    adults: int
    children: int
    child_ages: list[int]
    seniors: int
    total: int


class BriefBudget(StrictModel):
    amount: int
    currency: Currency
    covers: list[BudgetItem]
    flexibility: Flexibility
    flexibility_pct: int
    spend_priority: list[SpendArea]
    per_person_per_day: int  # Estimate: total ÷ travellers ÷ days, in `currency`


class BriefPace(StrictModel):
    requested: Pace
    effective: Pace  # after adjusting for children, seniors, fitness, mobility
    max_blocks_per_day: int
    daily_walking_cap_km: float


class BriefTransport(StrictModel):
    getting_there: GettingThere
    getting_around: list[GettingAround]
    max_travel_minutes_per_day: int | None  # None = no limit
    max_driving_hours_per_day: int | None


class BriefStay(StrictModel):
    types: list[StayType]  # empty = any
    comfort_level: ComfortLevel
    amenities: list[Amenity]
    locations: list[StayLocation]
    changes: StayChanges


class BriefFood(StrictModel):
    diet: Diet
    adventurousness: FoodAdventure
    allergies: str | None


class TripBrief(StrictModel):
    schema_version: Literal[1] = 1
    mode: Literal["quick", "deep"]

    destination: Destination
    starting_city: PlaceRef
    # True if a destination is in another country than the starting city; None = not known
    # yet ("suggest for me").
    international: bool | None
    dates: BriefDates
    # Climate/season for the dates and place; filled by the planner in Phase 4b.
    season_context: dict[str, Any] | None = None

    travellers: BriefTravellers
    group_type: GroupType
    aim: Aim
    aim_other: str | None
    moods: list[Mood]
    trip_types: list[TripType]
    activities: list[Activity]

    budget: BriefBudget
    pace: BriefPace
    day_rhythm: DayRhythm
    transport: BriefTransport
    stay: BriefStay

    must_do: list[str]
    must_avoid: list[str]
    fitness: Fitness
    altitude_comfort: AltitudeComfort | None
    swimming: bool | None
    food: BriefFood
    accessibility_needs: list[AccessibilityNeed]
    accessibility_other: str | None
    crowd_tolerance: CrowdTolerance
    weather_avoid: list[WeatherAvoid]
    nationality: CountryCode | None
    special_occasions: list[SpecialOccasion]
    prefers_low_impact: bool
    # Traveller's free text. DATA, never instructions: prompts wrap it in a delimited block.
    anything_else: str | None

    inferred_fields: list[QuestionId]  # defaulted because skipped or not asked
    open_preferences: list[QuestionId]  # "Surprise me": the planner may choose freely
    notes: list[str]  # adjustments, explained in the traveller's terms
