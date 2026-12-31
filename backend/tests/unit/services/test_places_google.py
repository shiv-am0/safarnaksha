"""GooglePlacesProvider against a fake network (httpx.MockTransport): no real calls.

Response bodies copy the shape of real Places API (New) answers (checked 2026-12-31).
"""

import json
from collections.abc import Callable, Iterable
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
    LOCATE_FIELDS,
    RESOLVE_FIELDS,
    SEARCH_FIELDS,
    GooglePlacesProvider,
)
from app.services.solver.models import GeoPoint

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


SEARCH_RESULT = {
    "places": [
        {
            "id": "ChIJ-jogini",
            "displayName": {"text": "Jogini Waterfall"},
            "location": {"latitude": 32.2735, "longitude": 77.1965},
            "types": ["tourist_attraction"],
            "primaryType": "tourist_attraction",
            "rating": 4.6,
            "userRatingCount": 6000,
            "regularOpeningHours": {
                "periods": [{"open": {"day": 0, "hour": 0, "minute": 0}}],
                "weekdayDescriptions": ["Open 24 hours"],
            },
            "businessStatus": "OPERATIONAL",
        },
        {
            "id": "ChIJ-closed",
            "displayName": {"text": "Closed Cafe"},
            "location": {"latitude": 32.25, "longitude": 77.18},
            "businessStatus": "CLOSED_PERMANENTLY",
        },
        {"id": "ChIJ-nowhere", "displayName": {"text": "No Location"}},
    ]
}


class MemoryCache:
    def __init__(self) -> None:
        self.points: dict[str, tuple[float, float]] = {}

    async def get(self, place_id: str) -> GeoPoint | None:
        point = self.points.get(place_id)
        return GeoPoint(lat=point[0], lng=point[1]) if point else None

    async def put_many(self, points: Iterable[tuple[str, float, float]]) -> None:
        for place_id, lat, lng in points:
            self.points[place_id] = (lat, lng)


async def test_search_text_sends_bias_and_fields_and_skips_closed_places() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=SEARCH_RESULT)

    cache = MemoryCache()
    http = httpx.AsyncClient(base_url=BASE_URL, transport=httpx.MockTransport(handler))
    provider = GooglePlacesProvider(http, KEY, Budget(), geo_cache=cache)
    near = GeoPoint(lat=32.24, lng=77.19)
    records = await provider.search_text("waterfall in Manali", near, 80_000, 30)

    (request,) = seen
    body = json.loads(request.content)
    assert request.headers["X-Goog-FieldMask"] == SEARCH_FIELDS
    assert body["pageSize"] == 20  # Google's maximum
    assert body["locationBias"]["circle"]["radius"] == 50_000.0  # Google's maximum
    assert [r.place_id for r in records] == ["ChIJ-jogini"]
    assert records[0].opening_periods is not None and records[0].opening_periods[0].close is None
    assert cache.points == {"ChIJ-jogini": (32.2735, 77.1965)}  # coordinates cached (D-027)


async def test_locate_uses_the_cache_before_calling_google() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        assert request.headers["X-Goog-FieldMask"] == LOCATE_FIELDS
        return httpx.Response(
            200, json={"id": "x", "location": {"latitude": 1.5, "longitude": 2.5}}
        )

    cache = MemoryCache()
    http = httpx.AsyncClient(base_url=BASE_URL, transport=httpx.MockTransport(handler))
    provider = GooglePlacesProvider(http, KEY, Budget(), geo_cache=cache)

    first = await provider.locate("x")
    second = await provider.locate("x")
    assert (first.lat, second.lng) == (1.5, 2.5)
    assert calls == [1]  # the second answer came from the cache


def _maths_bold(text: str) -> str:
    """Plain letters as Unicode "maths sans-serif bold" ones, like some listing names use."""
    return "".join(
        chr(0x1D5EE + ord(c) - ord("a"))
        if c.islower()
        else chr(0x1D5D4 + ord(c) - ord("A"))
        if c.isupper()
        else c
        for c in text
    )


def test_decorative_unicode_names_become_plain_text() -> None:
    from app.services.places.google import parse_place_records

    fancy = _maths_bold("The healthy kitchen")
    assert fancy != "The healthy kitchen"
    data = {
        "places": [
            {"id": "x", "displayName": {"text": fancy}, "location": {"latitude": 1, "longitude": 2}}
        ]
    }
    assert parse_place_records(data)[0].name == "The healthy kitchen"


async def test_find_place_asks_for_ids_only_and_takes_the_best_match() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"places": [{"id": "ChIJ-spiti"}, {"id": "ChIJ-other"}]})

    budget = Budget()
    provider, _ = make_provider(handler, budget)

    assert await provider.find_place("Spiti Valley, Himachal Pradesh") == "ChIJ-spiti"
    (request,) = seen
    assert request.url.path == "/v1/places:searchText"
    assert request.headers["X-Goog-FieldMask"] == "places.id"  # the cheapest Text Search SKU
    assert json.loads(request.content)["pageSize"] == 1
    assert budget.taken == ["SearchText"]


async def test_find_place_with_no_match_is_none() -> None:
    provider, _ = make_provider(lambda request: httpx.Response(200, json={}))

    assert await provider.find_place("Atlantis") is None
