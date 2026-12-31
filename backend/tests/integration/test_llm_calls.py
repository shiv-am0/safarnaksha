"""LLM call logs in real Postgres (llm_calls)."""

import uuid
from collections.abc import AsyncIterator
from decimal import Decimal

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import LlmCall, Trip
from app.db.session import create_engine, create_sessionmaker
from app.services.llm.recorder import CallRecord, DbCallRecorder

pytestmark = pytest.mark.db


@pytest.fixture
async def sessionmaker(
    migrated_database_url: str,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_engine(migrated_database_url)
    yield create_sessionmaker(engine)
    await engine.dispose()


def _record(trip_id: uuid.UUID | None, step: str) -> CallRecord:
    return CallRecord(
        step=step,
        model="openai:fake",
        prompt_version="ping.v1",
        input_tokens=1_000,
        cached_input_tokens=200,
        output_tokens=150,
        requests=1,
        cost_usd=Decimal("0.001760"),
        latency_ms=812,
        success=True,
        trip_id=trip_id,
    )


async def test_records_a_call_and_keeps_it_when_the_trip_is_deleted(
    sessionmaker: async_sessionmaker[AsyncSession],
) -> None:
    step = f"test-{uuid.uuid4().hex[:8]}"
    trip = Trip(anon_token_hash=f"hash-{step}", share_token=step)
    async with sessionmaker() as session, session.begin():
        session.add(trip)

    await DbCallRecorder(sessionmaker).record(_record(trip.id, step))

    async with sessionmaker() as session:
        call = (await session.scalars(select(LlmCall).where(LlmCall.step == step))).one()
        assert call.trip_id == trip.id
        assert call.cost_usd == Decimal("0.001760")  # exact, not a float
        assert call.created_at is not None

    async with sessionmaker() as session, session.begin():
        await session.delete(await session.get(Trip, trip.id))
    async with sessionmaker() as session, session.begin():
        call = (await session.scalars(select(LlmCall).where(LlmCall.step == step))).one()
        assert call.trip_id is None  # cost history outlives the trip
        await session.execute(delete(LlmCall).where(LlmCall.step == step))
