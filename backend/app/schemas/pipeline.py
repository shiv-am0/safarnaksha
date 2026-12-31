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
