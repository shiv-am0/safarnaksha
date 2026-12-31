"""The 30-day coordinate cache and our approved place tags, in real Postgres."""

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import PlaceGeoCache, PoiEnrichment
from app.db.session import create_engine, create_sessionmaker
from app.services.places.geo_cache import GeoCache
from app.services.planner.enrichment import db_enrichment

pytestmark = pytest.mark.db

NOW = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)


@pytest.fixture
async def sessionmaker(
    migrated_database_url: str,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_engine(migrated_database_url)
    yield create_sessionmaker(engine)
    await engine.dispose()


@pytest.fixture
def prefix() -> str:
    return f"test-{uuid.uuid4().hex[:8]}:"


async def _cleanup(maker: async_sessionmaker[AsyncSession], prefix: str) -> None:
    async with maker() as session, session.begin():
        await session.execute(
            delete(PlaceGeoCache).where(PlaceGeoCache.place_id.startswith(prefix))
        )
        await session.execute(
            delete(PoiEnrichment).where(PoiEnrichment.place_id.startswith(prefix))
        )


async def test_points_are_kept_for_30_days_then_deleted(
    sessionmaker: async_sessionmaker[AsyncSession], prefix: str
) -> None:
    clock = [NOW]
    cache = GeoCache(sessionmaker, "test", now=lambda: clock[0])
    try:
        await cache.put_many([(f"{prefix}a", 32.1, 77.1)])
        clock[0] = NOW + timedelta(days=29)
        assert (point := await cache.get(f"{prefix}a")) is not None and point.lat == 32.1

        clock[0] = NOW + timedelta(days=31)
        assert await cache.get(f"{prefix}a") is None
        await cache.put_many([])  # any write deletes expired rows
        async with sessionmaker() as session:
            assert await session.get(PlaceGeoCache, f"{prefix}a") is None
    finally:
        await _cleanup(sessionmaker, prefix)


async def test_refreshing_a_point_restarts_its_30_days(
    sessionmaker: async_sessionmaker[AsyncSession], prefix: str
) -> None:
    clock = [NOW]
    cache = GeoCache(sessionmaker, "test", now=lambda: clock[0])
    try:
        await cache.put_many([(f"{prefix}b", 1.0, 1.0)])
        clock[0] = NOW + timedelta(days=20)
        await cache.put_many([(f"{prefix}b", 2.0, 2.0)])
        clock[0] = NOW + timedelta(days=45)
        assert (point := await cache.get(f"{prefix}b")) is not None and point.lat == 2.0
    finally:
        await _cleanup(sessionmaker, prefix)


async def test_only_approved_tags_reach_the_planner(
    sessionmaker: async_sessionmaker[AsyncSession], prefix: str
) -> None:
    async with sessionmaker() as session, session.begin():
        session.add_all(
            [
                PoiEnrichment(
                    place_id=f"{prefix}ok",
                    tags={"stroller_ok": True},
                    source="founder",
                    status="approved",
                    approved_by="owner",
                ),
                PoiEnrichment(place_id=f"{prefix}draft", tags={"x": 1}, source="llm_draft"),
            ]
        )
    try:
        tags = await db_enrichment(sessionmaker)([f"{prefix}ok", f"{prefix}draft", "other"])
        assert tags == {f"{prefix}ok": {"stroller_ok": True}}
        async with sessionmaker() as session:
            draft = await session.scalar(
                select(PoiEnrichment.status).where(PoiEnrichment.place_id == f"{prefix}draft")
            )
        assert draft == "draft"  # LLM drafts start unapproved
    finally:
        await _cleanup(sessionmaker, prefix)
