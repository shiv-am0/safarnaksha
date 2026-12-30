"""Our tags for a real place ("mountain", "hill_station", "high_altitude", ...).

Google has no such tags, but the questionnaire (altitude questions) and the solver (slower
mountain roads) need them. Two sources, both our own data:
1. the curated list (known.py), matched by name or alias within the same country;
2. a region rule: places in Himalayan states and countries are "mountain" (Assumption: a
   broad rule; it only means the altitude questions are asked and travel is planned slower).
"""

from app.services.places.known import known_tags_by_name, normalise

MAX_TAGS = 10  # PlaceRef allows at most 10

# (country code, first-level region as Google names it).
MOUNTAIN_REGIONS = frozenset(
    {
        ("IN", "Himachal Pradesh"),
        ("IN", "Uttarakhand"),
        ("IN", "Ladakh"),
        ("IN", "Jammu and Kashmir"),
        ("IN", "Sikkim"),
        ("IN", "Arunachal Pradesh"),
    }
)
HIGH_ALTITUDE_REGIONS = frozenset({("IN", "Ladakh")})
MOUNTAIN_COUNTRIES = frozenset({"NP", "BT"})


def place_tags(name: str, region: str | None, country_code: str) -> list[str]:
    tags = set(known_tags_by_name().get((normalise(name), country_code), ()))
    if (country_code, region) in MOUNTAIN_REGIONS or country_code in MOUNTAIN_COUNTRIES:
        tags.add("mountain")
    if (country_code, region) in HIGH_ALTITUDE_REGIONS:
        tags.add("high_altitude")
    return sorted(tags)[:MAX_TAGS]
