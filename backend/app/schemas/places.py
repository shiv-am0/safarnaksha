"""Place search for the questionnaire: suggestions while typing, then the picked place.

Two steps, because Google bills place search as a "session": the suggestions while the
traveller types are cheap, and the session ends with one look-up of the place they picked
(country and region). The browser sends the same session token on every call of a session.
"""

from typing import Annotated

from pydantic import StringConstraints

from app.schemas.common import StrictModel

# Created by the browser (a UUID) for one search; groups the calls for billing.
SessionToken = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{8,64}$")]
PlaceId = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class PlaceSuggestion(StrictModel):
    place_id: PlaceId
    main_text: str  # "Manali"
    secondary_text: str | None = None  # "Himachal Pradesh, India"


class AutocompleteResult(StrictModel):
    suggestions: list[PlaceSuggestion]
    # Who the suggestions come from, shown next to them ("Google Maps"); None for our own data.
    attribution: str | None


class ResolveRequest(StrictModel):
    place_id: PlaceId
    # The suggestion's main text, kept as the place's name (Google's own name field costs a
    # pricier look-up; D-027).
    name: Annotated[str, StringConstraints(min_length=1, max_length=120)]
    session: SessionToken | None = None
