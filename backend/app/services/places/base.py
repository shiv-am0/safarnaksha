"""Places provider interface (CLAUDE.md rule 8).

Code that needs place data depends on this Protocol, not on a vendor: the fake (D-020) and
a real provider (Phase 4b) are interchangeable. A Protocol is Python's way to say "any
object with these methods will do", checked by mypy without inheritance.
"""

from typing import Literal, Protocol

from app.schemas.trip_input import PlaceRef

# "destination": places to travel to. "city": places to start from.
PlaceKind = Literal["destination", "city"]


class PlacesProvider(Protocol):
    async def autocomplete(self, query: str, kind: PlaceKind, limit: int) -> list[PlaceRef]:
        """Best matches for what the traveller has typed so far, most relevant first."""
        ...
