"""FastAPI application factory.

Run with:  uv run uvicorn app.main:create_app --factory --reload
A factory (a function that builds the app) means importing this module has no side
effects, so tests can build an app with their own settings.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.errors import ProblemDetails, register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="TripWeaver API",
        version="0.1.0",
        # Every route may return a problem+json error; document that shape once.
        responses={"default": {"model": ProblemDetails, "description": "Error (RFC 9457)"}},
    )
    app.state.settings = settings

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
