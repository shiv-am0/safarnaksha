"""P1: the trip's shape: stay bases, a theme per day, and what to search for (PRD §6).

The main model proposes; `normalise_strategy` then makes the answer fit the brief exactly
(one entry per day, valid base and query numbers, enough meal and stay queries), so later
steps never have to second-guess it and no extra paid call is needed for small slips.
"""

from app.schemas.pipeline import DayIdea, SearchQuery, Strategy
from app.schemas.trip_brief import TripBrief
from app.services.llm.agents import STRATEGY
from app.services.llm.runner import run_step
from app.services.planner.context import PipelineDeps, ResolvedDestination
from app.services.planner.prompt_inputs import brief_prompt

MAX_QUERIES = 20
DEFAULT_THEME = "Explore at your own pace"


async def plan_strategy(
    brief: TripBrief, destination: ResolvedDestination, deps: PipelineDeps
) -> Strategy:
    where = ", ".join(part for part in (destination.name, destination.region) if part)
    strategy = await run_step(STRATEGY, deps.llms["main"], brief_prompt(brief, where), deps.calls)
    return normalise_strategy(strategy, brief.dates.num_days)


def normalise_strategy(strategy: Strategy, num_days: int) -> Strategy:
    bases = strategy.bases[:2]
    queries = _dedupe(strategy.queries)[:MAX_QUERIES]
    queries = [q.model_copy(update={"base": min(q.base, len(bases))}) for q in queries]
    queries += _missing_queries(queries, len(bases))
    by_number = {day.day_number: day for day in strategy.days}
    days = []
    for number in range(1, num_days + 1):
        idea = by_number.get(number) or DayIdea(day_number=number, theme=DEFAULT_THEME)
        days.append(
            idea.model_copy(
                update={
                    "base": min(idea.base, len(bases)),
                    "focus_queries": [i for i in idea.focus_queries if 1 <= i <= len(queries)],
                }
            )
        )
    return strategy.model_copy(update={"bases": bases, "days": days, "queries": queries})


def _dedupe(queries: list[SearchQuery]) -> list[SearchQuery]:
    seen: set[tuple[str, str, int]] = set()
    unique = []
    for query in queries:
        key = (query.text.casefold(), query.purpose, query.base)
        if key not in seen:
            seen.add(key)
            unique.append(query)
    return unique


def _missing_queries(queries: list[SearchQuery], bases: int) -> list[SearchQuery]:
    """Every base needs a stay search and a meal search; add plain ones where missing."""
    extra = []
    for base in range(1, bases + 1):
        purposes = {q.purpose for q in queries if q.base == base}
        if "stay" not in purposes:
            extra.append(SearchQuery(text="hotels", purpose="stay", base=base))
        if "meal" not in purposes:
            extra.append(SearchQuery(text="restaurants", purpose="meal", base=base))
    return extra
