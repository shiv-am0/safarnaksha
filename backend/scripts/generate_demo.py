"""Plan BUILD_PLAN's sample trip for real (Google Places + the configured LLMs): P0 → P4.

Usage (from backend/): uv run python -m scripts.generate_demo --yes
Costs a few cents of LLM calls and about 15 Places searches (inside the free allowance).
Prints the solved days as a timetable, the chosen stays, and what the run cost.
The P5 text, critics and saving come in the next slice.
"""

import argparse
import asyncio
import sys
import time
from decimal import Decimal

from app.core.config import get_settings
from app.db.session import create_engine, create_sessionmaker
from app.services.llm.budget import CostBudget
from app.services.llm.models import build_llms
from app.services.llm.recorder import CallRecord, DbCallRecorder
from app.services.llm.runner import CallContext
from app.services.places.factory import build_places_http_client, build_places_provider
from app.services.planner.context import PipelineDeps, Skeleton, StepStatus
from app.services.planner.enrichment import db_enrichment
from app.services.planner.skeleton import build_skeleton
from app.services.trip_brief import derive_trip_brief
from tests.factories import raw_answers

# Manali as Google knows it (picked through the app's place search, 2026-12-31).
MANALI = {
    "place_id": "ChIJP9A_FgiHBDkRzXZQvg6oKYE",
    "name": "Manali",
    "region": "Himachal Pradesh",
    "country_code": "IN",
    "tags": ["hill_station", "mountain"],
}


class CostLog:
    def __init__(self, db: DbCallRecorder) -> None:
        self._db = db
        self.calls: list[CallRecord] = []

    async def record(self, call: CallRecord) -> None:
        self.calls.append(call)
        await self._db.record(call)


async def show_step(step: str, status: StepStatus, label: str) -> None:
    print(f"  {'→' if status == 'started' else '✓'} {label}")


def clock(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def print_skeleton(skeleton: Skeleton) -> None:
    for stay in skeleton.stays:
        name = stay.stay.name if stay.stay else "(no stay found; using the area centre)"
        print(f"\nBase {stay.base_number}: {stay.area}, staying at {name}")
    for day in skeleton.days:
        print(
            f"\nDay {day.day_number} · {day.date:%a %d %b} · {day.theme}"
            f"{' (rest day)' if day.rest_day else ''} · {day.schedule.status}"
        )
        for visit in day.schedule.visits:
            if visit.place_id and visit.place_id in skeleton.candidates:
                candidate = skeleton.candidates[visit.place_id]
                what = f"{candidate.record.name} ({candidate.preference_score:.2f})"
            else:
                what = f"{visit.meal} break (no restaurant found nearby)"
            print(f"  {clock(visit.start)}-{clock(visit.end)}  {visit.kind:<10} {what}")
        for relaxed in day.schedule.relaxed:
            print(f"  note: {relaxed.reason}")


async def demo() -> int:
    settings = get_settings()
    if settings.use_fake_providers:
        print("USE_FAKE_PROVIDERS=true: set it to false in the root .env for a real run.")
        return 1
    engine = create_engine(settings.database_url)
    sessionmaker = create_sessionmaker(engine)
    http = build_places_http_client(settings)
    costs = CostLog(DbCallRecorder(sessionmaker))
    deps = PipelineDeps(
        places=build_places_provider(settings, sessionmaker, http),
        llms=build_llms(settings),
        calls=CallContext(
            budget=CostBudget(settings.llm_max_cost_per_plan_usd),
            recorder=costs,
            timeout_s=settings.llm_timeout_s,
        ),
        enrichment=db_enrichment(sessionmaker),
        report=show_step,
    )
    brief = derive_trip_brief(raw_answers(destination={"kind": "place", "place": MANALI}))
    started = time.perf_counter()
    try:
        skeleton = await build_skeleton(brief, deps)
    finally:
        await http.aclose()
        await engine.dispose()
    seconds = time.perf_counter() - started
    print_skeleton(skeleton)
    spent = sum((c.cost_usd for c in costs.calls), Decimal(0))
    print(
        f"\n{len(costs.calls)} LLM calls, ${spent:.4f}; {len(skeleton.candidates)} places "
        f"considered; {seconds:.1f} s"
    )
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yes", action="store_true", help="confirm: this makes paid API calls")
    if not parser.parse_args().yes:
        print("This makes real (paid) LLM and Places calls. Run again with --yes to confirm.")
        sys.exit(2)
    sys.exit(asyncio.run(demo()))
