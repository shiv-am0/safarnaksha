# Safarnaksha

A deep AI travel planner: an adaptive questionnaire produces a grounded, validated itinerary shown as an interactive dashboard. See `docs/PRD.md` for what we're building and `docs/ROADMAP.md` for the phase plan.

## Prerequisites
- Docker with Compose
- [uv](https://docs.astral.sh/uv/) (installs Python 3.12 for you)
- Node.js 22+ and pnpm (`npm install -g pnpm`)

## Quickstart
```bash
cp .env.example .env
docker compose up -d                       # Postgres + backend (runs migrations)
curl localhost:8000/api/v1/health          # {"status":"ok"}
curl localhost:8000/api/v1/ready           # {"status":"ready"}

cd frontend
cp .env.example .env.local                 # BACKEND_URL=http://localhost:<BACKEND_PORT>
pnpm install
pnpm dev                                   # http://localhost:3000
```

If port 8000 or 5432 is taken on your machine, set `BACKEND_PORT` / `POSTGRES_PORT` in `.env` (and use that port in the URLs above).

Backend and frontend commands are listed in `CLAUDE.md` under "Commands".

## Repository layout
- `backend/`: FastAPI app, SQLAlchemy models, Alembic migrations, tests
- `frontend/`: Next.js app (App Router, Tailwind, shadcn/ui)
- `docs/`: PRD, build plan, decisions, roadmap, design exports
