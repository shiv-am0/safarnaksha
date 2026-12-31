"""Request/response bodies for "suggest for me" (PRD §10, D-034)."""

from datetime import datetime
from typing import Annotated

from pydantic import Field

from app.schemas.common import StrictModel
from app.schemas.pipeline import BudgetFit


class SuggestedDestination(StrictModel):
    """One suggestion as stored and shown: a Google place ID plus our own text (D-027)."""

    place_id: str
    name: str  # the planner's name for the place, e.g. "Spiti Valley"
    region: str
    why: list[str]
    season_fit: str
    budget_fit: BudgetFit
    budget_note: str
    # By road from the starting city: straight-line distance x detour / speed (an estimate).
    travel_minutes: int | None
    maps_url: str


class SuggestionRound(StrictModel):
    round: int
    input_version: int
    created_at: datetime
    options: list[SuggestedDestination]


class DestinationSuggestions(StrictModel):
    latest: SuggestionRound | None  # None until the first round is made
    rounds_left: int  # more rounds the trip may ask for today


class ChooseDestination(StrictModel):
    place_id: Annotated[str, Field(min_length=1, max_length=128)]
