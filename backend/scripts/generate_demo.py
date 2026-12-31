"""Plan BUILD_PLAN's sample trip for real (Google Places + the configured LLMs): P0 → P7.

Usage (from backend/): uv run python -m scripts.generate_demo --yes [--json PATH]
Costs a few cents of LLM calls and about 15 Places searches (inside the free allowance).
Prints the plan as a readable itinerary with what the run cost; --json also writes the
TripPlan JSON. Nothing is saved to the database (saving belongs to the generation job).
"""

import argparse
import asyncio
import sys
import time
from decimal import Decimal
from pathlib import Path

from app.core.config import get_settings
from app.db.session import create_engine, create_sessionmaker
from app.schemas.plan import TripPlan
from app.services.llm.budget import CostBudget
from app.services.llm.models import build_llms
from app.services.llm.recorder import CallRecord, DbCallRecorder
from app.services.llm.runner import CallContext
from app.services.places.factory import build_places_http_client, build_places_provider
from app.services.planner.context import PipelineDeps, StepStatus
from app.services.planner.enrichment import db_enrichment
from app.services.planner.pipeline import generate_plan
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


def print_plan(plan: TripPlan) -> None:
    s, b = plan.summary, plan.budget
    print(f"\n{s.title}: {s.tagline}")
    dates = f"{s.start_date:%d %b} to {s.end_date:%d %b}"
    print(f"{s.travellers_summary} · {dates} · match {s.match_score.overall}/100")
    print(f"\n{s.why_this_plan}")
    for stay in plan.stays:
        print(
            f"\nStay: {stay.name} ({stay.area}), nights {stay.nights}, "
            f"{stay.price_per_night.low:,}-{stay.price_per_night.high:,} {b.currency}/night"
        )
    for day in plan.days:
        print(
            f"\nDay {day.day_number} · {day.date:%a %d %b} · {day.theme} · {day.area}"
            f"{' (rest day)' if day.rest_day else ''}"
        )
        for block in day.blocks:
            print(f"  {block.start_time}-{block.end_time}  {block.title}")
            print(f"      {block.description}")
    print(
        f"\nEstimated total: {b.estimated_total.low:,}-{b.estimated_total.high:,} {b.currency} "
        f"(your budget {b.user_budget_total:,})"
    )
    for item in b.by_category:
        print(f"  {item.category:<20} {item.low:>8,}-{item.high:,}")
    print("\nRisks: " + "; ".join(f"{r.type}: {r.description}" for r in plan.risks))
    print(f"Validation: passed={plan.validation.passed}, {len(plan.validation.warnings)} warnings")


async def demo(json_path: Path | None) -> int:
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
        plan = await generate_plan(brief, deps)
    finally:
        await http.aclose()
        await engine.dispose()
    seconds = time.perf_counter() - started
    print_plan(plan)
    if json_path:
        await asyncio.to_thread(json_path.write_text, plan.model_dump_json(indent=1), "utf-8")
        print(f"TripPlan JSON written to {json_path}")
    spent = sum((c.cost_usd for c in costs.calls), Decimal(0))
    print(f"\n{len(costs.calls)} LLM calls, ${spent:.4f}; {seconds:.1f} s")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yes", action="store_true", help="confirm: this makes paid API calls")
    parser.add_argument("--json", type=Path, help="also write the TripPlan JSON to this file")
    args = parser.parse_args()
    if not args.yes:
        print("This makes real (paid) LLM and Places calls. Run again with --yes to confirm.")
        sys.exit(2)
    sys.exit(asyncio.run(demo(args.json)))
