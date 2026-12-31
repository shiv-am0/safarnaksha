"""P0, P2 and P3 with fake places and programmed fake models (no network)."""

import json
import re

import pytest
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo

from app.schemas.pipeline import SearchQuery, Strategy
from app.services.planner.context import Candidate, PlannerError
from app.services.planner.destination import resolve_destination
from app.services.planner.retrieve import locate_bases, retrieve_candidates
from app.services.planner.scoring import BATCH_SIZE, score_candidates
from app.services.trip_brief import derive_trip_brief
from tests.factories import raw_answers
from tests.fixtures.pipeline_scenarios import manali_family_brief, shortlist_brief
from tests.planner_helpers import make_deps, never_called, user_prompt


@pytest.fixture
def strategy() -> Strategy:
    return Strategy.model_validate(
        {
            "bases": [{"area": "Old Manali", "why": "quiet"}],
            "days": [{"day_number": 1, "theme": "Arrive"}],
            "queries": [
                {"text": "waterfall hike", "purpose": "activity"},
                {"text": "temple heritage", "purpose": "activity"},
                {"text": "family vegetarian restaurant", "purpose": "meal"},
                {"text": "family hotel", "purpose": "stay"},
            ],
        }
    )


# --- P0 --------------------------------------------------------------------------------


async def test_single_place_is_located_without_any_llm_call() -> None:
    deps, recorder = make_deps(never_called, never_called)
    destination = await resolve_destination(manali_family_brief(), deps)
    assert destination.name == "Manali"
    assert destination.location.lat == pytest.approx(32.2432)
    assert recorder.calls == []


async def test_shortlist_pick_uses_the_models_choice() -> None:
    def pick(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        assert "d3: <data" in user_prompt(messages)  # options are refs + data blocks
        return ModelResponse(
            parts=[
                ToolCallPart(info.output_tools[0].name, {"choice": "d3", "reason": "Fewer crowds."})
            ]
        )

    deps, _ = make_deps(never_called, pick)
    destination = await resolve_destination(shortlist_brief(), deps)
    assert destination.place_id == "fake:kasol"
    assert destination.chosen_reason == "Fewer crowds."


async def test_shortlist_pick_with_an_unknown_ref_falls_back_to_the_first_option() -> None:
    def pick(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        return ModelResponse(
            parts=[ToolCallPart(info.output_tools[0].name, {"choice": "d9", "reason": "?"})]
        )

    deps, _ = make_deps(never_called, pick)
    destination = await resolve_destination(shortlist_brief(), deps)
    assert destination.place_id == "fake:manali"
    assert destination.chosen_reason is None


async def test_suggest_for_me_needs_a_choice_first() -> None:
    deps, _ = make_deps(never_called, never_called)
    brief = derive_trip_brief(raw_answers(destination={"kind": "suggest"}))
    with pytest.raises(PlannerError):
        await resolve_destination(brief, deps)


# --- P2 --------------------------------------------------------------------------------


async def test_retrieve_merges_duplicates_and_classifies_lodging(strategy: Strategy) -> None:
    deps, _ = make_deps(never_called, never_called)
    destination = await resolve_destination(manali_family_brief(), deps)
    centers = await locate_bases(strategy, destination, deps)
    candidates = await retrieve_candidates(strategy, destination, centers, deps)

    assert "fake:poi:jogini" in candidates
    assert candidates["fake:poi:jogini"].purpose == "activity"
    assert candidates["fake:poi:johnson_lodge"].purpose == "stay"
    assert all(c.queries for c in candidates.values())
    assert len(candidates) == len({c.record.place_id for c in candidates.values()})


async def test_retrieve_fails_clearly_when_nothing_is_found(strategy: Strategy) -> None:
    deps, _ = make_deps(never_called, never_called)
    destination = await resolve_destination(manali_family_brief(), deps)
    nothing = strategy.model_copy(
        update={"queries": [SearchQuery(text="scuba diving", purpose="activity")]}
    )
    with pytest.raises(PlannerError):
        await retrieve_candidates(nothing, destination, [destination.location], deps)


# --- P3 --------------------------------------------------------------------------------


def scorer(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    """Scores every ref it was given, excludes c2, and adds a ref that doesn't exist."""
    refs = re.findall(r'"ref": "(c\d+)"', user_prompt(messages))
    scores = [
        {
            "ref": ref,
            "preference_score": 0.8,
            "visit_minutes": 90,
            "intensity": 2,
            "cost_low": 100,
            "cost_high": 50,  # below low: corrected to low
            "exclude": ref == "c2",
            "match_reasons": ["mood:calm"],
        }
        for ref in refs
    ] + [
        {
            "ref": "c999",
            "preference_score": 1,
            "visit_minutes": 30,
            "intensity": 1,
            "cost_low": 0,
            "cost_high": 0,
        }
    ]
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, {"scores": scores})])


async def test_scoring_maps_refs_drops_excluded_and_ignores_unknown_refs(
    strategy: Strategy,
) -> None:
    deps, recorder = make_deps(never_called, scorer)
    brief = manali_family_brief()
    destination = await resolve_destination(brief, deps)
    candidates = await retrieve_candidates(
        strategy, destination, await locate_bases(strategy, destination, deps), deps
    )
    to_score = [c for c in candidates.values() if c.purpose != "stay"]

    scored = await score_candidates(brief, destination, strategy, candidates, deps)

    excluded = to_score[1].record.place_id  # ref c2
    assert excluded not in scored
    kept = scored[to_score[0].record.place_id]
    assert (kept.preference_score, kept.visit_minutes, kept.cost_high) == (0.8, 90, 100)
    assert all(c.purpose == "stay" for c in scored.values() if c.preference_score == 0)
    assert len(recorder.calls) == -(-len(to_score) // BATCH_SIZE)  # one call per batch


async def test_place_names_reach_the_model_only_inside_a_data_block(strategy: Strategy) -> None:
    seen: list[str] = []

    def capture(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        seen.append(user_prompt(messages))
        return scorer(messages, info)

    deps, _ = make_deps(never_called, capture)
    brief = manali_family_brief()
    destination = await resolve_destination(brief, deps)
    candidates = await retrieve_candidates(
        strategy, destination, await locate_bases(strategy, destination, deps), deps
    )
    await score_candidates(brief, destination, strategy, candidates, deps)
    prompt = seen[0]
    block = prompt[prompt.index('<data kind="candidates">') :]
    assert "Jogini Waterfall" in block
    assert "Jogini Waterfall" not in prompt[: prompt.index('<data kind="candidates">')]
    assert json.loads(block.split("\n", 1)[1].rsplit("\n", 1)[0].replace("&amp;", "&"))


def test_google_types_decide_the_purpose_when_clear() -> None:
    from app.schemas.places import PlaceRecord
    from app.services.planner.retrieve import purpose_of

    def record(*types: str) -> PlaceRecord:
        return PlaceRecord(place_id="x", name="x", lat=0, lng=0, types=list(types))

    activity = SearchQuery(text="cafes", purpose="activity")
    assert purpose_of(record("cafe"), activity) == "meal"
    assert purpose_of(record("indian_restaurant"), activity) == "meal"
    assert purpose_of(record("lodging", "restaurant"), activity) == "stay"
    assert purpose_of(record("park"), SearchQuery(text="x", purpose="meal")) == "activity"
    assert purpose_of(record("museum"), activity) == "activity"


def _candidate(
    pid: str, name: str, lat: float, count: int, *types: str, query: int = 1
) -> Candidate:
    from app.schemas.places import PlaceRecord

    record = PlaceRecord(
        place_id=pid,
        name=name,
        lat=lat,
        lng=77.18,
        types=list(types) or ["park"],
        rating_count=count,
    )
    return Candidate(record=record, purpose="activity", queries={query})


def test_duplicate_listings_are_merged_into_the_most_rated() -> None:
    from app.services.planner.retrieve import merge_duplicates

    listings = [
        _candidate("a", "DHUNGRI VAN VIHAR ( Forest Park )", 32.2410, 50, query=1),
        _candidate("b", "Van Vihar", 32.2412, 900, query=2),
        _candidate("c", "Van Vihar National Park", 32.2415, 7000, query=3),
        _candidate("d", "Van Vihar", 32.3500, 10),  # same name, 12 km away: another place
        _candidate("f", "Van Vihar", 32.2530, 40, query=4),  # same name 1.3 km away: same
        _candidate("e", "Manali Snow Point", 32.3200, 300),
    ]
    kept = merge_duplicates(listings, "Manali")
    assert [c.record.place_id for c in kept] == ["c", "e", "d"]
    assert kept[0].queries == {1, 2, 3, 4}  # the kept listing remembers every search


def test_service_businesses_are_not_activities() -> None:
    from app.services.planner.retrieve import drop_unvisitable

    taxi = _candidate("t", "Mahinder Taxi", 32.24, 5, "car_rental", "point_of_interest")
    park = _candidate("p", "Nature Park", 32.24, 5, "park")
    assert [c.record.place_id for c in drop_unvisitable([taxi, park])] == ["p"]
