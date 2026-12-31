"""Job rows → AG-UI-shaped events, progress %, and the stream's follow loop (no database)."""

import uuid
from datetime import UTC, datetime
from typing import Any

from app.db.models import GenerationJob
from app.schemas.jobs import RunError, RunFinished, RunStarted, StepFinished, StepStarted
from app.services.jobs.events import FAILED_WITHOUT_MESSAGE, follow_job, job_events, job_view
from app.services.jobs.store import STEPS, progress_pct

TRIP_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")
JOB_ID = uuid.UUID("00000000-0000-4000-8000-000000000002")


def _job(
    status: str = "running", steps: list[dict[str, Any]] | None = None, **extra: Any
) -> GenerationJob:
    return GenerationJob(
        id=JOB_ID,
        trip_id=TRIP_ID,
        kind="generate",
        status=status,
        input_version=1,
        steps=steps or [],
        pct=0,
        created_at=datetime(2026, 12, 31, tzinfo=UTC),
        **extra,
    )


def _step(step: str, status: str) -> dict[str, str]:
    return {"step": step, "status": status, "label": f"{step} {status}"}


def test_a_running_job_lists_run_started_then_its_steps() -> None:
    job = _job(steps=[_step("destination", "started"), _step("destination", "finished")])

    events = job_events(job)

    assert events == [
        RunStarted(thread_id=TRIP_ID, run_id=JOB_ID),
        StepStarted(step_name="destination", label="destination started"),
        StepFinished(step_name="destination", label="destination finished"),
    ]


def test_a_finished_job_ends_with_run_finished_or_run_error() -> None:
    succeeded = job_events(_job("succeeded", plan_version=3))
    failed = job_events(_job("failed", error="Planning took too long. Please try again."))
    silent = job_events(_job("failed"))

    assert isinstance(succeeded[-1], RunFinished) and succeeded[-1].result.plan_version == 3
    assert failed[-1] == RunError(message="Planning took too long. Please try again.")
    assert silent[-1] == RunError(message=FAILED_WITHOUT_MESSAGE)


def test_events_use_ag_ui_camel_case_on_the_wire() -> None:
    view = job_view(_job(steps=[_step("strategy", "started")]))

    wire = view.model_dump(mode="json")["events"]

    assert wire[0] == {"type": "RUN_STARTED", "threadId": str(TRIP_ID), "runId": str(JOB_ID)}
    assert wire[1] == {"type": "STEP_STARTED", "stepName": "strategy", "label": "strategy started"}


def test_progress_counts_finished_known_steps_and_stays_below_100() -> None:
    assert progress_pct([]) == 0
    assert progress_pct([_step("destination", "started")]) == 0
    assert progress_pct([_step("destination", "finished"), _step("strategy", "finished")]) == 25
    assert progress_pct([_step(step, "finished") for step in STEPS]) == 99
    assert progress_pct([_step("unknown", "finished")]) == 0


async def test_follow_sends_each_event_once_until_the_job_finishes() -> None:
    started = [_step("destination", "started")]
    finished = [*started, _step("destination", "finished")]
    rows = iter(
        [
            _job(steps=started),  # nothing new since the first read
            _job(steps=finished),
            _job("failed", steps=finished, error="Stopped."),  # steps only ever grow
        ]
    )

    async def reload() -> GenerationJob | None:
        return next(rows)

    sent = [pair async for pair in follow_job(_job(steps=started), reload, poll_s=0)]

    numbers = [number for number, _ in sent]
    assert numbers == [0, 1, 2, 3]  # each number once, in order
    assert sent[-1][1] == RunError(message="Stopped.")


async def test_follow_resumes_after_the_last_event_number() -> None:
    job = _job("succeeded", steps=[_step("destination", "started")], plan_version=1)

    async def reload() -> GenerationJob | None:
        raise AssertionError("a finished job isn't re-read")

    sent = [number async for number, _ in follow_job(job, reload, after=1, poll_s=0)]

    assert sent == [2]


async def test_follow_stops_at_its_time_limit_or_when_the_job_is_gone() -> None:
    async def same() -> GenerationJob | None:
        return _job()

    async def gone() -> GenerationJob | None:
        return None

    assert [n async for n, _ in follow_job(_job(), same, poll_s=0, max_s=0)] == [0]
    assert [n async for n, _ in follow_job(_job(), gone, poll_s=0)] == [0]
