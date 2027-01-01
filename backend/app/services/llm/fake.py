"""A fake planner model for USE_FAKE_PROVIDERS=true: no network, no cost, same answer every time.

Used by end-to-end tests and offline development, next to the fake places provider (CLAUDE.md
rule 8). Unit tests use recorded real replies instead (tests/llm_replay.py); those are keyed by
the exact prompt, so they can't serve a questionnaire filled in by hand.

It answers each step from the step's output type and the refs ("c3", "b2") in the prompt, so
every reply validates and points only at places the pipeline offered. The text says plainly
that it is sample text. Search queries are chosen to match the fake Manali places.
"""

import re

from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RequestUsage

from app.core.config import ModelPrice
from app.services.llm.models import LLM, ModelRef, Role

FREE = ModelPrice(input=0, cached_input=0, output=0)
SAMPLE = "Sample text from the offline test planner."

# Refs inside the scoring prompt's data block, whose quotes are HTML-escaped.
_CANDIDATE_REF = re.compile(r"ref(?:\"|&quot;): (?:\"|&quot;)(c\d+)")

_PICK: dict[str, object] = {"choice": "d1", "reason": "First option on your list. " + SAMPLE}

_STRATEGY: dict[str, object] = {
    "bases": [{"area": "Town centre", "why": SAMPLE}],
    "days": [{"day_number": 1, "theme": "Easy first day", "rest_day": False}],
    "queries": [
        {"text": "temple heritage", "purpose": "activity"},
        {"text": "waterfall nature walk", "purpose": "activity"},
        {"text": "museum culture", "purpose": "activity"},
        {"text": "park forest kids", "purpose": "activity"},
        {"text": "scenic viewpoint", "purpose": "activity"},
        {"text": "monastery calm", "purpose": "activity"},
        {"text": "vegetarian restaurant", "purpose": "meal"},
        {"text": "cafe lunch", "purpose": "meal"},
        {"text": "family hotel", "purpose": "stay"},
    ],
    "weights": [{"tag": "nature", "weight": 0.7}, {"tag": "culture", "weight": 0.6}],
}

_TRIP: dict[str, object] = {
    "title": "Sample plan",
    "tagline": "Made offline by the test planner",
    "why_this_plan": SAMPLE + " Real plans explain here how the days fit your answers.",
    "stay_notes": [
        {
            "base": 1,
            "title": "A comfortable stay near the centre",
            "why_recommended": SAMPLE,
            "price_per_night_low": 2500,
            "price_per_night_high": 4000,
        }
    ],
    "costs": {
        "local_transport_low": 3000,
        "local_transport_high": 6000,
        "intercity_low": 4000,
        "intercity_high": 9000,
        "misc_low": 1000,
        "misc_high": 3000,
    },
    "budget_assumptions": [SAMPLE],
    "getting_there": [SAMPLE],
    "getting_around": [SAMPLE],
    "packing": [{"item": "Warm layers", "category": "clothing", "reason": SAMPLE}],
    "pre_trip": [{"task": "Book your stay", "due_days_before": 14}],
    "documents": ["Photo ID"],
}


def _scores(prompt: str) -> dict[str, object]:
    refs = _CANDIDATE_REF.findall(prompt)
    return {
        "scores": [
            {
                "ref": ref,
                "preference_score": 0.5 + (i % 5) / 10,  # 0.5 to 0.9, varied but fixed
                "visit_minutes": 60,
                "intensity": 2,
                "cost_low": 0,
                "cost_high": 300,
                "match_reasons": ["Sample match"],
            }
            for i, ref in enumerate(refs)
        ]
    }


# Destinations the fake places provider knows, in the order they're suggested (3 per round,
# so 3 rounds never run out). Only Manali has fake places to plan with, so it comes first.
_IDEA_PLACES = (
    ("Manali", "Himachal Pradesh"),
    ("Shimla", "Himachal Pradesh"),
    ("Kasol", "Himachal Pradesh"),
    ("Spiti Valley", "Himachal Pradesh"),
    ("Dharamshala", "Himachal Pradesh"),
    ("Kasauli", "Himachal Pradesh"),
    ("Rishikesh", "Uttarakhand"),
    ("Mussoorie", "Uttarakhand"),
    ("Nainital", "Uttarakhand"),
)
_UNKNOWN_IDEA = ("Nowhere Valley", "Himachal Pradesh")  # not in the fake data: gets dropped


def _idea(name: str, region: str) -> dict[str, object]:
    return {
        "search_query": f"{name}, {region}",
        "name": name,
        "region": region,
        "why": [f"A sample reason to visit {name}. {SAMPLE}"],
        "season_fit": SAMPLE,
        "budget_fit": "fits",
        "budget_note": SAMPLE,
    }


def _ideas(prompt: str) -> dict[str, object]:
    """Three places not yet suggested (named after "Already suggested"), plus one unknown."""
    _, _, seen = prompt.partition("Already suggested:")
    fresh = [place for place in _IDEA_PLACES if place[0] not in seen][:3]
    return {"ideas": [_idea(*place) for place in [*fresh, _UNKNOWN_IDEA]]}


def _answer(properties: set[str], prompt: str) -> dict[str, object]:
    """The reply for the step whose output type has these fields."""
    if "ideas" in properties:
        return _ideas(prompt)
    if "choice" in properties:
        return _PICK
    if "bases" in properties:
        return _STRATEGY
    if "scores" in properties:
        return _scores(prompt)
    if "blocks" in properties:
        # No text per stop: the composer fills each stop with plain text naming the place.
        return {"area": "Around your base", "blocks": []}
    if "tagline" in properties:
        return _TRIP
    return {"reply": "pong"}


def _respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    tool = info.output_tools[0]
    properties = set(tool.parameters_json_schema.get("properties", {}))
    prompt = "".join(
        str(part.content)
        for message in messages
        for part in getattr(message, "parts", [])
        if part.part_kind == "user-prompt"
    )
    return ModelResponse(
        parts=[ToolCallPart(tool.name, _answer(properties, prompt))],
        usage=RequestUsage(input_tokens=len(prompt) // 4, output_tokens=200),
    )


def fake_llms() -> dict[Role, LLM]:
    model = FunctionModel(_respond, model_name="fake-planner")
    return {
        role: LLM(ref=ModelRef("fake", "planner"), model=model, price=FREE)
        for role in ("main", "fast")
    }
