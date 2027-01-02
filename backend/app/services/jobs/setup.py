"""Build what planning needs, for the API app (main.py) and the queue consumer alike."""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.services.jobs.launchers import (
    InProcessLauncher,
    JobLauncher,
    QueueLauncher,
    send_to_vercel,
)
from app.services.jobs.runner import PlannerServices
from app.services.llm.fake import fake_llms
from app.services.llm.models import build_llms
from app.services.places.base import PlacesProvider


def build_planner_services(
    settings: Settings, places: PlacesProvider, sessionmaker: async_sessionmaker[AsyncSession]
) -> PlannerServices | None:
    """None when no AI models are configured: planning and suggestions then answer 503."""
    llms = fake_llms() if settings.use_fake_providers else build_llms(settings)
    if set(llms) != {"main", "fast"}:
        return None
    return PlannerServices(
        places=places,
        llms=llms,
        sessionmaker=sessionmaker,
        cost_cap_usd=settings.llm_max_cost_per_plan_usd,
        llm_timeout_s=settings.llm_timeout_s,
    )


def build_launcher(settings: Settings, services: PlannerServices) -> JobLauncher:
    if settings.job_launcher == "vercel_queue":
        return QueueLauncher(send_to_vercel, services.sessionmaker)
    return InProcessLauncher(services)
