"""A job row as AG-UI-shaped events (D-013), the same list for polling and for the stream.

Events are numbered by their position: the stream sends that number as the SSE event id, so
a browser that reconnects with `Last-Event-ID: 4` gets only events 5 onwards.
"""

import asyncio
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from app.db.models import GenerationJob, JobStatus
from app.schemas.jobs import (
    JobEvent,
    JobView,
    RunError,
    RunFinished,
    RunResult,
    RunStarted,
    StepFinished,
    StepStarted,
)

FAILED_WITHOUT_MESSAGE = "Planning stopped unexpectedly. Please try again."


def _step_event(step: dict[str, Any]) -> JobEvent:
    if step["status"] == "started":
        return StepStarted(step_name=step["step"], label=step["label"])
    return StepFinished(step_name=step["step"], label=step["label"])


def job_events(job: GenerationJob) -> list[JobEvent]:
    events: list[JobEvent] = [RunStarted(thread_id=job.trip_id, run_id=job.id)]
    events += [_step_event(step) for step in job.steps]
    if job.status == JobStatus.SUCCEEDED and job.plan_version is not None:
        events.append(
            RunFinished(
                thread_id=job.trip_id,
                run_id=job.id,
                result=RunResult(plan_version=job.plan_version),
            )
        )
    elif job.status == JobStatus.FAILED:
        events.append(RunError(message=job.error or FAILED_WITHOUT_MESSAGE))
    return events


def is_finished(job: GenerationJob) -> bool:
    return job.status != JobStatus.RUNNING


def job_view(job: GenerationJob) -> JobView:
    return JobView(
        job_id=job.id,
        trip_id=job.trip_id,
        kind=job.kind,  # the DB CHECK allows only these values; pydantic checks
        status=job.status,
        current_step=job.current_step,
        pct=job.pct,
        error=job.error,
        plan_version=job.plan_version,
        created_at=job.created_at,
        finished_at=job.finished_at,
        events=job_events(job),
    )


async def follow_job(
    job: GenerationJob,
    reload: Callable[[], Awaitable[GenerationJob | None]],
    after: int = -1,
    poll_s: float = 0.5,
    max_s: float = 180.0,
) -> AsyncIterator[tuple[int, JobEvent]]:
    """Yield (number, event) for events after number `after`, re-reading the job every
    `poll_s` seconds until it finishes. Stops after `max_s` (the pipeline's own limit is
    120 s); a client still waiting then reconnects and carries on from its last number."""
    deadline = time.monotonic() + max_s
    current: GenerationJob | None = job
    while current is not None:
        events = job_events(current)
        for number in range(after + 1, len(events)):
            yield number, events[number]
        after = max(after, len(events) - 1)
        if is_finished(current) or time.monotonic() >= deadline:
            return
        await asyncio.sleep(poll_s)
        current = await reload()
