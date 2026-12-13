"""Running timers: the job runner shared by the arq worker and the in-process scheduler.

* ArqScheduler (production): Redis + the arq worker (`arq oja.worker.WorkerSettings`).
* InProcessScheduler (local dev / single process): asyncio tasks; timers die with the process.
Both dedupe on the job key, and every handler re-checks state, so duplicates are harmless.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from .agent.deps import AgentDeps
from .agent.timers import JOBS
from .db.session import session_scope
from .dispatch import Services, flush_outbox
from .outbox import Job, Outbox

log = structlog.get_logger()


async def run_job(session: AsyncSession, services: Services, deps: AgentDeps, name: str,
                  kwargs: dict[str, str]) -> Any:
    handler = JOBS.get(name)
    if handler is None:
        log.error("unknown_job", job=name)
        return None
    outbox = Outbox()
    result = await handler(session, deps, outbox, **kwargs)
    await session.flush()
    await flush_outbox(services, outbox, session)
    log.info("job_done", job=name, result=str(result), sent=len(outbox.items), scheduled=len(outbox.jobs))
    return result


async def run_job_in_new_session(services: Services, deps: AgentDeps, name: str, kwargs: dict[str, str]) -> Any:
    async with session_scope() as session:
        return await run_job(session, services, deps, name, kwargs)


class InProcessScheduler:
    def __init__(self, services: Any, deps: AgentDeps) -> None:
        self.services, self.deps = services, deps
        self.tasks: dict[str, asyncio.Task[Any]] = {}

    async def schedule(self, job: Job) -> None:
        if job.key in self.tasks and not self.tasks[job.key].done():
            return

        async def later() -> None:
            await asyncio.sleep(job.delay_s)
            try:
                await run_job_in_new_session(self.services(), self.deps, job.name, job.kwargs)
            except Exception:
                log.exception("job_failed", job=job.name, key=job.key)

        self.tasks[job.key] = asyncio.create_task(later())


class ArqScheduler:
    def __init__(self, redis_url: str) -> None:
        self.redis_url = redis_url
        self._pool: Any = None

    async def schedule(self, job: Job) -> None:
        from arq import create_pool
        from arq.connections import RedisSettings

        if self._pool is None:
            self._pool = await create_pool(RedisSettings.from_dsn(self.redis_url))
        await self._pool.enqueue_job("run_timer", job.name, job.kwargs, _job_id=job.key,
                                     _defer_by=timedelta(seconds=job.delay_s))
