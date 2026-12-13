"""/ready reports whether the app can reach its database."""

import pytest
from fastapi.testclient import TestClient


@pytest.mark.db
def test_ready_when_database_is_reachable(db_client: TestClient) -> None:
    response = db_client.get("/api/v1/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_not_ready_when_database_is_unreachable(client: TestClient) -> None:
    # The default test settings point at localhost:1, where nothing listens.
    response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body["detail"] == "The database is not reachable."
    assert "localhost" not in response.text  # no connection details leak to the client
