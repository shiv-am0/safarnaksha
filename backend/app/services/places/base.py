"""Places provider interface (CLAUDE.md rule 8).

Code that needs place data depends on this Protocol, not on a vendor: the fake (D-020) and
Google (D-003) are interchangeable. A Protocol is Python's way to say "any object with these
methods will do", checked by mypy without inheritance.
"""

from typing import Literal, Protocol

from app.schemas.places import PlaceRecord, PlaceSuggestion
from app.schemas.trip_input import PlaceRef
from app.services.solver.models import GeoPoint

# "destination": places to travel to. "city": places to start from.
PlaceKind = Literal["destination", "city"]

# Google returns at most 5 suggestions per request; the fake matches it.
MAX_SUGGESTIONS = 5
# Google returns at most 20 places per text-search page.
MAX_SEARCH_RESULTS = 20


class PlacesProvider(Protocol):
    # Shown next to the provider's content ("Google Maps"); None for our own data.
    attribution: str | None

    async def autocomplete(
        self, query: str, kind: PlaceKind, session: str | None
    ) -> list[PlaceSuggestion]:
        """Best matches for what the traveller has typed so far, most relevant first."""
        ...

    async def resolve(self, place_id: str, name: str, session: str | None) -> PlaceRef:
        """The picked suggestion as a PlaceRef (country, region, tags). Ends the session."""
        ...

    async def locate(self, place_id: str) -> GeoPoint:
        """Where a place is (from the 30-day geo cache when possible)."""
        ...

    async def find_place(self, query: str) -> str | None:
        """The ID of the best match for a place name ("Spiti Valley, Himachal Pradesh"), or
        None if nothing matches. IDs only: the cheapest search."""
        ...

    async def search_text(
        self, query: str, near: GeoPoint | None, radius_m: int, limit: int
    ) -> list[PlaceRecord]:
        """Places matching a text query, preferring those within `radius_m` of `near`.
        Permanently or temporarily closed places are left out."""
        ...
