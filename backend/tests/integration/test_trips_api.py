"""POST /trips, GET /trips/{id}, PUT /trips/{id}/inputs against real Postgres."""

import asyncio
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.security import hash_token
from app.db.models import Trip, TripInput
from app.db.session import create_engine, create_sessionmaker
from app.services import trips as trip_service
from tests.factories import raw_answers_dict

pytestmark = pytest.mark.db

TRIPS = "/api/v1/trips"


def _create(client: TestClient, **overrides: Any) -> dict[str, Any]:
    response = client.post(TRIPS, json=raw_answers_dict(**overrides))
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def _auth(token: str) -> dict[str, str]:
    return {"X-Trip-Token": token}


async def _stored_trip(database_url: str, trip_id: str) -> tuple[Trip, int]:
    engine = create_engine(database_url)
    async with create_sessionmaker(engine)() as session:
        trip = await session.get(Trip, uuid.UUID(trip_id))
        assert trip is not None
        count = await session.scalar(
            select(func.count()).select_from(TripInput).where(TripInput.trip_id == trip.id)
        )
    await engine.dispose()
    return trip, count or 0


def test_create_trip_returns_token_once_and_stores_only_its_hash(
    db_client: TestClient, migrated_database_url: str
) -> None:
    body = _create(db_client)

    assert body["input_version"] == 1
    assert body["trip_brief"]["pace"]["effective"] == "balanced"
    trip, versions = asyncio.run(_stored_trip(migrated_database_url, body["trip_id"]))
    assert trip.anon_token_hash == hash_token(body["anon_token"])
    assert trip.anon_token_hash != body["anon_token"]
    assert trip.status == "draft"
    assert versions == 1


def test_incomplete_answers_get_422_listing_what_is_missing(db_client: TestClient) -> None:
    response = db_client.post(TRIPS, json=raw_answers_dict(pace=None, budget=None))

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    problems = response.json()["errors"]
    assert [(p["loc"], p["type"]) for p in problems] == [
        (["answers", "budget"], "missing"),
        (["answers", "pace"], "missing"),
    ]


def test_dates_in_the_past_get_422(db_client: TestClient) -> None:
    dates = {"kind": "exact", "start": "2026-12-01", "end": "2026-12-03"}
    response = db_client.post(TRIPS, json=raw_answers_dict(dates=dates))

    assert response.status_code == 422
    assert response.json()["errors"][0]["type"] == "date_in_past"


def test_malformed_answers_get_422(db_client: TestClient) -> None:
    response = db_client.post(TRIPS, json=raw_answers_dict(mood=["calm"] * 4))
    assert response.status_code == 422


def test_get_trip_with_token(db_client: TestClient) -> None:
    created = _create(db_client)

    response = db_client.get(f"{TRIPS}/{created['trip_id']}", headers=_auth(created["anon_token"]))

    assert response.status_code == 200
    body = response.json()
    assert body["input_version"] == 1
    assert body["status"] == "draft"
    assert body["answers"]["answers"]["group_type"] == "family"
    assert body["trip_brief"] == created["trip_brief"]


def test_missing_token_is_401_and_wrong_token_or_unknown_trip_is_404(
    db_client: TestClient,
) -> None:
    created = _create(db_client)
    url = f"{TRIPS}/{created['trip_id']}"

    assert db_client.get(url).status_code == 401
    assert db_client.get(url, headers=_auth("not-the-token")).status_code == 404
    unknown = db_client.get(f"{TRIPS}/{uuid.uuid4()}", headers=_auth(created["anon_token"]))
    assert unknown.status_code == 404
    # Another trip's token doesn't open this trip.
    other = _create(db_client)
    assert db_client.get(url, headers=_auth(other["anon_token"])).status_code == 404


def test_put_inputs_appends_versions(db_client: TestClient, migrated_database_url: str) -> None:
    created = _create(db_client)
    url = f"{TRIPS}/{created['trip_id']}"
    headers = _auth(created["anon_token"])

    second = db_client.put(f"{url}/inputs", json=raw_answers_dict(pace="relaxed"), headers=headers)
    third = db_client.put(f"{url}/inputs", json=raw_answers_dict(diet="veg"), headers=headers)

    assert second.status_code == 200, second.text
    assert second.json()["input_version"] == 2
    assert second.json()["trip_brief"]["pace"]["effective"] == "relaxed"
    assert third.json()["input_version"] == 3
    latest = db_client.get(url, headers=headers).json()
    assert latest["input_version"] == 3
    assert latest["trip_brief"]["food"]["diet"] == "veg"
    _, versions = asyncio.run(_stored_trip(migrated_database_url, created["trip_id"]))
    assert versions == 3  # old versions are kept, never overwritten


def test_put_requires_the_token_and_complete_answers(db_client: TestClient) -> None:
    created = _create(db_client)
    url = f"{TRIPS}/{created['trip_id']}/inputs"

    assert db_client.put(url, json=raw_answers_dict()).status_code == 401
    incomplete = db_client.put(
        url, json=raw_answers_dict(destination=None), headers=_auth(created["anon_token"])
    )
    assert incomplete.status_code == 422


def test_simultaneous_save_gets_409(db_client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    created = _create(db_client)

    # Simulate another save winning the race: we compute a version that already exists.
    async def stale_next_version(*_: object) -> int:
        return 1

    monkeypatch.setattr(trip_service, "next_input_version", stale_next_version)
    response = db_client.put(
        f"{TRIPS}/{created['trip_id']}/inputs",
        json=raw_answers_dict(),
        headers=_auth(created["anon_token"]),
    )

    assert response.status_code == 409
    assert response.json()["title"] == "Answers changed meanwhile"
