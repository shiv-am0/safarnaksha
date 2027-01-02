"""Generation jobs in Postgres: start one, log its steps, finish or fail it (D-006, D-036).

The job row is the source of truth for progress: the live stream and the polling route both
read it, so a browser that reconnects, or opens the trip later, sees the same steps, whichever
server instance it reaches. Trip status follows the job: generating while it runs, then ready
(a current plan exists) or failed (no plan to show).

A job runs in this process (local, Render) or in a queue-triggered function (Vercel, D-036).
Either way the runner first claims it, so a redelivered message never plans twice.
"""

import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from sqlalchemy import exists, func, select, type_coerce, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import AppError
from app.db.models import (
    GenerationJob,
    JobStatus,
    Plan,
    PlanStatus,
    Trip,
    TripInput,
    TripStatus,
)
from app.schemas.trip_brief import TripBrief
from app.schemas.trip_input import SuggestForMe
from app.services.planner.context import StepStatus
from app.services.trips import brief_of, latest_input

# The steps a generation reports, in order: the planner's (P0-P7), then saving (P8).
STEPS = ("destination", "strategy", "retrieve", "score", "schedule", "compose", "critics", "save")
DAY = timedelta(hours=24)
RESTARTED = "The server restarted while planning. Please try again."
INTERRUPTED = "Planning was interrupted. Please try again."
# A job still "running" after this long is dead: the pipeline stops itself after 120 s and a
# serverless function after 300 s. Old enough to never touch a job another instance runs.
STALE_AFTER = timedelta(minutes=6)


class JobAlreadyRunningError(AppError):
    status_code = 409
    title = "A plan is already being made"


class DestinationNotChosenError(AppError):
    status_code = 409
    title = "Choose a destination first"


class GenerationLimitError(AppError):
    status_code = 429
    title = "Daily planning limit reached"


class GlobalLimitError(AppError):
    status_code = 429
    title = "Planning is paused for today"


GLOBAL_LIMIT_MESSAGE = "Safarnaksha has made all its plans for today. Please try again tomorrow."


class JobNotFoundError(AppError):
    """Unknown job OR wrong token: the same answer, so IDs can't be probed."""

    status_code = 404
    title = "Job not found"


@dataclass(frozen=True)
class StartedJob:
    job: GenerationJob
    brief: TripBrief


async def start_generation(
    session: AsyncSession, trip: Trip, daily_limit: int, global_limit: int
) -> StartedJob:
    """Create a running job for the trip's latest answers, or say why it can't start.

    Two starts at the same moment can both pass the global count and overshoot it by one;
    that's accepted (it's a cost guard, not an exact quota)."""
    trip_input = await latest_input(session, trip.id)
    brief = brief_of(trip_input)
    if isinstance(brief.destination, SuggestForMe):
        raise DestinationNotChosenError(
            "Pick one destination (or a shortlist) in your answers before planning."
        )
    if await _started_today(session, trip.id) >= daily_limit:
        raise GenerationLimitError(
            f"This trip can be planned {daily_limit} times a day. Try again tomorrow."
        )
    await ensure_global_room(session, global_limit)
    # A run that died mid-way (a crashed instance) mustn't block this trip's next plan.
    await _fail_stale(session, STALE_AFTER, INTERRUPTED, trip_id=trip.id)
    job = GenerationJob(
        trip_id=trip.id,
        kind="generate",
        status=JobStatus.RUNNING,
        input_version=trip_input.version,
        steps=[],
        pct=0,
    )
    session.add(job)
    trip.status = TripStatus.GENERATING
    try:
        await session.commit()
    except IntegrityError as exc:  # uq_generation_jobs_one_active_per_trip
        await session.rollback()
        raise JobAlreadyRunningError(
            "Your plan is already being made. Follow its progress on the trip page."
        ) from exc
    return StartedJob(job=job, brief=brief)


async def ensure_global_room(session: AsyncSession, global_limit: int) -> None:
    """Raise once all trips together have started `global_limit` plans in 24 hours."""
    if await _started_today(session) >= global_limit:
        raise GlobalLimitError(GLOBAL_LIMIT_MESSAGE)


async def _started_today(session: AsyncSession, trip_id: uuid.UUID | None = None) -> int:
    """Plan generations started in the last 24 hours: by one trip, or by all of them."""
    query = (
        select(func.count())
        .select_from(GenerationJob)
        .where(GenerationJob.kind == "generate", GenerationJob.created_at > func.now() - DAY)
    )
    if trip_id is not None:
        query = query.where(GenerationJob.trip_id == trip_id)
    return await session.scalar(query) or 0


def progress_pct(steps: list[dict[str, Any]]) -> int:
    """Share of steps finished, capped at 99 until the job itself succeeds."""
    finished = {s["step"] for s in steps if s["status"] == "finished"}
    return min(99, round(100 * len(finished & set(STEPS)) / len(STEPS)))


class JobProgress:
    """The planner's StepReporter for one job: appends each step event to the job row."""

    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession], job_id: uuid.UUID) -> None:
        self._sessionmaker = sessionmaker
        self._job_id = job_id
        self._steps: list[dict[str, Any]] = []

    async def __call__(self, step: str, status: StepStatus, label: str) -> None:
        event = {"step": step, "status": status, "label": label}
        self._steps.append(event)
        async with self._sessionmaker() as session, session.begin():
            await session.execute(
                update(GenerationJob)
                .where(GenerationJob.id == self._job_id)
                .values(
                    # `||` appends to a JSONB array in place: no read-modify-write race.
                    steps=GenerationJob.steps.op("||")(type_coerce([event], JSONB)),
                    current_step=step,
                    pct=progress_pct(self._steps),
                )
            )


async def finish_job(
    session: AsyncSession, job_id: uuid.UUID, plan_version: int, label: str
) -> None:
    """Mark the job succeeded (in the transaction that saved the plan)."""
    event = {"step": "save", "status": "finished", "label": label}
    await session.execute(
        update(GenerationJob)
        .where(GenerationJob.id == job_id)
        .values(
            status=JobStatus.SUCCEEDED,
            steps=GenerationJob.steps.op("||")(type_coerce([event], JSONB)),
            current_step="save",
            pct=100,
            plan_version=plan_version,
            finished_at=func.now(),
        )
    )


async def fail_job(
    sessionmaker: async_sessionmaker[AsyncSession], job_id: uuid.UUID, message: str
) -> None:
    async with sessionmaker() as session, session.begin():
        trip_id = await session.scalar(
            update(GenerationJob)
            .where(GenerationJob.id == job_id, GenerationJob.status == JobStatus.RUNNING)
            .values(status=JobStatus.FAILED, error=message[:300], finished_at=func.now())
            .returning(GenerationJob.trip_id)
        )
        if trip_id is not None:
            await _settle_trips(session, [trip_id])


async def fail_stale_jobs(
    sessionmaker: async_sessionmaker[AsyncSession], older_than: timedelta = STALE_AFTER
) -> int:
    """At startup: mark failed the jobs that can't finish any more; returns how many.

    One long-running process (local, Render) passes `older_than=timedelta(0)`: every job still
    "running" belonged to the process that just stopped. With many serverless instances
    (Vercel), only jobs older than STALE_AFTER are dead; younger ones may be running elsewhere.
    """
    async with sessionmaker() as session, session.begin():
        failed = await _fail_stale(
            session, older_than, RESTARTED if not older_than else INTERRUPTED
        )
    return failed


async def expire_stale_jobs(
    session: AsyncSession, *, trip_id: uuid.UUID | None = None, job_id: uuid.UUID | None = None
) -> None:
    """Before reading a trip's or a job's status: fail its jobs that died mid-run (a crashed
    instance), so the page shows "try again" and a new plan isn't blocked. Commits."""
    await _fail_stale(session, STALE_AFTER, INTERRUPTED, trip_id=trip_id, job_id=job_id)
    await session.commit()


async def _fail_stale(
    session: AsyncSession,
    older_than: timedelta,
    message: str,
    *,
    trip_id: uuid.UUID | None = None,
    job_id: uuid.UUID | None = None,
) -> int:
    query = update(GenerationJob).where(
        GenerationJob.status == JobStatus.RUNNING,
        GenerationJob.created_at <= func.now() - older_than,
    )
    if trip_id is not None:
        query = query.where(GenerationJob.trip_id == trip_id)
    if job_id is not None:
        query = query.where(GenerationJob.id == job_id)
    trip_ids = list(
        await session.scalars(
            query.values(status=JobStatus.FAILED, error=message, finished_at=func.now()).returning(
                GenerationJob.trip_id
            )
        )
    )
    await _settle_trips(session, trip_ids)
    return len(trip_ids)


@dataclass(frozen=True)
class ClaimedJob:
    trip_id: uuid.UUID
    brief: TripBrief


async def claim_job(session: AsyncSession, job_id: uuid.UUID) -> ClaimedJob | None:
    """Take a running job for this runner, once: None if it was already claimed (a second
    delivery of the same queue message) or isn't running any more."""
    claimed = (
        await session.execute(
            update(GenerationJob)
            .where(
                GenerationJob.id == job_id,
                GenerationJob.status == JobStatus.RUNNING,
                GenerationJob.started_at.is_(None),
            )
            .values(started_at=func.now())
            .returning(GenerationJob.trip_id, GenerationJob.input_version)
        )
    ).first()
    if claimed is None:
        return None
    trip_input = await session.scalar(
        select(TripInput).where(
            TripInput.trip_id == claimed.trip_id, TripInput.version == claimed.input_version
        )
    )
    if trip_input is None:  # can't happen: inputs are append-only and cascade with the trip
        raise JobNotFoundError(f"Job {job_id} has no saved answers to plan.")
    return ClaimedJob(trip_id=claimed.trip_id, brief=brief_of(trip_input))


async def _settle_trips(session: AsyncSession, trip_ids: list[uuid.UUID]) -> None:
    """After a failed job: ready if the trip still has a current plan, otherwise failed."""
    if not trip_ids:
        return
    has_plan = exists().where(Plan.trip_id == Trip.id, Plan.status == PlanStatus.CURRENT)
    for status, condition in ((TripStatus.READY, has_plan), (TripStatus.FAILED, ~has_plan)):
        await session.execute(
            update(Trip)
            .where(Trip.id.in_(trip_ids), Trip.status == TripStatus.GENERATING, condition)
            .values(status=status)
        )


def is_running(job: GenerationJob) -> bool:
    return job.status == JobStatus.RUNNING


async def get_job(session: AsyncSession, job_id: uuid.UUID) -> GenerationJob | None:
    return await session.get(GenerationJob, job_id)


async def latest_job(session: AsyncSession, trip_id: uuid.UUID) -> GenerationJob | None:
    return await session.scalar(
        select(GenerationJob)
        .where(GenerationJob.trip_id == trip_id)
        .order_by(GenerationJob.created_at.desc())
        .limit(1)
    )


async def current_plan_version(session: AsyncSession, trip_id: uuid.UUID) -> int | None:
    return await session.scalar(
        select(Plan.version).where(Plan.trip_id == trip_id, Plan.status == PlanStatus.CURRENT)
    )
