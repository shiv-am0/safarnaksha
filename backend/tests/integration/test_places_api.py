"""Place search routes, served by the fake provider (no network)."""

from fastapi.testclient import TestClient

AUTOCOMPLETE = "/api/v1/places/autocomplete"
RESOLVE = "/api/v1/places/resolve"
SESSION = "0b5a7c3e-6f1d-4b8a-9e2c-1d3f5a7b9c0e"


def test_autocomplete_returns_suggestions_and_attribution(client: TestClient) -> None:
    response = client.get(AUTOCOMPLETE, params={"q": "manal", "session": SESSION})

    assert response.status_code == 200
    body = response.json()
    assert body["attribution"] is None  # fake data is ours
    assert body["suggestions"][0] == {
        "place_id": "fake:manali",
        "main_text": "Manali",
        "secondary_text": "Himachal Pradesh, IN",
    }


def test_autocomplete_kind_filters_and_caps_at_five(client: TestClient) -> None:
    response = client.get(AUTOCOMPLETE, params={"q": "de", "kind": "city"})

    assert response.status_code == 200
    assert 0 < len(response.json()["suggestions"]) <= 5


def test_autocomplete_validates_input(client: TestClient) -> None:
    assert client.get(AUTOCOMPLETE, params={"q": "m"}).status_code == 422  # too short
    assert client.get(AUTOCOMPLETE, params={"q": "x" * 65}).status_code == 422  # too long
    assert client.get(AUTOCOMPLETE, params={"q": "goa", "kind": "planet"}).status_code == 422
    assert client.get(AUTOCOMPLETE, params={"q": "goa", "session": "a b"}).status_code == 422


def test_resolve_returns_the_place_ref(client: TestClient) -> None:
    response = client.post(
        RESOLVE, json={"place_id": "fake:manali", "name": "Manali", "session": SESSION}
    )

    assert response.status_code == 200
    assert response.json() == {
        "place_id": "fake:manali",
        "name": "Manali",
        "region": "Himachal Pradesh",
        "country_code": "IN",
        "tags": ["mountain", "hill_station"],
    }


def test_resolve_unknown_place_is_a_problem_404(client: TestClient) -> None:
    response = client.post(RESOLVE, json={"place_id": "fake:atlantis", "name": "Atlantis"})

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["title"] == "Place not found"


def test_resolve_validates_input(client: TestClient) -> None:
    assert client.post(RESOLVE, json={"place_id": "fake:goa"}).status_code == 422  # no name
    assert client.post(RESOLVE, json={"place_id": "", "name": "Goa"}).status_code == 422
    too_long = {"place_id": "fake:goa", "name": "x" * 121}
    assert client.post(RESOLVE, json=too_long).status_code == 422
