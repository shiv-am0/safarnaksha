from typing import Any

import pytest
from pydantic import SecretStr
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.models.openai import OpenAIResponsesModel

from app.core.config import ModelPrice, Settings
from app.main import create_app
from app.services.llm.models import (
    LLMConfigError,
    ModelRef,
    build_llms,
    check_llm_settings,
    parse_model_ref,
)
from tests.conftest import UNUSED_DB_URL

PRICE = ModelPrice(input=1.0, cached_input=0.05, output=5.0)


def _settings(**values: Any) -> Settings:
    return Settings(_env_file=None, database_url=UNUSED_DB_URL, **values)


def test_parse_model_ref() -> None:
    assert parse_model_ref("openai:some-model") == ModelRef("openai", "some-model")
    assert parse_model_ref("anthropic:claude-x").key == "anthropic:claude-x"
    for bad in ("some-model", "openai:", "gemini:pro"):
        with pytest.raises(LLMConfigError):
            parse_model_ref(bad)


def test_no_models_configured_is_allowed() -> None:
    check_llm_settings(_settings())
    assert build_llms(_settings()) == {}


def test_a_configured_model_needs_its_providers_key() -> None:
    settings = _settings(llm_model_main="openai:m", llm_prices={"openai:m": PRICE})
    with pytest.raises(LLMConfigError, match="API key"):
        check_llm_settings(settings)


def test_a_configured_model_needs_a_price() -> None:
    settings = _settings(llm_model_fast="openai:m", openai_api_key=SecretStr("k"))
    with pytest.raises(LLMConfigError, match="LLM_PRICES"):
        check_llm_settings(settings)


def test_build_llms_uses_each_providers_model_class() -> None:
    settings = _settings(
        llm_model_main="anthropic:big",
        llm_model_fast="openai:small",
        openai_api_key=SecretStr("k1"),
        anthropic_api_key=SecretStr("k2"),
        llm_prices={"anthropic:big": PRICE, "openai:small": PRICE},
    )
    llms = build_llms(settings)
    assert isinstance(llms["main"].model, AnthropicModel)
    assert isinstance(llms["fast"].model, OpenAIResponsesModel)
    assert llms["fast"].model.model_name == "small"
    assert llms["fast"].price == PRICE


def test_app_refuses_to_start_with_broken_llm_settings() -> None:
    with pytest.raises(LLMConfigError):
        create_app(_settings(llm_model_main="openai:m"))


def test_banner_and_version_check_are_off() -> None:
    import os

    import app.services.llm  # noqa: F401  # the package sets the defaults on import

    assert os.environ["PYDANTIC_AI_NO_BANNER"] == "1"
    assert os.environ["PYDANTIC_AI_NO_VERSION_CHECK"] == "1"
