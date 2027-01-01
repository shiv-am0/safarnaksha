"""Suggest for me and the global daily cap, against real Postgres with the fake places and
the fake planner: suggest → choose → generate (PRD §10, D-034)."""

import asyncio
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.clock import today_anywhere
from app.core.config import Settings
from app.db.session import create_engine
from app.main import create_app
from tests.factories import TODAY, raw_answers_dict

pytestmark = pytest.mark.db

TRIPS = "/api/v1/trips"
SUGGEST = {"kind": "suggest"}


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


def _suggest(client: TestClient, trip_id: str, auth: dict[str, str]) -> dict[str, Any]:
    response = client.post(f"{TRIPS}/{trip_id}/destinations/suggest", headers=auth)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def _query(database_url: str, sql: str, **params: object) -> list[Any]:
    """Run one read-only query on the test database (the tests themselves are sync)."""

    async def run() -> list[Any]:
        engine = create_engine(database_url)
        async with engine.connect() as connection:
            rows = list((await connection.execute(text(sql), params)).scalars())
        await engine.dispose()
        return rows

    return asyncio.run(run())


def _wait_for_job(client: TestClient, job_id: str, auth: dict[str, str]) -> str:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        status: str = client.get(f"/api/v1/jobs/{job_id}", headers=auth).json()["status"]
        if status != "running":
            return status
        time.sleep(0.1)
    raise AssertionError("the job didn't finish in 30 s")


def _names(body: dict[str, Any]) -> list[str]:
    return [option["name"] for option in body["latest"]["options"]]


def test_suggest_then_choose_then_plan(client: TestClient, migrated_database_url: str) -> None:
    trip_id, auth = _trip(client, destination=SUGGEST)
    empty = client.get(f"{TRIPS}/{trip_id}/destinations/suggestions", headers=auth).json()
    assert empty == {"latest": None, "rounds_left": 3}

    first = _suggest(client, trip_id, auth)

    assert _names(first) == ["Manali", "Shimla", "Kasol"]  # the unfound idea is dropped
    assert first["rounds_left"] == 2
    assert first["latest"]["round"] == 1 and first["latest"]["input_version"] == 1
    manali = first["latest"]["options"][0]
    assert manali["place_id"] == "fake:manali"
    assert 12 * 60 <= manali["travel_minutes"] <= 15 * 60  # from Delhi, an estimate
    saved = client.get(f"{TRIPS}/{trip_id}/destinations/suggestions", headers=auth).json()
    assert saved == first  # a reload shows the saved round: no new AI call

    chosen = client.post(
        f"{TRIPS}/{trip_id}/destinations/choose", headers=auth, json={"place_id": "fake:manali"}
    )
    assert chosen.status_code == 200, chosen.text
    assert chosen.json()["input_version"] == 2
    trip = client.get(f"{TRIPS}/{trip_id}", headers=auth).json()
    assert trip["answers"]["answers"]["destination"]["kind"] == "place"
    assert trip["answers"]["answers"]["destination"]["place"]["name"] == "Manali"

    started = client.post(f"{TRIPS}/{trip_id}/generate", headers=auth)
    assert started.status_code == 202, started.text
    assert _wait_for_job(client, started.json()["job_id"], auth) == "succeeded"

    steps = _query(
        migrated_database_url,
        "SELECT step FROM llm_calls WHERE trip_id = :trip AND job_id IS NULL",
        trip=trip_id,
    )
    assert steps == ["destination_suggest"]  # logged with the trip, like any AI call


def test_later_rounds_show_new_places_up_to_three_a_day(client: TestClient) -> None:
    trip_id, auth = _trip(client, destination=SUGGEST)

    rounds = [_suggest(client, trip_id, auth) for _ in range(3)]

    names = [name for body in rounds for name in _names(body)]
    assert len(names) == len(set(names)) == 9  # never the same place twice
    assert [body["rounds_left"] for body in rounds] == [2, 1, 0]
    fourth = client.post(f"{TRIPS}/{trip_id}/destinations/suggest", headers=auth)
    assert fourth.status_code == 429
    assert fourth.json()["title"] == "No more suggestions today"
    # Any round's place can still be picked.
    picked = rounds[0]["latest"]["options"][1]["place_id"]
    chosen = client.post(
        f"{TRIPS}/{trip_id}/destinations/choose", headers=auth, json={"place_id": picked}
    )
    assert chosen.status_code == 200, chosen.text


def test_choosing_a_place_that_was_not_suggested_is_refused(client: TestClient) -> None:
    trip_id, auth = _trip(client, destination=SUGGEST)
    _suggest(client, trip_id, auth)

    response = client.post(
        f"{TRIPS}/{trip_id}/destinations/choose", headers=auth, json={"place_id": "fake:goa"}
    )

    assert response.status_code == 404
    assert response.json()["title"] == "Suggestion not found"


def test_trips_with_a_destination_get_no_suggestions(client: TestClient) -> None:
    trip_id, auth = _trip(client)  # Manali

    suggest = client.post(f"{TRIPS}/{trip_id}/destinations/suggest", headers=auth)
    choose = client.post(
        f"{TRIPS}/{trip_id}/destinations/choose", headers=auth, json={"place_id": "fake:manali"}
    )

    assert suggest.status_code == choose.status_code == 409
    assert suggest.json()["title"] == "This trip already has a destination"


def test_suggestions_need_the_trip_token(client: TestClient) -> None:
    trip_id, _ = _trip(client, destination=SUGGEST)
    url = f"{TRIPS}/{trip_id}/destinations/suggest"

    assert client.post(url).status_code == 401
    assert client.post(url, headers={"X-Trip-Token": "wrong"}).status_code == 404
    assert client.get(f"{TRIPS}/{trip_id}/destinations/suggestions").status_code == 401


def test_global_daily_cap_stops_new_plans_and_suggestions(migrated_database_url: str) -> None:
    # The test database is shared by the whole run: allow exactly one more plan than exist.
    (started_today,) = _query(
        migrated_database_url,
        "SELECT count(*) FROM generation_jobs "
        "WHERE kind = 'generate' AND created_at > now() - interval '24 hours'",
    )
    with open_client(migrated_database_url, generations_per_day_global=started_today + 1) as client:
        first_id, first_auth = _trip(client)
        first = client.post(f"{TRIPS}/{first_id}/generate", headers=first_auth)
        assert first.status_code == 202, first.text
        _wait_for_job(client, first.json()["job_id"], first_auth)
        other_id, other_auth = _trip(client)
        suggest_id, suggest_auth = _trip(client, destination=SUGGEST)

        plan = client.post(f"{TRIPS}/{other_id}/generate", headers=other_auth)
        ideas = client.post(f"{TRIPS}/{suggest_id}/destinations/suggest", headers=suggest_auth)

        assert plan.status_code == ideas.status_code == 429
        assert plan.json()["title"] == "Planning is paused for today"
        assert "try again tomorrow" in plan.json()["detail"]
