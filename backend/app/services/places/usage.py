"""Our own daily cap on paid provider calls, a second brake below Google's quota caps.

Every call first "takes" one unit. The count lives in Postgres (table provider_usage), so
it is shared by all server processes and survives restarts.
"""

from collections.abc import Callable, Mapping
from datetime import UTC, date, datetime, timedelta
from typing import Protocol

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import ProviderUsage
from app.services.places.errors import PlacesLimitReachedError

# Google's daily quotas reset at midnight Pacific time. We count in UTC-8 (Pacific standard
# time), so our day matches theirs (one hour off during US summer time; good enough).
QUOTA_DAY_OFFSET = timedelta(hours=-8)


def quota_day(now: datetime) -> date:
    return (now.astimezone(UTC) + QUOTA_DAY_OFFSET).date()


class CallBudget(Protocol):
    async def take(self, method: str) -> None:
        """Count one call to `method`, or raise PlacesLimitReachedError."""
        ...


class UsageCounter:
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        provider: str,
        daily_limits: Mapping[str, int],
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._sessionmaker = sessionmaker
        self._provider = provider
        self._limits = dict(daily_limits)
        self._now = now

    async def take(self, method: str) -> None:
        """Count one call, or raise PlacesLimitReachedError if today's limit is reached.

        One SQL statement does it atomically ("upsert"): insert today's row with count 1, or,
        if the row exists and is still under the limit, add 1. When the row is at the limit
        the WHERE clause skips the update, nothing is returned, and we refuse the call. Two
        simultaneous requests can't both slip through, because Postgres locks the row.
        """
        limit = self._limits.get(method, 0)  # a method without a limit is never called
        if limit <= 0:
            raise PlacesLimitReachedError(f"Calls to {method} are switched off.")
        statement = (
            insert(ProviderUsage)
            .values(day=quota_day(self._now()), provider=self._provider, method=method, count=1)
            .on_conflict_do_update(
                index_elements=["day", "provider", "method"],
                set_={"count": ProviderUsage.count + 1},
                where=ProviderUsage.count < limit,
            )
            .returning(ProviderUsage.count)
        )
        async with self._sessionmaker() as session, session.begin():
            counted = (await session.execute(statement)).scalar_one_or_none()
        if counted is None:
            raise PlacesLimitReachedError(
                "Today's place-search limit is used up. It resets at 1:30 pm India time."
            )
