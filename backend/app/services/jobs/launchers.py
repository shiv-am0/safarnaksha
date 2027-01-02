"""Start a generation job somewhere it can run to the end (D-006, D-036).

- InProcessLauncher: an asyncio task in this server process. Local development, tests, e2e
  and a single long-running server (Render). Tasks are cancelled, and their jobs failed, on
  shutdown.
- QueueLauncher: a Vercel Queue message. On Vercel a request's work may stop once its
  response is sent, so the plan runs in a queue-triggered function instead
  (app/queues/generation.py), which calls runner.run_job().

Both only need the job ID: the runner loads and claims the job itself.
"""

import asyncio
import logging
import uuid
from typing import Protocol

import vercel.queue
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from vercel.queue import Topic

from app.core.errors import AppError
from app.services.jobs.runner import PlannerServices, run_job
from app.services.jobs.store import fail_job

logger = logging.getLogger(__name__)

NOT_STARTED = "We couldn't start planning just now. Please try again."


class GenerationMessage(BaseModel):
    """The queue message: which job to run (everything else is in the job row)."""

    job_id: uuid.UUID


# Queue topic names allow [A-Za-z0-9_-]. Typed: messages are validated when received.
GENERATION_TOPIC = Topic[GenerationMessage]("generation")


class PlanningNotStartedError(AppError):
    status_code = 503
    title = "Couldn't start planning"


class JobLauncher(Protocol):
    async def start(self, job_id: uuid.UUID) -> None:
        """Hand the job over to run; returns at once."""
        ...

    async def shutdown(self) -> None:
        """Stop what this process is running (nothing for a queue)."""
        ...


class InProcessLauncher:
    """Keeps a reference to each running task (asyncio only keeps weak ones)."""

    def __init__(self, services: PlannerServices) -> None:
        self._services = services
        self._tasks: dict[uuid.UUID, asyncio.Task[None]] = {}

    async def start(self, job_id: uuid.UUID) -> None:
        task = asyncio.create_task(run_job(self._services, job_id), name=f"generation-{job_id}")
        self._tasks[job_id] = task
        task.add_done_callback(lambda _: self._tasks.pop(job_id, None))

    async def shutdown(self) -> None:
        tasks = list(self._tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


class SendMessage(Protocol):
    """An async send: vercel.queue.send on Vercel, or an embedded QueueClient's in tests."""

    async def __call__(
        self, topic: Topic[GenerationMessage], payload: GenerationMessage, *, idempotency_key: str
    ) -> object: ...


async def send_to_vercel(
    topic: Topic[GenerationMessage], payload: GenerationMessage, *, idempotency_key: str
) -> object:
    """Vercel's default client: region and OIDC token come from the function's environment."""
    return await vercel.queue.send(topic, payload, idempotency_key=idempotency_key)


class QueueLauncher:
    def __init__(self, send: SendMessage, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._send = send
        self._sessionmaker = sessionmaker

    async def start(self, job_id: uuid.UUID) -> None:
        try:
            # The job ID as idempotency key: a retried send can't queue the job twice.
            await self._send(
                GENERATION_TOPIC, GenerationMessage(job_id=job_id), idempotency_key=str(job_id)
            )
        except Exception as exc:
            logger.exception("couldn't queue a job", extra={"job_id": str(job_id)})
            await fail_job(self._sessionmaker, job_id, NOT_STARTED)
            raise PlanningNotStartedError(NOT_STARTED) from exc

    async def shutdown(self) -> None:
        return None
