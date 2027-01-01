"""Fake places provider over our curated list (D-020). No network, deterministic.

Used in tests, CI and the Playwright runs (USE_FAKE_PROVIDERS=true).
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.schemas.places import PlaceRecord, PlaceSuggestion
from app.schemas.trip_input import PlaceRef
from app.services.places.base import MAX_SEARCH_RESULTS, MAX_SUGGESTIONS, PlaceKind
from app.services.places.errors import PlaceNotFoundError
from app.services.places.known import KnownPlace, load_known_places, normalise
from app.services.solver.matrix import haversine_km
from app.services.solver.models import GeoPoint

POIS_FILE = Path(__file__).parent / "data" / "fake_pois.json"
# Words that say nothing about which place is meant.
STOPWORDS = frozenset({"a", "an", "the", "in", "near", "for", "with", "and", "of", "to", "best"})


@dataclass(frozen=True)
class FakePoi:
    record: PlaceRecord
    words: frozenset[str]  # keywords, name words and types, normalised


@dataclass(frozen=True)
class FakePois:
    destinations: dict[str, GeoPoint]
    places: list[FakePoi]


def _words(text: str) -> set[str]:
    return {word for word in re.split(r"[^a-z0-9]+", normalise(text)) if word} - STOPWORDS


def load_fake_pois(path: Path = POIS_FILE) -> FakePois:
    raw = json.loads(path.read_text(encoding="utf-8"))
    places = []
    for item in raw["places"]:
        keywords = item.pop("keywords")
        record = PlaceRecord.model_validate(item)
        words = _words(" ".join([record.name, *keywords, *record.types]).replace("_", " "))
        places.append(FakePoi(record=record, words=frozenset(words)))
    destinations = {pid: GeoPoint(**point) for pid, point in raw["destinations"].items()}
    return FakePois(destinations=destinations, places=places)


def match_rank(place: KnownPlace, query: str) -> int | None:
    """Lower is better: 0 name starts with the query, 1 an alias does, 2 a word in a name
    does. None = no match."""
    name, *aliases = place.names
    if name.startswith(query):
        return 0
    if any(alias.startswith(query) for alias in aliases):
        return 1
    if any(word.startswith(query) for text in place.names for word in text.split()[1:]):
        return 2
    return None


def _suggestion(place: PlaceRef) -> PlaceSuggestion:
    return PlaceSuggestion(
        place_id=place.place_id,
        main_text=place.name,
        secondary_text=", ".join(part for part in (place.region, place.country_code) if part),
    )


class FakePlacesProvider:
    attribution: str | None = None  # our own data: nothing to attribute

    def __init__(
        self, places: list[KnownPlace] | None = None, pois: FakePois | None = None
    ) -> None:
        self._places = places if places is not None else load_known_places()
        self._by_id = {place.ref.place_id: place.ref for place in self._places}
        self._pois = pois or load_fake_pois()

    async def autocomplete(
        self, query: str, kind: PlaceKind, session: str | None
    ) -> list[PlaceSuggestion]:
        needle = normalise(query)
        if not needle:
            return []
        ranked = [
            (rank, place.ref.name, place.ref)
            for place in self._places
            if kind in place.kinds and (rank := match_rank(place, needle)) is not None
        ]
        ranked.sort(key=lambda item: (item[0], item[1]))
        return [_suggestion(ref) for _, _, ref in ranked[:MAX_SUGGESTIONS]]

    async def resolve(self, place_id: str, name: str, session: str | None) -> PlaceRef:
        place = self._by_id.get(place_id)
        if place is None:
            raise PlaceNotFoundError(f"No place with ID {place_id!r}.")
        return place

    async def locate(self, place_id: str) -> GeoPoint:
        if place_id in self._pois.destinations:
            return self._pois.destinations[place_id]
        for poi in self._pois.places:
            if poi.record.place_id == place_id:
                return GeoPoint(lat=poi.record.lat, lng=poi.record.lng)
        raise PlaceNotFoundError(f"No location for {place_id!r} in the fake data.")

    async def find_place(self, query: str) -> str | None:
        """A known destination whose name or alias is the part before the first comma."""
        needle = normalise(query.split(",")[0])
        for place in self._places:
            if "destination" in place.kinds and needle in place.names:
                return place.ref.place_id
        return None

    async def search_text(
        self, query: str, near: GeoPoint | None, radius_m: int, limit: int
    ) -> list[PlaceRecord]:
        """Places sharing the most words with the query, best rated first among equals.
        "… in <place>" only says where to look (as with Google), so those words don't count.
        A bias point keeps only places within the radius (Google merely prefers them)."""
        what, _, _where = query.partition(" in ")
        wanted = _words(what)
        ranked: list[tuple[int, float, PlaceRecord]] = []
        for poi in self._pois.places:
            record = poi.record
            if near and haversine_km(near.lat, near.lng, record.lat, record.lng) * 1000 > radius_m:
                continue
            matches = len(wanted & poi.words)
            if matches:
                ranked.append((matches, record.rating or 0.0, record))
        ranked.sort(key=lambda item: (-item[0], -item[1], item[2].place_id))
        return [record for _, _, record in ranked[: min(limit, MAX_SEARCH_RESULTS)]]
