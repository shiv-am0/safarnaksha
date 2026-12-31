"""Saving plan versions (P8) in real Postgres."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Plan, PlanStatus, Trip
from app.schemas.plan import TripPlan, Validation
from app.services.planner.persist import PlanNotValidError, save_plan

pytestmark = pytest.mark.db


async def _trip(session: AsyncSession) -> Trip:
    unique = uuid.uuid4().hex
    trip = Trip(anon_token_hash=f"hash-{unique}", share_token=unique)
    session.add(trip)
    await session.flush()
    return trip


async def test_versions_count_up_and_only_the_newest_is_current(
    db_session: AsyncSession, recorded_plan: TripPlan
) -> None:
    trip = await _trip(db_session)

    first = await save_plan(db_session, trip.id, recorded_plan)
    second = await save_plan(db_session, trip.id, recorded_plan)

    assert (first.meta.plan_version, second.meta.plan_version) == (1, 2)
    rows = (
        await db_session.scalars(select(Plan).where(Plan.trip_id == trip.id).order_by(Plan.version))
    ).all()
    assert [(r.version, r.status, r.parent_version) for r in rows] == [
        (1, PlanStatus.ARCHIVED, None),
        (2, PlanStatus.CURRENT, 1),
    ]
    assert rows[1].plan["meta"]["plan_version"] == 2
    assert TripPlan.model_validate(rows[1].plan) == second  # stored JSON round-trips
    await db_session.refresh(trip)
    assert trip.status == "ready"


async def test_unvalidated_plans_are_refused(
    db_session: AsyncSession, recorded_plan: TripPlan
) -> None:
    trip = await _trip(db_session)
    failed = recorded_plan.model_copy(update={"validation": Validation(passed=False, warnings=[])})
    with pytest.raises(PlanNotValidError):
        await save_plan(db_session, trip.id, failed)


async def test_the_database_allows_one_current_plan_per_trip(
    db_session: AsyncSession, recorded_plan: TripPlan
) -> None:
    trip = await _trip(db_session)
    await save_plan(db_session, trip.id, recorded_plan)
    db_session.add(
        Plan(
            trip_id=trip.id,
            version=9,
            parent_version=None,
            status=PlanStatus.CURRENT,
            plan={},
            created_by="ai",
            prompt_versions={},
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.flush()
