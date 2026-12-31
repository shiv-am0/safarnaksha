"""FastAPI application factory.

Run with:  uv run uvicorn app.main:create_app --factory --reload
A factory (a function that builds the app) means importing this module has no side
effects, so tests can build an app with their own settings.
"""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.errors import ProblemDetails, register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.db.session import create_engine, create_sessionmaker
from app.services.jobs.runner import JobRunner, PlannerServices
from app.services.jobs.store import fail_stale_jobs
from app.services.llm.fake import fake_llms
from app.services.llm.models import build_llms, check_llm_settings
from app.services.places.base import PlacesProvider
from app.services.places.factory import (
    build_places_http_client,
    build_places_provider,
    check_places_settings,
)

API_PREFIX = "/api/v1"
STARTUP_DB_TIMEOUT_S = 5

logger = logging.getLogger(__name__)


def build_job_runner(
    settings: Settings, places: PlacesProvider, sessionmaker: async_sessionmaker[AsyncSession]
) -> JobRunner | None:
    """None when no AI models are configured: generation then answers 503."""
    llms = fake_llms() if settings.use_fake_providers else build_llms(settings)
    if set(llms) != {"main", "fast"}:
        return None
    services = PlannerServices(
        places=places,
        llms=llms,
        sessionmaker=sessionmaker,
        cost_cap_usd=settings.llm_max_cost_per_plan_usd,
        llm_timeout_s=settings.llm_timeout_s,
    )
    return JobRunner(services)


async def recover_jobs(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    """Jobs left running by a stopped process can't finish; mark them failed. Startup goes on
    if the database isn't reachable yet (the engine connects lazily, see below)."""
    try:
        async with asyncio.timeout(STARTUP_DB_TIMEOUT_S):
            stale = await fail_stale_jobs(sessionmaker)
    except Exception as exc:  # never block startup on this
        logger.warning("couldn't check for unfinished jobs", extra={"error": type(exc).__name__})
        return
    if stale:
        logger.warning("marked unfinished jobs as failed", extra={"count": stale})


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Startup: one engine (connection pool) for the whole app. It connects lazily,
        # on the first query, so startup doesn't fail if the DB is briefly down.
        engine = create_engine(settings.database_url)
        app.state.sessionmaker = create_sessionmaker(engine)
        places_http = build_places_http_client(settings)
        app.state.places_provider = build_places_provider(
            settings, app.state.sessionmaker, places_http
        )
        app.state.job_runner = build_job_runner(
            settings, app.state.places_provider, app.state.sessionmaker
        )
        await recover_jobs(app.state.sessionmaker)
        yield
        # Shutdown: stop running generations (each marks its job failed), then close
        # pooled connections cleanly.
        if app.state.job_runner is not None:
            await app.state.job_runner.shutdown()
        await places_http.aclose()
        await engine.dispose()

    app = FastAPI(
        title="Safarnaksha API",
        version="0.1.0",
        lifespan=lifespan,
        # Every route may return a problem+json error; document that shape once.
        responses={"default": {"model": ProblemDetails, "description": "Error (RFC 9457)"}},
    )
    app.state.settings = settings
    # Checked here, before startup, so a misconfiguration stops the app at once.
    check_places_settings(settings)
    check_llm_settings(settings)

    # Middleware added last runs first: RequestContext wraps CORS, so even CORS
    # responses carry a request ID.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)
    app.include_router(api_router, prefix=API_PREFIX)
    return app
