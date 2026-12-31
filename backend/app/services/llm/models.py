"""Which LLM to use, from config (CLAUDE.md rule 3: model IDs and keys come from env only).

A model is configured as "provider:model", e.g. "openai:<model-id>" (D-022). The keys are
passed to Pydantic AI explicitly, so they never need to be in the process environment.
"""

from dataclasses import dataclass
from typing import Literal

from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.models.openai import OpenAIResponsesModel
from pydantic_ai.providers.anthropic import AnthropicProvider
from pydantic_ai.providers.openai import OpenAIProvider

from app.core.config import ModelPrice, Settings

# "fake" is only the offline test planner (services/llm/fake.py); it can't be configured.
Provider = Literal["openai", "anthropic", "fake"]
PROVIDERS: tuple[Provider, ...] = ("openai", "anthropic")
Role = Literal["main", "fast"]


class LLMConfigError(RuntimeError):
    """The LLM settings can't work (unknown provider, missing key or price): refuse to start."""


@dataclass(frozen=True)
class ModelRef:
    provider: Provider
    name: str

    @property
    def key(self) -> str:
        """The "provider:model" string, as in LLM_MODEL_* and LLM_PRICES."""
        return f"{self.provider}:{self.name}"


def parse_model_ref(value: str) -> ModelRef:
    provider, sep, name = value.partition(":")
    if not sep or not name:
        raise LLMConfigError(f"Model {value!r} must look like 'provider:model'.")
    for known in PROVIDERS:
        if provider == known:
            return ModelRef(known, name)
    raise LLMConfigError(f"Unknown LLM provider {provider!r}; use one of {', '.join(PROVIDERS)}.")


def configured_models(settings: Settings) -> dict[Role, ModelRef]:
    models: dict[Role, ModelRef] = {}
    if settings.llm_model_main:
        models["main"] = parse_model_ref(settings.llm_model_main)
    if settings.llm_model_fast:
        models["fast"] = parse_model_ref(settings.llm_model_fast)
    return models


def _api_key(settings: Settings, provider: Provider) -> str | None:
    secrets = {"openai": settings.openai_api_key, "anthropic": settings.anthropic_api_key}
    secret = secrets.get(provider)
    return secret.get_secret_value() if secret else None


def check_llm_settings(settings: Settings) -> None:
    """Every configured model needs its provider's key and a price (D-022, D-029).

    Called at startup, so a typo stops the app at once instead of failing mid-generation.
    Without any configured model the app still starts; AI features then report "not set up".
    """
    for role, ref in configured_models(settings).items():
        if not _api_key(settings, ref.provider):
            raise LLMConfigError(
                f"LLM_MODEL_{role.upper()} uses {ref.provider}, but its API key is not set."
            )
        if ref.key not in settings.llm_prices:
            raise LLMConfigError(f"LLM_PRICES has no price for {ref.key!r}.")


def model_price(settings: Settings, ref: ModelRef) -> ModelPrice:
    return settings.llm_prices[ref.key]


def build_model(settings: Settings, ref: ModelRef) -> Model:
    """A Pydantic AI model for `ref`, using our key. Builds no connection until first use."""
    api_key = _api_key(settings, ref.provider)
    if api_key is None:
        raise LLMConfigError(f"No API key for {ref.provider}.")
    if ref.provider == "openai":
        return OpenAIResponsesModel(ref.name, provider=OpenAIProvider(api_key=api_key))
    return AnthropicModel(ref.name, provider=AnthropicProvider(api_key=api_key))


@dataclass(frozen=True)
class LLM:
    """A configured model, ready to call, with its price."""

    ref: ModelRef
    model: Model
    price: ModelPrice


def build_llms(settings: Settings) -> dict[Role, LLM]:
    """Both configured models (main and fast), checked first."""
    check_llm_settings(settings)
    return {
        role: LLM(ref=ref, model=build_model(settings, ref), price=model_price(settings, ref))
        for role, ref in configured_models(settings).items()
    }
