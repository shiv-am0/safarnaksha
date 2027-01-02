"""Trips: create from questionnaire answers, read, save new answer versions (PRD §14)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import SessionDep, TripDep
from app.core.clock import today_anywhere
from app.core.errors import ProblemDetails
from app.schemas.trip import InputsSaved, TripCreated, TripView
from app.schemas.trip_input import RawAnswers
from app.services import trips as trip_service
from app.services.jobs import store as job_store
from app.services.jobs.events import job_view

router = APIRouter(prefix="/trips", tags=["trips"])

TodayDep = Annotated[date, Depends(today_anywhere)]
_AUTH_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ProblemDetails},
    404: {"model": ProblemDetails},
}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={422: {"model": ProblemDetails}},
)
async def create_trip(answers: RawAnswers, session: SessionDep, today: TodayDep) -> TripCreated:
    created = await trip_service.create_trip(session, answers, today)
    return TripCreated(
        trip_id=created.trip.id,
        anon_token=created.anon_token,
        input_version=created.trip_input.version,
        trip_brief=trip_service.brief_of(created.trip_input),
    )


@router.get("/{trip_id}", responses=_AUTH_ERRORS)
async def get_trip(trip: TripDep, session: SessionDep) -> TripView:
    await job_store.expire_stale_jobs(session, trip_id=trip.id)  # a dead run shows "try again"
    await session.refresh(trip)
    trip_input = await trip_service.latest_input(session, trip.id)
    latest_job = await job_store.latest_job(session, trip.id)
    return TripView(
        trip_id=trip.id,
        status=trip.status,  # validated against the Literal; the DB CHECK guarantees it
        input_version=trip_input.version,
        answers=trip_service.answers_of(trip_input),
        trip_brief=trip_service.brief_of(trip_input),
        created_at=trip.created_at,
        updated_at=trip.updated_at,
        plan_version=await job_store.current_plan_version(session, trip.id),
        latest_job=job_view(latest_job) if latest_job else None,
    )


@router.put(
    "/{trip_id}/inputs",
    responses={**_AUTH_ERRORS, 409: {"model": ProblemDetails}, 422: {"model": ProblemDetails}},
)
async def save_inputs(
    answers: RawAnswers, trip: TripDep, session: SessionDep, today: TodayDep
) -> InputsSaved:
    trip_input = await trip_service.save_new_version(session, trip, answers, today)
    return InputsSaved(
        input_version=trip_input.version, trip_brief=trip_service.brief_of(trip_input)
    )
