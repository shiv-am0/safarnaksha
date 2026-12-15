import pytest

from app.services.solver.matrix import build_matrices, haversine_km, terrain, travel_minutes
from app.services.solver.models import GeoPoint, TravelModel

MODEL = TravelModel()
MALL_ROAD = GeoPoint(lat=32.2432, lng=77.1892, tags=("mountain",))  # Manali
HADIMBA = GeoPoint(lat=32.2484, lng=77.1806, tags=("mountain",))
CONNAUGHT = GeoPoint(lat=28.6315, lng=77.2167, tags=("city",))
INDIA_GATE = GeoPoint(lat=28.6129, lng=77.2295, tags=("city",))


def test_haversine_matches_known_distance() -> None:
    # Delhi to Mumbai is about 1,150 km in a straight line.
    assert haversine_km(28.6139, 77.2090, 19.0760, 72.8777) == pytest.approx(1150, rel=0.02)
    assert haversine_km(10, 10, 10, 10) == 0


def test_terrain_prefers_the_slower_road() -> None:
    assert terrain(MALL_ROAD, CONNAUGHT) == "mountain"
    assert terrain(CONNAUGHT, INDIA_GATE) == "city"
    assert terrain(GeoPoint(lat=0, lng=0), GeoPoint(lat=0, lng=1)) == "default"


def test_travel_minutes_by_terrain() -> None:
    # ~1 km apart in Manali: 1 km * 1.35 / 22 km/h = ~4 min, + 5 buffer.
    assert 7 <= travel_minutes(MALL_ROAD, HADIMBA, MODEL) <= 12
    # ~2.4 km in central Delhi traffic.
    assert 12 <= travel_minutes(CONNAUGHT, INDIA_GATE, MODEL) <= 20


def test_same_spot_is_a_short_walk_and_same_point_is_free() -> None:
    nearby = GeoPoint(lat=MALL_ROAD.lat + 0.0005, lng=MALL_ROAD.lng)  # ~55 m
    assert travel_minutes(MALL_ROAD, nearby, MODEL) == MODEL.same_spot_minutes
    assert travel_minutes(MALL_ROAD, MALL_ROAD, MODEL) == 0


def test_matrices_are_square_and_symmetric() -> None:
    minutes, kms = build_matrices([MALL_ROAD, HADIMBA, CONNAUGHT], MODEL)
    assert len(minutes) == 3 and all(len(row) == 3 for row in minutes)
    assert minutes[0][1] == minutes[1][0]
    assert kms[0][0] == 0
    assert kms[0][2] > 400  # Manali to Delhi


def test_cost_high_defaults_to_low() -> None:
    from app.services.solver.models import CostRange

    assert CostRange(low=300).high == 300
    assert CostRange(low=100, high=250).high == 250
