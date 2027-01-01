"""Trip briefs the planner is recorded and tested with (fake places, recorded LLM replies)."""

from app.schemas.trip_brief import TripBrief
from app.services.places.known import load_known_places
from app.services.trip_brief import derive_trip_brief
from tests.factories import raw_answers


def _known(place_id: str) -> dict[str, object]:
    place = next(p.ref for p in load_known_places() if p.ref.place_id == place_id)
    return place.model_dump()


def manali_family_brief() -> TripBrief:
    """BUILD_PLAN's sample: 5 days in Manali, 2 adults + a 7-year-old, ₹90,000."""
    return derive_trip_brief(raw_answers())


def shortlist_brief() -> TripBrief:
    """The same family choosing between Manali, Shimla and Kasol."""
    places = [_known("fake:manali"), _known("fake:shimla"), _known("fake:kasol")]
    return derive_trip_brief(raw_answers(destination={"kind": "shortlist", "places": places}))


def suggest_brief() -> TripBrief:
    """The same family asking us to suggest a destination ("suggest for me")."""
    return derive_trip_brief(raw_answers(destination={"kind": "suggest"}))
