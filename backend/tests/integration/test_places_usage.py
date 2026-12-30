"""Our daily Places limit, counted in real Postgres (provider_usage)."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import ProviderUsage
from app.db.session import create_engine, create_sessionmaker
from app.services.places.errors import PlacesLimitReachedError
from app.services.places.usage import UsageCounter

pytestmark = pytest.mark.db

DAY_ONE = datetime(2026, 12, 31, 9, 0, tzinfo=UTC)
DAY_TWO = datetime(2027, 1, 1, 9, 0, tzinfo=UTC)


@pytest.fixture
async def sessionmaker(
    migrated_database_url: str,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """Real commits (the counter opens its own sessions); rows are deleted afterwards."""
    engine = create_engine(migrated_database_url)
    maker = create_sessionmaker(engine)
    yield maker
    await engine.dispose()


@pytest.fixture
async def provider_name(sessionmaker: async_sessionmaker[AsyncSession]) -> AsyncIterator[str]:
    name = f"test-{uuid.uuid4().hex[:8]}"  # unique per test, so tests never share rows
    yield name
    async with sessionmaker() as session, session.begin():
        await session.execute(delete(ProviderUsage).where(ProviderUsage.provider == name))


async def _count(maker: async_sessionmaker[AsyncSession], provider: str) -> list[int]:
    async with maker() as session:
        rows = await session.scalars(
            select(ProviderUsage.count)
            .where(ProviderUsage.provider == provider)
            .order_by(ProviderUsage.day)
        )
        return list(rows)


async def test_counts_up_to_the_limit_then_refuses(
    sessionmaker: async_sessionmaker[AsyncSession], provider_name: str
) -> None:
    counter = UsageCounter(sessionmaker, provider_name, {"Autocomplete": 3}, now=lambda: DAY_ONE)
    for _ in range(3):
        await counter.take("Autocomplete")
    with pytest.raises(PlacesLimitReachedError):
        await counter.take("Autocomplete")
    assert await _count(sessionmaker, provider_name) == [3]


async def test_a_new_quota_day_starts_from_zero(
    sessionmaker: async_sessionmaker[AsyncSession], provider_name: str
) -> None:
    clock = [DAY_ONE]
    counter = UsageCounter(sessionmaker, provider_name, {"GetPlace": 1}, now=lambda: clock[0])
    await counter.take("GetPlace")
    clock[0] = DAY_TWO
    await counter.take("GetPlace")
    assert await _count(sessionmaker, provider_name) == [1, 1]


async def test_methods_without_a_limit_are_switched_off(
    sessionmaker: async_sessionmaker[AsyncSession], provider_name: str
) -> None:
    counter = UsageCounter(sessionmaker, provider_name, {"SearchText": 0})
    for method in ("SearchText", "SearchNearby"):
        with pytest.raises(PlacesLimitReachedError):
            await counter.take(method)
    assert await _count(sessionmaker, provider_name) == []


async def test_simultaneous_calls_never_overshoot(
    sessionmaker: async_sessionmaker[AsyncSession], provider_name: str
) -> None:
    counter = UsageCounter(sessionmaker, provider_name, {"Autocomplete": 5}, now=lambda: DAY_ONE)
    results = await asyncio.gather(
        *(counter.take("Autocomplete") for _ in range(12)), return_exceptions=True
    )
    refused = [r for r in results if isinstance(r, PlacesLimitReachedError)]
    assert len(refused) == 7
    assert await _count(sessionmaker, provider_name) == [5]
