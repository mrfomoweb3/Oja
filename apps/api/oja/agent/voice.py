"""Who gets a voice note as well as text (spec §6.10).

* Farmers always get voice + text: many read little, and they started with a voice note.
* Everyone else (buyers, shoppers, vendors) gets text, plus voice when their profile says
  `prefers_voice`, or when they sent a voice note themselves in their last 3 messages.

Applied once, just before sending, to every reply and outbox item, so no code path can
forget it. Voice is always in addition to text, never instead of it.
"""

from __future__ import annotations

from dataclasses import replace

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..channels.base import Reply
from ..db.models import Message, User

ALWAYS_VOICE_ROLES = frozenset({"farmer"})
RECENT_TURNS = 3


async def wants_voice(session: AsyncSession, user: User) -> bool:
    if user.role in ALWAYS_VOICE_ROLES or user.prefers_voice:
        return True
    recent = (await session.execute(
        select(Message.modality).where(Message.user_id == user.id, Message.direction == "in")
        .order_by(Message.created_at.desc()).limit(RECENT_TURNS)
    )).scalars().all()
    return "voice" in recent


def with_voice(replies: list[Reply], speak: bool) -> list[Reply]:
    return [replace(r, speak=True) if speak and not r.speak else r for r in replies]
