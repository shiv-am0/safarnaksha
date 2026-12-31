"""A cautious altitude rule (D-028, D-031): general guidance, never medical advice.

Published guidance (Wilderness Medical Society, as summarised by the CDC Yellow Book and
AAFP): avoid going up to sleep at 2,750 m or higher in a single day, raise sleeping altitude
by no more than 500 m a night above 3,000 m, and take a rest day for every 1,000 m gained.
Our plans have at most two stay bases in one region, so the rule becomes: the first day at
any base where you sleep at 2,750 m or higher is a rest (acclimatisation) day.

Elevations come from a small curated table (data/elevations.json). A place we don't know
but that is tagged "high_altitude" counts as high, to stay on the safe side.
"""

import json
from functools import cache
from pathlib import Path

from app.schemas.pipeline import Strategy
from app.services.places.known import normalise

HIGH_SLEEP_M = 2_750
DATA_FILE = Path(__file__).parent / "data" / "elevations.json"


@cache
def _elevations() -> dict[str, int]:
    raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))["elevations_m"]
    return {normalise(name): int(metres) for name, metres in raw.items()}


def elevation_m(name: str) -> int | None:
    """Exact match first, then the first known place named inside ("Kaza town" → Kaza)."""
    key = normalise(name)
    table = _elevations()
    if key in table:
        return table[key]
    for known, metres in sorted(table.items(), key=lambda item: -len(item[0])):
        if f" {known} " in f" {key} ":
            return metres
    return None


def sleeps_high(area: str, destination: str, destination_tags: tuple[str, ...]) -> bool:
    """Whether nights at this base are at or above HIGH_SLEEP_M (unknown + tagged = high)."""
    for name in (area, destination):
        metres = elevation_m(name)
        if metres is not None:
            return metres >= HIGH_SLEEP_M
    return "high_altitude" in destination_tags


def high_bases(strategy: Strategy, destination: str, tags: tuple[str, ...]) -> set[int]:
    return {
        number
        for number, base in enumerate(strategy.bases, start=1)
        if sleeps_high(base.area, destination, tags)
    }


def acclimatisation_days(strategy: Strategy, high: set[int]) -> set[int]:
    """The first day at each high base."""
    first_day: dict[int, int] = {}
    for day in strategy.days:
        first_day.setdefault(day.base, day.day_number)
    return {day for base, day in first_day.items() if base in high}


def apply_altitude_rule(strategy: Strategy, destination: str, tags: tuple[str, ...]) -> Strategy:
    """Make the first day at every high base a rest day (before scheduling)."""
    rest = acclimatisation_days(strategy, high_bases(strategy, destination, tags))
    if not rest:
        return strategy
    days = [
        day.model_copy(update={"rest_day": True}) if day.day_number in rest else day
        for day in strategy.days
    ]
    return strategy.model_copy(update={"days": days})
