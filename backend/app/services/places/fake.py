"""Fake places provider over our curated list (D-020). No network, deterministic.

Used in tests, CI and the Playwright runs (USE_FAKE_PROVIDERS=true).
"""

from app.schemas.places import PlaceSuggestion
from app.schemas.trip_input import PlaceRef
from app.services.places.base import MAX_SUGGESTIONS, PlaceKind
from app.services.places.errors import PlaceNotFoundError
from app.services.places.known import KnownPlace, load_known_places, normalise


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

    def __init__(self, places: list[KnownPlace] | None = None) -> None:
        self._places = places if places is not None else load_known_places()
        self._by_id = {place.ref.place_id: place.ref for place in self._places}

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
