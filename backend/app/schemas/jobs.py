"""Generation jobs and their progress events (PRD §14; D-013: AG-UI-shaped events).

AG-UI is an open protocol for streaming an agent's progress to a UI. We send the same event
shapes over our own Server-Sent Events stream: RUN_STARTED, STEP_STARTED / STEP_FINISHED,
then RUN_FINISHED or RUN_ERROR. Event fields are camelCase on the wire, as in AG-UI.

`GET /jobs/{id}` returns the same events as the stream, so polling and streaming share one
type in the frontend.
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.schemas.plan import TripPlan

JobStatusName = Literal["running", "succeeded", "failed"]


class AgUiEvent(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        serialize_by_alias=True,
    )


class RunStarted(AgUiEvent):
    type: Literal["RUN_STARTED"] = "RUN_STARTED"
    thread_id: uuid.UUID  # the trip
    run_id: uuid.UUID  # the job


class StepStarted(AgUiEvent):
    type: Literal["STEP_STARTED"] = "STEP_STARTED"
    step_name: str
    label: str  # plain words for the traveller, e.g. "Shaping your days"


class StepFinished(AgUiEvent):
    type: Literal["STEP_FINISHED"] = "STEP_FINISHED"
    step_name: str
    label: str


class RunResult(BaseModel):
    plan_version: int


class RunFinished(AgUiEvent):
    type: Literal["RUN_FINISHED"] = "RUN_FINISHED"
    thread_id: uuid.UUID
    run_id: uuid.UUID
    result: RunResult


class RunError(AgUiEvent):
    type: Literal["RUN_ERROR"] = "RUN_ERROR"
    message: str  # safe to show the traveller


JobEvent = Annotated[
    RunStarted | StepStarted | StepFinished | RunFinished | RunError,
    Field(discriminator="type"),
]


class JobView(BaseModel):
    job_id: uuid.UUID
    trip_id: uuid.UUID
    kind: Literal["generate", "edit", "suggest"]
    status: JobStatusName
    current_step: str | None
    pct: int
    error: str | None
    plan_version: int | None
    created_at: datetime
    finished_at: datetime | None
    # Everything that happened so far, in order; the stream sends these same events.
    events: list[JobEvent]


class GenerationStarted(BaseModel):
    job_id: uuid.UUID


class PlanView(BaseModel):
    trip_id: uuid.UUID
    version: int
    status: Literal["proposed", "current", "archived"]
    created_at: datetime
    plan: TripPlan
