"""Retention (spec §15.4): what the consent notice promises, enforced every night.

  * voice audio older than VOICE_RETENTION_DAYS (90): file deleted, message keeps its text
  * markets older than DATA_RETENTION_DAYS (730): listing, threads, offers, messages, deal,
    Deal Sheet files and agent decisions all deleted
  * any other message or agent decision older than that: deleted
  * expired or used sign-in links, expired web sessions, Telegram update ids older than 7 days

Runs from the arq worker (cron, 03:17 UTC) and from `scripts/purge.py`. Safe to run twice.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

import structlog
from sqlalchemy import delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings
from .db.models import AgentEvent, Deal, Listing, Message, Offer, TelegramUpdate, Thread, WebLogin, WebSession
from .storage import Storage

log = structlog.get_logger()
UPDATE_IDS_KEPT = timedelta(days=7)  # Telegram redelivers for at most ~24 h


@dataclass
class Purged:
    voice_files: int = 0
    listings: int = 0
    messages: int = 0
    agent_events: int = 0
    web_logins: int = 0
    web_sessions: int = 0
    telegram_updates: int = 0


def _n(result: object) -> int:
    return int(getattr(result, "rowcount", 0) or 0)


async def purge(session: AsyncSession, storage: Storage, now: datetime) -> Purged:
    s = settings()
    out = Purged()
    voice_cutoff = now - timedelta(days=s.voice_retention_days)
    data_cutoff = now - timedelta(days=s.data_retention_days)

    # 1. voice audio: delete the file first, then forget the path (a failed delete retries tomorrow)
    while True:
        rows = (await session.execute(select(Message.id, Message.audio_path).where(
            Message.audio_path.is_not(None), Message.created_at < voice_cutoff).limit(500))).all()
        if not rows:
            break
        await storage.delete_keys([p for _, p in rows if p])
        await session.execute(update(Message).where(Message.id.in_([i for i, _ in rows])).values(audio_path=None))
        out.voice_files += len(rows)

    # 2. whole markets past the data window
    old = select(Listing.id).where(Listing.created_at < data_cutoff)
    old_threads = select(Thread.id).where(Thread.listing_id.in_(old))
    deal_ids = (await session.execute(select(Deal.id).where(Deal.listing_id.in_(old)))).scalars().all()
    for did in deal_ids:
        await storage.delete_prefix(f"deals/{did}")
    out.agent_events += _n(await session.execute(delete(AgentEvent).where(
        or_(AgentEvent.listing_id.in_(old), AgentEvent.thread_id.in_(old_threads)))))
    await session.execute(delete(Offer).where(Offer.thread_id.in_(old_threads)))
    await session.execute(delete(Deal).where(Deal.listing_id.in_(old)))
    msgs = await session.execute(delete(Message).where(
        or_(Message.listing_id.in_(old), Message.thread_id.in_(old_threads))))
    out.messages += _n(msgs)
    await session.execute(delete(Thread).where(Thread.listing_id.in_(old)))
    out.listings = _n(await session.execute(delete(Listing).where(Listing.created_at < data_cutoff)))

    # 3. loose messages and decisions past the data window (their audio went in step 1)
    out.messages += _n(await session.execute(delete(Message).where(
        Message.created_at < data_cutoff, Message.audio_path.is_(None))))
    out.agent_events += _n(await session.execute(delete(AgentEvent).where(AgentEvent.created_at < data_cutoff)))

    # 4. sign-in leftovers and idempotency keys
    out.web_logins = _n(await session.execute(delete(WebLogin).where(
        or_(WebLogin.expires_at < now, WebLogin.used_at.is_not(None)))))
    out.web_sessions = _n(await session.execute(delete(WebSession).where(WebSession.expires_at < now)))
    out.telegram_updates = _n(await session.execute(delete(TelegramUpdate).where(
        TelegramUpdate.received_at < now - UPDATE_IDS_KEPT)))
    await session.flush()
    log.info("retention_purge", **asdict(out))
    return out
