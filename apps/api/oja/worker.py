"""arq worker (spec §5.1, §8.3): `uv run arq oja.worker.WorkerSettings`."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from arq import cron
from arq.connections import RedisSettings

from .config import settings
from .db.session import session_scope
from .jobs import run_job_in_new_session
from .observability import init_sentry
from .retention import purge
from .storage import make_storage
from .wiring import agent_deps, services


async def run_timer(ctx: dict[str, Any], name: str, kwargs: dict[str, str]) -> Any:
    return await run_job_in_new_session(services(), agent_deps(), name, kwargs)


async def nightly_purge(ctx: dict[str, Any]) -> dict[str, int]:
    """Retention (spec §15.4): voice after 90 days, everything else after 2 years."""
    from dataclasses import asdict

    async with session_scope() as session:
        return asdict(await purge(session, make_storage(), datetime.now(UTC)))


async def startup(ctx: dict[str, Any]) -> None:
    init_sentry("worker")


class WorkerSettings:
    on_startup = startup
    functions = [run_timer]
    cron_jobs = [cron(nightly_purge, hour=3, minute=17, unique=True, timeout=1800)]
    redis_settings = RedisSettings.from_dsn(settings().redis_url)
    max_tries = 3
