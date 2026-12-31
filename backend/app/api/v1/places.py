"""Place search for the questionnaire (destination and starting city).

The browser never talks to Google: the key stays on the server (PRD §14).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.schemas.places import AutocompleteResult, ResolveRequest, SessionToken
from app.schemas.trip_input import PlaceRef
from app.services.places.base import PlaceKind, PlacesProvider

router = APIRouter(prefix="/places", tags=["places"])


def get_places_provider(request: Request) -> PlacesProvider:
    provider: PlacesProvider = request.app.state.places_provider
    return provider


Provider = Annotated[PlacesProvider, Depends(get_places_provider)]


@router.get("/autocomplete")
async def autocomplete(
    provider: Provider,
    q: Annotated[str, Query(min_length=2, max_length=64)],
    kind: PlaceKind = "destination",
    session: Annotated[SessionToken | None, Query()] = None,
) -> AutocompleteResult:
    suggestions = await provider.autocomplete(q, kind, session)
    return AutocompleteResult(suggestions=suggestions, attribution=provider.attribution)


@router.post("/resolve")
async def resolve(provider: Provider, body: ResolveRequest) -> PlaceRef:
    """The picked suggestion with its country, region and our tags."""
    return await provider.resolve(body.place_id, body.name, body.session)
