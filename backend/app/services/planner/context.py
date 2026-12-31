"""What the planner steps share: their dependencies, progress reporting, and the data that
flows from one step to the next (P0 → P4). Plain dataclasses: none of this is stored.
"""

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal, Protocol

from app.schemas.pipeline import QueryPurpose, Strategy
from app.schemas.places import PlaceRecord
from app.services.llm.models import LLM, Role
from app.services.llm.runner import CallContext
from app.services.places.base import PlacesProvider
from app.services.solver.models import Candidate as SolverCandidate
from app.services.solver.models import DayConstraints, DaySchedule, GeoPoint

StepStatus = Literal["started", "finished"]


class StepReporter(Protocol):
    """Told when a step starts and finishes (drives live progress; Phase 4b slice 4)."""

    async def __call__(self, step: str, status: StepStatus, label: str) -> None: ...


async def no_report(step: str, status: StepStatus, label: str) -> None:
    return None


# Our own approved tags per place_id (poi_enrichment; empty in the MVP, D-028).
EnrichmentLookup = Callable[[list[str]], Awaitable[dict[str, dict[str, Any]]]]


async def no_enrichment(place_ids: list[str]) -> dict[str, dict[str, Any]]:
    return {}


@dataclass
class PipelineDeps:
    places: PlacesProvider
    llms: Mapping[Role, LLM]
    calls: CallContext
    enrichment: EnrichmentLookup = no_enrichment
    report: StepReporter = no_report


class PlannerError(RuntimeError):
    """The planner can't produce a plan; the message is safe to show the traveller."""


@dataclass(frozen=True)
class ResolvedDestination:
    place_id: str
    name: str
    region: str | None
    country_code: str
    tags: tuple[str, ...]
    location: GeoPoint
    chosen_reason: str | None = None  # P0's reason when it picked from a shortlist


@dataclass
class Candidate:
    """A retrieved place (P2), later scored (P3). Google fields are used, not stored."""

    record: PlaceRecord
    purpose: QueryPurpose
    queries: set[int] = field(default_factory=set)  # 1-based numbers of the matching queries
    enrichment: dict[str, Any] = field(default_factory=dict)
    # Set by P3:
    preference_score: float = 0.0
    visit_minutes: int = 60
    intensity: int = 2
    cost_low: int = 0
    cost_high: int = 0
    match_reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class StayChoice:
    base_number: int  # 1 or 2
    area: str
    center: GeoPoint  # where the area is (the day's start and end when no stay was found)
    stay: PlaceRecord | None


@dataclass(frozen=True)
class SolvedDay:
    day_number: int
    date: date
    theme: str
    base_number: int
    rest_day: bool
    schedule: DaySchedule
    # The solver's inputs, kept for the critics (P6) and partial re-solves (P7, edits).
    constraints: DayConstraints
    pool: tuple[SolverCandidate, ...]


@dataclass
class Skeleton:
    """Everything P5 (compose) needs: the solved days are final, P5 only adds text."""

    destination: ResolvedDestination
    strategy: Strategy
    stays: list[StayChoice]
    days: list[SolvedDay]
    candidates: dict[str, Candidate]  # every scored place, scheduled or not
