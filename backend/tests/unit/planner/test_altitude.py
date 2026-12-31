from app.schemas.pipeline import Strategy
from app.services.critics.altitude import (
    apply_altitude_rule,
    elevation_m,
    high_bases,
    sleeps_high,
)


def _strategy(*bases: str, day_bases: tuple[int, ...] = (1, 1, 1)) -> Strategy:
    return Strategy.model_validate(
        {
            "bases": [{"area": area, "why": "x"} for area in bases],
            "days": [
                {"day_number": i, "theme": "t", "base": base}
                for i, base in enumerate(day_bases, start=1)
            ],
            "queries": [{"text": f"q{i}", "purpose": "activity"} for i in range(4)],
        }
    )


def test_elevation_lookup_by_name_alias_and_contained_name() -> None:
    assert elevation_m("Leh") == 3500
    assert elevation_m("kaza") == 3800
    assert elevation_m("Old Manali") == 2100
    assert elevation_m("Central Leh market") == 3500
    assert elevation_m("Somewhere Unknown") is None


def test_unknown_place_tagged_high_altitude_counts_as_high() -> None:
    assert sleeps_high("Upper camp", "Mystery Valley", ("high_altitude",))
    assert not sleeps_high("Upper camp", "Mystery Valley", ("mountain",))
    assert not sleeps_high("Old Manali", "Manali", ("high_altitude",))  # known: 2,100 m


def test_first_day_at_a_high_base_becomes_a_rest_day() -> None:
    strategy = _strategy("Leh", day_bases=(1, 1, 1))
    result = apply_altitude_rule(strategy, "Leh", ("high_altitude",))
    assert [d.rest_day for d in result.days] == [True, False, False]


def test_each_high_base_gets_its_own_first_rest_day() -> None:
    strategy = _strategy("Manali", "Kaza", day_bases=(1, 1, 2, 2))
    assert high_bases(strategy, "Spiti Valley", ()) == {2}
    result = apply_altitude_rule(strategy, "Spiti Valley", ())
    assert [d.rest_day for d in result.days] == [False, False, True, False]


def test_low_trips_are_unchanged() -> None:
    strategy = _strategy("Old Manali")
    assert apply_altitude_rule(strategy, "Manali", ("mountain",)) is strategy
