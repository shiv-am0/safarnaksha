"""Job launchers against real Postgres (D-036): a job runs once however often it's delivered,
dead runs expire, and the Vercel Queue path works end to end on the embedded queue service
(the SDK's local stand-in for Vercel Queues: same send, delivery and acknowledgement)."""

import asyncio
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager, contextmanager
from typing import Any

import anyio
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from vercel.queue.embedded import embedded_queue_service

from app.api.v1.generation import get_job_launcher
from app.core.clock import today_anywhere
from app.core.config import Settings
from app.db.session import create_engine
from app.main import create_app
from app.queues import generation as consumer
from app.services.jobs.launchers import NOT_STARTED, GenerationMessage, QueueLauncher
from app.services.jobs.runner import PlannerServices, run_job
from app.services.jobs.store import INTERRUPTED
from tests.factories import TODAY, raw_answers_dict

pytestmark = pytest.mark.db

TRIPS = "/api/v1/trips"
JOBS = "/api/v1/jobs"


class IdleLauncher:
    """Starts nothing: the job waits, unclaimed, as if its queue message were in flight."""

    async def start(self, job_id: object) -> None:
        return None

    async def shutdown(self) -> None:
        return None


@contextmanager
def open_client(database_url: str, **settings: Any) -> Iterator[TestClient]:
    app = create_app(Settings(_env_file=None, env="test", database_url=database_url, **settings))
    app.dependency_overrides[today_anywhere] = lambda: TODAY
    with TestClient(app) as client:
        yield client


def _queued_job(client: TestClient) -> tuple[str, dict[str, str], str]:
    """A trip with a running, unclaimed job."""
    client.app.dependency_overrides[get_job_launcher] = IdleLauncher  # type: ignore[attr-defined]
    created = client.post(TRIPS, json=raw_answers_dict()).json()
    auth = {"X-Trip-Token": created["anon_token"]}
    started = client.post(f"{TRIPS}/{created['trip_id']}/generate", headers=auth)
    assert started.status_code == 202, started.text
    return created["trip_id"], auth, started.json()["job_id"]


def _services(client: TestClient) -> PlannerServices:
    services: PlannerServices = client.app.state.planner_services  # type: ignore[attr-defined]
    return services


def _on_app_loop(client: TestClient, fn: Callable[..., Awaitable[Any]], *args: object) -> Any:
    """Run a coroutine function on the app's event loop (its database pool lives there)."""
    return client.portal.call(fn, *args)  # type: ignore[union-attr]


def _sql(database_url: str, sql: str, **params: object) -> list[Any]:
    async def run() -> list[Any]:
        engine = create_engine(database_url)
        async with engine.begin() as connection:
            result = await connection.execute(text(sql), params)
            rows = list(result.scalars()) if result.returns_rows else []
        await engine.dispose()
        return rows

    return asyncio.run(run())


def _job(client: TestClient, job_id: str, auth: dict[str, str]) -> dict[str, Any]:
    job: dict[str, Any] = client.get(f"{JOBS}/{job_id}", headers=auth).json()
    return job


def test_a_job_is_planned_once_however_often_it_is_delivered(
    migrated_database_url: str,
) -> None:
    with open_client(migrated_database_url) as client:
        _, auth, job_id = _queued_job(client)

        _on_app_loop(client, run_job, _services(client), uuid.UUID(job_id))
        _on_app_loop(client, run_job, _services(client), uuid.UUID(job_id))  # redelivered

        job = _job(client, job_id, auth)
        assert job["status"] == "succeeded" and job["plan_version"] == 1
    # The second delivery made no AI calls: only one compose_trip for this job.
    calls = _sql(
        migrated_database_url,
        "SELECT count(*) FROM llm_calls WHERE job_id = :job AND step = 'compose_trip'",
        job=job_id,
    )
    assert calls == [1]


def test_a_redelivery_while_the_first_run_is_busy_does_nothing(
    migrated_database_url: str,
) -> None:
    with open_client(migrated_database_url) as client:
        _, auth, job_id = _queued_job(client)
        # Another instance claimed it a moment ago and is still planning.
        _sql(
            migrated_database_url,
            "UPDATE generation_jobs SET started_at = now() WHERE id = :job",
            job=job_id,
        )

        _on_app_loop(client, run_job, _services(client), uuid.UUID(job_id))

        assert _job(client, job_id, auth)["status"] == "running"


def test_a_run_that_died_expires_and_the_trip_can_plan_again(
    migrated_database_url: str,
) -> None:
    with open_client(migrated_database_url) as client:
        trip_id, auth, job_id = _queued_job(client)
        _sql(
            migrated_database_url,
            "UPDATE generation_jobs SET started_at = now() - interval '7 minutes', "
            "created_at = now() - interval '7 minutes' WHERE id = :job",
            job=job_id,
        )

        job = _job(client, job_id, auth)
        trip = client.get(f"{TRIPS}/{trip_id}", headers=auth).json()
        again = client.post(f"{TRIPS}/{trip_id}/generate", headers=auth)

    assert job["status"] == "failed" and job["error"] == INTERRUPTED
    assert trip["status"] == "failed" and trip["latest_job"]["status"] == "failed"
    assert again.status_code == 202, again.text


def test_queue_mode_startup_leaves_young_running_jobs_alone(migrated_database_url: str) -> None:
    with open_client(migrated_database_url) as client:
        _, auth, job_id = _queued_job(client)

    # Another serverless instance starting up must not fail a plan still running elsewhere.
    with open_client(migrated_database_url, job_launcher="vercel_queue") as restarted:
        assert _job(restarted, job_id, auth)["status"] == "running"
    with open_client(migrated_database_url) as restarted:  # one process: it was ours, it died
        assert _job(restarted, job_id, auth)["status"] == "failed"


def test_a_job_that_cannot_be_queued_fails_cleanly(migrated_database_url: str) -> None:
    async def broken_send(*args: object, **kwargs: object) -> object:
        raise ConnectionError("queue unreachable")

    with open_client(migrated_database_url) as client:
        services = _services(client)
        client.app.state.job_launcher = QueueLauncher(broken_send, services.sessionmaker)  # type: ignore[attr-defined]
        created = client.post(TRIPS, json=raw_answers_dict()).json()
        auth = {"X-Trip-Token": created["anon_token"]}

        response = client.post(f"{TRIPS}/{created['trip_id']}/generate", headers=auth)
        trip = client.get(f"{TRIPS}/{created['trip_id']}", headers=auth).json()

    assert response.status_code == 503
    assert response.json()["title"] == "Couldn't start planning"
    assert trip["latest_job"]["status"] == "failed"
    assert trip["latest_job"]["error"] == NOT_STARTED


def test_vercel_queue_path_end_to_end_on_the_embedded_queue(
    migrated_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """POST /generate → QueueLauncher.send → queue delivery → handle_generation → plan saved."""
    with open_client(migrated_database_url) as client:
        services = _services(client)

        @asynccontextmanager
        async def test_services() -> AsyncIterator[PlannerServices]:
            yield services  # the app's fake planner and test database

        monkeypatch.setattr(consumer, "planner_services", test_services)
        created = client.post(TRIPS, json=raw_answers_dict()).json()
        auth = {"X-Trip-Token": created["anon_token"]}

        async def plan_through_the_queue() -> str:
            async with embedded_queue_service() as queue:
                queue_client = queue.get_async_client()

                async def send(
                    topic: Any, payload: GenerationMessage, *, idempotency_key: str
                ) -> object:
                    return await queue_client.send(topic, payload, idempotency_key=idempotency_key)

                client.app.state.job_launcher = QueueLauncher(send, services.sessionmaker)  # type: ignore[attr-defined]
                response = await anyio.to_thread.run_sync(
                    lambda: client.post(f"{TRIPS}/{created['trip_id']}/generate", headers=auth)
                )
                assert response.status_code == 202, response.text
                job_id: str = response.json()["job_id"]
                queue.dispatcher.wake()
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    job = await anyio.to_thread.run_sync(lambda: _job(client, job_id, auth))
                    if job["status"] != "running":
                        return str(job["status"])
                    await anyio.sleep(0.1)
                raise AssertionError("the queued job didn't finish in 30 s")

        status = _on_app_loop(client, plan_through_the_queue)

    assert status == "succeeded"
