"""Run the full bot locally with Telegram long polling (no public URL needed).
Same dispatcher as the webhook. Stop with Ctrl-C.

    cd apps/api && uv run alembic upgrade head && uv run python scripts/run_polling.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from oja.api.webhooks import handle_event  # noqa: E402
from oja.channels.telegram import TelegramAdapter, parse_update  # noqa: E402
from oja.config import settings  # noqa: E402
from oja.wiring import services  # noqa: E402


async def main() -> None:
    if not settings().telegram_bot_token:
        sys.exit("TELEGRAM_BOT_TOKEN is not set")
    adapter = services().adapter
    assert isinstance(adapter, TelegramAdapter)
    await adapter._call("deleteWebhook")
    print("polling… (Ctrl-C to stop)")
    offset = 0
    while True:
        for u in await adapter.get_updates(offset):
            offset = u["update_id"] + 1
            ev = parse_update(u)
            if ev:
                await handle_event(ev)


if __name__ == "__main__":
    asyncio.run(main())
