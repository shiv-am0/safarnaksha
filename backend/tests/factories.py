"""Test data builders: a complete, valid set of answers that tests tweak.

Usage: raw_answers_dict(travellers={"adults": 2, "children": 0, "child_ages": []})
Overrides replace whole answers; pass None to remove one.
"""

from copy import deepcopy
from datetime import date, timedelta
from typing import Any

from app.schemas.trip_input import RawAnswers

# Fixed "today" for tests that check dates against the calendar.
TODAY = date(2026, 12, 15)

MANALI = {
    "place_id": "fake:manali",
    "name": "Manali",
    "region": "Himachal Pradesh",
    "country_code": "IN",
    "tags": ["mountain", "hill_station"],
}
DELHI = {
    "place_id": "fake:delhi",
    "name": "Delhi",
    "region": "Delhi",
    "country_code": "IN",
    "tags": ["city"],
}
BANGKOK = {
    "place_id": "fake:bangkok",
    "name": "Bangkok",
    "region": "Bangkok",
    "country_code": "TH",
    "tags": ["city"],
}

# BUILD_PLAN's sample trip: 5 days in Himachal, 2 adults + 1 child (7), ₹90,000.
FAMILY_TRIP_ANSWERS: dict[str, Any] = {
    "destination": {"kind": "place", "place": MANALI},
    "starting_city": DELHI,
    "dates": {
        "kind": "exact",
        "start": (TODAY + timedelta(days=60)).isoformat(),
        "end": (TODAY + timedelta(days=64)).isoformat(),
    },
    "travellers": {"adults": 2, "children": 1, "child_ages": [7], "seniors": 0},
    "group_type": "family",
    "aim": {"value": "recharge"},
    "mood": ["calm", "playful"],
    "trip_type": ["nature", "road_trip"],
    "budget": {"amount": 90000, "currency": "INR"},
    "pace": "packed",
    "activities": ["cafes", "scenic_drives", "wildlife"],
}


def raw_answers_dict(mode: str = "quick", **overrides: Any) -> dict[str, Any]:
    answers = deepcopy(FAMILY_TRIP_ANSWERS)
    for key, value in overrides.items():
        if value is None:
            answers.pop(key, None)
        else:
            answers[key] = value
    return {"schema_version": 1, "mode": mode, "answers": answers, "skipped": [], "surprise_me": []}


def raw_answers(mode: str = "quick", **overrides: Any) -> RawAnswers:
    return RawAnswers.model_validate(raw_answers_dict(mode, **overrides))
