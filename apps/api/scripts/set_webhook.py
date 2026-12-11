"""Point Telegram at the deployed webhook: {PUBLIC_BASE_URL}/webhooks/telegram/{SECRET_PATH}."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from oja.channels.telegram import TelegramAdapter  # noqa: E402
from oja.config import settings  # noqa: E402


async def main() -> None:
    s = settings()
    missing = [k for k in ("telegram_bot_token", "public_base_url", "telegram_webhook_secret_path",
                           "telegram_webhook_secret_token") if not getattr(s, k)]
    if missing:
        sys.exit(f"missing settings: {', '.join(missing)}")
    url = f"{s.public_base_url.rstrip('/')}/webhooks/telegram/{s.telegram_webhook_secret_path}"
    await TelegramAdapter(s.telegram_bot_token, s.telegram_webhook_secret_token).set_webhook(url)
    print("webhook set (path secret not printed)")


if __name__ == "__main__":
    asyncio.run(main())
