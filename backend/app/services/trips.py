"""Trips and their versioned answers. Routes call these; no HTTP details here."""

import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import hash_token, new_access_token, new_share_token, token_matches
from app.db.models import Trip, TripInput
from app.schemas.trip_brief import TripBrief
from app.schemas.trip_input import RawAnswers
from app.services.answer_checks import ensure_ready_to_save
from app.services.trip_brief import derive_trip_brief


class TripNotFoundError(AppError):
    """Unknown trip OR wrong token: the same answer, so IDs can't be probed."""

    status_code = 404
    title = "Trip not found"


class InputVersionConflictError(AppError):
    status_code = 409
    title = "Answers changed meanwhile"


@dataclass(frozen=True)
class CreatedTrip:
    trip: Trip
    trip_input: TripInput
    anon_token: str  # plain token: return it to the client once, never store or log it


def _validated_input(raw: RawAnswers, version: int, today: date) -> TripInput:
    ensure_ready_to_save(raw, today)
    brief = derive_trip_brief(raw)
    return TripInput(
        version=version,
        raw_answers=raw.model_dump(mode="json"),
        trip_brief=brief.model_dump(mode="json"),
    )


async def create_trip(session: AsyncSession, raw: RawAnswers, today: date) -> CreatedTrip:
    trip_input = _validated_input(raw, version=1, today=today)
    token = new_access_token()
    trip = Trip(anon_token_hash=hash_token(token), share_token=new_share_token())
    trip.inputs = [trip_input]
    session.add(trip)
    await session.commit()
    return CreatedTrip(trip=trip, trip_input=trip_input, anon_token=token)


async def get_trip_with_token(session: AsyncSession, trip_id: uuid.UUID, token: str) -> Trip:
    trip = await session.get(Trip, trip_id)
    if trip is None or not token_matches(token, trip.anon_token_hash):
        raise TripNotFoundError("No trip with this ID, or the access token doesn't match.")
    return trip


async def latest_input(session: AsyncSession, trip_id: uuid.UUID) -> TripInput:
    result = await session.scalars(
        select(TripInput)
        .where(TripInput.trip_id == trip_id)
        .order_by(TripInput.version.desc())
        .limit(1)
    )
    trip_input = result.first()
    if trip_input is None:  # every trip is created with version 1
        raise TripNotFoundError("This trip has no saved answers.")
    return trip_input


async def next_input_version(session: AsyncSession, trip_id: uuid.UUID) -> int:
    highest = await session.scalar(
        select(func.max(TripInput.version)).where(TripInput.trip_id == trip_id)
    )
    return (highest or 0) + 1


async def save_new_version(
    session: AsyncSession, trip: Trip, raw: RawAnswers, today: date
) -> TripInput:
    """Append version N+1 (answers are never edited in place).

    Two saves at the same moment can both compute N+1; the database's unique
    (trip_id, version) constraint lets only one in, and the other gets a 409 to retry.
    """
    version = await next_input_version(session, trip.id)
    trip_input = _validated_input(raw, version=version, today=today)
    trip_input.trip_id = trip.id
    session.add(trip_input)
    trip.updated_at = func.now()  # SQL expression: the DB sets the time on flush
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise InputVersionConflictError(
            "These answers were saved from somewhere else at the same time. Reload and try again."
        ) from exc
    await session.refresh(trip)
    return trip_input


def brief_of(trip_input: TripInput) -> TripBrief:
    return TripBrief.model_validate(trip_input.trip_brief)


def answers_of(trip_input: TripInput) -> RawAnswers:
    return RawAnswers.model_validate(trip_input.raw_answers)
