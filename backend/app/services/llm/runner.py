"""Run one LLM step: check the budget, call the model, log tokens/cost/latency, return output.

The output is already validated against the agent's Pydantic type; if the model's answer
doesn't fit, Pydantic AI asks again (at most MAX_REQUESTS_PER_STEP requests in total).
"""

import time
import uuid
from dataclasses import dataclass
from decimal import Decimal

from pydantic_ai.usage import RunUsage, UsageLimits

from app.services.llm.agents import StepAgent
from app.services.llm.budget import CostBudget
from app.services.llm.models import LLM
from app.services.llm.pricing import call_cost_usd
from app.services.llm.recorder import CallRecord, CallRecorder

MAX_REQUESTS_PER_STEP = 3  # the first request plus up to 2 retries after invalid output


class LLMStepError(RuntimeError):
    """An LLM step failed (timeout, provider error, output that never validated)."""

    def __init__(self, step: str) -> None:
        super().__init__(f"The AI step '{step}' failed.")
        self.step = step


@dataclass
class CallContext:
    """What every call in one generation shares."""

    budget: CostBudget
    recorder: CallRecorder
    timeout_s: float
    trip_id: uuid.UUID | None = None
    job_id: uuid.UUID | None = None


async def run_step[OutputT](
    step_agent: StepAgent[OutputT], llm: LLM, user_prompt: str, ctx: CallContext
) -> OutputT:
    ctx.budget.ensure_room()
    started = time.perf_counter()
    # Pydantic AI adds each request's tokens to this object as it goes, so even a run that
    # fails after retries tells us what it used (and cost).
    usage = RunUsage()
    try:
        result = await step_agent.agent.run(
            user_prompt,
            model=llm.model,
            usage=usage,
            usage_limits=UsageLimits(request_limit=MAX_REQUESTS_PER_STEP),
            model_settings={"timeout": ctx.timeout_s},
        )
    except Exception as exc:
        await _finish(step_agent, llm, ctx, usage, started, error=exc)
        raise LLMStepError(step_agent.step) from exc
    await _finish(step_agent, llm, ctx, usage, started)
    return result.output


async def _finish[OutputT](
    step_agent: StepAgent[OutputT],
    llm: LLM,
    ctx: CallContext,
    usage: RunUsage,
    started: float,
    error: Exception | None = None,
) -> None:
    cost = call_cost_usd(usage, llm.price)
    ctx.budget.add(cost)
    await _record(step_agent, llm, ctx, usage, cost, started, error)


async def _record[OutputT](
    step_agent: StepAgent[OutputT],
    llm: LLM,
    ctx: CallContext,
    usage: RunUsage,
    cost: Decimal,
    started: float,
    error: Exception | None = None,
) -> None:
    await ctx.recorder.record(
        CallRecord(
            step=step_agent.step,
            model=llm.ref.key,
            prompt_version=step_agent.prompt.label,
            input_tokens=usage.input_tokens,
            cached_input_tokens=usage.cache_read_tokens,
            output_tokens=usage.output_tokens,
            requests=usage.requests,
            cost_usd=cost,
            latency_ms=round((time.perf_counter() - started) * 1000),
            success=error is None,
            error=type(error).__name__ if error else None,
            trip_id=ctx.trip_id,
            job_id=ctx.job_id,
        )
    )
