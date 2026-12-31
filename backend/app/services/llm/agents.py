"""Every LLM call is one of these agents (CLAUDE.md rule 2), each with a typed output.

An agent here has no model: the caller passes the configured main or fast model at run
time (services/llm/models.py), so model IDs stay in config. Each agent is tied to its
prompt file version, which run_step records with every call.
P7's text repair reuses COMPOSE_DAY with the fast model.
"""

from dataclasses import dataclass

from pydantic import BaseModel, Field
from pydantic_ai import Agent

from app.schemas.pipeline import (
    DayText,
    DestinationIdeas,
    DestinationPick,
    ScoreBatch,
    Strategy,
    TripText,
)
from app.services.llm.prompts import Prompt, load_prompt

# How often Pydantic AI may ask the model again when its output fails validation.
OUTPUT_RETRIES = 2


@dataclass(frozen=True)
class StepAgent[OutputT]:
    step: str
    prompt: Prompt
    agent: Agent[None, OutputT]


def step_agent[OutputT](
    step: str, output_type: type[OutputT], prompt: Prompt
) -> StepAgent[OutputT]:
    agent: Agent[None, OutputT] = Agent(
        output_type=output_type, instructions=prompt.text, retries=OUTPUT_RETRIES, name=step
    )
    return StepAgent(step=step, prompt=prompt, agent=agent)


class Ping(BaseModel):
    """Connection check (scripts/llm_ping.py)."""

    reply: str = Field(max_length=120)


PING = step_agent("ping", Ping, load_prompt("ping", 1))


# --- Planner steps (PRD §6). Output types: app/schemas/pipeline.py --------------------

DESTINATION_SUGGEST = step_agent(
    "destination_suggest", DestinationIdeas, load_prompt("destination_suggest", 1)
)
DESTINATION_PICK = step_agent(
    "destination_pick", DestinationPick, load_prompt("destination_pick", 1)
)
STRATEGY = step_agent("strategy", Strategy, load_prompt("strategy", 1))
SCORE = step_agent("score", ScoreBatch, load_prompt("score", 1))
COMPOSE_DAY = step_agent("compose_day", DayText, load_prompt("compose_day", 1))
COMPOSE_TRIP = step_agent("compose_trip", TripText, load_prompt("compose_trip", 1))
