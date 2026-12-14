"""Write the API's OpenAPI schema to a file, without starting a server or a database.

Usage (from backend/): uv run python -m scripts.export_openapi <output.json>
Used by the frontend's `pnpm gen:api` to generate TypeScript types (D-008).
"""

import json
import sys
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.main import create_app

# create_app needs settings, but building the schema never connects to the database.
_PLACEHOLDER_DB_URL = "postgresql+asyncpg://openapi:unused@localhost:1/unused"


def build_openapi_schema() -> dict[str, Any]:
    settings = Settings(_env_file=None, database_url=_PLACEHOLDER_DB_URL)
    return create_app(settings).openapi()


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m scripts.export_openapi <output.json>", file=sys.stderr)
        return 2
    output = Path(argv[1])
    # sort_keys: stable output, so regenerating without API changes produces no diff.
    output.write_text(json.dumps(build_openapi_schema(), indent=2, sort_keys=True) + "\n")
    print(f"export_openapi: wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
