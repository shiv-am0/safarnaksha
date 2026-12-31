"""P0: which place the trip goes to, and where it is (PRD §6).

- One place: look up its location.
- A shortlist: the fast model picks one of the given places (it can only answer with a ref
  from the list; anything else falls back to the first option).
- "Suggest for me": the traveller picks from suggestions first (POST /destinations/suggest,
  slice 4), so generation can't start yet.
"""

from app.schemas.trip_brief import TripBrief
from app.schemas.trip_input import PlaceRef, Shortlist, SinglePlace
from app.services.llm.agents import DESTINATION_PICK
from app.services.llm.prompts import data_block
from app.services.llm.runner import run_step
from app.services.planner.context import PipelineDeps, PlannerError, ResolvedDestination
from app.services.planner.prompt_inputs import brief_prompt


async def resolve_destination(brief: TripBrief, deps: PipelineDeps) -> ResolvedDestination:
    destination = brief.destination
    reason: str | None = None
    if isinstance(destination, SinglePlace):
        place = destination.place
    elif isinstance(destination, Shortlist):
        place, reason = await _pick_from_shortlist(brief, destination.places, deps)
    else:
        raise PlannerError("Pick one of the suggested destinations first.")
    location = await deps.places.locate(place.place_id)
    return ResolvedDestination(
        place_id=place.place_id,
        name=place.name,
        region=place.region,
        country_code=place.country_code,
        tags=tuple(place.tags),
        location=location,
        chosen_reason=reason,
    )


async def _pick_from_shortlist(
    brief: TripBrief, places: list[PlaceRef], deps: PipelineDeps
) -> tuple[PlaceRef, str | None]:
    options = {f"d{i}": place for i, place in enumerate(places, start=1)}
    listing = "\n".join(
        f"{ref}: " + data_block("place", f"{p.name}, {p.region or ''} {p.country_code}")
        for ref, p in options.items()
    )
    prompt = f"{brief_prompt(brief, 'one of the options below')}\n\nOptions:\n{listing}"
    pick = await run_step(DESTINATION_PICK, deps.llms["fast"], prompt, deps.calls)
    if pick.choice in options:
        return options[pick.choice], pick.reason
    return places[0], None  # the model answered with a ref we didn't offer
