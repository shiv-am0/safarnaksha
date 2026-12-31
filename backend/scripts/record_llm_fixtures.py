"""Record real LLM replies for the planner tests (costs a few cents; asks for --yes).

Usage (from backend/): uv run python -m scripts.record_llm_fixtures --yes [--only NAME]
Runs the whole planner (P0-P7) with the configured real models on our FAKE place data, and
saves each reply in tests/fixtures/llm/<scenario>.json. Tests replay them (tests/llm_replay.py).
Re-record after changing a prompt, an output type, the fake place data or the scenarios.
"""

import argparse
import asyncio
import sys
from decimal import Decimal

from app.core.config import get_settings
from app.services.destinations import suggestions_prompt
from app.services.llm.agents import DESTINATION_SUGGEST
from app.services.llm.budget import CostBudget
from app.services.llm.models import LLM, Role, build_llms
from app.services.llm.recorder import CallRecord
from app.services.llm.runner import CallContext, run_step
from app.services.places.fake import FakePlacesProvider
from app.services.planner.context import PipelineDeps
from app.services.planner.destination import resolve_destination
from app.services.planner.pipeline import generate_plan
from tests.fixtures.pipeline_scenarios import manali_family_brief, shortlist_brief, suggest_brief
from tests.llm_replay import Recording, RecordingModel, save_recording


class PrintRecorder:
    def __init__(self) -> None:
        self.total = Decimal(0)

    async def record(self, call: CallRecord) -> None:
        self.total += call.cost_usd
        status = "ok" if call.success else f"FAILED {call.error}"
        print(
            f"  {call.step:<17} {call.model:<24} {call.input_tokens:>6} in "
            f"{call.output_tokens:>5} out  ${call.cost_usd:.5f}  {call.latency_ms} ms  {status}"
        )


def recording_deps(
    llms: dict[Role, LLM], recording: Recording, recorder: PrintRecorder
) -> PipelineDeps:
    settings = get_settings()
    wrapped = {
        role: LLM(ref=llm.ref, model=RecordingModel(llm.model, recording), price=llm.price)
        for role, llm in llms.items()
    }
    calls = CallContext(
        budget=CostBudget(settings.llm_max_cost_per_plan_usd),
        recorder=recorder,
        timeout_s=settings.llm_timeout_s,
    )
    return PipelineDeps(places=FakePlacesProvider(), llms=wrapped, calls=calls)


async def record_family(llms: dict[Role, LLM], recorder: PrintRecorder) -> None:
    print("manali_family (P1 strategy, P3 scoring, P5 compose, P7 repair):")
    recording: Recording = {}
    plan = await generate_plan(manali_family_brief(), recording_deps(llms, recording, recorder))
    print(f"  saved {save_recording('manali_family', recording)}")
    print(
        f"  {plan.summary.title}: {len(plan.days)} days, {len(plan.validation.warnings)} warnings"
    )
    for day in plan.days:
        print(f"  day {day.day_number} ({day.theme}): " + ", ".join(b.title for b in day.blocks))


async def record_shortlist(llms: dict[Role, LLM], recorder: PrintRecorder) -> None:
    print("shortlist_pick (P0 destination pick):")
    recording: Recording = {}
    picked = await resolve_destination(shortlist_brief(), recording_deps(llms, recording, recorder))
    print(f"  picked {picked.name}: {picked.chosen_reason}")
    print(f"  saved {save_recording('shortlist_pick', recording)}")


async def record_suggest(llms: dict[Role, LLM], recorder: PrintRecorder) -> None:
    print("suggest_round (destination ideas for suggest for me):")
    recording: Recording = {}
    deps = recording_deps(llms, recording, recorder)
    prompt = suggestions_prompt(suggest_brief(), [])
    ideas = await run_step(DESTINATION_SUGGEST, deps.llms["fast"], prompt, deps.calls)
    for idea in ideas.ideas:
        print(f"  {idea.name} ({idea.region}), budget {idea.budget_fit}: {'; '.join(idea.why)}")
    print(f"  saved {save_recording('suggest_round', recording)}")


SCENARIOS = {
    "manali_family": record_family,
    "shortlist_pick": record_shortlist,
    "suggest_round": record_suggest,
}


async def record(only: str | None) -> int:
    llms = build_llms(get_settings())
    if set(llms) != {"main", "fast"}:
        print("Set LLM_MODEL_MAIN and LLM_MODEL_FAST (and LLM_PRICES) in the root .env.")
        return 1
    recorder = PrintRecorder()
    for name, scenario in SCENARIOS.items():
        if only in (None, name):
            await scenario(llms, recorder)
    print(f"Total: ${recorder.total:.5f}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yes", action="store_true", help="confirm: this makes paid API calls")
    parser.add_argument("--only", choices=sorted(SCENARIOS), help="record just this scenario")
    args = parser.parse_args()
    if not args.yes:
        print("This makes real (paid) LLM calls. Run again with --yes to confirm.")
        sys.exit(2)
    sys.exit(asyncio.run(record(args.only)))
