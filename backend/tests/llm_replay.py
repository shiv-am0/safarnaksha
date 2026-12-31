"""Record real LLM replies once, replay them in tests (no live calls in tests or CI).

- RecordingModel wraps a real model and saves each reply's output under a key made from
  the request's instructions and prompt (a SHA-256 hash, so the file doesn't hold the text).
- replay_model() is a fake model (FunctionModel) that answers each request with the reply
  recorded for the same instructions and prompt. If the prompt changed (new prompt version,
  different data), it fails loudly: re-record with `scripts.record_llm_fixtures`.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    ToolCallPart,
    UserPromptPart,
)
from pydantic_ai.models import ModelRequestParameters
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.wrapper import WrapperModel
from pydantic_ai.settings import ModelSettings
from pydantic_ai.usage import RequestUsage

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "llm"

Recording = dict[str, dict[str, Any]]


def prompt_key(messages: list[ModelMessage]) -> str:
    """Hash of the first request's instructions and user prompt (retries keep the key)."""
    first = next(m for m in messages if isinstance(m, ModelRequest))
    prompt = "".join(str(part.content) for part in first.parts if isinstance(part, UserPromptPart))
    instructions = getattr(first, "instructions", None) or ""
    return hashlib.sha256(f"{instructions}\n---\n{prompt}".encode()).hexdigest()[:20]


def output_args(response: ModelResponse) -> dict[str, Any] | None:
    for part in response.parts:
        if isinstance(part, ToolCallPart):
            return part.args_as_dict()
        if isinstance(part, TextPart):
            try:
                parsed = json.loads(part.content)
            except ValueError:
                continue
            if isinstance(parsed, dict):
                return parsed
    return None


class RecordingModel(WrapperModel):
    def __init__(self, wrapped: Any, recording: Recording) -> None:
        super().__init__(wrapped)
        self.recording = recording

    async def request(
        self,
        messages: list[ModelMessage],
        model_settings: ModelSettings | None,
        model_request_parameters: ModelRequestParameters,
    ) -> ModelResponse:
        response = await super().request(messages, model_settings, model_request_parameters)
        args = output_args(response)
        if args is not None:  # the last reply for a prompt is the one that validated
            self.recording[prompt_key(messages)] = {
                "output": args,
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
            }
        return response


def replay_model(recording: Recording) -> FunctionModel:
    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        key = prompt_key(messages)
        if key not in recording:
            raise AssertionError(
                f"No recorded LLM reply for prompt {key}. The prompt changed: re-record with "
                "`uv run python -m scripts.record_llm_fixtures --yes`."
            )
        saved = recording[key]
        return ModelResponse(
            parts=[ToolCallPart(info.output_tools[0].name, saved["output"])],
            usage=RequestUsage(
                input_tokens=saved["input_tokens"], output_tokens=saved["output_tokens"]
            ),
        )

    return FunctionModel(respond)


def load_recording(name: str) -> Recording:
    data: Recording = json.loads((FIXTURES_DIR / f"{name}.json").read_text(encoding="utf-8"))
    return data


def save_recording(name: str, recording: Recording) -> Path:
    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    path = FIXTURES_DIR / f"{name}.json"
    path.write_text(
        json.dumps(recording, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return path
