import asyncio
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from scripts.ensure_database import ensure_database

pytestmark = pytest.mark.db


async def _drop(url: str, name: str) -> None:
    engine = create_async_engine(
        make_url(url).set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    async with engine.connect() as connection:
        await connection.execute(text(f'DROP DATABASE IF EXISTS "{name}"'))
    await engine.dispose()


def test_creates_a_missing_database_once(test_database_url: str) -> None:
    name = f"tw_tmp_{uuid.uuid4().hex[:8]}"
    url = make_url(test_database_url).set(database=name).render_as_string(hide_password=False)
    try:
        assert asyncio.run(ensure_database(url)) is True
        assert asyncio.run(ensure_database(url)) is False
    finally:
        asyncio.run(_drop(test_database_url, name))


def test_refuses_unusual_names(test_database_url: str) -> None:
    url = make_url(test_database_url).set(database='x"; DROP').render_as_string(hide_password=False)
    with pytest.raises(ValueError, match="unusual database name"):
        asyncio.run(ensure_database(url))
