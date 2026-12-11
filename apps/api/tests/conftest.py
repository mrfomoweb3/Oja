from __future__ import annotations

import os
import subprocess
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://localhost/oja_test")
API = Path(__file__).resolve().parents[1]


def _db_available() -> bool:
    import asyncio

    import asyncpg

    async def ping() -> bool:
        try:
            conn = await asyncpg.connect(TEST_DB.replace("+asyncpg", ""), timeout=3)
            await conn.close()
            return True
        except Exception:
            return False

    return asyncio.run(ping())


DB_OK = _db_available()


@pytest.fixture(scope="session")
def migrated_db() -> str:
    if not DB_OK:
        pytest.skip("test database not reachable")
    env = {**os.environ, "DATABASE_URL": TEST_DB}
    for args in (["downgrade", "base"], ["upgrade", "head"]):  # also exercises the migration
        subprocess.run(["uv", "run", "alembic", *args], cwd=API, env=env, check=True, capture_output=True)
    return TEST_DB


@pytest.fixture
async def session(migrated_db: str) -> AsyncIterator[object]:
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
    from sqlalchemy.pool import NullPool

    engine = create_async_engine(migrated_db, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.execute(text(
            "TRUNCATE users, buyer_profiles, vendor_profiles, listings, threads, messages, offers, deals, "
            "agent_events, reference_prices, lexicon_terms, telegram_updates, reports RESTART IDENTITY CASCADE"))
    async with AsyncSession(engine, expire_on_commit=False) as s:
        yield s
    await engine.dispose()
