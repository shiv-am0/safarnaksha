"""Which launcher runs jobs (D-036), and that the queue consumer imports without settings."""

import importlib
from typing import Any
from unittest.mock import MagicMock

import pytest

from app.core.config import Settings
from app.services.jobs.launchers import (
    GENERATION_TOPIC,
    GenerationMessage,
    InProcessLauncher,
    QueueLauncher,
)
from app.services.jobs.setup import build_launcher


def _settings(**values: Any) -> Settings:
    return Settings(_env_file=None, database_url="postgresql://u:p@db/x", **values)


def test_in_process_by_default_and_the_queue_on_vercel() -> None:
    services = MagicMock()  # only its sessionmaker is touched

    assert isinstance(build_launcher(_settings(), services), InProcessLauncher)
    assert isinstance(
        build_launcher(_settings(job_launcher="vercel_queue"), services), QueueLauncher
    )


def test_the_message_is_just_the_job_id() -> None:
    message = GenerationMessage.model_validate({"job_id": "6f1c0a52-7a0e-4b8e-9d55-1b7c2f0d9a11"})

    assert message.model_dump(mode="json") == {"job_id": "6f1c0a52-7a0e-4b8e-9d55-1b7c2f0d9a11"}
    assert GENERATION_TOPIC.name == "generation"


def test_the_consumer_module_imports_without_settings_or_a_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Vercel imports it at build time to read the subscription, before any env vars exist."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    module = importlib.import_module("app.queues.generation")

    assert callable(module.handle_generation)
