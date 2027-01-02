"""Vercel build step for the backend (D-036): apply database migrations, production only.

Vercel runs this after installing dependencies (pyproject.toml, [tool.vercel.scripts]).
Preview deployments (every pushed branch) skip it, so they never change the production
database. Locally: VERCEL_ENV=production uv run python -m scripts.vercel_build
"""

import os
import sys
from pathlib import Path

from alembic.config import Config

from alembic import command

ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"


def main() -> int:
    environment = os.environ.get("VERCEL_ENV", "development")
    if environment != "production":
        print(f"vercel_build: VERCEL_ENV={environment}, skipping migrations.")
        return 0
    print("vercel_build: applying migrations (alembic upgrade head)...")
    # alembic/env.py connects with Settings.database_connect_url (the direct URL on Neon).
    command.upgrade(Config(str(ALEMBIC_INI)), "head")
    print("vercel_build: migrations done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
