"""run_step with a fake model (FunctionModel): no network calls."""

from collections.abc import Callable
from decimal import Decimal

import pytest
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RequestUsage

from app.core.config import ModelPrice
from app.services.llm.agents import PING
from app.services.llm.budget import CostBudget, CostCapExceededError
from app.services.llm.models import LLM, ModelRef
from app.services.llm.recorder import CallRecord
from app.services.llm.runner import MAX_REQUESTS_PER_STEP, CallContext, LLMStepError, run_step

PRICE = ModelPrice(input=1.0, cached_input=0.05, output=5.0)
USAGE = RequestUsage(input_tokens=1_000, output_tokens=200)

# A function that answers like a model would: FunctionModel calls it for each request.
Respond = Callable[[list[ModelMessage], AgentInfo], ModelResponse]


class ListRecorder:
    def __init__(self) -> None:
        self.calls: list[CallRecord] = []

    async def record(self, call: CallRecord) -> None:
        self.calls.append(call)


def _reply(args: dict[str, object]) -> Respond:
    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)], usage=USAGE)

    return respond


def _llm(function: Respond) -> LLM:
    return LLM(ref=ModelRef("openai", "fake"), model=FunctionModel(function), price=PRICE)


def _ctx(cap: str = "0.25") -> tuple[CallContext, ListRecorder]:
    recorder = ListRecorder()
    return CallContext(budget=CostBudget(Decimal(cap)), recorder=recorder, timeout_s=5), recorder


async def test_returns_validated_output_and_records_the_call() -> None:
    ctx, recorder = _ctx()
    output = await run_step(PING, _llm(_reply({"reply": "Ready!"})), "Are you ready?", ctx)

    assert output.reply == "Ready!"
    (call,) = recorder.calls
    assert call.step == "ping"
    assert call.model == "openai:fake"
    assert call.prompt_version == "ping.v1"
    assert (call.input_tokens, call.output_tokens, call.requests) == (1_000, 200, 1)
    assert call.cost_usd == Decimal("0.002")  # 1,000 x $1/M + 200 x $5/M
    assert call.success and call.error is None
    assert ctx.budget.spent == Decimal("0.002")


async def test_invalid_output_is_retried_and_all_requests_are_paid_for() -> None:
    answers = iter([{"reply": "x" * 500}, {"reply": "Ready!"}])  # first one is too long

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        return ModelResponse(
            parts=[ToolCallPart(info.output_tools[0].name, next(answers))], usage=USAGE
        )

    ctx, recorder = _ctx()
    assert (await run_step(PING, _llm(respond), "hi", ctx)).reply == "Ready!"
    assert recorder.calls[0].requests == 2
    assert recorder.calls[0].cost_usd == Decimal("0.004")


async def test_a_step_that_never_validates_fails_but_still_logs_its_cost() -> None:
    ctx, recorder = _ctx()
    with pytest.raises(LLMStepError) as caught:
        await run_step(PING, _llm(_reply({"reply": "x" * 500})), "hi", ctx)

    assert caught.value.step == "ping"
    (call,) = recorder.calls
    assert not call.success and call.error
    assert call.requests == MAX_REQUESTS_PER_STEP
    assert ctx.budget.spent == call.cost_usd > 0


async def test_provider_errors_become_step_errors() -> None:
    def broken(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        raise ConnectionError("provider down")

    ctx, recorder = _ctx()
    with pytest.raises(LLMStepError):
        await run_step(PING, _llm(broken), "hi", ctx)
    assert recorder.calls[0].error == "ConnectionError"


async def test_no_call_is_made_once_the_budget_is_spent() -> None:
    called: list[int] = []

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        called.append(1)
        return _reply({"reply": "hi"})(messages, info)

    ctx, recorder = _ctx(cap="0")
    with pytest.raises(CostCapExceededError):
        await run_step(PING, _llm(respond), "hi", ctx)
    assert called == [] and recorder.calls == []


async def test_recorded_error_never_contains_the_message() -> None:
    def leaky(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        raise ValueError("traveller said: my passport number is X123")

    ctx, recorder = _ctx()
    with pytest.raises(LLMStepError):
        await run_step(PING, _llm(leaky), "hi", ctx)
    assert recorder.calls[0].error == "ValueError"
