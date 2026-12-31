"""Place search for the questionnaire: suggestions while typing, then the picked place.

Two steps, because Google bills place search as a "session": the suggestions while the
traveller types are cheap, and the session ends with one look-up of the place they picked
(country and region). The browser sends the same session token on every call of a session.
"""

from typing import Annotated

from pydantic import Field, StringConstraints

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


class OpeningPoint(StrictModel):
    """A moment in the week, as Google gives it: day 0 = Sunday … 6 = Saturday."""

    day: Annotated[int, Field(ge=0, le=6)]
    hour: Annotated[int, Field(ge=0, le=23)]
    minute: Annotated[int, Field(ge=0, le=59)]


class OpeningPeriod(StrictModel):
    open: OpeningPoint
    close: OpeningPoint | None = None  # None: open 24 hours (Google's convention)


class PlaceRecord(StrictModel):
    """A place found by text search, used during one generation and never stored (D-027),
    except its place ID (forever) and coordinates (geo cache, 30 days)."""

    place_id: PlaceId
    name: str
    lat: Annotated[float, Field(ge=-90, le=90)]
    lng: Annotated[float, Field(ge=-180, le=180)]
    types: list[str] = Field(default_factory=list)
    primary_type: str | None = None
    rating: Annotated[float, Field(ge=0, le=5)] | None = None
    rating_count: Annotated[int, Field(ge=0)] | None = None
    price_level: str | None = None  # Google's PRICE_LEVEL_* value
    # None: hours unknown. []: never open. Otherwise the weekly opening periods.
    opening_periods: list[OpeningPeriod] | None = None
    address: str | None = None
