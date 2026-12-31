"""P8: save a validated plan as the trip's next version (PRD §6; CLAUDE.md rules 6 and 9).

In one transaction: the trip row is locked (so two saves for one trip can't race), the
current plan becomes archived, the new version is inserted as current, and the trip is
marked ready. The plan JSON of a saved version is never changed afterwards.
"""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Plan, PlanStatus, Trip, TripStatus
from app.schemas.plan import TripPlan


class PlanNotValidError(RuntimeError):
    """Refuse to store a plan the critics didn't pass (rule 6)."""


async def save_plan(
    session: AsyncSession, trip_id: uuid.UUID, plan: TripPlan, created_by: str = "ai"
) -> TripPlan:
    if not plan.validation.passed:
        raise PlanNotValidError("Only validated plans are saved.")
    trip = await session.scalar(select(Trip).where(Trip.id == trip_id).with_for_update())
    if trip is None:
        raise LookupError(f"Trip {trip_id} doesn't exist.")
    latest = await session.scalar(select(func.max(Plan.version)).where(Plan.trip_id == trip_id))
    version = (latest or 0) + 1
    saved = plan.model_copy(update={"meta": plan.meta.model_copy(update={"plan_version": version})})
    await session.execute(
        update(Plan)
        .where(Plan.trip_id == trip_id, Plan.status == PlanStatus.CURRENT)
        .values(status=PlanStatus.ARCHIVED)
    )
    session.add(
        Plan(
            trip_id=trip_id,
            version=version,
            parent_version=latest,
            status=PlanStatus.CURRENT,
            plan=saved.model_dump(mode="json"),
            created_by=created_by,
            prompt_versions=saved.meta.prompt_versions,
        )
    )
    trip.status = TripStatus.READY
    await session.flush()
    return saved
