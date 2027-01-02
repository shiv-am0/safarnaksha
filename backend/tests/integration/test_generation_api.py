"""Generation end to end against real Postgres, with the fake places and the fake planner:
POST /trips/{id}/generate → GET /jobs/{id} and its SSE stream → GET /trips/{id}/plan."""

import json
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.v1.generation import get_job_launcher
from app.core.clock import today_anywhere
from app.core.config import Settings
from app.main import create_app
from app.services.jobs import runner as runner_module
from app.services.jobs.store import RESTARTED, STEPS
from app.services.planner.context import PlannerError
from tests.factories import TODAY, raw_answers_dict

pytestmark = pytest.mark.db

TRIPS = "/api/v1/trips"
JOBS = "/api/v1/jobs"


@contextmanager
def open_client(database_url: str, **settings: Any) -> Iterator[TestClient]:
    app = create_app(Settings(_env_file=None, env="test", database_url=database_url, **settings))
    app.dependency_overrides[today_anywhere] = lambda: TODAY
    with TestClient(app) as client:
        yield client


@pytest.fixture
def client(migrated_database_url: str) -> Iterator[TestClient]:
    with open_client(migrated_database_url) as test_client:
        yield test_client


def _trip(client: TestClient, **answers: Any) -> tuple[str, dict[str, str]]:
    response = client.post(TRIPS, json=raw_answers_dict(**answers))
    assert response.status_code == 201, response.text
    body = response.json()
    return body["trip_id"], {"X-Trip-Token": body["anon_token"]}


def _generate(client: TestClient, trip_id: str, auth: dict[str, str]) -> str:
    response = client.post(f"{TRIPS}/{trip_id}/generate", headers=auth)
    assert response.status_code == 202, response.text
    job_id: str = response.json()["job_id"]
    return job_id


def _wait(client: TestClient, job_id: str, auth: dict[str, str]) -> dict[str, Any]:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        job: dict[str, Any] = client.get(f"{JOBS}/{job_id}", headers=auth).json()
        if job["status"] != "running":
            return job
        time.sleep(0.1)
    raise AssertionError("the job didn't finish in 30 s")


def _stream(client: TestClient, job_id: str, headers: dict[str, str]) -> list[dict[str, Any]]:
    """Read the SSE stream to its end: [{"id": "0", "data": {...}}, ...]."""
    events: list[dict[str, Any]] = []
    with client.stream("GET", f"{JOBS}/{job_id}/events", headers=headers) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        # Proxies (the Next.js server) must not gzip the stream, or events arrive all at once.
        assert "no-transform" in response.headers["cache-control"]
        current: dict[str, Any] = {}
        for line in response.iter_lines():
            if line.startswith("id: "):
                current["id"] = line[4:]
            elif line.startswith("data: "):
                current["data"] = json.loads(line[6:])
            elif not line and current:
                events.append(current)
                current = {}
    return events


class IdleLauncher:
    """Starts nothing: the job stays "running", as if the planner were still busy."""

    async def start(self, job_id: object) -> None:
        return None

    async def shutdown(self) -> None:
        return None


def test_generate_runs_the_pipeline_in_the_background_and_saves_plan_1(
    client: TestClient,
) -> None:
    trip_id, auth = _trip(client)

    job_id = _generate(client, trip_id, auth)
    job = _wait(client, job_id, auth)

    assert job["status"] == "succeeded", job["error"]
    assert job["pct"] == 100 and job["plan_version"] == 1
    types = [event["type"] for event in job["events"]]
    assert types[0] == "RUN_STARTED" and types[-1] == "RUN_FINISHED"
    finished = [e["stepName"] for e in job["events"] if e["type"] == "STEP_FINISHED"]
    assert finished == list(STEPS)
    assert job["events"][-1]["result"] == {"plan_version": 1}

    trip = client.get(f"{TRIPS}/{trip_id}", headers=auth).json()
    assert trip["status"] == "ready"
    assert trip["plan_version"] == 1
    assert trip["latest_job"]["job_id"] == job_id

    plan = client.get(f"{TRIPS}/{trip_id}/plan", headers=auth).json()
    assert plan["version"] == 1 and plan["status"] == "current"
    assert plan["plan"]["meta"]["plan_version"] == 1
    assert plan["plan"]["validation"]["passed"] is True
    assert client.get(f"{TRIPS}/{trip_id}/plan?version=1", headers=auth).status_code == 200
    assert client.get(f"{TRIPS}/{trip_id}/plan?version=2", headers=auth).status_code == 404


def test_the_stream_sends_live_events_then_resumes_after_last_event_id(
    client: TestClient,
) -> None:
    trip_id, auth = _trip(client)
    job_id = _generate(client, trip_id, auth)

    live = _stream(client, job_id, auth)  # opened at once, while the job is running

    assert [e["id"] for e in live] == [str(n) for n in range(len(live))]
    assert live[0]["data"]["type"] == "RUN_STARTED"
    assert live[-1]["data"]["type"] == "RUN_FINISHED"
    assert [e["data"] for e in live] == _wait(client, job_id, auth)["events"]

    resumed = _stream(client, job_id, {**auth, "Last-Event-ID": "3"})
    assert resumed == live[4:]


def test_a_second_generate_while_one_runs_is_409(client: TestClient) -> None:
    client.app.dependency_overrides[get_job_launcher] = IdleLauncher  # type: ignore[attr-defined]
    trip_id, auth = _trip(client)
    _generate(client, trip_id, auth)

    second = client.post(f"{TRIPS}/{trip_id}/generate", headers=auth)

    assert second.status_code == 409
    assert second.json()["title"] == "A plan is already being made"
    assert client.get(f"{TRIPS}/{trip_id}", headers=auth).json()["status"] == "generating"


def test_planner_errors_fail_the_job_with_their_message(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def too_slow(*args: object) -> None:
        raise PlannerError("Planning took too long. Please try again.")

    monkeypatch.setattr(runner_module, "generate_plan", too_slow)
    trip_id, auth = _trip(client)

    job = _wait(client, _generate(client, trip_id, auth), auth)

    assert job["status"] == "failed"
    assert job["events"][-1] == {
        "type": "RUN_ERROR",
        "message": "Planning took too long. Please try again.",
    }
    trip = client.get(f"{TRIPS}/{trip_id}", headers=auth).json()
    assert trip["status"] == "failed" and trip["plan_version"] is None
    assert client.get(f"{TRIPS}/{trip_id}/plan", headers=auth).status_code == 404


def test_a_trip_without_a_chosen_destination_is_409(client: TestClient) -> None:
    trip_id, auth = _trip(client, destination={"kind": "suggest"})

    response = client.post(f"{TRIPS}/{trip_id}/generate", headers=auth)

    assert response.status_code == 409
    assert response.json()["title"] == "Choose a destination first"


def test_the_daily_limit_counts_every_start(migrated_database_url: str) -> None:
    with open_client(migrated_database_url, generations_per_trip_per_day=1) as client:
        trip_id, auth = _trip(client)
        _wait(client, _generate(client, trip_id, auth), auth)

        again = client.post(f"{TRIPS}/{trip_id}/generate", headers=auth)

    assert again.status_code == 429


def test_jobs_need_the_trips_token(client: TestClient) -> None:
    client.app.dependency_overrides[get_job_launcher] = IdleLauncher  # type: ignore[attr-defined]
    trip_id, auth = _trip(client)
    job_id = _generate(client, trip_id, auth)
    _, other_auth = _trip(client)

    assert client.get(f"{JOBS}/{job_id}").status_code == 401
    assert client.get(f"{JOBS}/{job_id}", headers=other_auth).status_code == 404
    assert client.get(f"{JOBS}/{job_id}/events", headers=other_auth).status_code == 404
    unknown = "00000000-0000-4000-8000-000000000000"
    assert client.get(f"{JOBS}/{unknown}", headers=auth).status_code == 404
    assert client.post(f"{TRIPS}/{trip_id}/generate", headers=other_auth).status_code == 404


def test_no_ai_models_means_503(client: TestClient) -> None:
    client.app.state.job_launcher = None  # type: ignore[attr-defined]
    trip_id, auth = _trip(client)

    response = client.post(f"{TRIPS}/{trip_id}/generate", headers=auth)

    assert response.status_code == 503
    assert client.get(f"{TRIPS}/{trip_id}", headers=auth).json()["latest_job"] is None


def test_a_restart_fails_jobs_that_were_still_running(migrated_database_url: str) -> None:
    with open_client(migrated_database_url) as client:
        client.app.dependency_overrides[get_job_launcher] = IdleLauncher  # type: ignore[attr-defined]
        trip_id, auth = _trip(client)
        job_id = _generate(client, trip_id, auth)

    with open_client(migrated_database_url) as restarted:  # startup checks for stale jobs
        job = restarted.get(f"{JOBS}/{job_id}", headers=auth).json()
        trip = restarted.get(f"{TRIPS}/{trip_id}", headers=auth).json()

    assert job["status"] == "failed" and job["error"] == RESTARTED
    assert trip["status"] == "failed"
