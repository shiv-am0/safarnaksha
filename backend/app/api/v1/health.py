"""Health checks.

- /health ("liveness"): is the process up? Touches nothing else.
- /ready ("readiness"): can it serve real traffic? Checks the database.
A deploy platform restarts the app when /health fails, and stops sending it traffic
while /ready fails.
"""

import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ProblemDetails
from app.db.session import get_session, ping_database

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


class HealthStatus(BaseModel):
    status: Literal["ok"] = "ok"


class ReadyStatus(BaseModel):
    status: Literal["ready"] = "ready"


class DatabaseUnavailableError(AppError):
    status_code = 503
    title = "Service Unavailable"


@router.get("/health")
async def health() -> HealthStatus:
    return HealthStatus()


@router.get("/ready", responses={503: {"model": ProblemDetails}})
async def ready(session: Annotated[AsyncSession, Depends(get_session)]) -> ReadyStatus:
    try:
        await ping_database(session)
    except (OSError, SQLAlchemyError, TimeoutError) as exc:
        # Log the error type only: driver messages can include connection details.
        logger.warning("database not reachable", extra={"error_type": type(exc).__name__})
        raise DatabaseUnavailableError("The database is not reachable.") from exc
    return ReadyStatus()
