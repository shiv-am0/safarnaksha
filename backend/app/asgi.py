"""The ASGI app as a module-level object, for hosts that import one (Vercel, D-036).

Locally: uv run uvicorn app.main:create_app --factory (no import-time side effects there).
"""

from app.main import create_app

app = create_app()
