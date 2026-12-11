"""Inbound event dispatcher: channel event -> onboarding or language pipeline -> DB.

Order for every event:
  1. idempotency (telegram_updates.update_id)                    §5.1
  2. ack button presses
  3. /delete (confirmed with a button)                           §15.4
  4. not onboarded → onboarding state machine                    §3.2–3.4
  5. onboarded → inbound pipeline → Message row (+ intent)       §6.2
     Agent routing (listings, negotiation) is attached in later build days via `on_understood`.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from typing import Any, Protocol

import structlog
from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from .channels.base import Button, ChannelAdapter, ChannelUserRef, InboundEvent, Reply
from .config import settings
from .db.models import (
    AgentEvent,
    BuyerProfile,
    Deal,
    Listing,
    Message,
    Offer,
    TelegramUpdate,
    Thread,
    User,
    VendorProfile,
)
from .language.i18n import t
from .language.numbers import speakable
from .language.pipeline import InboundResult, SpeechService, history_from_rows, process_inbound
from .language.understand import Understander
from .onboarding import handle as onboarding_handle
from .onboarding import is_done
from .outbox import Job, Outbox
from .storage import Storage

log = structlog.get_logger()
WAT = timezone(timedelta(hours=1))
OnUnderstood = Callable[[AsyncSession, User, Message, InboundResult, Outbox], Awaitable[list[Reply]]]
OnButton = Callable[[AsyncSession, User, str, Outbox], Awaitable[list[Reply] | None]]
OnContact = Callable[[AsyncSession, User, str, bool, Outbox], Awaitable[list[Reply]]]


class Scheduler(Protocol):
    async def schedule(self, job: Job) -> None: ...
TTS = Callable[[str, str], Awaitable[bytes]]


@dataclass
class Services:
    adapter: ChannelAdapter
    speech: SpeechService
    understander: Understander
    storage: Storage
    on_understood: OnUnderstood | None = None
    on_button: OnButton | None = None
    tts: TTS | None = None
    on_contact: OnContact | None = None
    scheduler: Scheduler | None = None


async def _seen(session: AsyncSession, update_id: int | None) -> bool:
    if update_id is None:
        return False
    res = await session.execute(
        insert(TelegramUpdate).values(update_id=update_id).on_conflict_do_nothing().returning(TelegramUpdate.update_id)
    )
    return res.scalar_one_or_none() is None


async def _get_user(session: AsyncSession, ev: InboundEvent) -> User | None:
    return (await session.execute(
        select(User).where(User.channel == ev.channel, User.channel_user_id == ev.user.user_id)
    )).scalar_one_or_none()


async def send_to(services: Services, to: ChannelUserRef, r: Reply, lang: str | None) -> None:
    """Text always; a voice note too when the reply asks for it (§6.10). TTS failure → text only."""
    try:
        await services.adapter.send_text(to, r.text, r)
    except Exception as e:  # noqa: BLE001 — one failed send must not abort the others
        log.error("send_failed", error=str(e)[:200])
        return
    if r.speak and services.tts is not None and lang:
        try:
            style = settings().number_style(lang)
            ogg = await services.tts(speakable(r.text, lang, style), lang)  # type: ignore[arg-type]
            await services.adapter.send_voice(to, ogg, None)
        except Exception as e:  # noqa: BLE001 — never lose the text because voice failed
            log.warning("tts_failed", error=str(e)[:200])
    if r.document is not None:
        try:
            await services.adapter.send_document(to, r.document, r.document_name or "document.pdf", None)
        except Exception as e:  # noqa: BLE001
            log.error("send_document_failed", error=str(e)[:200])


async def send(services: Services, ev: InboundEvent, replies: list[Reply], lang: str | None = None,
               outbox: Outbox | None = None) -> None:
    for r in replies:
        await send_to(services, ev.user, r, lang)
    if outbox is not None:
        await flush_outbox(services, outbox)


async def flush_outbox(services: Services, outbox: Outbox) -> None:
    for o in outbox.items:
        await send_to(services, o.to, o.reply, o.lang)
    for job in outbox.jobs:
        if services.scheduler is None:
            log.warning("no_scheduler", job=job.name, key=job.key)
            continue
        try:
            await services.scheduler.schedule(job)
        except Exception as e:  # noqa: BLE001 — a lost timer must not lose the messages above
            log.error("schedule_failed", job=job.name, key=job.key, error=str(e)[:200])


async def delete_user_data(session: AsyncSession, storage: Storage, user: User) -> None:
    """/delete: remove the user's rows and voice files (§15.4, acceptance §21.8)."""
    own_listings = select(Listing.id).where(Listing.owner_id == user.id)
    threads = select(Thread.id).where(or_(Thread.counterparty_id == user.id, Thread.listing_id.in_(own_listings)))
    deal_ids = (await session.execute(select(Deal.id).where(
        or_(Deal.thread_id.in_(threads), Deal.listing_id.in_(own_listings))))).scalars().all()
    for did in deal_ids:  # deal sheets name both parties: they go too
        await storage.delete_prefix(f"deals/{did}")
    await session.execute(delete(Offer).where(Offer.thread_id.in_(threads)))
    await session.execute(delete(Deal).where(or_(Deal.thread_id.in_(threads), Deal.listing_id.in_(own_listings))))
    await session.execute(delete(Message).where(or_(Message.user_id == user.id, Message.thread_id.in_(threads))))
    await session.execute(delete(Thread).where(Thread.id.in_(threads)))
    await session.execute(delete(Listing).where(Listing.owner_id == user.id))
    await session.execute(delete(BuyerProfile).where(BuyerProfile.user_id == user.id))
    await session.execute(delete(VendorProfile).where(VendorProfile.user_id == user.id))
    await session.execute(delete(User).where(User.id == user.id))
    await storage.delete_prefix(f"voice/{user.id}")


async def _onboard(session: AsyncSession, services: Services, ev: InboundEvent, user: User | None) -> None:
    now = datetime.now(UTC).isoformat()
    step = onboarding_handle(user.onboarding if user else None, ev, now)
    if user is None:
        user = User(channel=ev.channel, channel_user_id=ev.user.user_id, role="farmer",
                    preferred_language=step.state.get("lang") or "en", onboarding={})
        session.add(user)
        await session.flush()
    if step.state.get("step") is None and not step.completed and ev.button_data == "consent:no":
        await delete_user_data(session, services.storage, user)  # declined: keep nothing
        await send(services, ev, step.replies)
        return
    for k, v in step.user_updates.items():
        setattr(user, k, datetime.fromisoformat(v) if k == "consent_at" and v else v)
    if ev.first_name and not user.display_name and step.completed:
        user.display_name = ev.first_name
    user.onboarding = step.state
    if step.buyer is not None:
        await session.merge(BuyerProfile(user_id=user.id, **step.buyer))
    if step.vendor is not None:
        await session.merge(VendorProfile(user_id=user.id, **step.vendor))
    await session.flush()
    await send(services, ev, step.replies)


def _lang_switch(user: User, detected: str) -> bool:
    """Two messages in a row in another language → switch preferred_language (§6.3)."""
    state = dict(user.onboarding or {})
    streak = state.get("lang_streak") or {}
    if detected == user.preferred_language:
        state["lang_streak"] = {}
        user.onboarding = state
        return False
    n = streak.get("n", 0) + 1 if streak.get("lang") == detected else 1
    state["lang_streak"] = {"lang": detected, "n": n}
    user.onboarding = state
    if n >= 2:
        user.preferred_language = detected
        state["lang_streak"] = {}
        user.onboarding = state
        return True
    return False


async def dispatch(session: AsyncSession, services: Services, ev: InboundEvent) -> None:
    if await _seen(session, ev.update_id):
        log.info("duplicate_update", update_id=ev.update_id)
        return
    if ev.callback_id:
        await services.adapter.ack_button(ev.callback_id)
    user = await _get_user(session, ev)

    # /delete with confirmation
    if ev.kind == "command" and ev.command == "delete" and user is not None:
        lang = user.preferred_language
        await send(services, ev, [Reply(t("delete_confirm", lang), buttons=[[
            Button(t("answer_yes", lang), "delete:yes"), Button(t("answer_no", lang), "delete:no")]])])
        return
    if ev.button_data in ("delete:yes", "delete:no") and user is not None:
        lang = user.preferred_language
        if ev.button_data == "delete:yes":
            await delete_user_data(session, services.storage, user)
            await send(services, ev, [Reply(t("deleted", lang), remove_keyboard=True)])
        else:
            await send(services, ev, [Reply(t("delete_cancelled", lang))])
        return

    if user is not None and user.blocked:
        return
    if user is None or not is_done(user.onboarding) or (ev.kind == "command" and ev.command in ("start", "shop", "vendor")):
        await _onboard(session, services, ev, user)
        return

    outbox = Outbox()
    if ev.extra.get("contact") and services.on_contact is not None:
        said = await services.on_contact(session, user, ev.text or "", bool(ev.extra.get("own_contact")), outbox)
        await session.flush()
        await send(services, ev, said, user.preferred_language, outbox)
        return
    if ev.kind == "button" and services.on_button is not None and ev.button_data:
        out = await services.on_button(session, user, ev.button_data, outbox)
        if out is not None:
            await session.flush()
            await send(services, ev, out, user.preferred_language, outbox)
            return
    if ev.kind not in ("text", "voice"):
        await send(services, ev, [Reply(t("unsupported", user.preferred_language))])
        return

    history_rows = (await session.execute(
        select(Message).where(Message.user_id == user.id).order_by(Message.created_at.desc()).limit(6)
    )).scalars().all()
    result = await process_inbound(
        kind=ev.kind, text=ev.text, media_ref=ev.media_ref, profile_lang=user.preferred_language,  # type: ignore[arg-type]
        role=user.role, location=user.location_text, history=history_from_rows(list(reversed(history_rows))),
        downloader=services.adapter, speech=services.speech, understander=services.understander,
        today_wat=datetime.now(WAT).strftime("%A %d %B %Y, %H:%M WAT"),
    )
    if result.error_key:
        await send(services, ev, [Reply(t(result.error_key, user.preferred_language))])
        return

    audio_path = None
    if result.audio_bytes:
        audio_path = await services.storage.put(f"voice/{user.id}/{uuid.uuid4()}.ogg", result.audio_bytes)
    intent = result.intent
    msg = Message(
        user_id=user.id, direction="in", modality=result.modality, language=result.lang,
        text_original=result.text_original, text_tonemarked=result.text_tonemarked,
        gloss_en=intent.gloss_en if intent else None, audio_path=audio_path, audio_seconds=result.audio_seconds,
        intent=intent.model_dump() if intent else None, channel_message_id=ev.channel_message_id,
    )
    session.add(msg)
    await session.flush()
    session.add(AgentEvent(node="understand", decision={
        "message_id": str(msg.id), "kind": intent.kind if intent else None,
        "readback_reasons": result.readback_reasons, "prompt_version": result.prompt_version,
        "llm_ms": result.llm_ms, "stt_ms": result.stt_ms,
    }, cost_usd=result.llm_cost_usd))

    replies: list[Reply] = []
    detected = intent.language_detected if intent else None
    if detected and detected not in ("mixed",) and _lang_switch(user, detected):
        replies.append(Reply(t("lang_switched", user.preferred_language)))
    if services.on_understood is not None:
        replies += await services.on_understood(session, user, msg, result, outbox)
    else:
        replies.append(Reply(t("received", user.preferred_language)))
    await session.flush()
    await send(services, ev, replies, user.preferred_language, outbox)


def describe(ev: InboundEvent) -> dict[str, Any]:
    return {"update_id": ev.update_id, "kind": ev.kind, "chat": ev.user.user_id}
