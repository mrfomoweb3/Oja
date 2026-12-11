"""WhatsApp Cloud API adapter — STUB, disabled by WHATSAPP_ENABLED=false (spec §5.3).

Why it is off for the MVP is in docs/whatsapp.md. Every method raises so a
misconfiguration fails loudly instead of silently dropping messages.
"""

from __future__ import annotations

from fastapi import Request

from .base import ChannelUserRef, InboundEvent, Reply, SentRef


class WhatsAppDisabled(RuntimeError):
    pass


class WhatsAppAdapter:
    name = "whatsapp"

    def _off(self) -> WhatsAppDisabled:
        return WhatsAppDisabled("WhatsApp channel is not enabled in the MVP (see docs/whatsapp.md)")

    async def parse_webhook(self, request: Request) -> list[InboundEvent]:
        raise self._off()

    async def send_text(self, to: ChannelUserRef, text: str, reply: Reply | None = None) -> SentRef:
        raise self._off()

    async def send_voice(self, to: ChannelUserRef, ogg_bytes: bytes, caption: str | None) -> SentRef:
        raise self._off()

    async def send_document(self, to: ChannelUserRef, file: bytes, filename: str, caption: str | None) -> SentRef:
        raise self._off()

    async def download_media(self, media_ref: str) -> bytes:
        raise self._off()

    async def ack_button(self, callback_id: str) -> None:
        raise self._off()
