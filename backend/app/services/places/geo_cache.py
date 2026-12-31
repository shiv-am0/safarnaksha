"""Coordinates of places for up to 30 days (D-027), so we don't pay to look them up again.

Google allows caching latitude/longitude for at most 30 consecutive days, then they must be
deleted; place IDs may be kept forever. Expired rows are deleted on every write.
"""

from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import PlaceGeoCache
from app.services.solver.models import GeoPoint

MAX_AGE = timedelta(days=30)


class PointCache(Protocol):
    async def get(self, place_id: str) -> GeoPoint | None: ...

    async def put_many(self, points: Iterable[tuple[str, float, float]]) -> None: ...


class GeoCache:
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        provider: str,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._sessionmaker = sessionmaker
        self._provider = provider
        self._now = now

    async def get(self, place_id: str) -> GeoPoint | None:
        async with self._sessionmaker() as session:
            row = await session.scalar(
                select(PlaceGeoCache).where(
                    PlaceGeoCache.place_id == place_id, PlaceGeoCache.expires_at > self._now()
                )
            )
        return GeoPoint(lat=row.lat, lng=row.lng) if row else None

    async def put_many(self, points: Iterable[tuple[str, float, float]]) -> None:
        """Store (place_id, lat, lng) triples; refreshing a place restarts its 30 days."""
        now = self._now()
        rows = [
            {
                "place_id": place_id,
                "provider": self._provider,
                "lat": lat,
                "lng": lng,
                "fetched_at": now,
                "expires_at": now + MAX_AGE,
            }
            for place_id, lat, lng in points
        ]
        async with self._sessionmaker() as session, session.begin():
            await session.execute(delete(PlaceGeoCache).where(PlaceGeoCache.expires_at <= now))
            if rows:
                statement = insert(PlaceGeoCache).values(rows)
                await session.execute(
                    statement.on_conflict_do_update(
                        index_elements=["place_id"],
                        set_={
                            "lat": statement.excluded.lat,
                            "lng": statement.excluded.lng,
                            "fetched_at": statement.excluded.fetched_at,
                            "expires_at": statement.excluded.expires_at,
                        },
                    )
                )
