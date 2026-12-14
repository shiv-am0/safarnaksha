"""HTTP-level tests for the health route, request IDs and problem+json error responses."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import AppError


def test_health_returns_ok_with_request_id(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert len(response.headers["x-request-id"]) == 32


def test_echoes_well_formed_incoming_request_id(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"X-Request-ID": "trace-42"})

    assert response.headers["x-request-id"] == "trace-42"


def test_unknown_route_returns_problem_json(client: TestClient) -> None:
    response = client.get("/api/v1/nope")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body["title"] == "Not Found"
    assert body["status"] == 404
    assert body["instance"] == "/api/v1/nope"
    assert body["request_id"] == response.headers["x-request-id"]


def test_validation_error_returns_problem_json_without_echoing_input(app: FastAPI) -> None:
    @app.get("/test/items/{item_id}")
    async def item(item_id: int) -> dict[str, int]:
        return {"item_id": item_id}

    with TestClient(app) as client:
        response = client.get("/test/items/not-a-number")

    assert response.status_code == 422
    body = response.json()
    assert body["errors"][0]["loc"] == ["path", "item_id"]
    assert "input" not in body["errors"][0]


def test_app_error_maps_to_its_status(app: FastAPI) -> None:
    class TripNotFoundError(AppError):
        status_code = 404
        title = "Trip not found"

    @app.get("/test/trip")
    async def trip() -> None:
        raise TripNotFoundError("No trip with that ID.")

    with TestClient(app) as client:
        response = client.get("/test/trip")

    assert response.status_code == 404
    assert response.json()["title"] == "Trip not found"
    assert response.json()["detail"] == "No trip with that ID."


def test_unhandled_error_returns_generic_500_without_internals(app: FastAPI) -> None:
    @app.get("/test/crash")
    async def crash() -> None:
        raise RuntimeError("secret internal detail")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/test/crash")

    assert response.status_code == 500
    assert response.headers["content-type"] == "application/problem+json"
    assert "secret internal detail" not in response.text
    assert response.json()["request_id"] == response.headers["x-request-id"]


def test_cors_allows_configured_origin(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})

    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_cors_ignores_other_origins(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": "http://evil.test"})

    assert "access-control-allow-origin" not in response.headers
