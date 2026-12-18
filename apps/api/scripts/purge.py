"""Run the retention purge once (the arq worker also runs it nightly): uv run python scripts/purge.py"""

from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from oja.db.session import session_scope  # noqa: E402
from oja.retention import purge  # noqa: E402
from oja.storage import make_storage  # noqa: E402


async def main() -> None:
    async with session_scope() as session:
        print(json.dumps(asdict(await purge(session, make_storage(), datetime.now(UTC)))))


if __name__ == "__main__":
    asyncio.run(main())
