"""Check the LLM setup with one tiny real call per configured model (costs a fraction of a cent).

Usage (from backend/): uv run python -m scripts.llm_ping --yes
Reads LLM_MODEL_MAIN / LLM_MODEL_FAST, their API keys and LLM_PRICES from the root .env,
prints each model's reply, tokens, cost and time, and logs the calls in `llm_calls`.
"""

import argparse
import asyncio
import sys

from app.core.config import get_settings
from app.db.session import create_engine, create_sessionmaker
from app.services.llm.agents import PING
from app.services.llm.budget import CostBudget
from app.services.llm.models import LLMConfigError, build_llms
from app.services.llm.recorder import CallRecord, DbCallRecorder
from app.services.llm.runner import CallContext, LLMStepError, run_step


class PrintingRecorder:
    """Logs to the database and keeps the record to print it."""

    def __init__(self, db: DbCallRecorder) -> None:
        self._db = db
        self.last: CallRecord | None = None

    async def record(self, call: CallRecord) -> None:
        self.last = call
        await self._db.record(call)


async def ping() -> int:
    settings = get_settings()
    try:
        llms = build_llms(settings)
    except LLMConfigError as exc:
        print(f"LLM settings problem: {exc}")
        return 1
    if not llms:
        print("No model configured: set LLM_MODEL_MAIN and LLM_MODEL_FAST in the root .env.")
        return 1

    engine = create_engine(settings.database_url)
    recorder = PrintingRecorder(DbCallRecorder(create_sessionmaker(engine)))
    ctx = CallContext(
        budget=CostBudget(settings.llm_max_cost_per_plan_usd),
        recorder=recorder,
        timeout_s=settings.llm_timeout_s,
    )
    failures = 0
    try:
        for role, llm in llms.items():
            try:
                output = await run_step(PING, llm, "Are you ready?", ctx)
            except LLMStepError as exc:
                failures += 1
                print(f"{role:<5} {llm.ref.key}: FAILED ({type(exc.__cause__).__name__})")
                continue
            call = recorder.last
            assert call is not None  # noqa: S101  # run_step always records
            print(
                f"{role:<5} {llm.ref.key}: {output.reply!r}\n"
                f"      {call.input_tokens} in / {call.output_tokens} out tokens, "
                f"${call.cost_usd:.6f}, {call.latency_ms} ms"
            )
    finally:
        await engine.dispose()
    print(f"Total: ${ctx.budget.spent:.6f}")
    return 1 if failures else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yes", action="store_true", help="confirm: this makes paid API calls")
    if not parser.parse_args().yes:
        print("This makes real (paid) API calls. Run again with --yes to confirm.")
        sys.exit(2)
    sys.exit(asyncio.run(ping()))
