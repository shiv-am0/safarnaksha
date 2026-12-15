"""Travel time between places from straight-line distance (D-023: no routing API yet).

minutes = distance_km * detour_factor / speed(terrain) + buffer, or a short walk when two
places are next to each other. Speeds depend on terrain tags. All numbers are in
TravelModel so they can be tuned from tester feedback.
"""

import math
from collections.abc import Sequence
from typing import Literal, Protocol

from app.services.solver.models import TravelModel

EARTH_RADIUS_KM = 6371.0088
MOUNTAIN_TAGS = frozenset({"mountain", "hill_station", "high_altitude"})
CITY_TAGS = frozenset({"city"})

Terrain = Literal["mountain", "city", "default"]


class Located(Protocol):
    """Anything with a position and tags (Candidate, GeoPoint)."""

    @property
    def lat(self) -> float: ...
    @property
    def lng(self) -> float: ...
    @property
    def tags(self) -> tuple[str, ...]: ...


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance between two points on Earth, in km."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def terrain(a: Located, b: Located) -> Terrain:
    """The slower terrain wins: mountain beats city beats default."""
    tags = set(a.tags) | set(b.tags)
    if tags & MOUNTAIN_TAGS:
        return "mountain"
    if tags & CITY_TAGS:
        return "city"
    return "default"


def road_km(a: Located, b: Located, model: TravelModel) -> float:
    return haversine_km(a.lat, a.lng, b.lat, b.lng) * model.detour_factor


def travel_minutes(a: Located, b: Located, model: TravelModel) -> int:
    straight = haversine_km(a.lat, a.lng, b.lat, b.lng)
    if straight < model.same_spot_km:
        return model.same_spot_minutes if straight > 0 else 0
    speed = {
        "mountain": model.speed_kmh_mountain,
        "city": model.speed_kmh_city,
        "default": model.speed_kmh_default,
    }[terrain(a, b)]
    return math.ceil(straight * model.detour_factor / speed * 60) + model.buffer_minutes


def build_matrices(
    points: Sequence[Located], model: TravelModel
) -> tuple[list[list[int]], list[list[float]]]:
    """Minutes and road-km between every pair of points (row = from, column = to)."""
    minutes = [[travel_minutes(a, b, model) for b in points] for a in points]
    kms = [[round(road_km(a, b, model), 2) for b in points] for a in points]
    return minutes, kms
