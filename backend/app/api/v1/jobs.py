"""Follow a generation job: GET /jobs/{id} (polling) and GET /jobs/{id}/events (SSE).

SSE = Server-Sent Events: one long HTTP response in which the server writes an event each
time something happens; the browser reads them as they arrive. Both routes need the trip's
token (X-Trip-Token), so the browser reads the stream with fetch() rather than EventSource,
which can't send headers.
"""

import uuid
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.deps import TripTokenMissingError
from app.core.errors import ProblemDetails
from app.db.models import GenerationJob
from app.schemas.jobs import JobView
from app.services.jobs.events import follow_job, job_view
from app.services.jobs.store import JobNotFoundError, expire_stale_jobs, get_job, is_running
from app.services.trips import TripNotFoundError, get_trip_with_token

router = APIRouter(prefix="/jobs", tags=["jobs"])

_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ProblemDetails},
    404: {"model": ProblemDetails},
}


def _sessionmaker(request: Request) -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] = request.app.state.sessionmaker
    return maker


async def require_job(
    job_id: uuid.UUID,
    request: Request,
    x_trip_token: Annotated[str | None, Header()] = None,
) -> GenerationJob:
    """The job in the URL, if X-Trip-Token opens its trip. Uses its own short session, not
    the request's, so a long stream doesn't hold a database connection open."""
    if not x_trip_token:
        raise TripTokenMissingError("Send the trip's access token in the X-Trip-Token header.")
    async with _sessionmaker(request)() as session:
        job = await get_job(session, job_id)
        if job is None:
            raise JobNotFoundError("No job with this ID, or the access token doesn't match.")
        try:
            await get_trip_with_token(session, job.trip_id, x_trip_token)
        except TripNotFoundError as exc:
            raise JobNotFoundError(
                "No job with this ID, or the access token doesn't match."
            ) from exc
        if is_running(job):  # a run that died on another instance ends as "try again"
            await expire_stale_jobs(session, job_id=job.id)
            await session.refresh(job)
    return job


JobDep = Annotated[GenerationJob, Depends(require_job)]


@router.get("/{job_id}", responses=_ERRORS)
async def read_job(job: JobDep) -> JobView:
    """The job's state and every event so far (for clients that can't stream)."""
    return job_view(job)


def _last_event_number(value: str | None) -> int:
    return int(value) if value and value.isdigit() else -1


def no_transform(response: Response) -> None:
    """Proxies must pass events through as they come. Without this, the Next.js server gzips
    the stream and the browser gets every event at once, at the end. Set in a dependency:
    a streaming route's own body only runs after the headers are sent. (FastAPI adds its own
    "no-cache" header too; repeated Cache-Control headers combine.)"""
    response.headers["Cache-Control"] = "no-cache, no-transform"


@router.get(
    "/{job_id}/events",
    response_class=EventSourceResponse,
    responses=_ERRORS,
    dependencies=[Depends(no_transform)],
)
async def stream_job(
    job: JobDep,
    request: Request,
    last_event_id: Annotated[str | None, Header(max_length=12)] = None,
) -> AsyncIterator[ServerSentEvent]:
    """Live progress as AG-UI-shaped events (the same ones GET /jobs/{id} lists), each with
    its number as the SSE id. After a dropped connection, send `Last-Event-ID` to resume."""
    sessionmaker = _sessionmaker(request)

    async def reload() -> GenerationJob | None:
        async with sessionmaker() as session:
            return await get_job(session, job.id)

    async for number, event in follow_job(job, reload, after=_last_event_number(last_event_id)):
        yield ServerSentEvent(data=event, id=str(number))
