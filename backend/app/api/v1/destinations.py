"""Suggest for me (PRD §10, D-034): ideas for a trip without a destination, and picking one.

Trip-scoped, so only the trip's owner (X-Trip-Token) can spend suggestion calls.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import SessionDep, TripDep
from app.api.v1.generation import RunnerDep, SettingsDep
from app.api.v1.places import Provider
from app.core.clock import today_anywhere
from app.core.errors import ProblemDetails
from app.schemas.destinations import ChooseDestination, DestinationSuggestions
from app.schemas.trip import InputsSaved
from app.services import destinations as service
from app.services.trips import brief_of

router = APIRouter(prefix="/trips", tags=["destinations"])

TodayDep = Annotated[date, Depends(today_anywhere)]


def _problems(*codes: int) -> dict[int | str, dict[str, object]]:
    return {code: {"model": ProblemDetails} for code in (401, 404, *codes)}


@router.get("/{trip_id}/destinations/suggestions", responses=_problems())
async def get_suggestions(trip: TripDep, session: SessionDep) -> DestinationSuggestions:
    """The latest round of suggestions (if any) and how many more rounds are allowed today."""
    return await service.suggestions_view(session, trip.id)


@router.post("/{trip_id}/destinations/suggest", responses=_problems(409, 429, 502, 503))
async def suggest(
    trip: TripDep, session: SessionDep, runner: RunnerDep, settings: SettingsDep
) -> DestinationSuggestions:
    """Make the next round of 3 suggestions (10-20 seconds: one AI call, then place searches)."""
    services = runner.services
    deps = service.SuggestDeps(
        places=services.places, llm=services.llms["fast"], calls=services.calls_for(trip.id)
    )
    return await service.suggest(session, trip, deps, settings.generations_per_day_global)


@router.post("/{trip_id}/destinations/choose", responses=_problems(409, 422))
async def choose(
    body: ChooseDestination,
    trip: TripDep,
    session: SessionDep,
    places: Provider,
    today: TodayDep,
) -> InputsSaved:
    """Save the picked suggestion as the destination (a new answers version)."""
    trip_input = await service.choose(session, trip, body.place_id, places, today)
    return InputsSaved(input_version=trip_input.version, trip_brief=brief_of(trip_input))
