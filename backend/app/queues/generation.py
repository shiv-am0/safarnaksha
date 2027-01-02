"""Queue consumer for plan generation on Vercel (D-036).

POST /trips/{id}/generate (with JOB_LAUNCHER=vercel_queue) sends a GenerationMessage; Vercel
then invokes this function with it, in its own invocation with up to 300 s to run, and the
queue keeps the message leased while it works. Declared in pyproject.toml under
[[tool.vercel.subscribers]], so Vercel builds it as a queue-triggered function.

Importing this module must not need settings or a database: Vercel imports it at build time
to read the subscription.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from vercel.queue import subscribe

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import create_engine, create_sessionmaker
from app.services.jobs.launchers import GENERATION_TOPIC, GenerationMessage
from app.services.jobs.runner import PlannerServices, run_job
from app.services.jobs.setup import build_planner_services
from app.services.llm.models import check_llm_settings
from app.services.places.factory import (
    build_places_http_client,
    build_places_provider,
    check_places_settings,
)


class PlanningNotConfiguredError(RuntimeError):
    """No AI models in this deployment's settings (LLM_MODEL_MAIN, LLM_MODEL_FAST)."""


@asynccontextmanager
async def planner_services() -> AsyncIterator[PlannerServices]:
    """Fresh services for one message, closed afterwards. Not cached across messages: a
    connection pool belongs to the event loop that opened it, and the runtime may use a new
    loop per invocation. Opening them costs well under a second of a ~1-minute plan."""
    settings = get_settings()
    configure_logging(settings.log_level)
    check_places_settings(settings)
    check_llm_settings(settings)
    engine = create_engine(settings.database_connect_url)
    places_http = build_places_http_client(settings)
    try:
        sessionmaker = create_sessionmaker(engine)
        places = build_places_provider(settings, sessionmaker, places_http)
        services = build_planner_services(settings, places, sessionmaker)
        if services is None:
            raise PlanningNotConfiguredError("Set LLM_MODEL_MAIN and LLM_MODEL_FAST.")
        yield services
    finally:
        await places_http.aclose()
        await engine.dispose()


# Two attempts: if the first handler dies before claiming the job (e.g. the database was
# briefly unreachable), the second plans it; once claimed, a redelivery does nothing.
@subscribe(topic=GENERATION_TOPIC, consumer_group="planner", max_attempts=2, retry_after=30)
async def handle_generation(message: GenerationMessage) -> None:
    async with planner_services() as services:
        await run_job(services, message.job_id)
