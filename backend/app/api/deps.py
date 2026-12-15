"""Shared route dependencies."""

import uuid
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.db.models import Trip
from app.db.session import get_session
from app.services.trips import get_trip_with_token

SessionDep = Annotated[AsyncSession, Depends(get_session)]


class TripTokenMissingError(AppError):
    status_code = 401
    title = "Access token required"


async def require_trip(
    trip_id: uuid.UUID,
    session: SessionDep,
    x_trip_token: Annotated[str | None, Header()] = None,
) -> Trip:
    """The trip in the URL, if the X-Trip-Token header proves access to it."""
    if not x_trip_token:
        raise TripTokenMissingError("Send the trip's access token in the X-Trip-Token header.")
    return await get_trip_with_token(session, trip_id, x_trip_token)


TripDep = Annotated[Trip, Depends(require_trip)]
