"""TripPlan: the plan contract (PRD §7), the single most important shape in the system.

Stored as JSON in `plans.plan` (one row per version), served to the dashboard, and the
source of the generated TypeScript types. Times are "HH:MM" strings on the trip's dates.

Places (D-027): a block points at a Google place by `place_id`; `places` holds only our own
fields (a Google Maps link built from the ID, our approved tags). Google's names, ratings and
hours are never stored; titles and descriptions are our own text.
"""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Clock = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$|^24:00$")]
Money = Annotated[int, Field(ge=0)]
Intensity = Annotated[int, Field(ge=1, le=5)]


class PlanModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Range(PlanModel):
    """An estimate: low to high, in the plan's currency. Shown as an estimate in the UI."""

    low: Money
    high: Money


class SolverInfo(PlanModel):
    status: Literal["optimal", "feasible", "relaxed"]
    runtime_ms: int
    relaxed_constraints: list[str]  # plain-language notes, one per relaxed rule


class PlanMeta(PlanModel):
    schema_version: Literal[1] = 1
    plan_version: int
    generated_at: datetime
    model_main: str
    model_fast: str
    prompt_versions: dict[str, str]  # step → "strategy.v1"
    trip_brief_hash: str  # SHA-256 of the brief this plan was made from
    solver: SolverInfo


class PlaceLink(PlanModel):
    name: str  # as the traveller sees it in our text (our block title)
    country_code: str
    place_id: str


class MatchScore(PlanModel):
    overall: Annotated[int, Field(ge=0, le=100)]
    breakdown: dict[str, Annotated[int, Field(ge=0, le=100)]]


class Summary(PlanModel):
    title: str
    tagline: str
    destination: PlaceLink
    start_date: date
    end_date: date
    num_days: int
    travellers_summary: str
    mood_tags: list[str]
    trip_type_tags: list[str]
    why_this_plan: str
    match_score: MatchScore


BudgetCategory = Literal[
    "stay", "food", "activities", "local_transport", "intercity_transport", "misc"
]


class CategoryCost(PlanModel):
    category: BudgetCategory
    low: Money
    high: Money


class DayCost(PlanModel):
    day_number: int
    low: Money
    high: Money


class PlanBudget(PlanModel):
    currency: str
    user_budget_total: Money
    flexibility_pct: int
    estimated_total: Range
    by_category: list[CategoryCost]
    by_day: list[DayCost]
    assumptions: list[str]
    savings_tips: list[str]


class Booking(PlanModel):
    needed: bool
    tip: str | None = None


class Travel(PlanModel):
    mode: Literal["road"] = "road"
    duration_min: int
    distance_km: float
    is_estimate: Literal[True] = True


BlockType = Literal["activity", "meal", "transit", "checkin", "free_time", "rest"]


class Block(PlanModel):
    id: str  # stable within the plan: "d2-b3"
    type: BlockType
    start_time: Clock
    end_time: Clock
    title: str
    description: str
    tip: str | None = None
    place_id: str | None = None  # must exist in TripPlan.places
    cost: Range
    cost_per: Literal["person", "group"] = "person"
    booking: Booking
    tags: list[str] = []
    match_reasons: list[str] = []
    preference_score: Annotated[float, Field(ge=0, le=1)] | None = None
    intensity: Intensity | None = None
    locked: bool = False
    source: Literal["ai", "user"] = "ai"
    travel_to_next: Travel | None = None


class Day(PlanModel):
    day_number: int
    date: date
    theme: str
    area: str
    intensity: Intensity
    weather_note: str | None = None  # no weather provider in the MVP (D-023)
    rest_day: bool = False
    blocks: list[Block]


class Stay(PlanModel):
    id: str
    name: str  # our text: the stay's name as written in the plan
    place_id: str | None
    area: str
    type: str
    comfort_level: str
    price_per_night: Range
    nights: list[int]  # day numbers spent there
    why_recommended: str
    match_reasons: list[str]
    tradeoffs: list[str]
    search_links: list[str]


class PlaceInfo(PlanModel):
    """Only our own fields (D-027)."""

    maps_url: str
    enrichment_tags: dict[str, object] = {}


class PoolItem(PlanModel):
    place_id: str
    purpose: Literal["activity", "meal"]
    preference_score: Annotated[float, Field(ge=0, le=1)]
    est_duration_min: int
    intensity: Intensity
    cost: Range
    match_reasons: list[str]
    scheduled: bool


class FoodGuideItem(PlanModel):
    id: str
    name: str
    place_id: str | None = None
    cuisine: str
    dietary_fit: list[str]
    price_band: str
    must_try: list[str]


class Logistics(PlanModel):
    getting_there: list[str]
    getting_around: list[str]
    local_tips: list[str]
    safety_notes: list[str]
    connectivity: str
    money_tips: list[str]


class PackingItem(PlanModel):
    item: str
    category: str
    reason: str


class PreTripTask(PlanModel):
    task: str
    due_days_before: int
    done: bool = False


class Checklists(PlanModel):
    packing: list[PackingItem]
    pre_trip: list[PreTripTask]
    documents: list[str]


RiskType = Literal["weather", "crowds", "closure", "altitude", "budget", "safety"]


class Risk(PlanModel):
    type: RiskType
    description: str
    mitigation: str


class ValidationWarning(PlanModel):
    rule: str
    section_path: str  # e.g. "days[2].blocks[d2-b3]"
    message: str


class Validation(PlanModel):
    passed: bool
    warnings: list[ValidationWarning]


class TripPlan(PlanModel):
    meta: PlanMeta
    summary: Summary
    budget: PlanBudget
    days: list[Day]
    stays: list[Stay]
    places: dict[str, PlaceInfo]
    candidate_pool: list[PoolItem]
    food_guide: list[FoodGuideItem]
    logistics: Logistics
    checklists: Checklists
    risks: list[Risk]
    validation: Validation
