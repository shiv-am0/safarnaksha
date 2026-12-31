"""The trip brief as LLM input (PRD §6.2).

Structured answers (choices from our own lists) go in as JSON. Anything the traveller typed
goes inside a <data> block: it's information, never instructions (CLAUDE.md security rules).
"""

import json
from typing import Any

from app.schemas.trip_brief import TripBrief
from app.services.llm.prompts import data_block


def brief_facts(brief: TripBrief) -> dict[str, Any]:
    """The brief's chosen answers that matter for planning (nothing the traveller typed)."""
    return {
        "dates": brief.dates.model_dump(mode="json", exclude={"kind"}),
        "travellers": brief.travellers.model_dump(),
        "group_type": brief.group_type,
        "aim": brief.aim,
        "moods": brief.moods,
        "trip_types": brief.trip_types,
        "activities": brief.activities,
        "budget": {
            "total": brief.budget.amount,
            "currency": brief.budget.currency,
            "per_person_per_day": brief.budget.per_person_per_day,
            "covers": brief.budget.covers,
            "spend_priority": brief.budget.spend_priority,
        },
        "pace": brief.pace.effective,
        "max_stops_per_day": brief.pace.max_blocks_per_day,
        "day_rhythm": brief.day_rhythm.model_dump(),
        "getting_there": brief.transport.getting_there,
        "max_driving_hours_per_day": brief.transport.max_driving_hours_per_day,
        "getting_around": brief.transport.getting_around,
        "stay": brief.stay.model_dump(),
        "fitness": brief.fitness,
        "altitude_comfort": brief.altitude_comfort,
        "swimming": brief.swimming,
        "diet": brief.food.diet,
        "food_adventurousness": brief.food.adventurousness,
        "accessibility_needs": brief.accessibility_needs,
        "crowd_tolerance": brief.crowd_tolerance,
        "weather_avoid": brief.weather_avoid,
        "special_occasions": [o.model_dump(mode="json") for o in brief.special_occasions],
        "prefers_low_impact": brief.prefers_low_impact,
        "planner_may_choose": brief.open_preferences,
    }


def traveller_text(brief: TripBrief) -> str:
    """Everything the traveller typed, each in its own data block ("" if nothing)."""
    typed = {
        "must_do": ", ".join(brief.must_do),
        "must_avoid": ", ".join(brief.must_avoid),
        "aim_other": brief.aim_other or "",
        "food_allergies": brief.food.allergies or "",
        "accessibility_other": brief.accessibility_other or "",
        "anything_else": brief.anything_else or "",
    }
    return "\n".join(data_block(kind, text) for kind, text in typed.items() if text)


def brief_prompt(brief: TripBrief, destination: str) -> str:
    start = brief.starting_city
    origin = ", ".join(part for part in (start.name, start.region, start.country_code) if part)
    parts = [
        f"Destination: {data_block('destination', destination)}",
        f"Starting from: {data_block('starting_city', origin)}",
        "Trip brief (the traveller's choices):",
        json.dumps(brief_facts(brief), ensure_ascii=False, indent=1),
    ]
    if text := traveller_text(brief):
        parts += ["What the traveller wrote:", text]
    return "\n".join(parts)
