"""Place autocomplete for the questionnaire (destination and starting city)."""

from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.schemas.trip_input import PlaceRef
from app.services.places.base import PlaceKind, PlacesProvider

router = APIRouter(prefix="/places", tags=["places"])


@router.get("/autocomplete")
async def autocomplete(
    request: Request,
    q: Annotated[str, Query(min_length=2, max_length=64)],
    kind: PlaceKind = "destination",
    limit: Annotated[int, Query(ge=1, le=10)] = 8,
) -> list[PlaceRef]:
    provider: PlacesProvider = request.app.state.places_provider
    return await provider.autocomplete(q, kind, limit)
