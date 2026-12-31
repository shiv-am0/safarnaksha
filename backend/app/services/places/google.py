"""Google Places API (New) provider (D-003, D-027).

- Every call counts against our own daily limit first (usage.py), then goes to Google.
- Field masks ask only for the fields we use: Google bills by the most expensive field.
- Network errors and 5xx answers are retried twice with growing, jittered waits
  ("exponential backoff with jitter": wait about 0.5 s, then 1 s, randomised so many
  clients don't retry at the same moment). A used-up quota is never retried.
- The API key travels only in a request header and is never logged.
"""

import asyncio
import logging
import random
import unicodedata
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import quote

import httpx

from app.schemas.places import OpeningPeriod, PlaceRecord, PlaceSuggestion
from app.schemas.trip_input import PlaceRef
from app.services.places.base import MAX_SEARCH_RESULTS, MAX_SUGGESTIONS, PlaceKind
from app.services.places.errors import (
    PlaceNotFoundError,
    PlacesLimitReachedError,
    PlacesUnavailableError,
)
from app.services.places.geo_cache import PointCache
from app.services.places.tags import place_tags
from app.services.places.usage import CallBudget
from app.services.solver.models import GeoPoint

logger = logging.getLogger(__name__)

BASE_URL = "https://places.googleapis.com/v1"
PROVIDER = "google_places"
ATTRIBUTION = "Google Maps"  # Google's required text when there's no Google map (D-027)

# Places travellers go to: towns, states, areas like "Spiti Valley", natural features and
# national parks (checked against live results, 2026-12-31). Google allows up to 5 types.
DESTINATION_TYPES = [
    "locality",
    "administrative_area_level_1",
    "colloquial_area",
    "natural_feature",
    "national_park",
]
CITY_TYPES = ["(cities)"]  # Google's collection of places it treats as cities

# Essentials-tier fields only (cheapest Place Details SKU): enough for country and region.
RESOLVE_FIELDS = "id,addressComponents"
LOCATE_FIELDS = "id,location"  # Essentials
# Only the place ID: Text Search's cheapest SKU ("Essentials IDs Only"). Used to check that a
# suggested destination exists (D-034).
FIND_FIELDS = "places.id"
# Text Search fields the pipeline needs. Rating, price level and opening hours make this the
# Enterprise SKU (7,000 free calls a month with India billing; D-027).
SEARCH_FIELDS = ",".join(
    f"places.{field}"
    for field in (
        "id",
        "displayName",
        "location",
        "types",
        "primaryType",
        "rating",
        "userRatingCount",
        "priceLevel",
        "regularOpeningHours",
        "shortFormattedAddress",
        "businessStatus",
    )
)
MAX_BIAS_RADIUS_M = 50_000  # Google's limit for a location-bias circle

LANGUAGE = "en"
REGION = "in"  # format results for Indian travellers (not a filter)


class GooglePlacesProvider:
    attribution: str | None = ATTRIBUTION

    def __init__(
        self,
        http: httpx.AsyncClient,
        api_key: str,
        usage: CallBudget,
        *,
        retries: int = 2,
        backoff_s: float = 0.5,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        geo_cache: PointCache | None = None,
    ) -> None:
        self._http = http
        self._api_key = api_key
        self._usage = usage
        self._retries = retries
        self._backoff_s = backoff_s
        self._sleep = sleep
        self._geo_cache = geo_cache

    async def autocomplete(
        self, query: str, kind: PlaceKind, session: str | None
    ) -> list[PlaceSuggestion]:
        body: dict[str, Any] = {
            "input": query,
            "includedPrimaryTypes": DESTINATION_TYPES if kind == "destination" else CITY_TYPES,
            "languageCode": LANGUAGE,
            "regionCode": REGION,
        }
        if session:
            body["sessionToken"] = session
        data = await self._call("Autocomplete", "POST", "/places:autocomplete", json=body)
        return parse_suggestions(data)[:MAX_SUGGESTIONS]

    async def resolve(self, place_id: str, name: str, session: str | None) -> PlaceRef:
        params = {"languageCode": LANGUAGE, "regionCode": REGION}
        if session:
            params["sessionToken"] = session  # ends the billing session (D-027)
        data = await self._call(
            "GetPlace",
            "GET",
            f"/places/{quote(place_id, safe='')}",
            params=params,
            field_mask=RESOLVE_FIELDS,
        )
        return parse_place_ref(data, name)

    async def locate(self, place_id: str) -> GeoPoint:
        if self._geo_cache and (cached := await self._geo_cache.get(place_id)):
            return cached
        data = await self._call(
            "GetPlace",
            "GET",
            f"/places/{quote(place_id, safe='')}",
            params={"languageCode": LANGUAGE},
            field_mask=LOCATE_FIELDS,
        )
        location = data.get("location")
        if not location:
            raise PlaceNotFoundError("Google has no location for that place.")
        point = GeoPoint(lat=location["latitude"], lng=location["longitude"])
        if self._geo_cache:
            await self._geo_cache.put_many([(place_id, point.lat, point.lng)])
        return point

    async def search_text(
        self, query: str, near: GeoPoint | None, radius_m: int, limit: int
    ) -> list[PlaceRecord]:
        body: dict[str, Any] = {
            "textQuery": query,
            "pageSize": min(limit, MAX_SEARCH_RESULTS),
            "languageCode": LANGUAGE,
            "regionCode": REGION,
        }
        if near:
            body["locationBias"] = {
                "circle": {
                    "center": {"latitude": near.lat, "longitude": near.lng},
                    "radius": float(min(radius_m, MAX_BIAS_RADIUS_M)),
                }
            }
        data = await self._call(
            "SearchText", "POST", "/places:searchText", json=body, field_mask=SEARCH_FIELDS
        )
        records = parse_place_records(data)
        if self._geo_cache and records:
            # Free refresh of the 30-day coordinates for places we may schedule.
            await self._geo_cache.put_many((r.place_id, r.lat, r.lng) for r in records)
        return records

    async def find_place(self, query: str) -> str | None:
        body = {"textQuery": query, "pageSize": 1, "languageCode": LANGUAGE, "regionCode": REGION}
        data = await self._call(
            "SearchText", "POST", "/places:searchText", json=body, field_mask=FIND_FIELDS
        )
        found = data.get("places") or []
        place_id = found[0].get("id") if found else None
        return place_id if isinstance(place_id, str) and place_id else None

    async def _call(
        self,
        method: str,
        verb: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
        field_mask: str | None = None,
    ) -> dict[str, Any]:
        headers = {"X-Goog-Api-Key": self._api_key}
        if field_mask:
            headers["X-Goog-FieldMask"] = field_mask
        for attempt in range(self._retries + 1):
            last_attempt = attempt == self._retries
            await self._usage.take(method)  # every attempt is a billed call
            try:
                response = await self._http.request(
                    verb, path, json=json, params=params, headers=headers
                )
            except httpx.TransportError as exc:  # timeouts, refused connections, DNS
                logger.warning(
                    "places call failed",
                    extra={"method": method, "error": type(exc).__name__, "attempt": attempt},
                )
                if last_attempt:
                    raise PlacesUnavailableError("Google Places didn't answer.") from exc
                await self._sleep(self._wait(attempt))
                continue
            if response.is_success:
                result: dict[str, Any] = response.json()
                return result
            status = google_status(response)
            logger.warning(
                "places call refused",
                extra={
                    "method": method,
                    "http_status": response.status_code,
                    "google_status": status,
                    "attempt": attempt,
                },
            )
            if response.status_code == 429 or status == "RESOURCE_EXHAUSTED":
                raise PlacesLimitReachedError(
                    "Google's daily place-search quota is used up. It resets at 1:30 pm India time."
                )
            if method == "GetPlace" and response.status_code in (400, 404):
                raise PlaceNotFoundError("That place can't be found any more. Search again.")
            if response.status_code >= 500 and not last_attempt:
                await self._sleep(self._wait(attempt))
                continue
            raise PlacesUnavailableError("Google Places refused the request.")
        raise AssertionError("unreachable: the loop returns or raises")  # pragma: no cover

    def _wait(self, attempt: int) -> float:
        # random() here only spreads retries out; it isn't security-sensitive.
        jitter = 0.5 + random.random()  # noqa: S311
        return float(self._backoff_s * 2**attempt * jitter)


def google_status(response: httpx.Response) -> str | None:
    """Google's error code ("RESOURCE_EXHAUSTED", "INVALID_ARGUMENT"...), if the body has one."""
    try:
        body = response.json()
    except ValueError:
        return None
    error = body.get("error") if isinstance(body, dict) else None
    status = error.get("status") if isinstance(error, dict) else None
    return status if isinstance(status, str) else None


def parse_suggestions(data: dict[str, Any]) -> list[PlaceSuggestion]:
    suggestions: list[PlaceSuggestion] = []
    for item in data.get("suggestions", []):
        prediction = item.get("placePrediction")
        if not prediction:
            continue  # a query prediction ("pizza near…"); we only ask for places
        structured = prediction.get("structuredFormat", {})
        main = structured.get("mainText", {}).get("text") or prediction["text"]["text"]
        secondary = structured.get("secondaryText", {}).get("text")
        suggestions.append(
            PlaceSuggestion(
                place_id=prediction["placeId"], main_text=main, secondary_text=secondary
            )
        )
    return suggestions


def _component(data: dict[str, Any], kind: str) -> dict[str, Any] | None:
    for component in data.get("addressComponents", []):
        if kind in component.get("types", []):
            result: dict[str, Any] = component
            return result
    return None


def parse_place_ref(data: dict[str, Any], name: str) -> PlaceRef:
    country = _component(data, "country")
    if country is None:
        raise PlaceNotFoundError("That place isn't in a country we can plan for.")
    country_code = str(country["shortText"]).upper()
    state = _component(data, "administrative_area_level_1")
    state_name = str(state["longText"]) if state else None
    return PlaceRef(
        place_id=data["id"],
        name=name,
        # "Manali, Himachal Pradesh", but not "Himachal Pradesh, Himachal Pradesh".
        region=state_name if state_name != name else None,
        country_code=country_code,
        tags=place_tags(name, state_name, country_code),
    )


CLOSED_STATUSES = frozenset({"CLOSED_PERMANENTLY", "CLOSED_TEMPORARILY"})


def parse_place_records(data: dict[str, Any]) -> list[PlaceRecord]:
    records: list[PlaceRecord] = []
    for place in data.get("places", []):
        location = place.get("location")
        if not location or place.get("businessStatus") in CLOSED_STATUSES:
            continue
        hours = place.get("regularOpeningHours")
        records.append(
            PlaceRecord(
                place_id=place["id"],
                # NFKC turns decorative "maths bold" letters some listings use into plain ones.
                name=unicodedata.normalize(
                    "NFKC", place.get("displayName", {}).get("text") or place["id"]
                ),
                lat=location["latitude"],
                lng=location["longitude"],
                types=place.get("types", []),
                primary_type=place.get("primaryType"),
                rating=place.get("rating"),
                rating_count=place.get("userRatingCount"),
                price_level=place.get("priceLevel"),
                opening_periods=(
                    [OpeningPeriod.model_validate(p) for p in hours.get("periods", [])]
                    if hours is not None
                    else None
                ),
                address=place.get("shortFormattedAddress"),
            )
        )
    return records
