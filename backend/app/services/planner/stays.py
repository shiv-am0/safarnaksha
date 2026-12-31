"""Pick a place to stay for each base (no LLM; PRD §6 P4 "stays chosen by area fit +
comfort level + price band").

Score = rating + popularity bonus - distance from the base area - mismatch between the
place's price level and the traveller's comfort level. Deterministic: ties go to the
smaller place_id.
"""

import math

from app.schemas.places import PlaceRecord
from app.schemas.trip_input import ComfortLevel
from app.services.planner.context import Candidate
from app.services.solver.matrix import haversine_km
from app.services.solver.models import GeoPoint

MAX_STAY_DISTANCE_KM = 15.0
DEFAULT_RATING = 3.8  # for places without ratings yet

PRICE_LEVELS = {
    "PRICE_LEVEL_FREE": 0,
    "PRICE_LEVEL_INEXPENSIVE": 1,
    "PRICE_LEVEL_MODERATE": 2,
    "PRICE_LEVEL_EXPENSIVE": 3,
    "PRICE_LEVEL_VERY_EXPENSIVE": 4,
}
COMFORT_PRICE_LEVEL: dict[ComfortLevel, int] = {"budget": 1, "mid": 2, "premium": 3, "luxury": 4}


def stay_score(record: PlaceRecord, center: GeoPoint, comfort: ComfortLevel) -> float:
    rating = record.rating if record.rating is not None else DEFAULT_RATING
    popularity = 0.2 * math.log10((record.rating_count or 0) + 1)
    distance = haversine_km(center.lat, center.lng, record.lat, record.lng)
    level = PRICE_LEVELS.get(record.price_level or "")
    price_gap = 0 if level is None else abs(level - COMFORT_PRICE_LEVEL[comfort])
    return rating + popularity - 0.05 * distance - 0.5 * price_gap


def pick_stay(
    candidates: list[Candidate], center: GeoPoint, comfort: ComfortLevel
) -> PlaceRecord | None:
    nearby = [
        c.record
        for c in candidates
        if c.purpose == "stay"
        and haversine_km(center.lat, center.lng, c.record.lat, c.record.lng) <= MAX_STAY_DISTANCE_KM
    ]
    if not nearby:
        return None
    return min(nearby, key=lambda r: (-stay_score(r, center, comfort), r.place_id))
