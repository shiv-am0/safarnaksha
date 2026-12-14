from fastapi.testclient import TestClient

URL = "/api/v1/places/autocomplete"


def test_autocomplete_returns_place_refs(client: TestClient) -> None:
    response = client.get(URL, params={"q": "manal"})

    assert response.status_code == 200
    first = response.json()[0]
    assert first == {
        "place_id": "fake:manali",
        "name": "Manali",
        "region": "Himachal Pradesh",
        "country_code": "IN",
        "tags": ["mountain", "hill_station"],
    }


def test_autocomplete_kind_and_limit(client: TestClient) -> None:
    response = client.get(URL, params={"q": "de", "kind": "city", "limit": 2})

    assert response.status_code == 200
    assert len(response.json()) <= 2


def test_autocomplete_validates_input(client: TestClient) -> None:
    assert client.get(URL, params={"q": "m"}).status_code == 422  # too short
    assert client.get(URL, params={"q": "x" * 65}).status_code == 422  # too long
    assert client.get(URL, params={"q": "goa", "kind": "planet"}).status_code == 422
    assert client.get(URL, params={"q": "goa", "limit": 50}).status_code == 422
