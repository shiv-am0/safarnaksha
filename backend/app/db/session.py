"""Database engine and per-request sessions.

- The engine owns a pool of connections; one per app, created at startup.
- A session is a short-lived unit of work; one per request, via the `get_session` dependency.
"""

import asyncio
from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def create_engine(database_url: str) -> AsyncEngine:
    return create_async_engine(
        database_url,
        # Check a pooled connection is alive before using it (survives DB restarts).
        pool_pre_ping=True,
        # asyncpg's connect timeout in seconds; the default (60 s) would hang requests.
        connect_args={"timeout": 5},
    )


def create_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    # expire_on_commit=False: objects stay readable after commit without another query,
    # which matters in async code where lazy reloading isn't allowed.
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: `session: AsyncSession = Depends(get_session)`.

    The `async with` closes the session (returning its connection to the pool) after the
    request, even if the route raised an error.
    """
    sessionmaker: async_sessionmaker[AsyncSession] = request.app.state.sessionmaker
    async with sessionmaker() as session:
        yield session


async def ping_database(session: AsyncSession, timeout_s: float = 3.0) -> None:
    """Run a trivial query; raises if the database can't answer within `timeout_s`."""
    async with asyncio.timeout(timeout_s):
        await session.execute(text("SELECT 1"))
