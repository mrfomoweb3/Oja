"""Admin API (spec §12, §13.2): listings, transcripts, kill switch, cancel, block, metrics."""

from __future__ import annotations

import statistics
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import Text, delete, func, literal_column, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..agent import negotiation
from ..agent.deps import AgentDeps
from ..board import alias, describe
from ..db.models import AgentEvent, Deal, Listing, Message, Offer, ReferencePrice, Thread, User
from ..dispatch import Services, flush_outbox
from ..language.render import commodity_label, unit_label
from ..outbox import Outbox
from ..storage import Storage
from .deps import get_session, get_storage, require_admin

router = APIRouter(prefix="/api", dependencies=[Depends(require_admin)])


def get_services() -> Services:
    from ..wiring import services

    return services()


def get_agent_deps() -> AgentDeps:
    from ..wiring import agent_deps

    return agent_deps()


@router.get("/admin/listings")
async def listings(session: AsyncSession = Depends(get_session)) -> list[dict[str, Any]]:
    rows = (await session.execute(
        select(Listing, User).join(User, Listing.owner_id == User.id).order_by(Listing.created_at.desc()).limit(200)
    )).all()
    counts = dict((await session.execute(
        select(Thread.listing_id, func.count()).group_by(Thread.listing_id))).all())
    deals = {d.listing_id: d for d in (await session.execute(select(Deal))).scalars()}
    return [{
        "id": str(li.id), "status": li.status, "commodity_id": li.commodity_id,
        "quantity": float(li.quantity) if li.quantity is not None else None, "unit": li.unit,
        "commodity": commodity_label(li.commodity_id, "en") if li.commodity_id else li.item_description,
        "unit_label": unit_label(li.unit, "en", float(li.quantity or 1)) if li.unit else None,
        "mode": li.mode,
        "location": li.location_text, "floor_ngn": li.floor_price_ngn, "created_at": li.created_at.isoformat(),
        "owner": (u.display_name or "").split(" ")[0] or None, "owner_lang": u.preferred_language,
        "threads": counts.get(li.id, 0), "share_token": li.share_token,
        "deal_price_ngn": deals[li.id].price_ngn if li.id in deals else None,
    } for li, u in rows]


@router.get("/admin/listings/{listing_id}/threads")
async def listing_threads(listing_id: str, session: AsyncSession = Depends(get_session)) -> list[dict[str, Any]]:
    threads = (await session.execute(select(Thread).where(Thread.listing_id == listing_id)
                                     .order_by(Thread.created_at, Thread.id))).scalars().all()
    return [{"id": str(th.id), "alias": alias(i), "status": th.status, "paused": th.agent_paused,
             "best_offer_ngn": th.best_offer_ngn} for i, th in enumerate(threads)]


@router.get("/threads/{thread_id}")
async def thread_detail(thread_id: str, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    th = await session.get(Thread, thread_id)
    if th is None:
        raise HTTPException(404)
    listing = await session.get(Listing, th.listing_id)
    buyer = await session.get(User, th.counterparty_id)
    assert listing is not None and buyer is not None
    siblings = (await session.execute(select(Thread.id).where(Thread.listing_id == listing.id)
                                      .order_by(Thread.created_at, Thread.id))).scalars().all()
    aliases = {tid: alias(i) for i, tid in enumerate(siblings)}
    msgs = (await session.execute(select(Message).where(Message.thread_id == th.id)
                                  .order_by(Message.created_at))).scalars().all()
    offers = (await session.execute(select(Offer).where(Offer.thread_id == th.id)
                                    .order_by(Offer.created_at))).scalars().all()
    events = (await session.execute(select(AgentEvent).where(AgentEvent.thread_id == th.id)
                                    .order_by(AgentEvent.id))).scalars().all()
    all_offers = (await session.execute(select(Offer).where(Offer.thread_id.in_(siblings)))).scalars().all()
    offer_thread = {str(o.id): o.thread_id for o in all_offers}
    return {
        "id": str(th.id), "alias": aliases[th.id], "status": th.status, "paused": th.agent_paused,
        "listing_id": str(listing.id), "rounds": th.rounds, "hostile_count": th.hostile_count,
        "simulated": th.is_simulated,
        "buyer": {"id": str(buyer.id), "first_name": (buyer.display_name or "").split(" ")[0] or None,
                  "lang": buyer.preferred_language, "state": buyer.state, "blocked": buyer.blocked},
        "messages": [{
            "id": str(m.id), "dir": m.direction, "modality": m.modality, "lang": m.language,
            "text": m.text_original, "tonemarked": m.text_tonemarked, "gloss": m.gloss_en,
            "intent": m.intent, "act": m.act, "has_audio": bool(m.audio_path), "simulated": m.simulated,
            "at": m.created_at.isoformat(),
        } for m in msgs],
        "offers": [{"id": str(o.id), "by": o.by, "amount_ngn": o.amount_ngn, "unit": o.unit,
                    "converted_from": o.converted_from, "at": o.created_at.isoformat()} for o in offers],
        "events": [{"id": e.id, "node": e.node, "decision": e.decision,
                    "cost_usd": float(e.cost_usd) if e.cost_usd is not None else None,
                    "text": describe(e, aliases, offer_thread), "at": e.created_at.isoformat()} for e in events],
    }


@router.get("/messages/{message_id}/audio")
async def message_audio(message_id: str, session: AsyncSession = Depends(get_session),
                        storage: Storage = Depends(get_storage)) -> Response:
    m = await session.get(Message, message_id)
    if m is None or not m.audio_path:
        raise HTTPException(404)
    return Response(await storage.get(m.audio_path), media_type="audio/ogg")


class PauseBody(BaseModel):
    paused: bool = True


@router.post("/threads/{thread_id}/pause")
async def pause(thread_id: str, body: PauseBody, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    """Kill switch (§9.5 rule 8): the guards refuse every send on a paused thread."""
    th = await session.get(Thread, thread_id)
    if th is None:
        raise HTTPException(404)
    th.agent_paused = body.paused
    session.add(AgentEvent(listing_id=th.listing_id, thread_id=th.id, node="admin_pause",
                           decision={"paused": body.paused}))
    return {"id": str(th.id), "paused": th.agent_paused}


@router.post("/listings/{listing_id}/cancel")
async def cancel(listing_id: str, session: AsyncSession = Depends(get_session),
                 services: Services = Depends(get_services),
                 deps: AgentDeps = Depends(get_agent_deps)) -> dict[str, str]:
    listing = await session.get(Listing, listing_id)
    if listing is None:
        raise HTTPException(404)
    if listing.status in ("closed_won", "cancelled"):
        raise HTTPException(409, f"listing is {listing.status}")
    outbox = Outbox()
    await negotiation.end_market(session, listing, deps, outbox, tell_owner=False)
    listing.status = "cancelled"
    session.add(AgentEvent(listing_id=listing.id, node="admin_cancel", decision={}))
    await session.flush()
    await flush_outbox(services, outbox, session)
    return {"id": str(listing.id), "status": listing.status}


async def delete_listing(session: AsyncSession, storage: Storage, listing: Listing) -> int:
    """Remove a (test) market and everything under it, including the deal price it fed into /prices.
    Returns how many deal prices were withdrawn."""
    threads = select(Thread.id).where(Thread.listing_id == listing.id)
    deals = (await session.execute(select(Deal).where(Deal.listing_id == listing.id))).scalars().all()
    withdrawn = 0
    for deal in deals:
        await storage.delete_prefix(f"deals/{deal.id}")
        day = deal.created_at.date()
        rp = (await session.execute(select(ReferencePrice.id).where(
            ReferencePrice.source == "deal", ReferencePrice.commodity_id == (listing.commodity_id or ""),
            ReferencePrice.unit == deal.unit, ReferencePrice.price_ngn == deal.price_ngn,
            ReferencePrice.state.is_(None) if listing.state is None else ReferencePrice.state == listing.state,
            ReferencePrice.observed_on.between(day - timedelta(days=1), day + timedelta(days=1)),
        ).limit(1))).scalar_one_or_none()
        if rp is not None:
            await session.execute(delete(ReferencePrice).where(ReferencePrice.id == rp))
            withdrawn += 1
    await session.execute(delete(Offer).where(Offer.thread_id.in_(threads)))
    await session.execute(delete(Deal).where(Deal.listing_id == listing.id))
    await session.execute(delete(Message).where(
        or_(Message.listing_id == listing.id, Message.thread_id.in_(threads))))
    await session.execute(delete(AgentEvent).where(AgentEvent.listing_id == listing.id))
    await session.execute(delete(Thread).where(Thread.listing_id == listing.id))
    await session.execute(delete(Listing).where(Listing.id == listing.id))
    return withdrawn


@router.delete("/admin/listings/{listing_id}")
async def remove_listing(listing_id: str, session: AsyncSession = Depends(get_session),
                         storage: Storage = Depends(get_storage), services: Services = Depends(get_services),
                         deps: AgentDeps = Depends(get_agent_deps)) -> dict[str, Any]:
    """Clear a test market before a demo. A live one is ended first (buyers are thanked, nobody else told)."""
    listing = await session.get(Listing, listing_id)
    if listing is None:
        raise HTTPException(404)
    if listing.status in ("active", "closing"):
        outbox = Outbox()
        await negotiation.end_market(session, listing, deps, outbox, tell_owner=False)
        await flush_outbox(services, outbox, session)
    withdrawn = await delete_listing(session, storage, listing)
    return {"id": listing_id, "deleted": True, "deal_prices_withdrawn": withdrawn}


class BlockBody(BaseModel):
    blocked: bool = True


@router.post("/admin/users/{user_id}/block")
async def block(user_id: str, body: BlockBody, session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    u = await session.get(User, user_id)
    if u is None:
        raise HTTPException(404)
    u.blocked = body.blocked
    return {"id": str(u.id), "blocked": u.blocked}


@router.get("/admin/metrics")
async def metrics(session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    """§14: uplift vs first offer (headline), vs floor, time to deal, language mix, costs, guard blocks."""
    by_status = dict((await session.execute(
        select(Listing.status, func.count()).group_by(Listing.status))).all())
    uplift, vs_floor, minutes = [], [], []
    for deal, listing in (await session.execute(select(Deal, Listing).join(Listing))).all():
        first = (await session.execute(
            select(Offer.amount_ngn).join(Thread, Offer.thread_id == Thread.id)
            .where(Thread.listing_id == listing.id, Offer.by == "counterparty")
            .order_by(Offer.created_at).limit(1))).scalar_one_or_none()
        if first:
            uplift.append((deal.price_ngn - first) / first * 100)
        if listing.floor_price_ngn:
            vs_floor.append((deal.price_ngn - listing.floor_price_ngn) / listing.floor_price_ngn * 100)
        if listing.activated_at:
            minutes.append((deal.created_at - listing.activated_at).total_seconds() / 60)
    langs = dict((await session.execute(
        select(User.preferred_language, func.count()).group_by(User.preferred_language))).all())
    msg_langs = dict((await session.execute(
        select(Message.language, func.count()).where(Message.direction == "in")
        .group_by(Message.language))).all())
    llm_cost = (await session.execute(select(func.coalesce(func.sum(AgentEvent.cost_usd), 0)))).scalar_one()
    rule = literal_column("agent_events.decision->>'rule'", Text)
    blocks: dict[str, int] = dict((await session.execute(
        select(rule, func.count()).where(AgentEvent.node == "guard_blocked").group_by(rule))).all())

    def mean(xs: list[float]) -> float | None:
        return round(statistics.fmean(xs), 1) if xs else None

    return {
        "listings": by_status, "deals": len(uplift) if uplift else len(vs_floor),
        "uplift_vs_first_offer_pct": mean(uplift), "uplift_vs_floor_pct": mean(vs_floor),
        "median_minutes_to_deal": round(statistics.median(minutes), 1) if minutes else None,
        "users_by_language": langs, "inbound_messages_by_language": {k or "unknown": v for k, v in msg_langs.items()},
        "llm_cost_usd": float(llm_cost), "guard_blocks": blocks,
    }
