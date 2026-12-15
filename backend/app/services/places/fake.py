"""Fake places provider over a curated JSON list (D-020). No network, deterministic."""

import json
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from app.schemas.trip_input import PlaceRef
from app.services.places.base import PlaceKind

DATA_FILE = Path(__file__).parent / "fake_data" / "places.json"


def normalise(text: str) -> str:
    """Lowercase and strip accents, so "male" finds "Malé" and "ILE" finds "Île"."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char)).strip()


@dataclass(frozen=True)
class FakePlace:
    ref: PlaceRef
    kinds: frozenset[str]
    names: tuple[str, ...]  # normalised name first, then aliases


def match_rank(place: FakePlace, query: str) -> int | None:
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


def load_places(path: Path = DATA_FILE) -> list[FakePlace]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    places: list[FakePlace] = []
    for item in raw["places"]:
        ref = PlaceRef(
            place_id=item["place_id"],
            name=item["name"],
            region=item["region"],
            country_code=item["country_code"],
            tags=item["tags"],
        )
        names = tuple(normalise(text) for text in [item["name"], *item["aliases"]])
        places.append(FakePlace(ref=ref, kinds=frozenset(item["kinds"]), names=names))
    return places


class FakePlacesProvider:
    def __init__(self, places: list[FakePlace] | None = None) -> None:
        self._places = places if places is not None else load_places()

    async def autocomplete(self, query: str, kind: PlaceKind, limit: int) -> list[PlaceRef]:
        needle = normalise(query)
        if not needle:
            return []
        ranked = [
            (rank, place.ref.name, place.ref)
            for place in self._places
            if kind in place.kinds and (rank := match_rank(place, needle)) is not None
        ]
        ranked.sort(key=lambda item: (item[0], item[1]))
        return [ref for _, _, ref in ranked[:limit]]
