"""P2: find real places for the strategy's search queries (no LLM; PRD §6).

- Each stay base is located first ("Old Manali, Manali"), so its queries search near it.
- Queries run in parallel, at most SEARCH_CONCURRENCY at a time (an asyncio Semaphore is a
  counter that makes extra tasks wait), to stay gentle on the Places quota.
- A place found by several queries is kept once, remembering every query that found it.
- Google's place types decide the purpose when they're clear: lodging is a stay and food
  places are meals, whatever query found them (a café found by a "cafés" activity search is
  still where lunch happens), and anything else is an activity (a park is never lunch).
- Businesses that aren't somewhere to go (taxi services, travel agents, shops…) are dropped.
- Google often lists one place several times ("Van Vihar", "Van Vihar National Park"):
  listings with the same distinctive name words within SAME_NAME_RADIUS_KM, or where one
  name contains the other within DUPLICATE_RADIUS_KM, are merged into the most-rated one.
"""

import asyncio
import logging
import re

from app.schemas.pipeline import QueryPurpose, SearchQuery, Strategy
from app.schemas.places import PlaceRecord
from app.services.places.errors import PlacesUnavailableError
from app.services.places.known import normalise
from app.services.planner.context import Candidate, PipelineDeps, PlannerError, ResolvedDestination
from app.services.solver.matrix import haversine_km
from app.services.solver.models import GeoPoint

logger = logging.getLogger(__name__)

SEARCH_CONCURRENCY = 4
SEARCH_RADIUS_M = 25_000  # around a base: a day trip's reach in the hills
BASE_SEARCH_RADIUS_M = 50_000  # where to look for the base area itself
MAX_CANDIDATES = 150
LODGING_TYPES = frozenset({"lodging", "hotel", "resort_hotel", "hostel", "guest_house"})
FOOD_TYPES = frozenset(
    {"restaurant", "cafe", "coffee_shop", "bakery", "meal_takeaway", "food_court"}
)

# Google types of businesses that are never a place to visit or eat (Table A types).
NOT_A_VISIT_TYPES = frozenset(
    {
        "car_rental",
        "car_dealer",
        "travel_agency",
        "taxi_stand",
        "transportation_service",
        "real_estate_agency",
        "insurance_agency",
        "atm",
        "bank",
        "gas_station",
        "parking",
        "hospital",
        "pharmacy",
        "doctor",
        "school",
        "corporate_office",
    }
)
DUPLICATE_RADIUS_KM = 0.6  # one name contains the other ("Van Vihar" / "Dhungri Van Vihar")
SAME_NAME_RADIUS_KM = 2.0  # the same distinctive name: almost surely the same place
# Words that don't tell two places apart ("Van Vihar Park" and "Van Vihar" are one place).
GENERIC_NAME_WORDS = frozenset(
    {"the", "and", "of", "park", "national", "forest", "point", "temple", "cafe", "restaurant"}
)


def purpose_of(record: PlaceRecord, query: SearchQuery) -> QueryPurpose:
    types = set(record.types)
    if types & LODGING_TYPES:
        return "stay"
    if types & FOOD_TYPES or any(t.endswith("_restaurant") for t in types):
        return "meal"
    return "activity"  # not lodging, not food: something to see or do, whatever the query


async def locate_bases(
    strategy: Strategy, destination: ResolvedDestination, deps: PipelineDeps
) -> list[GeoPoint]:
    """Where each base area is; the destination itself when the search finds nothing."""

    async def locate(area: str) -> GeoPoint:
        found = await deps.places.search_text(
            f"{area}, {destination.name}", destination.location, BASE_SEARCH_RADIUS_M, 1
        )
        return GeoPoint(lat=found[0].lat, lng=found[0].lng) if found else destination.location

    return list(await asyncio.gather(*(locate(base.area) for base in strategy.bases)))


async def retrieve_candidates(
    strategy: Strategy,
    destination: ResolvedDestination,
    centers: list[GeoPoint],
    deps: PipelineDeps,
) -> dict[str, Candidate]:
    limit = asyncio.Semaphore(SEARCH_CONCURRENCY)

    async def search(query: SearchQuery) -> list[PlaceRecord]:
        async with limit:
            try:
                return await deps.places.search_text(
                    f"{query.text} in {destination.name}",
                    centers[query.base - 1],
                    SEARCH_RADIUS_M,
                    20,
                )
            except PlacesUnavailableError:
                # One failed search shouldn't sink the plan; a used-up quota still does.
                # The query text is left out of the log: it's derived from the traveller.
                logger.warning(
                    "place search failed", extra={"purpose": query.purpose, "base": query.base}
                )
                return []

    results = await asyncio.gather(*(search(q) for q in strategy.queries))
    candidates: dict[str, Candidate] = {}
    for number, (query, records) in enumerate(zip(strategy.queries, results, strict=True), 1):
        for record in records:
            candidate = candidates.get(record.place_id)
            if candidate is None:
                candidate = Candidate(record=record, purpose=purpose_of(record, query))
                candidates[record.place_id] = candidate
            candidate.queries.add(number)
    found = merge_duplicates(drop_unvisitable(list(candidates.values())), destination.name)
    if not any(c.purpose != "stay" for c in found):
        raise PlannerError(f"We couldn't find places to visit in {destination.name}.")
    kept = sorted(
        found,
        key=lambda c: (-len(c.queries), -(c.record.rating or 0), c.record.place_id),
    )[:MAX_CANDIDATES]
    enrichment = await deps.enrichment([c.record.place_id for c in kept])
    for candidate in kept:
        candidate.enrichment = enrichment.get(candidate.record.place_id, {})
    return {c.record.place_id: c for c in kept}


def _name_core(name: str, destination: str) -> frozenset[str]:
    words = set(re.split(r"[^a-z0-9]+", normalise(name))) - {""}
    return frozenset(words - GENERIC_NAME_WORDS - set(normalise(destination).split()))


def drop_unvisitable(candidates: list[Candidate]) -> list[Candidate]:
    return [
        c
        for c in candidates
        if c.purpose != "activity" or not NOT_A_VISIT_TYPES & set(c.record.types)
    ]


def _same_place(a: Candidate, a_core: frozenset[str], b: Candidate, b_core: frozenset[str]) -> bool:
    if not a_core or not b_core:
        return False
    if a_core == b_core:
        radius = SAME_NAME_RADIUS_KM
    elif a_core <= b_core or b_core <= a_core:
        radius = DUPLICATE_RADIUS_KM
    else:
        return False
    return haversine_km(a.record.lat, a.record.lng, b.record.lat, b.record.lng) <= radius


def merge_duplicates(candidates: list[Candidate], destination: str) -> list[Candidate]:
    """Most-rated listing first; a later one that duplicates a kept one is merged into it."""
    ordered = sorted(candidates, key=lambda c: (-(c.record.rating_count or 0), c.record.place_id))
    kept: list[tuple[Candidate, frozenset[str]]] = []
    for candidate in ordered:
        core = _name_core(candidate.record.name, destination)
        twin = next(
            (
                other
                for other, other_core in kept
                if other.purpose == candidate.purpose
                and _same_place(candidate, core, other, other_core)
            ),
            None,
        )
        if twin is None:
            kept.append((candidate, core))
        else:
            twin.queries |= candidate.queries
    return [candidate for candidate, _ in kept]
