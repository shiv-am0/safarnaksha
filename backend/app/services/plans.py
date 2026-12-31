"""Read saved plan versions (writing is P8, services/planner/persist.py)."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.db.models import Plan, PlanStatus


class PlanNotFoundError(AppError):
    status_code = 404
    title = "Plan not found"


async def load_plan(session: AsyncSession, trip_id: uuid.UUID, version: int | None) -> Plan:
    """A specific version, or the current plan when `version` is None."""
    query = select(Plan).where(Plan.trip_id == trip_id)
    if version is None:
        query = query.where(Plan.status == PlanStatus.CURRENT)
    else:
        query = query.where(Plan.version == version)
    plan = await session.scalar(query)
    if plan is None:
        detail = "This trip has no plan yet." if version is None else f"No plan version {version}."
        raise PlanNotFoundError(detail)
    return plan
