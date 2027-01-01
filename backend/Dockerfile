# Backend image, used by docker compose (local dev) and by Render (the free preview, D-035).
FROM python:3.12-slim

# uv, pinned to the version used locally.
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /bin/

# The virtualenv lives outside /app, so mounting the source code over /app (for live
# reload) doesn't hide the installed packages.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first: this layer is cached until pyproject.toml or uv.lock change.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen

COPY . .

# Run as an unprivileged user, not root.
RUN useradd --create-home --uid 1000 app
USER app

EXPOSE 8000
# Apply migrations, then serve on $PORT (hosts like Render set it; 8000 otherwise). One
# process on purpose: generation jobs live in this process (D-006). docker compose swaps in
# a command with --reload for local development.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8000}"]
