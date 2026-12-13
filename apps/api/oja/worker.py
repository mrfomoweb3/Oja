"""arq worker (spec §5.1, §8.3): `uv run arq oja.worker.WorkerSettings`."""

from __future__ import annotations

from typing import Any

from arq.connections import RedisSettings

from .config import settings
from .jobs import run_job_in_new_session
from .observability import init_sentry
from .wiring import agent_deps, services


async def run_timer(ctx: dict[str, Any], name: str, kwargs: dict[str, str]) -> Any:
    return await run_job_in_new_session(services(), agent_deps(), name, kwargs)


async def startup(ctx: dict[str, Any]) -> None:
    init_sentry("worker")


class WorkerSettings:
    on_startup = startup
    functions = [run_timer]
    redis_settings = RedisSettings.from_dsn(settings().redis_url)
    max_tries = 3
