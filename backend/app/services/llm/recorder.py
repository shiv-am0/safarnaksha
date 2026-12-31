"""One `llm_calls` row per LLM call: tokens, cost, latency, prompt version (CLAUDE.md rule 2).

No prompt text or model output is stored here: they can contain the traveller's answers.
"""

import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import LlmCall


@dataclass(frozen=True)
class CallRecord:
    step: str  # pipeline step, e.g. "strategy"
    model: str  # "provider:model"
    prompt_version: str  # e.g. "strategy.v1"
    input_tokens: int
    cached_input_tokens: int
    output_tokens: int
    requests: int  # more than 1 when the output failed validation and was retried
    cost_usd: Decimal
    latency_ms: int
    success: bool
    error: str | None = None  # error class name, never the message (it may echo input)
    trip_id: uuid.UUID | None = None
    job_id: uuid.UUID | None = None


class CallRecorder(Protocol):
    async def record(self, call: CallRecord) -> None: ...


class DbCallRecorder:
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def record(self, call: CallRecord) -> None:
        async with self._sessionmaker() as session, session.begin():
            session.add(
                LlmCall(
                    trip_id=call.trip_id,
                    job_id=call.job_id,
                    step=call.step,
                    model=call.model,
                    prompt_version=call.prompt_version,
                    input_tokens=call.input_tokens,
                    cached_input_tokens=call.cached_input_tokens,
                    output_tokens=call.output_tokens,
                    requests=call.requests,
                    cost_usd=call.cost_usd,
                    latency_ms=call.latency_ms,
                    success=call.success,
                    error=call.error,
                )
            )
