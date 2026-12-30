"""Our curated list of well-known places (data/known_places.json): our own names, aliases
and tags, not Google data (D-020, D-027).

Two uses: tags for real places (tags.py), and the whole data set of the fake provider.
"""

import json
import unicodedata
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from app.schemas.trip_input import PlaceRef

DATA_FILE = Path(__file__).parent / "data" / "known_places.json"


def normalise(text: str) -> str:
    """Lowercase and strip accents, so "male" finds "Malé" and "ILE" finds "Île"."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char)).strip()


@dataclass(frozen=True)
class KnownPlace:
    ref: PlaceRef
    kinds: frozenset[str]
    names: tuple[str, ...]  # normalised name first, then aliases


def load_known_places(path: Path = DATA_FILE) -> list[KnownPlace]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    places: list[KnownPlace] = []
    for item in raw["places"]:
        ref = PlaceRef(
            place_id=item["place_id"],
            name=item["name"],
            region=item["region"],
            country_code=item["country_code"],
            tags=item["tags"],
        )
        names = tuple(normalise(text) for text in [item["name"], *item["aliases"]])
        places.append(KnownPlace(ref=ref, kinds=frozenset(item["kinds"]), names=names))
    return places


@cache
def known_tags_by_name() -> dict[tuple[str, str], tuple[str, ...]]:
    """(normalised name or alias, country code) → our tags. Loaded once per process."""
    index: dict[tuple[str, str], tuple[str, ...]] = {}
    for place in load_known_places():
        for name in place.names:
            index.setdefault((name, place.ref.country_code), tuple(place.ref.tags))
    return index
