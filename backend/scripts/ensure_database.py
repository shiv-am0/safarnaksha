"""Create the database in DATABASE_URL if it doesn't exist yet (used before e2e runs).

Usage (from backend/): uv run python -m scripts.ensure_database
Postgres only runs docker-entrypoint init scripts when the volume is first created, so a
database added later (like safarnaksha_e2e) has to be created by a script like this.
"""

import asyncio
import re
import sys

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings

SAFE_NAME = r"^[a-z_][a-z0-9_]{0,62}$"


async def ensure_database(database_url: str) -> bool:
    """Returns True if the database was created, False if it already existed."""
    url = make_url(database_url)
    name = url.database or ""
    if not re.fullmatch(SAFE_NAME, name):
        raise ValueError(f"refusing unusual database name: {name!r}")
    # Connect to the maintenance database to create the target one.
    engine = create_async_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as connection:
            exists = await connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}
            )
            if exists:
                return False
            # Identifiers can't be bound as parameters; the name was validated above.
            await connection.execute(text(f'CREATE DATABASE "{name}"'))
            return True
    finally:
        await engine.dispose()


def main() -> int:
    created = asyncio.run(ensure_database(get_settings().database_url))
    print("ensure_database: created" if created else "ensure_database: already exists")
    return 0


if __name__ == "__main__":
    sys.exit(main())
