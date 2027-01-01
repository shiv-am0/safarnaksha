"""Destination suggestions ("suggest for me") the traveller picks from (PRD §10, D-034).

Retrieve, then choose (CLAUDE.md rule 5): the fast model proposes places by name, and only
the ones Google Places finds (by ID) are shown. Picking one saves a new answers version with
that place as the destination, so planning then runs as for any chosen place.
"""

import asyncio
import math
import uuid
from collections.abc import Set
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.db.models import DestinationSuggestionRound, Trip, TripInput
from app.schemas.destinations import DestinationSuggestions, SuggestedDestination, SuggestionRound
from app.schemas.pipeline import DestinationIdea
from app.schemas.trip_brief import TripBrief
from app.schemas.trip_input import SinglePlace, SuggestForMe
from app.services.jobs.store import DAY, ensure_global_room
from app.services.llm.agents import DESTINATION_SUGGEST
from app.services.llm.budget import CostCapExceededError
from app.services.llm.models import LLM
from app.services.llm.prompts import data_block
from app.services.llm.runner import CallContext, LLMStepError, run_step
from app.services.places.base import PlacesProvider
from app.services.places.errors import PlaceNotFoundError
from app.services.places.tags import place_tags
from app.services.planner.assemble import maps_url
from app.services.planner.prompt_inputs import brief_prompt
from app.services.solver.matrix import MOUNTAIN_TAGS, haversine_km
from app.services.solver.models import GeoPoint
from app.services.trips import answers_of, brief_of, latest_input, save_new_version

ROUNDS_PER_DAY = 3  # PRD §10: "max 3 rounds"; per 24 hours, like plan generations
SHOWN = 3
# Intercity road travel (estimate, D-034): roads are about 1.3 times the straight line; average
# speeds include stops. Hill roads are slower.
ROAD_DETOUR = 1.3
SPEED_KMH_HILLS = 45.0
SPEED_KMH_PLAINS = 55.0


class DestinationAlreadyChosenError(AppError):
    status_code = 409
    title = "This trip already has a destination"


class SuggestionLimitError(AppError):
    status_code = 429
    title = "No more suggestions today"


class SuggestionsBusyError(AppError):
    status_code = 409
    title = "Suggestions are already being made"


class SuggestionsUnavailableError(AppError):
    status_code = 502
    title = "Couldn't suggest places right now"


class SuggestionNotFoundError(AppError):
    status_code = 404
    title = "Suggestion not found"


@dataclass(frozen=True)
class SuggestDeps:
    places: PlacesProvider
    llm: LLM  # the fast model
    calls: CallContext


async def suggestions_view(session: AsyncSession, trip_id: uuid.UUID) -> DestinationSuggestions:
    rounds = await _rounds(session, trip_id)
    latest = rounds[0] if rounds else None
    return DestinationSuggestions(
        latest=_round_view(latest) if latest else None,
        rounds_left=max(0, ROUNDS_PER_DAY - await _rounds_today(session, trip_id)),
    )


async def suggest(
    session: AsyncSession, trip: Trip, deps: SuggestDeps, global_limit: int
) -> DestinationSuggestions:
    """Make and save the next round of suggestions for a trip that asked for them."""
    trip_input = await _input_wanting_suggestions(session, trip.id)
    if await _rounds_today(session, trip.id) >= ROUNDS_PER_DAY:
        raise SuggestionLimitError(
            f"You can ask for {ROUNDS_PER_DAY} rounds of suggestions a day. Pick one of them, "
            "or choose a place yourself in your answers."
        )
    # No point suggesting places nobody can plan today (and it saves the calls).
    await ensure_global_room(session, global_limit)

    rounds = await _rounds(session, trip.id)
    seen = [SuggestedDestination.model_validate(o) for r in rounds for o in r.options]
    brief = brief_of(trip_input)
    ideas = await _ideas(brief, [s.name for s in seen], deps)
    options = await ground(ideas, brief, deps.places, exclude={s.place_id for s in seen})
    if not options:
        raise SuggestionsUnavailableError(
            "We couldn't find places matching your answers this time. Please try again."
        )

    row = DestinationSuggestionRound(
        trip_id=trip.id,
        round=(rounds[0].round if rounds else 0) + 1,
        input_version=trip_input.version,
        options=[option.model_dump(mode="json") for option in options],
    )
    session.add(row)
    try:
        await session.commit()
    except IntegrityError as exc:  # uq (trip_id, round): another request saved it first
        await session.rollback()
        raise SuggestionsBusyError("Your suggestions are already on their way.") from exc
    return await suggestions_view(session, trip.id)


async def choose(
    session: AsyncSession, trip: Trip, place_id: str, places: PlacesProvider, today: date
) -> TripInput:
    """Save a new answers version whose destination is the picked suggestion."""
    trip_input = await _input_wanting_suggestions(session, trip.id)
    option = next(
        (
            SuggestedDestination.model_validate(o)
            for r in await _rounds(session, trip.id)
            for o in r.options
            if o["place_id"] == place_id
        ),
        None,
    )
    if option is None:
        raise SuggestionNotFoundError("That place isn't one of this trip's suggestions.")
    # Same lookup as picking from the search box (D-027): region and country from Google,
    # the name from our suggestion.
    place = await places.resolve(place_id, option.name, session=None)
    raw = answers_of(trip_input)
    answers = raw.answers.model_copy(update={"destination": SinglePlace(kind="place", place=place)})
    return await save_new_version(session, trip, raw.model_copy(update={"answers": answers}), today)


async def ground(
    ideas: list[DestinationIdea],
    brief: TripBrief,
    places: PlacesProvider,
    exclude: Set[str] = frozenset(),
) -> list[SuggestedDestination]:
    """Keep the ideas Places can find (in the model's order), at most SHOWN, no repeats."""
    # Look up the starting city while the searches run (all at once, not one by one).
    origin_task = asyncio.create_task(_locate(places, brief.starting_city.place_id))
    try:
        found = await asyncio.gather(*(_find(places, idea.search_query) for idea in ideas))
    except BaseException:
        origin_task.cancel()  # e.g. the daily Places limit: don't leave the lookup running
        raise
    origin = await origin_task
    options: list[SuggestedDestination] = []
    taken = set(exclude)
    for idea, place_id in zip(ideas, found, strict=True):
        if place_id is None or place_id in taken:
            continue
        taken.add(place_id)
        options.append(await _option(idea, place_id, origin, places))
        if len(options) == SHOWN:
            break
    return options


def road_minutes(origin: GeoPoint, destination: GeoPoint, hills: bool) -> int:
    """Rough door-to-door road time between two cities (D-034), rounded up to 30 minutes."""
    km = haversine_km(origin.lat, origin.lng, destination.lat, destination.lng) * ROAD_DETOUR
    minutes = km / (SPEED_KMH_HILLS if hills else SPEED_KMH_PLAINS) * 60
    return max(30, math.ceil(minutes / 30) * 30)


async def _option(
    idea: DestinationIdea, place_id: str, origin: GeoPoint | None, places: PlacesProvider
) -> SuggestedDestination:
    travel = None
    if origin is not None and (where := await _locate(places, place_id)) is not None:
        hills = bool(MOUNTAIN_TAGS & set(place_tags(idea.name, idea.region, "IN")))
        travel = road_minutes(origin, where, hills)
    return SuggestedDestination(
        place_id=place_id,
        name=idea.name,
        region=idea.region,
        why=idea.why,
        season_fit=idea.season_fit,
        budget_fit=idea.budget_fit,
        budget_note=idea.budget_note,
        travel_minutes=travel,
        maps_url=maps_url(", ".join(p for p in (idea.name, idea.region) if p), place_id),
    )


def suggestions_prompt(brief: TripBrief, seen_names: list[str]) -> str:
    prompt = brief_prompt(brief, "not chosen yet: suggest destinations")
    if seen_names:
        prompt += "\n\nAlready suggested: " + data_block("already_suggested", ", ".join(seen_names))
    return prompt


async def _ideas(
    brief: TripBrief, seen_names: list[str], deps: SuggestDeps
) -> list[DestinationIdea]:
    prompt = suggestions_prompt(brief, seen_names)
    try:
        result = await run_step(DESTINATION_SUGGEST, deps.llm, prompt, deps.calls)
    except (LLMStepError, CostCapExceededError) as exc:
        raise SuggestionsUnavailableError(
            "Our planner couldn't come up with places just now. Please try again."
        ) from exc
    return result.ideas


async def _find(places: PlacesProvider, query: str) -> str | None:
    try:
        return await places.find_place(query)
    except PlaceNotFoundError:
        return None


async def _locate(places: PlacesProvider, place_id: str) -> GeoPoint | None:
    try:
        return await places.locate(place_id)
    except PlaceNotFoundError:
        return None  # no travel estimate, but the suggestion still counts


async def _input_wanting_suggestions(session: AsyncSession, trip_id: uuid.UUID) -> TripInput:
    trip_input = await latest_input(session, trip_id)
    if not isinstance(brief_of(trip_input).destination, SuggestForMe):
        raise DestinationAlreadyChosenError(
            "Suggestions are for trips without a destination. Change it in your answers instead."
        )
    return trip_input


async def _rounds(session: AsyncSession, trip_id: uuid.UUID) -> list[DestinationSuggestionRound]:
    """All rounds of a trip, newest first."""
    result = await session.scalars(
        select(DestinationSuggestionRound)
        .where(DestinationSuggestionRound.trip_id == trip_id)
        .order_by(DestinationSuggestionRound.round.desc())
    )
    return list(result)


async def _rounds_today(session: AsyncSession, trip_id: uuid.UUID) -> int:
    count = await session.scalar(
        select(func.count())
        .select_from(DestinationSuggestionRound)
        .where(
            DestinationSuggestionRound.trip_id == trip_id,
            DestinationSuggestionRound.created_at > func.now() - DAY,
        )
    )
    return count or 0


def _round_view(row: DestinationSuggestionRound) -> SuggestionRound:
    return SuggestionRound(
        round=row.round,
        input_version=row.input_version,
        created_at=row.created_at,
        options=[SuggestedDestination.model_validate(o) for o in row.options],
    )
