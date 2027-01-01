"""What each LLM step of the planner must return (PRD §6). Pydantic AI validates the model's
answer against these types and asks again if it doesn't fit.

LLM steps never output times or ordering (D-009); the solver decides those.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

Short = Annotated[str, Field(min_length=1, max_length=80)]
Reason = Annotated[str, Field(max_length=300)]


# --- P0: pick one destination from the traveller's shortlist ---------------------------


class DestinationPick(BaseModel):
    choice: Annotated[str, Field(max_length=8)]  # a ref from the list, e.g. "d2"
    reason: Reason


# --- Suggest for me: destination ideas, before P0 (PRD §10) ---------------------------

BudgetFit = Literal["fits", "tight", "over"]
Point = Annotated[str, Field(min_length=1, max_length=140)]


class DestinationIdea(BaseModel):
    """One idea, written by the model. It becomes a suggestion only if Places finds it."""

    search_query: Annotated[str, Field(min_length=2, max_length=80)]  # "Spiti Valley, Himachal"
    name: Annotated[str, Field(min_length=1, max_length=40)]  # "Spiti Valley"
    region: Annotated[str, Field(max_length=60)] = ""  # "Himachal Pradesh"
    why: Annotated[list[Point], Field(min_length=1, max_length=3)]
    season_fit: Annotated[str, Field(min_length=1, max_length=160)]
    budget_fit: BudgetFit
    budget_note: Annotated[str, Field(min_length=1, max_length=160)]


class DestinationIdeas(BaseModel):
    # One more than we show, so a place Google can't find doesn't leave a gap.
    ideas: Annotated[list[DestinationIdea], Field(min_length=3, max_length=4)]


# --- P1: strategy ----------------------------------------------------------------------

QueryPurpose = Literal["activity", "meal", "stay"]


class StayBase(BaseModel):
    area: Annotated[str, Field(min_length=1, max_length=60)]  # searchable, e.g. "Old Manali"
    why: Reason


class DayIdea(BaseModel):
    day_number: Annotated[int, Field(ge=1, le=30)]
    theme: Annotated[str, Field(min_length=1, max_length=60)]
    base: Annotated[int, Field(ge=1, le=2)] = 1
    rest_day: bool = False
    focus_queries: Annotated[list[Annotated[int, Field(ge=1)]], Field(max_length=6)] = []


class SearchQuery(BaseModel):
    text: Short
    purpose: QueryPurpose
    base: Annotated[int, Field(ge=1, le=2)] = 1


class PreferenceWeight(BaseModel):
    tag: Annotated[str, Field(min_length=1, max_length=24)]
    weight: Annotated[float, Field(ge=0, le=1)]


class Strategy(BaseModel):
    bases: Annotated[list[StayBase], Field(min_length=1, max_length=2)]
    days: Annotated[list[DayIdea], Field(min_length=1, max_length=30)]
    queries: Annotated[list[SearchQuery], Field(min_length=4, max_length=24)]
    weights: Annotated[list[PreferenceWeight], Field(max_length=10)] = []


# --- P3: score candidates --------------------------------------------------------------


class CandidateScore(BaseModel):
    ref: Annotated[str, Field(max_length=8)]  # e.g. "c7"
    preference_score: Annotated[float, Field(ge=0, le=1)]
    visit_minutes: Annotated[int, Field(ge=10, le=600)]
    intensity: Annotated[int, Field(ge=1, le=5)]
    cost_low: Annotated[int, Field(ge=0)]
    cost_high: Annotated[int, Field(ge=0)]
    exclude: bool = False
    exclude_reason: Annotated[str, Field(max_length=120)] | None = None
    match_reasons: Annotated[list[Annotated[str, Field(max_length=40)]], Field(max_length=4)] = []


class ScoreBatch(BaseModel):
    scores: list[CandidateScore]


# --- P5: compose (text only; the solved days are read-only input) ----------------------

Line = Annotated[str, Field(min_length=1, max_length=200)]


class BlockText(BaseModel):
    ref: Annotated[str, Field(max_length=8)]  # e.g. "b3"
    title: Annotated[str, Field(min_length=1, max_length=70)]
    description: Annotated[str, Field(min_length=1, max_length=320)]
    tip: Annotated[str, Field(max_length=160)] | None = None
    booking_needed: bool = False
    booking_tip: Annotated[str, Field(max_length=160)] | None = None


class DayText(BaseModel):
    area: Annotated[str, Field(min_length=1, max_length=60)]
    blocks: list[BlockText]


class StayNote(BaseModel):
    base: Annotated[int, Field(ge=1, le=2)]
    title: Annotated[str, Field(min_length=1, max_length=80)]
    why_recommended: Reason
    tradeoffs: Annotated[list[Line], Field(max_length=3)] = []
    price_per_night_low: Annotated[int, Field(ge=0)]
    price_per_night_high: Annotated[int, Field(ge=0)]


class CostEstimates(BaseModel):
    """Whole-group totals for the trip, in the trip's currency (estimates)."""

    local_transport_low: Annotated[int, Field(ge=0)]
    local_transport_high: Annotated[int, Field(ge=0)]
    intercity_low: Annotated[int, Field(ge=0)]
    intercity_high: Annotated[int, Field(ge=0)]
    misc_low: Annotated[int, Field(ge=0)]
    misc_high: Annotated[int, Field(ge=0)]


class FoodGuideEntry(BaseModel):
    ref: Annotated[str, Field(max_length=8)] | None = None  # a meal place's ref, if one
    name: Annotated[str, Field(min_length=1, max_length=80)]
    cuisine: Annotated[str, Field(min_length=1, max_length=40)]
    dietary_fit: Annotated[list[Annotated[str, Field(max_length=24)]], Field(max_length=4)] = []
    price_band: Literal["budget", "mid", "premium"]
    must_try: Annotated[list[Annotated[str, Field(max_length=60)]], Field(max_length=3)] = []


class PackingEntry(BaseModel):
    item: Annotated[str, Field(min_length=1, max_length=60)]
    category: Annotated[str, Field(min_length=1, max_length=24)]
    reason: Annotated[str, Field(max_length=120)]


class PreTripEntry(BaseModel):
    task: Line
    due_days_before: Annotated[int, Field(ge=0, le=180)]


class RiskEntry(BaseModel):
    type: Literal["weather", "crowds", "closure", "altitude", "budget", "safety"]
    description: Line
    mitigation: Line


class TripText(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=60)]
    tagline: Annotated[str, Field(min_length=1, max_length=100)]
    why_this_plan: Annotated[str, Field(min_length=1, max_length=800)]  # ≤ about 120 words
    stay_notes: Annotated[list[StayNote], Field(max_length=2)] = []
    costs: CostEstimates
    budget_assumptions: Annotated[list[Line], Field(max_length=5)] = []
    savings_tips: Annotated[list[Line], Field(max_length=5)] = []
    food_guide: Annotated[list[FoodGuideEntry], Field(max_length=8)] = []
    getting_there: Annotated[list[Line], Field(max_length=4)] = []
    getting_around: Annotated[list[Line], Field(max_length=4)] = []
    local_tips: Annotated[list[Line], Field(max_length=5)] = []
    safety_notes: Annotated[list[Line], Field(max_length=5)] = []
    connectivity: Annotated[str, Field(max_length=200)] = ""
    money_tips: Annotated[list[Line], Field(max_length=4)] = []
    packing: Annotated[list[PackingEntry], Field(max_length=15)] = []
    pre_trip: Annotated[list[PreTripEntry], Field(max_length=8)] = []
    documents: Annotated[list[Line], Field(max_length=6)] = []
    risks: Annotated[list[RiskEntry], Field(max_length=6)] = []
