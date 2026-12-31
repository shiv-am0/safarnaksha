"""GooglePlacesProvider against a fake network (httpx.MockTransport): no real calls.

Response bodies copy the shape of real Places API (New) answers (checked 2026-12-31).
"""

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from app.services.places.errors import (
    PlaceNotFoundError,
    PlacesLimitReachedError,
    PlacesUnavailableError,
)
from app.services.places.google import (
    BASE_URL,
    CITY_TYPES,
    DESTINATION_TYPES,
    RESOLVE_FIELDS,
    GooglePlacesProvider,
)

KEY = "test-key-not-real"

SPITI_DETAILS = {
    "id": "ChIJ-spiti",
    "addressComponents": [
        {"longText": "Spiti Valley", "shortText": "Spiti Valley", "types": ["colloquial_area"]},
        {
            "longText": "Himachal Pradesh",
            "shortText": "HP",
            "types": ["administrative_area_level_1"],
        },
        {"longText": "India", "shortText": "IN", "types": ["country", "political"]},
    ],
}

SUGGESTIONS = {
    "suggestions": [
        {
            "placePrediction": {
                "placeId": "ChIJ-manali",
                "text": {"text": "Manali, Himachal Pradesh, India"},
                "structuredFormat": {
                    "mainText": {"text": "Manali"},
                    "secondaryText": {"text": "Himachal Pradesh, India"},
                },
                "types": ["locality", "political"],
            }
        },
        {"queryPrediction": {"text": {"text": "manali hotels"}}},
        {"placePrediction": {"placeId": "ChIJ-bare", "text": {"text": "Bare Place"}}},
    ]
}


class Budget:
    """Stand-in for UsageCounter: records the methods taken, can refuse."""

    def __init__(self, refuse: bool = False) -> None:
        self.taken: list[str] = []
        self.refuse = refuse

    async def take(self, method: str) -> None:
        if self.refuse:
            raise PlacesLimitReachedError("limit")
        self.taken.append(method)


Handler = Callable[[httpx.Request], httpx.Response]


def make_provider(
    handler: Handler, budget: Budget | None = None
) -> tuple[GooglePlacesProvider, list[float]]:
    waits: list[float] = []

    async def no_sleep(seconds: float) -> None:
        waits.append(seconds)

    http = httpx.AsyncClient(base_url=BASE_URL, transport=httpx.MockTransport(handler))
    provider = GooglePlacesProvider(http, KEY, budget or Budget(), sleep=no_sleep)
    return provider, waits


def error(status: int, google_status: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": status, "status": google_status}})


async def test_autocomplete_sends_key_types_and_session() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=SUGGESTIONS)

    provider, _ = make_provider(handler)
    suggestions = await provider.autocomplete("manal", "destination", "session-123")

    (request,) = seen
    body: dict[str, Any] = json.loads(request.content)
    assert request.url.path == "/v1/places:autocomplete"
    assert request.headers["X-Goog-Api-Key"] == KEY
    assert body["input"] == "manal"
    assert body["includedPrimaryTypes"] == DESTINATION_TYPES
    assert body["sessionToken"] == "session-123"
    # Query predictions are skipped; a prediction without structured text uses its full text.
    assert [(s.place_id, s.main_text, s.secondary_text) for s in suggestions] == [
        ("ChIJ-manali", "Manali", "Himachal Pradesh, India"),
        ("ChIJ-bare", "Bare Place", None),
    ]


async def test_city_search_uses_the_cities_collection_and_no_session() -> None:
    bodies: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={})

    provider, _ = make_provider(handler)
    assert await provider.autocomplete("pun", "city", None) == []
    assert bodies[0]["includedPrimaryTypes"] == CITY_TYPES
    assert "sessionToken" not in bodies[0]


async def test_resolve_asks_for_essentials_fields_and_builds_a_place_ref() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=SPITI_DETAILS)

    provider, _ = make_provider(handler)
    place = await provider.resolve("ChIJ-spiti", "Spiti Valley", "session-123")

    (request,) = seen
    assert request.url.path == "/v1/places/ChIJ-spiti"
    assert request.url.params["sessionToken"] == "session-123"
    assert request.headers["X-Goog-FieldMask"] == RESOLVE_FIELDS
    assert place.place_id == "ChIJ-spiti"
    assert place.name == "Spiti Valley"  # the traveller's picked suggestion
    assert place.region == "Himachal Pradesh"
    assert place.country_code == "IN"
    assert "high_altitude" in place.tags  # from our curated list


async def test_resolving_a_state_drops_the_repeated_region() -> None:
    details = {
        "id": "ChIJ-hp",
        "addressComponents": [
            {"longText": "Himachal Pradesh", "types": ["administrative_area_level_1"]},
            {"longText": "India", "shortText": "IN", "types": ["country"]},
        ],
    }
    provider, _ = make_provider(lambda _: httpx.Response(200, json=details))
    place = await provider.resolve("ChIJ-hp", "Himachal Pradesh", None)
    assert place.region is None
    assert place.tags == ["mountain"]


async def test_resolve_without_a_country_is_not_found() -> None:
    provider, _ = make_provider(lambda _: httpx.Response(200, json={"id": "x"}))
    with pytest.raises(PlaceNotFoundError):
        await provider.resolve("x", "Somewhere", None)


async def test_unknown_place_id_is_not_found() -> None:
    provider, _ = make_provider(lambda _: error(400, "INVALID_ARGUMENT"))
    with pytest.raises(PlaceNotFoundError):
        await provider.resolve("not-an-id", "Nowhere", None)


async def test_quota_exhausted_is_not_retried() -> None:
    calls: list[int] = []

    def handler(_: httpx.Request) -> httpx.Response:
        calls.append(1)
        return error(429, "RESOURCE_EXHAUSTED")

    provider, waits = make_provider(handler)
    with pytest.raises(PlacesLimitReachedError):
        await provider.autocomplete("goa", "destination", None)
    assert len(calls) == 1
    assert waits == []


async def test_server_errors_are_retried_then_succeed() -> None:
    answers = iter([error(503, "UNAVAILABLE"), error(500, "INTERNAL")])

    def handler(_: httpx.Request) -> httpx.Response:
        return next(answers, httpx.Response(200, json=SUGGESTIONS))

    budget = Budget()
    provider, waits = make_provider(handler, budget)
    assert len(await provider.autocomplete("man", "destination", None)) == 2
    assert budget.taken == ["Autocomplete"] * 3  # every attempt is a billed call
    assert len(waits) == 2
    assert waits[1] > waits[0] * 0.6  # grows each time, despite the jitter


async def test_network_errors_give_up_after_the_retries() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("too slow", request=request)

    provider, waits = make_provider(handler)
    with pytest.raises(PlacesUnavailableError):
        await provider.autocomplete("goa", "destination", None)
    assert len(waits) == 2


async def test_client_errors_are_not_retried() -> None:
    provider, waits = make_provider(lambda _: error(403, "PERMISSION_DENIED"))
    with pytest.raises(PlacesUnavailableError):
        await provider.autocomplete("goa", "destination", None)
    assert waits == []


async def test_our_daily_limit_stops_the_call_before_google() -> None:
    calls: list[int] = []

    def handler(_: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, json=SUGGESTIONS)

    provider, _ = make_provider(handler, Budget(refuse=True))
    with pytest.raises(PlacesLimitReachedError):
        await provider.autocomplete("goa", "destination", None)
    assert calls == []


async def test_key_is_never_logged(caplog: pytest.LogCaptureFixture) -> None:
    provider, _ = make_provider(lambda _: error(403, "PERMISSION_DENIED"))
    with pytest.raises(PlacesUnavailableError):
        await provider.autocomplete("goa", "destination", None)
    logged = " ".join(f"{record.getMessage()} {record.__dict__}" for record in caplog.records)
    assert "PERMISSION_DENIED" in logged
    assert KEY not in logged
