"""Application settings, read from environment variables (12-factor config).

pydantic-settings maps each field to an env var of the same name (case-insensitive),
validates its type, and fails fast at startup if a required value is missing.
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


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
    # Only used by the test suite.
    test_database_url: str | None = None
    # JSON list in the env var, e.g. CORS_ORIGINS=["http://localhost:3000"]
    cors_origins: list[str] = []
    use_fake_providers: bool = True


@lru_cache
def get_settings() -> Settings:
    """Build settings once per process and reuse them."""
    return Settings()  # values come from the environment
