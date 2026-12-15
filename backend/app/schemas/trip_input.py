"""Questionnaire answers as the browser sends them (PRD §5.2).

`RawAnswers` is the request body for POST /trips and PUT /trips/{id}/inputs, and what
`trip_inputs.raw_answers` stores. It checks shape and ranges only. Whether the answers are
complete enough to save (essentials, dates not in the past) is checked in
`app/services/answer_checks.py`, because "today" and "essential" are business rules.

Every answer field is optional: a missing field means "not answered" (or skipped). Field
names are the question IDs shared with the frontend through the generated types.
"""

from datetime import date
from typing import Annotated, Literal, get_args

from pydantic import AfterValidator, Field, StringConstraints, model_validator

from app.schemas.common import CountryCode, ShortText, StrictModel, no_duplicates

# --- Option sets (one Literal per question; the frontend gets them as TS unions) ---------

GroupType = Literal["solo", "couple", "family", "friends", "colleagues", "mixed"]
Aim = Literal[
    "honeymoon",
    "celebration",
    "recharge",
    "adventure",
    "culture",
    "food",
    "spiritual",
    "photography",
    "workation",
    "reunion",
    "other",
]
Mood = Literal[
    "calm", "romantic", "thrilling", "social", "reflective", "luxurious", "rustic", "playful"
]
TripType = Literal[
    "adventure",
    "offbeat",
    "luxury",
    "backpacking",
    "road_trip",
    "trek",
    "beach",
    "heritage",
    "wildlife",
    "nature",
    "city",
    "wellness",
]
Currency = Literal["INR", "USD", "EUR", "GBP", "AED", "SGD", "THB"]
BudgetItem = Literal[
    "travel_to_destination", "local_transport", "stays", "food", "activities", "shopping"
]
SpendArea = Literal["stay", "experiences", "food", "transit_comfort"]
Flexibility = Literal["strict", "plus_10", "plus_25"]
Pace = Literal["relaxed", "balanced", "packed"]
DayStart = Literal["early", "normal", "late"]
MaxTravelTime = Literal["1h", "2h", "4h", "no_limit"]
GettingThere = Literal["flight", "train", "bus", "self_drive", "no_preference"]
GettingAround = Literal["public_transport", "cabs", "self_drive", "scooter", "walking"]
StayType = Literal["hotel", "resort", "homestay", "hostel", "villa", "camping", "boutique"]
ComfortLevel = Literal["budget", "mid", "premium", "luxury"]
Amenity = Literal["pool", "kitchen", "workspace", "parking", "pet_friendly", "view", "breakfast"]
StayLocation = Literal["central", "quiet", "near_nature", "near_nightlife"]
StayChanges = Literal["one_base", "ok_to_move", "love_variety"]
Activity = Literal[
    "trekking",
    "water_sports",
    "museums",
    "markets",
    "cafes",
    "nightlife",
    "spa",
    "wildlife",
    "photography",
    "workshops",
    "religious_sites",
    "shopping",
    "scenic_drives",
    "food_walks",
]
Fitness = Literal["low", "moderate", "high"]
AltitudeComfort = Literal["comfortable", "unsure", "avoid"]
Diet = Literal["veg", "vegan", "jain", "eggetarian", "non_veg", "halal", "kosher", "no_preference"]
FoodAdventure = Literal["familiar", "some_local", "street_food"]
AccessibilityNeed = Literal["wheelchair", "limited_walking", "stroller", "other"]
CrowdTolerance = Literal["avoid", "dont_mind"]
WeatherAvoid = Literal["rain", "heat", "cold"]
OccasionKind = Literal["birthday", "anniversary", "other"]

MAX_TRIP_DAYS = 30
MAX_TRAVELLERS = 20
FREE_TEXT_MAX = 1000

# --- Answer shapes ------------------------------------------------------------------------


class PlaceRef(StrictModel):
    """A place picked from autocomplete (copied from the places provider's result)."""

    place_id: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    name: Annotated[str, StringConstraints(min_length=1, max_length=120)]
    region: Annotated[str, StringConstraints(max_length=120)] | None = None
    country_code: CountryCode
    tags: Annotated[
        list[Annotated[str, StringConstraints(max_length=24)]], Field(max_length=10)
    ] = Field(default_factory=list)


class SinglePlace(StrictModel):
    kind: Literal["place"]
    place: PlaceRef


class Shortlist(StrictModel):
    """ "I'm choosing between these": 2 or 3 places; the planner picks one (Phase 4b)."""

    kind: Literal["shortlist"]
    places: Annotated[list[PlaceRef], Field(min_length=2, max_length=3)]

    @model_validator(mode="after")
    def _distinct_places(self) -> "Shortlist":
        ids = [p.place_id for p in self.places]
        if len(set(ids)) != len(ids):
            raise ValueError("shortlisted places must be different")
        return self


class SuggestForMe(StrictModel):
    kind: Literal["suggest"]


# A discriminated union: the "kind" field says which shape the rest of the object has.
Destination = Annotated[SinglePlace | Shortlist | SuggestForMe, Field(discriminator="kind")]


class ExactDates(StrictModel):
    kind: Literal["exact"]
    start: date
    end: date

    @model_validator(mode="after")
    def _valid_range(self) -> "ExactDates":
        if self.end < self.start:
            raise ValueError("end date must be on or after the start date")
        if (self.end - self.start).days + 1 > MAX_TRIP_DAYS:
            raise ValueError(f"a trip can be at most {MAX_TRIP_DAYS} days")
        return self


class FlexibleDates(StrictModel):
    """ "Sometime in March, for 5 days." `month` is "YYYY-MM"."""

    kind: Literal["flexible"]
    month: Annotated[str, StringConstraints(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
    num_days: Annotated[int, Field(ge=1, le=MAX_TRIP_DAYS)]


Dates = Annotated[ExactDates | FlexibleDates, Field(discriminator="kind")]


class Travellers(StrictModel):
    adults: Annotated[int, Field(ge=0, le=MAX_TRAVELLERS)] = 1
    children: Annotated[int, Field(ge=0, le=10)] = 0
    child_ages: list[Annotated[int, Field(ge=0, le=17)]] = Field(default_factory=list)
    seniors: Annotated[int, Field(ge=0, le=MAX_TRAVELLERS)] = 0

    @model_validator(mode="after")
    def _consistent(self) -> "Travellers":
        total = self.adults + self.children + self.seniors
        if not 1 <= total <= MAX_TRAVELLERS:
            raise ValueError(f"travellers must be between 1 and {MAX_TRAVELLERS} in total")
        if len(self.child_ages) != self.children:
            raise ValueError("give one age for each child")
        return self


class AimAnswer(StrictModel):
    value: Aim
    other_text: Annotated[str, StringConstraints(max_length=80)] | None = None


class Budget(StrictModel):
    amount: Annotated[int, Field(ge=1, le=1_000_000_000)]
    currency: Currency = "INR"


class DayRhythm(StrictModel):
    start: DayStart = "normal"
    night_owl: bool = False


class DrivingComfort(StrictModel):
    max_hours_per_day: Annotated[int, Field(ge=1, le=12)]


class MustDoAvoid(StrictModel):
    must_do: Annotated[list[ShortText], Field(max_length=20), AfterValidator(no_duplicates)] = (
        Field(default_factory=list)
    )
    must_avoid: Annotated[list[ShortText], Field(max_length=20), AfterValidator(no_duplicates)] = (
        Field(default_factory=list)
    )


class Accessibility(StrictModel):
    needs: Annotated[
        list[AccessibilityNeed], Field(max_length=4), AfterValidator(no_duplicates)
    ] = Field(default_factory=list)
    other_text: Annotated[str, StringConstraints(max_length=120)] | None = None


class SpecialOccasion(StrictModel):
    kind: OccasionKind
    date: date
    note: Annotated[str, StringConstraints(max_length=80)] | None = None


class Answers(StrictModel):
    """One optional field per question. Field name = question ID."""

    destination: Destination | None = None
    starting_city: PlaceRef | None = None
    dates: Dates | None = None
    travellers: Travellers | None = None
    group_type: GroupType | None = None
    aim: AimAnswer | None = None
    mood: (
        Annotated[list[Mood], Field(min_length=1, max_length=3), AfterValidator(no_duplicates)]
        | None
    ) = None
    trip_type: (
        Annotated[list[TripType], Field(min_length=1), AfterValidator(no_duplicates)] | None
    ) = None
    budget: Budget | None = None
    budget_covers: (
        Annotated[list[BudgetItem], Field(min_length=1), AfterValidator(no_duplicates)] | None
    ) = None
    spend_priority: (
        Annotated[list[SpendArea], Field(min_length=4, max_length=4), AfterValidator(no_duplicates)]
        | None
    ) = None
    budget_flexibility: Flexibility | None = None
    pace: Pace | None = None
    day_rhythm: DayRhythm | None = None
    max_travel_time: MaxTravelTime | None = None
    getting_there: GettingThere | None = None
    getting_around: (
        Annotated[list[GettingAround], Field(min_length=1), AfterValidator(no_duplicates)] | None
    ) = None
    driving_comfort: DrivingComfort | None = None
    stay_type: (
        Annotated[list[StayType], Field(min_length=1), AfterValidator(no_duplicates)] | None
    ) = None
    comfort_level: ComfortLevel | None = None
    amenities: Annotated[list[Amenity], AfterValidator(no_duplicates)] | None = None
    stay_location: Annotated[list[StayLocation], AfterValidator(no_duplicates)] | None = None
    stay_changes: StayChanges | None = None
    activities: (
        Annotated[list[Activity], Field(min_length=1), AfterValidator(no_duplicates)] | None
    ) = None
    must_do_avoid: MustDoAvoid | None = None
    fitness: Fitness | None = None
    altitude_comfort: AltitudeComfort | None = None
    swimming: bool | None = None
    diet: Diet | None = None
    food_adventure: FoodAdventure | None = None
    allergies: Annotated[str, StringConstraints(max_length=300)] | None = None
    accessibility: Accessibility | None = None
    crowd_tolerance: CrowdTolerance | None = None
    weather_preference: Annotated[list[WeatherAvoid], AfterValidator(no_duplicates)] | None = None
    nationality: CountryCode | None = None
    special_occasions: Annotated[list[SpecialOccasion], Field(max_length=5)] | None = None
    sustainability: bool | None = None
    anything_else: Annotated[str, StringConstraints(max_length=FREE_TEXT_MAX)] | None = None


QuestionId = Literal[
    "destination",
    "starting_city",
    "dates",
    "travellers",
    "group_type",
    "aim",
    "mood",
    "trip_type",
    "budget",
    "budget_covers",
    "spend_priority",
    "budget_flexibility",
    "pace",
    "day_rhythm",
    "max_travel_time",
    "getting_there",
    "getting_around",
    "driving_comfort",
    "stay_type",
    "comfort_level",
    "amenities",
    "stay_location",
    "stay_changes",
    "activities",
    "must_do_avoid",
    "fitness",
    "altitude_comfort",
    "swimming",
    "diet",
    "food_adventure",
    "allergies",
    "accessibility",
    "crowd_tolerance",
    "weather_preference",
    "nationality",
    "special_occasions",
    "sustainability",
    "anything_else",
]

# Asked in Quick mode and required to save (PRD §5.2 "E").
ESSENTIAL_QUESTIONS: frozenset[QuestionId] = frozenset(
    {
        "destination",
        "starting_city",
        "dates",
        "travellers",
        "group_type",
        "aim",
        "mood",
        "trip_type",
        "budget",
        "pace",
        "activities",
    }
)
ALL_QUESTIONS: tuple[QuestionId, ...] = get_args(QuestionId)


class RawAnswers(StrictModel):
    """The questionnaire state the browser sends when saving."""

    schema_version: Literal[1] = 1
    mode: Literal["quick", "deep"]
    answers: Answers
    # Questions the traveller skipped, or answered with "Surprise me" (non-essential only).
    skipped: Annotated[list[QuestionId], AfterValidator(no_duplicates)] = Field(
        default_factory=list
    )
    surprise_me: Annotated[list[QuestionId], AfterValidator(no_duplicates)] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def _skip_rules(self) -> "RawAnswers":
        for name, ids in (("skipped", self.skipped), ("surprise_me", self.surprise_me)):
            essential = sorted(set(ids) & ESSENTIAL_QUESTIONS)
            if essential:
                raise ValueError(f"{name} can't include essential questions: {essential}")
        both = sorted(set(self.skipped) & set(self.surprise_me))
        if both:
            raise ValueError(f"a question can't be both skipped and 'surprise me': {both}")
        return self
