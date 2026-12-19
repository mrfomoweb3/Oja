"""Point Telegram at the deployed webhook: {PUBLIC_BASE_URL}/webhooks/telegram/{SECRET_PATH}."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from oja.channels.telegram import TelegramAdapter  # noqa: E402
from oja.config import settings  # noqa: E402

COMMANDS = [
    ("start", "Sign up, or start over"),
    ("profile", "See your profile"),
    ("prices", "Market prices for your produce"),
    ("web", "Get a sign-in link for the website"),
    ("language", "Change language"),
    ("voice", "Voice notes on or off"),
    ("help", "What you can send"),
    ("delete", "Delete all your data"),
]


async def main() -> None:
    s = settings()
    missing = [k for k in ("telegram_bot_token", "public_base_url", "telegram_webhook_secret_path",
                           "telegram_webhook_secret_token") if not getattr(s, k)]
    if missing:
        sys.exit(f"missing settings: {', '.join(missing)}")
    url = f"{s.public_base_url.rstrip('/')}/webhooks/telegram/{s.telegram_webhook_secret_path}"
    tg = TelegramAdapter(s.telegram_bot_token, s.telegram_webhook_secret_token)
    await tg.set_webhook(url)
    await tg.set_commands(COMMANDS)
    print("webhook and command menu set (path secret not printed)")


if __name__ == "__main__":
    asyncio.run(main())
