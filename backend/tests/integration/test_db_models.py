"""Database rules for trips and trip_inputs, checked against real Postgres."""

import uuid

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Trip, TripInput, TripStatus

pytestmark = pytest.mark.db


def _new_trip(**overrides: object) -> Trip:
    unique = uuid.uuid4().hex
    fields: dict[str, object] = {"anon_token_hash": f"hash-{unique}", "share_token": unique}
    fields.update(overrides)
    return Trip(**fields)


async def test_new_trip_gets_id_draft_status_and_timestamps(db_session: AsyncSession) -> None:
    trip = _new_trip()
    db_session.add(trip)
    await db_session.flush()
    await db_session.refresh(trip)

    assert isinstance(trip.id, uuid.UUID)
    assert trip.status == TripStatus.DRAFT
    assert trip.created_at is not None
    assert trip.created_at.tzinfo is not None  # stored as TIMESTAMPTZ


async def test_unknown_status_is_rejected(db_session: AsyncSession) -> None:
    db_session.add(_new_trip(status="archived"))

    with pytest.raises(IntegrityError, match="ck_trips_status_valid"):
        await db_session.flush()


async def test_share_token_must_be_unique(db_session: AsyncSession) -> None:
    db_session.add_all([_new_trip(share_token="same"), _new_trip(share_token="same")])

    with pytest.raises(IntegrityError, match="uq_trips_share_token"):
        await db_session.flush()


async def test_a_trip_cannot_have_two_inputs_with_the_same_version(
    db_session: AsyncSession,
) -> None:
    trip = _new_trip()
    trip.inputs = [TripInput(version=1, raw_answers={}), TripInput(version=1, raw_answers={})]
    db_session.add(trip)

    with pytest.raises(IntegrityError, match="uq_trip_inputs_trip_id_version"):
        await db_session.flush()


async def test_input_version_must_be_positive(db_session: AsyncSession) -> None:
    trip = _new_trip()
    trip.inputs = [TripInput(version=0, raw_answers={})]
    db_session.add(trip)

    with pytest.raises(IntegrityError, match="ck_trip_inputs_version_positive"):
        await db_session.flush()


async def test_deleting_a_trip_deletes_its_inputs(db_session: AsyncSession) -> None:
    trip = _new_trip()
    trip.inputs = [TripInput(version=1, raw_answers={}), TripInput(version=2, raw_answers={})]
    db_session.add(trip)
    await db_session.flush()
    trip_id = trip.id
    db_session.expunge_all()  # forget loaded objects so Postgres, not the ORM, does the cascade

    await db_session.execute(delete(Trip).where(Trip.id == trip_id))
    remaining = await db_session.scalar(
        select(func.count()).select_from(TripInput).where(TripInput.trip_id == trip_id)
    )

    assert remaining == 0


async def test_answers_are_stored_as_queryable_jsonb(db_session: AsyncSession) -> None:
    answers = {"destination": "Manali", "travellers": {"adults": 2, "children": [7]}}
    trip = _new_trip()
    trip.inputs = [TripInput(version=1, raw_answers=answers)]
    db_session.add(trip)
    await db_session.flush()

    # JSONB lets Postgres look inside the document: ->> 'destination' = 'Manali'
    found = await db_session.scalar(
        select(TripInput).where(TripInput.raw_answers["destination"].astext == "Manali")
    )

    assert found is not None
    assert found.raw_answers == answers
