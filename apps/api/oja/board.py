"""Live Board snapshot (spec §13.1, §12): one JSON view of a listing, anonymised.

Public-safe by construction: buyers are "Buyer A/B/…" with language and state only;
no names, phones, or chat ids. The owner appears by first name. Outgoing messages get an
English gloss rendered deterministically from the stored act (the same template the
fallback renderer uses), so the gloss can never disagree with what the act said.
"""

from __future__ import annotations

import string
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .agent.acts import Act
from .db.models import AgentEvent, Deal, Listing, Message, Offer, Thread, User
from .language.render import commodity_label, naira, template_render, unit_label

MESSAGES_PER_CARD = 6
TIMELINE_LIMIT = 60


def alias(i: int) -> str:
    letters = string.ascii_uppercase
    return f"Buyer {letters[i % 26]}{'' if i < 26 else i // 26}"


def _gloss_out(act: dict[str, Any] | None) -> str | None:
    if not act:
        return None
    try:
        return template_render(Act(**act), "en")
    except Exception:  # noqa: BLE001 — an old or partial act must not break the board
        return None


def _pct(a: int | None, b: int | None) -> float | None:
    return round((a - b) / b * 100, 1) if a and b else None


async def snapshot(session: AsyncSession, listing: Listing) -> dict[str, Any]:
    owner = await session.get(User, listing.owner_id)
    lang = owner.preferred_language if owner else "en"
    threads = list((await session.execute(
        select(Thread).where(Thread.listing_id == listing.id).order_by(Thread.created_at, Thread.id))).scalars())
    aliases = {th.id: alias(i) for i, th in enumerate(threads)}
    buyers = {u.id: u for u in (await session.execute(
        select(User).where(User.id.in_([th.counterparty_id for th in threads])))).scalars()}
    msgs = list((await session.execute(
        select(Message).where(Message.thread_id.in_([th.id for th in threads])).order_by(Message.created_at)
    )).scalars())
    offers = list((await session.execute(
        select(Offer).where(Offer.thread_id.in_([th.id for th in threads])).order_by(Offer.created_at))).scalars())
    first_offer = next((o.amount_ngn for o in offers if o.by == "counterparty"), None)

    live = [th for th in threads if th.best_offer_ngn and th.status not in ("declined", "timeout")]
    best_th = max(live, key=lambda th: th.best_offer_ngn or 0) if live else None
    deal = (await session.execute(select(Deal).where(Deal.listing_id == listing.id))).scalar_one_or_none()

    cards = []
    for th in threads:
        b = buyers.get(th.counterparty_id)
        mine = [m for m in msgs if m.thread_id == th.id][-MESSAGES_PER_CARD:]
        status = th.status
        if listing.winner_thread_id == th.id:
            status = "won" if listing.status == "closed_won" else "confirming"
        elif best_th is not None and th.id == best_th.id and listing.status == "active":
            status = "best"
        cards.append({
            "id": str(th.id), "alias": aliases[th.id], "lang": b.preferred_language if b else None,
            "state": b.state if b else None, "status": status, "raw_status": th.status,
            "best_offer_ngn": th.best_offer_ngn, "our_ask_ngn": th.last_agent_ask_ngn, "rounds": th.rounds,
            "simulated": th.is_simulated, "paused": th.agent_paused,
            "trail": [o.amount_ngn for o in offers if o.thread_id == th.id and o.by == "counterparty"],
            "messages": [{
                "dir": m.direction, "text": m.text_original, "lang": m.language, "at": m.created_at.isoformat(),
                "gloss": m.gloss_en if m.direction == "in" else _gloss_out(m.act),
                "voice": m.modality == "voice",
            } for m in mine],
        })

    src = await session.get(Message, listing.source_message_id) if listing.source_message_id else None
    return {
        "listing": {
            "id": str(listing.id), "status": listing.status, "mode": listing.mode,
            "commodity": {"id": listing.commodity_id, "en": commodity_label(listing.commodity_id, "en"),
                          "local": commodity_label(listing.commodity_id, lang)},
            "quantity": float(listing.quantity) if listing.quantity is not None else None,
            "unit": {"id": listing.unit, "en": unit_label(listing.unit, "en", float(listing.quantity or 1)),
                     "one_en": unit_label(listing.unit, "en", 1), "local": unit_label(listing.unit, lang)},
            "location": listing.location_text, "state": listing.state,
            "floor_ngn": listing.floor_price_ngn, "target_ngn": listing.target_price_ngn,
            "opening_ask_ngn": listing.opening_ask_ngn,
            "activated_at": listing.activated_at.isoformat() if listing.activated_at else None,
            "deadline_at": listing.deadline_at.isoformat(),
            "owner": {"first_name": ((owner.display_name or "").split(" ")[0] or None) if owner else None,
                      "lang": lang},
            "source": {"text": src.text_original, "gloss": src.gloss_en, "lang": src.language,
                       "has_audio": bool(src.audio_path)} if src else None,
        },
        "threads": cards,
        "best": {
            "thread_id": str(best_th.id), "alias": aliases[best_th.id], "amount_ngn": best_th.best_offer_ngn,
            "vs_floor_pct": _pct(best_th.best_offer_ngn, listing.floor_price_ngn),
            "first_offer_ngn": first_offer, "uplift_pct": _pct(best_th.best_offer_ngn, first_offer),
        } if best_th else None,
        "deal": {
            "price_ngn": deal.price_ngn, "total_ngn": deal.total_ngn, "quantity": float(deal.quantity),
            "alias": aliases.get(deal.thread_id), "has_sheet": bool(deal.deal_sheet_path),
            "uplift_pct": _pct(deal.price_ngn, first_offer), "vs_floor_pct": _pct(deal.price_ngn, listing.floor_price_ngn),
        } if deal else None,
        "simulated": any(th.is_simulated for th in threads),
        "timeline": await timeline(session, listing, aliases, offers),
    }


async def timeline(session: AsyncSession, listing: Listing, aliases: dict[Any, str],
                   offers: list[Offer]) -> list[dict[str, Any]]:
    events = list((await session.execute(
        select(AgentEvent).where(AgentEvent.listing_id == listing.id).order_by(AgentEvent.id.desc())
        .limit(TIMELINE_LIMIT * 3))).scalars())
    offer_thread = {str(o.id): o.thread_id for o in offers}
    out = []
    for e in reversed(events):
        text = describe(e, aliases, offer_thread)
        if text:
            out.append({"id": e.id, "at": e.created_at.isoformat(), "node": e.node, "text": text,
                        "thread": aliases.get(e.thread_id) if e.thread_id else None})
    return out[-TIMELINE_LIMIT:]


def describe(e: AgentEvent, aliases: dict[Any, str], offer_thread: dict[str, Any]) -> str | None:
    """Agent decision → one plain English line for the board (None = not shown)."""
    d = e.decision or {}
    who = aliases.get(e.thread_id, "a buyer") if e.thread_id else ""
    n = e.node
    if n == "match":
        return f"Matched {d.get('matched', 0)} buyers · opening ask {naira(d.get('opening_ask_ngn'))}"
    if n == "offer_recorded":
        conv = f" (converted from {d['converted_from']})" if d.get("converted_from") else ""
        return f"{who} offered {naira(d.get('amount_ngn'))}{conv}"
    if n == "strategy":
        if d.get("move") == "hold":
            return f"Holding {who}: their offer meets our ask"
        if d.get("move") == "final":
            return f"Final offer to {who}"
        cite = offer_thread.get(d.get("competitor_offer_id") or "")
        using = f" using {aliases.get(cite, 'another buyer')}'s real offer" if cite else ""
        return f"Countered {who} at {naira(d.get('price_ngn'))}{using}"
    if n == "market_decide" and d.get("decision") != "wait":
        reason = {"target_met": "target met", "deadline_above_limit": "deadline, best offer above floor",
                  "deadline_no_valid_offer": "deadline, nobody reached the floor"}.get(d.get("reason", ""), "")
        return f"Market decision: {d.get('decision', '').replace('_', ' ')} ({reason})"
    if n == "accepted_our_ask":
        return f"{who} accepted our ask of {naira(d.get('price_ngn'))}: closing now"
    if n == "accept_outbid":
        return f"{who} accepted {naira(d.get('price_ngn'))}, but a better offer of {naira(d.get('best_ngn'))} is live"
    if n == "close_begin":
        return f"Asked {who} to confirm {naira(d.get('price_ngn'))}"
    if n == "deal_closed":
        return f"Deal closed with {who}: {naira(d.get('price_ngn'))} each, total {naira(d.get('total_ngn'))}"
    if n == "guard_blocked":
        return f"Guard blocked a message to {who}: {d.get('rule')}"
    if n == "stop":
        return f"{who} asked to stop: opted out, no more messages"
    if n == "winner_backed_out":
        return f"{who} backed out: moving to the next best offer"
    if n == "confirm_timeout":
        return f"{who} did not confirm in time: moving to the next best offer"
    if n == "followup":
        return f"Followed up with {who}"
    if n == "no_deal":
        return "No offer reached the floor: asked the farmer what to do"
    if n == "reopen":
        extra = f" with a new floor of {naira(d.get('new_floor'))}" if d.get("new_floor") else ""
        return f"Market reopened{extra}"
    if n == "market_ended":
        return "Market ended: buyers thanked and released"
    if n == "hostile_pause":
        return f"Paused {who} after repeated hostile messages"
    if n == "clarify_unit":
        return f"Asked {who} whether {naira(d.get('amount'))} is per unit or for everything"
    if n == "admin_pause":
        return f"Admin {'paused' if d.get('paused') else 'resumed'} {who}"
    return None


EVENT_TYPE = {
    "match": "thread_opened", "offer_recorded": "offer", "strategy": "message", "render": "message",
    "market_decide": "status", "close_begin": "status", "deal_closed": "deal_closed", "deal_sheet": "deal_closed",
    "market_ended": "released", "no_deal": "status", "reopen": "status", "admin_pause": "status",
}
