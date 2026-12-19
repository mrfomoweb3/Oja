"""Telegram Bot API adapter (spec §5.1).

* Webhook requests are verified with X-Telegram-Bot-Api-Secret-Token.
* Text sent with parse_mode MarkdownV2 is escaped; by default we send plain text
  (no parse_mode), which needs no escaping and cannot be broken by user input.
* Outbound is rate limited: ~25 msg/s globally, ~1 msg/s per chat (§5.1).
"""

from __future__ import annotations

import asyncio
import hmac
import re
import time
from collections import defaultdict
from typing import Any

import httpx
from fastapi import HTTPException, Request

from .base import ChannelUserRef, InboundEvent, Reply, SentRef

_MDV2_SPECIAL = re.compile(r"([_*\[\]()~`>#+\-=|{}.!\\])")


def escape_markdown_v2(text: str) -> str:
    return _MDV2_SPECIAL.sub(r"\\\1", text)


class RateLimiter:
    """In-process token bucket. One API process is enough for the MVP; the Redis
    version (shared by api + worker) replaces it when the worker lands (Day 5)."""

    def __init__(self, global_per_s: float = 25, per_chat_s: float = 1.0):
        self.global_gap = 1 / global_per_s
        self.chat_gap = per_chat_s
        self._last_global = 0.0
        self._last_chat: dict[str, float] = defaultdict(float)
        self._lock = asyncio.Lock()

    async def wait(self, chat: str) -> None:
        async with self._lock:
            now = time.monotonic()
            delay = max(self._last_global + self.global_gap - now, self._last_chat[chat] + self.chat_gap - now, 0)
            self._last_global = now + delay
            self._last_chat[chat] = now + delay
        if delay:
            await asyncio.sleep(delay)


def parse_update(u: dict[str, Any]) -> InboundEvent | None:
    """Telegram update JSON -> InboundEvent (pure; unit-tested)."""
    uid = u.get("update_id")
    if cq := u.get("callback_query"):
        chat = cq.get("message", {}).get("chat", {}).get("id") or cq["from"]["id"]
        return InboundEvent(
            "telegram", uid, ChannelUserRef("telegram", str(chat)), "button",
            button_data=cq.get("data"), callback_id=cq.get("id"), first_name=cq["from"].get("first_name"),
        )
    msg = u.get("message") or u.get("edited_message")
    if not msg:
        return None
    ref = ChannelUserRef("telegram", str(msg["chat"]["id"]))
    common: dict[str, Any] = {
        "first_name": msg.get("from", {}).get("first_name"),
        "channel_message_id": str(msg.get("message_id")),
    }
    if loc := msg.get("location"):
        return InboundEvent("telegram", uid, ref, "location", lat=loc["latitude"], lng=loc["longitude"], **common)
    media = msg.get("voice") or msg.get("audio")
    if media:
        return InboundEvent(
            "telegram", uid, ref, "voice", media_ref=media["file_id"], media_seconds=media.get("duration"),
            media_bytes=media.get("file_size"), text=msg.get("caption"), **common,
        )
    if contact := msg.get("contact"):
        own = contact.get("user_id") is not None and contact.get("user_id") == msg.get("from", {}).get("id")
        return InboundEvent("telegram", uid, ref, "text", text=contact.get("phone_number"),
                            extra={"contact": True, "own_contact": own}, **common)
    text = msg.get("text")
    if text is None:
        return InboundEvent("telegram", uid, ref, "unsupported", **common)
    if text.startswith("/"):
        head, _, arg = text[1:].partition(" ")
        return InboundEvent("telegram", uid, ref, "command", text=text, command=head.split("@")[0].lower(),
                            command_arg=arg.strip() or None, **common)
    return InboundEvent("telegram", uid, ref, "text", text=text, **common)


class TelegramAdapter:
    name = "telegram"

    def __init__(self, token: str, secret_token: str = "", http: httpx.AsyncClient | None = None):
        self.token = token
        self.secret_token = secret_token
        self.api = f"https://api.telegram.org/bot{token}"
        self.file_api = f"https://api.telegram.org/file/bot{token}"
        self.http = http or httpx.AsyncClient(timeout=30)
        self.limiter = RateLimiter()

    # ---- inbound
    def verify(self, request: Request) -> None:
        got = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not self.secret_token or not hmac.compare_digest(got, self.secret_token):
            raise HTTPException(status_code=401, detail="bad secret token")

    async def parse_webhook(self, request: Request) -> list[InboundEvent]:
        self.verify(request)
        ev = parse_update(await request.json())
        return [ev] if ev else []

    # ---- outbound
    async def _call(self, method: str, chat: str | None = None, **kw: Any) -> Any:
        if chat is not None:
            await self.limiter.wait(chat)
        for attempt in range(3):
            r = await self.http.post(f"{self.api}/{method}", **kw)
            data = r.json()
            if data.get("ok"):
                return data.get("result")
            retry = data.get("parameters", {}).get("retry_after")
            if r.status_code == 429 and retry and attempt < 2:
                await asyncio.sleep(float(retry))
                continue
            raise RuntimeError(f"telegram {method}: {data.get('description')}")
        return None

    @staticmethod
    def _markup(reply: Reply | None) -> dict[str, Any] | None:
        if reply is None:
            return None
        if reply.buttons:
            return {"inline_keyboard": [[{"text": b.label, "callback_data": b.data} for b in row]
                                        for row in reply.buttons]}
        if reply.request_contact:
            return {"keyboard": [[{"text": "📞", "request_contact": True}]],
                    "resize_keyboard": True, "one_time_keyboard": True}
        if reply.request_location:
            return {"keyboard": [[{"text": "📍", "request_location": True}]],
                    "resize_keyboard": True, "one_time_keyboard": True}
        if reply.remove_keyboard:
            return {"remove_keyboard": True}
        return None

    async def send_text(self, to: ChannelUserRef, text: str, reply: Reply | None = None) -> SentRef:
        body: dict[str, Any] = {"chat_id": to.user_id, "text": text[:4096]}
        if (markup := self._markup(reply)) is not None:
            body["reply_markup"] = markup
        if reply is not None and reply.no_preview:
            body["link_preview_options"] = {"is_disabled": True}
        res = await self._call("sendMessage", to.user_id, json=body)
        return SentRef(str(res.get("message_id")) if res else None)

    async def send_voice(self, to: ChannelUserRef, ogg_bytes: bytes, caption: str | None) -> SentRef:
        data = {"chat_id": to.user_id}
        if caption:
            data["caption"] = caption[:1024]
        res = await self._call("sendVoice", to.user_id, data=data,
                               files={"voice": ("voice.ogg", ogg_bytes, "audio/ogg")})
        return SentRef(str(res.get("message_id")) if res else None)

    async def send_document(self, to: ChannelUserRef, file: bytes, filename: str, caption: str | None) -> SentRef:
        data = {"chat_id": to.user_id}
        if caption:
            data["caption"] = caption[:1024]
        res = await self._call("sendDocument", to.user_id, data=data, files={"document": (filename, file)})
        return SentRef(str(res.get("message_id")) if res else None)

    async def send_photo(self, to: ChannelUserRef, png: bytes, caption: str | None) -> SentRef:
        data = {"chat_id": to.user_id}
        if caption:
            data["caption"] = caption[:1024]
        res = await self._call("sendPhoto", to.user_id, data=data, files={"photo": ("chart.png", png, "image/png")})
        return SentRef(str(res.get("message_id")) if res else None)

    async def send_action(self, to: ChannelUserRef, action: str) -> None:
        try:
            await self._call("sendChatAction", json={"chat_id": to.user_id, "action": action})
        except RuntimeError:
            pass  # cosmetic only

    async def ack_button(self, callback_id: str) -> None:
        try:
            await self._call("answerCallbackQuery", json={"callback_query_id": callback_id})
        except RuntimeError:
            pass

    async def download_media(self, media_ref: str) -> bytes:
        info = await self._call("getFile", json={"file_id": media_ref})
        r = await self.http.get(f"{self.file_api}/{info['file_path']}")
        r.raise_for_status()
        return r.content

    async def set_webhook(self, url: str) -> None:
        await self._call("setWebhook", json={
            "url": url, "secret_token": self.secret_token,
            "allowed_updates": ["message", "callback_query"], "drop_pending_updates": False,
        })

    async def set_commands(self, commands: list[tuple[str, str]]) -> None:
        """The menu Telegram shows next to the message box."""
        await self._call("setMyCommands", json={
            "commands": [{"command": c, "description": d} for c, d in commands]})

    async def get_updates(self, offset: int, timeout: int = 50) -> list[dict[str, Any]]:
        r = await self.http.post(f"{self.api}/getUpdates", json={"offset": offset, "timeout": timeout},
                                 timeout=timeout + 10)
        data = r.json()
        return list(data.get("result") or [])
