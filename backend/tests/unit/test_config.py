import pytest
from pydantic import ValidationError

from app.core.config import Settings, asyncpg_url


def test_reads_values_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@db:5432/x")
    monkeypatch.setenv("CORS_ORIGINS", '["http://a.test", "http://b.test"]')
    monkeypatch.setenv("USE_FAKE_PROVIDERS", "false")

    settings = Settings(_env_file=None)

    assert settings.database_url == "postgresql+asyncpg://u:p@db:5432/x"
    assert settings.cors_origins == ["http://a.test", "http://b.test"]
    assert settings.use_fake_providers is False


def test_missing_database_url_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None)


def test_rejects_unknown_log_level(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@db:5432/x")
    monkeypatch.setenv("LOG_LEVEL", "LOUD")

    with pytest.raises(ValidationError, match="log_level"):
        Settings(_env_file=None)


def test_places_settings_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@db:5432/x")
    monkeypatch.setenv("GOOGLE_PLACES_API_KEY", "secret-places-key")
    monkeypatch.setenv("PLACES_DAILY_LIMITS", '{"Autocomplete": 10}')

    settings = Settings(_env_file=None)

    assert settings.google_places_api_key is not None
    assert settings.google_places_api_key.get_secret_value() == "secret-places-key"
    assert "secret-places-key" not in repr(settings)  # SecretStr hides it
    assert settings.places_daily_limits == {"Autocomplete": 10}


def test_places_limits_default_below_google_caps() -> None:
    settings = Settings(_env_file=None, database_url="postgresql+asyncpg://u:p@db:5432/x")
    # Google Cloud caps (2026-12-31): SearchText 300, GetPlace 500, Autocomplete 1,000 a day.
    assert settings.places_daily_limits == {
        "SearchText": 250,
        "GetPlace": 450,
        "Autocomplete": 900,
    }


def test_llm_settings_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@db:5432/x")
    monkeypatch.setenv("LLM_MODEL_MAIN", "openai:main-model")
    monkeypatch.setenv("OPENAI_API_KEY", "secret-openai-key")
    monkeypatch.setenv(
        "LLM_PRICES", '{"openai:main-model": {"input": 1, "cached_input": 0.05, "output": 5}}'
    )
    monkeypatch.setenv("LLM_MAX_COST_PER_PLAN_USD", "0.10")

    settings = Settings(_env_file=None)

    assert settings.llm_model_main == "openai:main-model"
    assert settings.llm_prices["openai:main-model"].cached_input == 0.05
    assert str(settings.llm_max_cost_per_plan_usd) == "0.10"
    assert "secret-openai-key" not in repr(settings)


@pytest.mark.parametrize(
    ("pasted", "used"),
    [
        # Neon's connection string, as copied from its dashboard.
        (
            "postgresql://user:pw@ep-cool-name.ap-southeast-1.aws.neon.tech/neondb"
            "?sslmode=require&channel_binding=require",
            "postgresql+asyncpg://user:pw@ep-cool-name.ap-southeast-1.aws.neon.tech/neondb"
            "?ssl=require",
        ),
        ("postgres://u:p@host:5432/db", "postgresql+asyncpg://u:p@host:5432/db"),
        ("postgresql+asyncpg://u:p@db:5432/x", "postgresql+asyncpg://u:p@db:5432/x"),
        (
            "postgresql+psycopg://u:p@db/x?sslmode=require",
            "postgresql+psycopg://u:p@db/x?sslmode=require",
        ),
    ],
)
def test_pasted_database_urls_work_with_asyncpg(pasted: str, used: str) -> None:
    assert asyncpg_url(pasted) == used
    assert Settings(_env_file=None, database_url=pasted).database_url == used


def test_the_direct_database_url_wins_when_there_are_two() -> None:
    # Neon's Vercel integration: DATABASE_URL pooled, DATABASE_URL_UNPOOLED direct (D-036).
    settings = Settings(
        _env_file=None,
        database_url="postgresql://u:p@ep-x-pooler.neon.tech/db?sslmode=require",
        database_url_unpooled="postgresql://u:p@ep-x.neon.tech/db?sslmode=require",
    )
    assert settings.database_connect_url == "postgresql+asyncpg://u:p@ep-x.neon.tech/db?ssl=require"

    alone = Settings(_env_file=None, database_url="postgresql://u:p@db/x")
    assert alone.database_connect_url == "postgresql+asyncpg://u:p@db/x"


def test_jobs_run_in_process_unless_told_otherwise() -> None:
    assert (
        Settings(_env_file=None, database_url="postgresql://u:p@db/x").job_launcher == "inprocess"
    )
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="postgresql://u:p@db/x", job_launcher="celery")
