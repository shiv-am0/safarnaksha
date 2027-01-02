"""Application settings, read from environment variables (12-factor config).

pydantic-settings maps each field to an env var of the same name (case-insensitive),
validates its type, and fails fast at startup if a required value is missing.
"""

from decimal import Decimal
from functools import lru_cache
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import BaseModel, NonNegativeFloat, PositiveInt, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ModelPrice(BaseModel):
    """USD per 1M tokens (the provider's short-context Standard rates; D-029)."""

    input: NonNegativeFloat
    cached_input: NonNegativeFloat
    output: NonNegativeFloat


# Drivers SQLAlchemy may be told about; anything else (postgres://, postgresql://) gets asyncpg.
_ASYNCPG_SCHEME = "postgresql+asyncpg"
# libpq options in hosted connection strings (Neon's) that asyncpg rejects as unknown arguments.
_LIBPQ_ONLY = {"channel_binding"}


def asyncpg_url(url: str) -> str:
    """Make a pasted Postgres URL work with our async driver (asyncpg).

    Hosted databases such as Neon give libpq-style URLs: `postgresql://...?sslmode=require&
    channel_binding=require`. asyncpg calls the TLS option `ssl` (same values: require,
    verify-full, ...) and has no channel binding, so `sslmode` is renamed and
    `channel_binding` dropped; the connection is still encrypted (TLS) and authenticated
    with SCRAM (D-035).
    """
    parts = urlsplit(url)
    if parts.scheme in {"postgres", "postgresql"}:
        parts = parts._replace(scheme=_ASYNCPG_SCHEME)
    if parts.scheme != _ASYNCPG_SCHEME:
        return url  # another driver on purpose: leave it alone
    query = [
        ("ssl" if key == "sslmode" else key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key not in _LIBPQ_ONLY
    ]
    return urlunsplit(parts._replace(query=urlencode(query)))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # Local runs from backend/ read the repo-root .env; in Docker the env vars are injected.
        env_file=("../.env", ".env"),
        extra="ignore",  # .env also holds POSTGRES_* for docker compose
    )

    env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # Required: no default, so a missing DATABASE_URL stops the app at startup.
    database_url: str
    # Neon's Vercel integration sets DATABASE_URL to its pooled (PgBouncer) address and this
    # to the direct one. Preferred when set: asyncpg's prepared statements need a direct
    # connection, and so do migrations (D-036).
    database_url_unpooled: str | None = None
    # Only used by the test suite.
    test_database_url: str | None = None
    # JSON list in the env var, e.g. CORS_ORIGINS=["http://localhost:3000"]
    cors_origins: list[str] = []
    # True: our curated fake data, no network (tests, CI, offline dev). False: real providers.
    use_fake_providers: bool = True

    # Google Places API (New), D-003. SecretStr hides the value in logs and reprs.
    google_places_api_key: SecretStr | None = None
    # Our own daily call limits per Places method, kept below the caps set in Google Cloud
    # (JSON in the env var). A method missing here is never called.
    places_daily_limits: dict[str, int] = {"SearchText": 250, "GetPlace": 450, "Autocomplete": 900}
    places_timeout_s: float = 10.0

    # LLMs (D-022): "provider:model" strings, e.g. "openai:<model-id>". Unset = no AI calls.
    llm_model_main: str | None = None  # strategy (P1), compose (P5)
    llm_model_fast: str | None = None  # destination pick (P0), scoring (P3), text repair (P7)
    openai_api_key: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None
    # Price per configured model, keyed by the same "provider:model" string (JSON in the env
    # var). Required for every configured model: costs are logged and capped from it.
    llm_prices: dict[str, ModelPrice] = {}
    llm_max_cost_per_plan_usd: Decimal = Decimal("0.25")
    llm_timeout_s: float = 60.0
    # Plan generations a trip may start in 24 hours, failed ones included (cost control,
    # PRD §14A). Each one is also capped at LLM_MAX_COST_PER_PLAN_USD.
    generations_per_trip_per_day: PositiveInt = 3
    # Plan generations all trips together may start in 24 hours (a wallet guard for a public
    # preview, D-034). Google's daily Places quota usually stops plans earlier.
    generations_per_day_global: PositiveInt = 50

    # Where generation jobs run (D-036): an asyncio task in this process, or a Vercel Queue
    # message handled by a queue-triggered function (needed on Vercel's serverless runtime).
    job_launcher: Literal["inprocess", "vercel_queue"] = "inprocess"

    @property
    def database_connect_url(self) -> str:
        """The URL the app and migrations connect with: the direct one when there are two."""
        return self.database_url_unpooled or self.database_url

    @field_validator("database_url", "database_url_unpooled", "test_database_url")
    @classmethod
    def _asyncpg_url(cls, url: str | None) -> str | None:
        return asyncpg_url(url) if url else url


@lru_cache
def get_settings() -> Settings:
    """Build settings once per process and reuse them."""
    return Settings()  # values come from the environment
