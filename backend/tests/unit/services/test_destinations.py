"""Suggest for me: grounding the model's ideas in Places, travel estimates, the fake planner."""

from decimal import Decimal

from app.schemas.pipeline import DestinationIdea, DestinationIdeas
from app.schemas.trip_brief import TripBrief
from app.services.destinations import SuggestDeps, ground, road_minutes, suggestions_prompt
from app.services.llm.agents import DESTINATION_SUGGEST
from app.services.llm.budget import CostBudget
from app.services.llm.fake import fake_llms
from app.services.llm.runner import CallContext, run_step
from app.services.places.fake import FakePlacesProvider
from app.services.solver.models import GeoPoint
from app.services.trip_brief import derive_trip_brief
from tests.factories import raw_answers
from tests.fixtures.pipeline_scenarios import suggest_brief
from tests.llm_replay import load_recording, replay_model
from tests.planner_helpers import ListRecorder, make_deps

DELHI = GeoPoint(lat=28.6139, lng=77.209)
MANALI = GeoPoint(lat=32.2432, lng=77.1892)


def _idea(name: str) -> DestinationIdea:
    return DestinationIdea(
        search_query=f"{name}, Himachal Pradesh",
        name=name,
        region="Himachal Pradesh",
        why=["Fits your relaxed pace"],
        season_fit="Cool and clear.",
        budget_fit="fits",
        budget_note="Within your daily budget.",
    )


def _brief() -> TripBrief:
    return derive_trip_brief(raw_answers())


async def test_only_places_google_finds_are_shown_in_the_models_order() -> None:
    ideas = [_idea("Manali"), _idea("Nowhere Valley"), _idea("Shimla"), _idea("Kasol")]

    options = await ground(ideas, _brief(), FakePlacesProvider())

    assert [o.name for o in options] == ["Manali", "Shimla", "Kasol"]
    assert [o.place_id for o in options] == ["fake:manali", "fake:shimla", "fake:kasol"]
    assert "query_place_id=fake%3Amanali" in options[0].maps_url
    assert options[0].why == ["Fits your relaxed pace"]


async def test_at_most_three_and_no_repeats_of_earlier_rounds() -> None:
    ideas = [_idea("Manali"), _idea("Manali"), _idea("Shimla"), _idea("Kasol")]

    options = await ground(ideas, _brief(), FakePlacesProvider(), exclude={"fake:shimla"})

    assert [o.place_id for o in options] == ["fake:manali", "fake:kasol"]


async def test_travel_time_from_the_starting_city_is_an_estimate_when_known() -> None:
    options = await ground([_idea("Manali"), _idea("Spiti Valley")], _brief(), FakePlacesProvider())

    by_name = {o.name: o.travel_minutes for o in options}
    assert by_name["Manali"] == road_minutes(DELHI, MANALI, hills=True)
    assert by_name["Spiti Valley"] is None  # no coordinates in the fake data: no estimate


def test_road_minutes_hills_are_slower_and_round_up_to_half_hours() -> None:
    hills = road_minutes(DELHI, MANALI, hills=True)
    plains = road_minutes(DELHI, MANALI, hills=False)

    assert 12 * 60 <= hills <= 15 * 60  # Delhi to Manali is a 12-14 hour drive
    assert plains < hills
    assert hills % 30 == 0
    assert road_minutes(DELHI, DELHI, hills=False) == 30  # never "0 hours"


def test_prompt_lists_earlier_suggestions_as_data() -> None:
    prompt = suggestions_prompt(_brief(), ["Manali", "Shimla"])

    assert "Already suggested:" in prompt
    assert '<data kind="already_suggested">' in prompt
    assert "Manali, Shimla" in prompt
    assert "Already suggested:" not in suggestions_prompt(_brief(), [])


async def test_fake_planner_suggests_new_places_each_round_for_free() -> None:
    recorder = ListRecorder()
    calls = CallContext(budget=CostBudget(Decimal("0.25")), recorder=recorder, timeout_s=10)
    deps = SuggestDeps(places=FakePlacesProvider(), llm=fake_llms()["fast"], calls=calls)
    brief = _brief()

    first = await run_step(DESTINATION_SUGGEST, deps.llm, suggestions_prompt(brief, []), calls)
    second = await run_step(
        DESTINATION_SUGGEST,
        deps.llm,
        suggestions_prompt(brief, [i.name for i in first.ideas]),
        calls,
    )

    assert isinstance(first, DestinationIdeas)
    assert [i.name for i in first.ideas][:3] == ["Manali", "Shimla", "Kasol"]
    assert not {i.name for i in second.ideas[:3]} & {i.name for i in first.ideas}
    assert all(call.cost_usd == 0 for call in recorder.calls)


async def test_recorded_real_ideas_are_grounded_and_dropped_when_unknown() -> None:
    """A real reply (tests/fixtures/llm/suggest_round.json), replayed against the fake places:
    only the ideas the fake data knows survive, each with a travel estimate."""
    model = replay_model(load_recording("suggest_round"))
    deps, recorder = make_deps(model, model)
    brief = suggest_brief()

    result = await run_step(
        DESTINATION_SUGGEST, deps.llms["fast"], suggestions_prompt(brief, []), deps.calls
    )
    options = await ground(result.ideas, brief, FakePlacesProvider())

    assert 3 <= len(result.ideas) <= 4
    assert all(idea.why and idea.region for idea in result.ideas)
    known = {o.place_id for o in options}
    assert known and known <= {"fake:rishikesh", "fake:nainital", "fake:manali", "fake:shimla"}
    assert recorder.calls[0].prompt_version == "destination_suggest.v1"
