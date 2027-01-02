"""Run one generation job: claim it, plan (P0-P7), save the plan (P8), finish the job.

POST /trips/{id}/generate creates the job row and hands its ID to a launcher (launchers.py):
an asyncio task in this process (D-006), or a Vercel Queue message whose consumer calls
run_job() in its own function (D-036). Every outcome ends in the job row: succeeded with a
plan version, or failed with a message the traveller can read.
"""

import asyncio
import logging
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.schemas.trip_brief import TripBrief
from app.services.jobs.store import (
    RESTARTED,
    JobProgress,
    claim_job,
    fail_job,
    finish_job,
)
from app.services.llm.budget import CostBudget
from app.services.llm.models import LLM, Role
from app.services.llm.recorder import DbCallRecorder
from app.services.llm.runner import CallContext
from app.services.places.base import PlacesProvider
from app.services.planner.context import PipelineDeps, PlannerError
from app.services.planner.enrichment import db_enrichment
from app.services.planner.persist import save_plan
from app.services.planner.pipeline import generate_plan

logger = logging.getLogger(__name__)

UNEXPECTED = "Something went wrong while planning. Your answers are safe; please try again."


@dataclass(frozen=True)
class PlannerServices:
    """What every generation shares, built once at startup."""

    places: PlacesProvider
    llms: Mapping[Role, LLM]
    sessionmaker: async_sessionmaker[AsyncSession]
    cost_cap_usd: Decimal
    llm_timeout_s: float

    def calls_for(self, trip_id: uuid.UUID, job_id: uuid.UUID | None = None) -> CallContext:
        """LLM call tracking for one run: a fresh cost cap (D-028), logged to llm_calls."""
        return CallContext(
            budget=CostBudget(self.cost_cap_usd),
            recorder=DbCallRecorder(self.sessionmaker),
            timeout_s=self.llm_timeout_s,
            trip_id=trip_id,
            job_id=job_id,
        )

    def deps_for(self, job_id: uuid.UUID, trip_id: uuid.UUID) -> PipelineDeps:
        return PipelineDeps(
            places=self.places,
            llms=self.llms,
            calls=self.calls_for(trip_id, job_id),
            enrichment=db_enrichment(self.sessionmaker),
            report=JobProgress(self.sessionmaker, job_id),
        )


async def run_generation(
    services: PlannerServices, job_id: uuid.UUID, trip_id: uuid.UUID, brief: TripBrief
) -> None:
    started = time.perf_counter()
    deps = services.deps_for(job_id, trip_id)
    log = {"job_id": str(job_id), "trip_id": str(trip_id)}
    try:
        plan = await generate_plan(brief, deps)
        await deps.report("save", "started", "Saving your plan")
        async with services.sessionmaker() as session, session.begin():
            saved = await save_plan(session, trip_id, plan)
            await finish_job(session, job_id, saved.meta.plan_version, "Your plan is ready")
    except PlannerError as exc:
        await fail_job(services.sessionmaker, job_id, str(exc))
        # PlannerError messages are written for the traveller: no answers or keys in them.
        logger.warning("generation failed", extra={**log, "reason": str(exc)})
        return
    except asyncio.CancelledError:
        await fail_job(services.sessionmaker, job_id, RESTARTED)
        raise
    except Exception:
        logger.exception("generation crashed", extra=log)
        await fail_job(services.sessionmaker, job_id, UNEXPECTED)
        return
    logger.info(
        "generation finished",
        extra={
            **log,
            "plan_version": saved.meta.plan_version,
            "seconds": round(time.perf_counter() - started, 1),
            "llm_cost_usd": str(deps.calls.budget.spent),
        },
    )


async def run_job(services: PlannerServices, job_id: uuid.UUID) -> None:
    """Plan a job, unless a runner already claimed it.

    A queue may deliver a message again (at-least-once delivery, D-036). Only the first
    delivery plans; a later one does nothing, whether the first run is still going or died
    mid-run (then the stale sweep fails the job after STALE_AFTER, with "try again"). So a
    plan is never made, or paid for, twice. Planning problems never raise: they end in the
    job row.
    """
    async with services.sessionmaker() as session, session.begin():
        claimed = await claim_job(session, job_id)
    if claimed is None:
        logger.warning("job already claimed or finished", extra={"job_id": str(job_id)})
        return
    await run_generation(services, job_id, claimed.trip_id, claimed.brief)
