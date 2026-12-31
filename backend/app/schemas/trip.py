"""Request/response bodies for /trips."""

import uuid
from datetime import datetime
from typing import Literal

from app.schemas.common import StrictModel
from app.schemas.jobs import JobView
from app.schemas.trip_brief import TripBrief
from app.schemas.trip_input import RawAnswers

TripStatusName = Literal["draft", "generating", "ready", "failed"]


class TripCreated(StrictModel):
    trip_id: uuid.UUID
    # Shown once, never again: the browser must keep it (sent as X-Trip-Token).
    anon_token: str
    input_version: int
    trip_brief: TripBrief


class InputsSaved(StrictModel):
    input_version: int
    trip_brief: TripBrief


class TripView(StrictModel):
    trip_id: uuid.UUID
    status: TripStatusName
    input_version: int
    answers: RawAnswers
    trip_brief: TripBrief
    created_at: datetime
    updated_at: datetime
    plan_version: int | None  # the current plan, if one was made
    latest_job: JobView | None  # the most recent generation, running or finished
