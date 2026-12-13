"""Intake for listing owners (spec §3.1 steps 2–3, §6.7, §8.1 IntakeGraph):
parse → validate → (read-back?) → upsert listing → start market.

Plain async functions; every step is logged as an agent_event with its node
name. The market/negotiation engine (negotiation.py) takes over once a listing
is active, via the `on_listing_active` hook.
"""

from __future__ import annotations

import secrets
from datetime import timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..channels.base import Button, Reply
from ..config import settings
from ..db.models import AgentEvent, Listing, Message, Thread, User
from ..language.i18n import t
from ..language.lexicon import default_unit, unit_kg
from ..language.numbers import Lang
from ..language.pipeline import InboundResult
from ..language.places import resolve
from ..language.render import render
from ..language.validate import SANITY_HIGH, SANITY_LOW
from ..market.reference_prices import get_reference_price
from ..outbox import Outbox
from .acts import Act, ActKind
from .budget import renderer_for
from .deps import AgentDeps
from .guards import GuardContext
from .policy import Mode, Policy

OPEN_DRAFT = ("draft", "awaiting_readback")
IntakeDeps = AgentDeps


def default_policy() -> Policy:
    return Policy.demo() if settings().demo_mode else Policy()


def _owner_ctx(listing: Listing | None) -> GuardContext:
    mode: Mode = "buy" if listing is not None and listing.mode == "buy" else "sell"
    return GuardContext(listing_id=str(listing.id) if listing else "", thread_id="", mode=mode,
                        limit_ngn=(listing.floor_price_ngn or 0) if listing else 0, policy=Policy(), to_owner=True)


async def say_to_owner(act: Act, user: User, listing: Listing | None, deps: IntakeDeps, session: AsyncSession,
                       buttons: list[list[Button]] | None = None) -> Reply:
    renderer = await renderer_for(session, listing, deps.renderer)
    r = await render(act, user.preferred_language, _owner_ctx(listing), renderer,  # type: ignore[arg-type]
                     honorific=user.honorific)
    session.add(AgentEvent(listing_id=listing.id if listing else None, node="render",
                           decision={"act": act.act, "source": r.source, "violations": r.violations},
                           cost_usd=r.cost_usd))
    return Reply(r.text, buttons=buttons or [])  # voice: the send-time policy (agent/voice.py)


def _act_for(listing: Listing, kind: ActKind, **kw: Any) -> Act:
    return Act(act=kind, price_ngn=kw.pop("price", None), quantity=float(listing.quantity) if listing.quantity else None,
               unit=listing.unit, commodity_id=listing.commodity_id, location=listing.location_text,
               mode="buy" if listing.mode == "buy" else "sell", item=listing.item_description, **kw)


async def _latest(session: AsyncSession, user: User, statuses: tuple[str, ...]) -> Listing | None:
    return (await session.execute(
        select(Listing).where(Listing.owner_id == user.id, Listing.status.in_(statuses))
        .order_by(Listing.created_at.desc()).limit(1)
    )).scalar_one_or_none()


async def activate(session: AsyncSession, listing: Listing, user: User, deps: IntakeDeps,
                   outbox: Outbox) -> list[Reply]:
    listing.status = "active"
    listing.share_token = listing.share_token or secrets.token_urlsafe(16)
    await session.flush()
    session.add(AgentEvent(listing_id=listing.id, node="start_market", decision={"status": "active"}))
    started = _act_for(listing, "listing_started", price=listing.floor_price_ngn if listing.mode == "buy" else None)
    replies = [await say_to_owner(started, user, listing, deps, session)]
    if deps.on_listing_active:
        await deps.on_listing_active(session, listing, outbox)
    return replies


async def on_understood(session: AsyncSession, user: User, msg: Message, result: InboundResult,
                        deps: IntakeDeps, outbox: Outbox) -> list[Reply]:
    lang: Lang = user.preferred_language  # type: ignore[assignment]
    intent = result.intent
    assert intent is not None
    kind = intent.kind
    buying = user.role == "shopper"  # shopper mode (§3.4): the same flow, mode "buy", budget = limit
    draft = await _latest(session, user, OPEN_DRAFT)
    active = await _latest(session, user, ("active", "closing"))

    if kind == "cancel":
        target = draft or active
        if target is None:
            return [await say_to_owner(Act(act="nothing_active"), user, None, deps, session)]
        target.status = "cancelled"
        session.add(AgentEvent(listing_id=target.id, node="cancel", decision={"by": "owner"}))
        return [await say_to_owner(Act(act="listing_cancelled"), user, target, deps, session)]

    if kind == "status_request":
        if active is None:
            return [await say_to_owner(Act(act="nothing_active"), user, None, deps, session)]
        best_of = func.min if active.mode == "buy" else func.max
        best = (await session.execute(
            select(best_of(Thread.best_offer_ngn)).where(Thread.listing_id == active.id))).scalar_one_or_none()
        act = _act_for(active, "status", price=best) if best else _act_for(active, "listing_started")
        return [await say_to_owner(act, user, active, deps, session)]

    if draft is not None and draft.status == "awaiting_readback" and kind in ("accept", "reject"):
        if kind == "accept":
            return await activate(session, draft, user, deps, outbox)
        draft.status = "draft"
        return [await say_to_owner(Act(act="readback_rejected"), user, draft, deps, session)]

    fills_draft = draft is not None and kind in ("set_policy", "offer", "counter_offer", "other", "onboarding_answer",
                                                 "create_listing", "shopper_request")
    creates = kind == "shopper_request" if buying else kind == "create_listing"
    if not creates and not fills_draft:
        return [Reply(t("received", lang))]

    # --- upsert the listing from this intent (a correction replaces earlier values) ---
    listing = draft  # an open draft is completed / corrected by the next listing message
    if listing is None:
        listing = Listing(mode="buy" if buying else "sell", owner_id=user.id, status="draft",
                          policy=default_policy().model_dump(),
                          deadline_at=deps.now() + timedelta(hours=default_policy().deadline_hours),
                          source_message_id=msg.id)
        session.add(listing)
    if buying:
        # One request = one lot; any count stays in the item text ("3 × bags of cement").
        raw = intent.commodity_raw or intent.commodity_id
        if raw:
            q = intent.quantity
            listing.item_description = (f"{q:g} × {raw}" if q and q != 1 else raw)[:120]
        listing.quantity, listing.unit = 1, "piece"
    else:
        if intent.commodity_id:
            listing.commodity_id = intent.commodity_id
        if intent.quantity is not None:
            listing.quantity = intent.quantity
        unit = intent.unit or (intent.floor_price.per_unit if intent.floor_price else None)
        if unit and unit != "total":
            listing.unit = unit
        if listing.unit is None and listing.commodity_id:
            listing.unit = default_unit(listing.commodity_id)
        listing.unit_kg_estimate = unit_kg(listing.unit) if listing.unit else None
    if intent.location_raw:
        listing.location_text = intent.location_raw
        place = resolve(intent.location_raw)
        listing.state = place.state if place else user.state
    elif not listing.location_text:
        listing.location_text, listing.state = user.location_text, user.state
    floor = intent.floor_price or (intent.price if fills_draft else None)
    if floor and floor.amount_ngn:
        listing.floor_price_ngn = floor.amount_ngn
    if intent.target_price and intent.target_price.amount_ngn:
        listing.target_price_ngn = intent.target_price.amount_ngn
    await session.flush()

    # --- ask for what is missing ---
    if buying and not listing.item_description:
        session.add(AgentEvent(listing_id=listing.id, node="intake", decision={"missing": "item"}))
        return [await say_to_owner(_act_for(listing, "ask_commodity"), user, listing, deps, session)]
    if not buying and (not listing.commodity_id or listing.quantity is None):
        session.add(AgentEvent(listing_id=listing.id, node="intake", decision={"missing": "commodity_or_qty"}))
        return [await say_to_owner(Act(act="ask_commodity"), user, listing, deps, session)]
    if not listing.floor_price_ngn:
        session.add(AgentEvent(listing_id=listing.id, node="intake", decision={"missing": "budget" if buying else "floor"}))
        kind_ask: ActKind = "ask_budget" if buying else "ask_floor"
        return [await say_to_owner(_act_for(listing, kind_ask), user, listing, deps, session)]

    # --- read-back decision (§6.7) ---
    reasons = list(result.readback_reasons) if result.needs_readback else []
    ref = None if buying else await get_reference_price(session, listing.commodity_id or "", listing.unit or "",
                                                        listing.state)
    if ref and not SANITY_LOW <= listing.floor_price_ngn / ref.price_ngn <= SANITY_HIGH:
        reasons.append("price_out_of_range")
    session.add(AgentEvent(listing_id=listing.id, node="validate", decision={
        "readback_reasons": reasons, "reference_price_id": ref.id if ref else None}))
    if reasons:
        listing.status = "awaiting_readback"
        await session.flush()
        buttons = [[Button(t("answer_yes", lang), "readback:yes"), Button(t("answer_no", lang), "readback:no")]]
        act = _act_for(listing, "readback", price=listing.floor_price_ngn)
        return [await say_to_owner(act, user, listing, deps, session, buttons)]
    return await activate(session, listing, user, deps, outbox)


async def on_button(session: AsyncSession, user: User, data: str, deps: IntakeDeps,
                    outbox: Outbox) -> list[Reply] | None:
    if not data.startswith("readback:"):
        return None
    draft = await _latest(session, user, ("awaiting_readback",))
    if draft is None:
        return [await say_to_owner(Act(act="nothing_active"), user, None, deps, session)]
    if data == "readback:yes":
        return await activate(session, draft, user, deps, outbox)
    draft.status = "draft"
    return [await say_to_owner(Act(act="readback_rejected"), user, draft, deps, session)]
