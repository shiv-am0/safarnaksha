"""Building blocks for planner tests: fake places, fake models, a call log in memory."""

from collections.abc import Callable
from decimal import Decimal

from pydantic_ai.messages import ModelMessage, ModelResponse, UserPromptPart
from pydantic_ai.models import Model
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.core.config import ModelPrice
from app.services.llm.budget import CostBudget
from app.services.llm.models import LLM, ModelRef
from app.services.llm.recorder import CallRecord
from app.services.llm.runner import CallContext
from app.services.places.fake import FakePlacesProvider
from app.services.planner.context import PipelineDeps, StepStatus

PRICE = ModelPrice(input=1.0, cached_input=0.05, output=5.0)
Respond = Callable[[list[ModelMessage], AgentInfo], ModelResponse]


class ListRecorder:
    def __init__(self) -> None:
        self.calls: list[CallRecord] = []

    async def record(self, call: CallRecord) -> None:
        self.calls.append(call)


class StepLog:
    def __init__(self) -> None:
        self.events: list[tuple[str, StepStatus]] = []

    async def __call__(self, step: str, status: StepStatus, label: str) -> None:
        self.events.append((step, status))


def llm(model: Model | Respond, name: str = "fake") -> LLM:
    built = model if isinstance(model, Model) else FunctionModel(model)
    return LLM(ref=ModelRef("openai", name), model=built, price=PRICE)


def make_deps(main: Model | Respond, fast: Model | Respond) -> tuple[PipelineDeps, ListRecorder]:
    recorder = ListRecorder()
    calls = CallContext(budget=CostBudget(Decimal("0.25")), recorder=recorder, timeout_s=10)
    deps = PipelineDeps(
        places=FakePlacesProvider(),
        llms={"main": llm(main, "main"), "fast": llm(fast, "fast")},
        calls=calls,
        report=StepLog(),
    )
    return deps, recorder


def user_prompt(messages: list[ModelMessage]) -> str:
    return "".join(
        str(part.content)
        for message in messages
        for part in getattr(message, "parts", [])
        if isinstance(part, UserPromptPart)
    )


def never_called(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    raise AssertionError("this model shouldn't be called")
