"""Channel-agnostic inbound events and the ChannelAdapter protocol (spec §5.4)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol

from fastapi import Request

EventKind = Literal["text", "voice", "location", "button", "command", "unsupported"]


@dataclass(frozen=True)
class ChannelUserRef:
    channel: str
    user_id: str  # telegram chat_id


@dataclass(frozen=True)
class SentRef:
    channel_message_id: str | None


@dataclass
class InboundEvent:
    channel: str
    update_id: int | None
    user: ChannelUserRef
    kind: EventKind
    text: str | None = None
    media_ref: str | None = None  # file id to download
    media_seconds: float | None = None
    media_bytes: int | None = None
    lat: float | None = None
    lng: float | None = None
    button_data: str | None = None  # callback data
    callback_id: str | None = None
    command: str | None = None  # "start", "shop", "vendor", "delete", ...
    command_arg: str | None = None
    first_name: str | None = None
    channel_message_id: str | None = None
    extra: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class Button:
    label: str
    data: str


@dataclass
class Reply:
    """A message to send, already in the recipient's language."""

    text: str
    buttons: list[list[Button]] = field(default_factory=list)
    request_location: bool = False
    speak: bool = False  # also send as a voice note
    remove_keyboard: bool = False
    request_contact: bool = False  # Telegram "share my phone" button (after a confirmed deal only)
    document: bytes | None = None  # sent after the text, e.g. the Deal Sheet PDF
    document_name: str = ""
    no_preview: bool = False  # no link preview (sign-in links)
    photo: bytes | None = None  # PNG sent after the text, e.g. the /prices chart


class ChannelAdapter(Protocol):
    name: str

    async def parse_webhook(self, request: Request) -> list[InboundEvent]: ...

    async def send_text(self, to: ChannelUserRef, text: str, reply: Reply | None = None) -> SentRef: ...

    async def send_voice(self, to: ChannelUserRef, ogg_bytes: bytes, caption: str | None) -> SentRef: ...

    async def send_document(
        self, to: ChannelUserRef, file: bytes, filename: str, caption: str | None
    ) -> SentRef: ...

    async def download_media(self, media_ref: str) -> bytes: ...

    async def ack_button(self, callback_id: str) -> None: ...
