"""Make a plan and read it: POST /trips/{id}/generate, GET /trips/{id}/plan (PRD §14)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.deps import SessionDep, TripDep
from app.core.config import Settings
from app.core.errors import AppError, ProblemDetails
from app.schemas.jobs import GenerationStarted, PlanView
from app.schemas.plan import TripPlan
from app.services import plans as plan_service
from app.services.jobs.launchers import JobLauncher
from app.services.jobs.runner import PlannerServices
from app.services.jobs.store import start_generation

router = APIRouter(prefix="/trips", tags=["plans"])


class PlanningUnavailableError(AppError):
    status_code = 503
    title = "Planning isn't set up"


NO_MODELS = "This server has no AI models configured (LLM_MODEL_MAIN and LLM_MODEL_FAST)."


def get_job_launcher(request: Request) -> JobLauncher:
    launcher: JobLauncher | None = request.app.state.job_launcher
    if launcher is None:
        raise PlanningUnavailableError(NO_MODELS)
    return launcher


def get_planner_services(request: Request) -> PlannerServices:
    services: PlannerServices | None = request.app.state.planner_services
    if services is None:
        raise PlanningUnavailableError(NO_MODELS)
    return services


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


LauncherDep = Annotated[JobLauncher, Depends(get_job_launcher)]
ServicesDep = Annotated[PlannerServices, Depends(get_planner_services)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]


def _problems(*codes: int) -> dict[int | str, dict[str, object]]:
    return {code: {"model": ProblemDetails} for code in (401, 404, *codes)}


@router.post(
    "/{trip_id}/generate",
    status_code=status.HTTP_202_ACCEPTED,
    responses=_problems(409, 429, 503),
)
async def generate(
    trip: TripDep, session: SessionDep, launcher: LauncherDep, settings: SettingsDep
) -> GenerationStarted:
    """Start planning the trip's latest answers in the background; follow the job's events."""
    started = await start_generation(
        session,
        trip,
        daily_limit=settings.generations_per_trip_per_day,
        global_limit=settings.generations_per_day_global,
    )
    await launcher.start(started.job.id)
    return GenerationStarted(job_id=started.job.id)


@router.get("/{trip_id}/plan", responses=_problems())
async def get_plan(
    trip: TripDep,
    session: SessionDep,
    version: Annotated[int | None, Query(ge=1)] = None,
) -> PlanView:
    """The current plan, or a specific version."""
    plan = await plan_service.load_plan(session, trip.id, version)
    return PlanView(
        trip_id=trip.id,
        version=plan.version,
        status=plan.status,  # the DB CHECK allows only these; pydantic checks
        created_at=plan.created_at,
        plan=TripPlan.model_validate(plan.plan),
    )
