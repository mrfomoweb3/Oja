"""Market + negotiation engine (spec §3.1 steps 4–9, §8.1 Market/Negotiation, §9).

Plain async code over Postgres, not LangGraph (docs/DECISIONS.md): the offers table
is the single source of truth the guards check against, so a separate graph
checkpoint store would only duplicate it. Every step logs an agent_event with its
node name, which is what the Live Board replays.

Flow (sell mode; buy mode mirrors it through policy/strategy):
  start_market     match buyers → one thread each → ask_price (AI disclosed)
  on_buyer_message stop / hostile → record offer in the ledger (unit-converted)
                   → evaluate market (advisory lock) → per-thread move (strategy)
  evaluate         policy.decide(): wait | close (confirm with winner) | no_deal
  confirm_deal     winner says yes → Deal row, others released, owner told
  backed_out       winner says no → next best valid offer, else back to waiting
  on_deadline      evaluate at t = 1 (scheduled by the Day 5 timers)

Every outbound act goes through guard_act + render (guard_render) in send_act.
A blocked act is never sent; the violation is logged.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from ..channels.base import Button, Reply
from ..db.models import AgentEvent, BuyerProfile, Deal, Listing, Message, Offer, Thread, User, VendorProfile
from ..db.models import ReferencePrice as ReferencePriceRow
from ..deals.deal_sheet import DealSheetData, Party
from ..deals.deal_sheet import build as build_sheet
from ..language.i18n import t
from ..language.lexicon import unit_kg
from ..language.numbers import Lang
from ..language.pipeline import InboundResult
from ..language.render import render, slots
from ..language.schemas import Intent
from ..market import risk
from ..market.matching import match_buyers, match_vendors
from ..market.reference_prices import get_reference_price
from ..outbox import Outbox
from .acts import Act, ActReferences
from .budget import renderer_for
from .deps import AgentDeps
from .guards import PRICE_ACTS, GuardContext, GuardViolation, LedgerOffer, guard_act, is_stop_message
from .intake import say_to_owner
from .policy import Mode, OfferView, Policy, acceptable, current_ask, decide, opening_price, rank
from .strategy import Competing, at_least_as_good, respond
from .voice import wants_voice

OPEN_THREAD = ("invited", "engaged", "offer_made", "countered")
CLOSED_THREAD = ("released", "declined", "timeout", "accepted")
HOSTILE_LIMIT = 3
TOTAL_LOOKS_LIKE = 2.5  # an un-united amount this many times our opening ask is probably a lot total


def _policy(listing: Listing) -> Policy:
    return Policy(**(listing.policy or {}))


def _mode(listing: Listing) -> Mode:
    return "buy" if listing.mode == "buy" else "sell"


def _limit(listing: Listing) -> int:
    return listing.floor_price_ngn or 0


def elapsed(listing: Listing, now: datetime) -> float:
    if listing.activated_at is None:
        return 0.0
    span = (listing.deadline_at - listing.activated_at).total_seconds()
    return 1.0 if span <= 0 else min(max((now - listing.activated_at).total_seconds() / span, 0.0), 1.0)


def _event(session: AsyncSession, node: str, listing: Listing | None, thread: Thread | None = None,
           **decision: Any) -> None:
    session.add(AgentEvent(listing_id=listing.id if listing else None, thread_id=thread.id if thread else None,
                           node=node, decision=decision))


def _lot_act(listing: Listing, kind: Any, **kw: Any) -> Act:
    return Act(act=kind, unit=listing.unit, quantity=float(listing.quantity) if listing.quantity else None,
               commodity_id=listing.commodity_id, location=listing.location_text, mode=_mode(listing),
               item=listing.item_description, **kw)


# --- ledger + guard context ---------------------------------------------------------------------

async def _ledger(session: AsyncSession, listing: Listing) -> list[tuple[Offer, Thread]]:
    rows = await session.execute(
        select(Offer, Thread).join(Thread, Offer.thread_id == Thread.id).where(Thread.listing_id == listing.id)
        .order_by(Offer.created_at))
    return [(o, th) for o, th in rows.all()]


async def _ctx(session: AsyncSession, listing: Listing, thread: Thread, first: bool = False) -> GuardContext:
    ledger = [LedgerOffer(str(o.id), str(th.id), str(listing.id), o.by, o.amount_ngn)  # type: ignore[arg-type]
              for o, th in await _ledger(session, listing)]
    return GuardContext(listing_id=str(listing.id), thread_id=str(thread.id), mode=_mode(listing),
                        limit_ngn=_limit(listing), policy=_policy(listing), ledger=ledger,
                        is_first_message=first, thread_paused=thread.agent_paused,
                        thread_declined=thread.status == "declined")


async def send_act(session: AsyncSession, listing: Listing, thread: Thread, buyer: User, act: Act,
                   deps: AgentDeps, outbox: Outbox, *, first: bool = False,
                   buttons: list[list[Button]] | None = None, document: tuple[bytes, str] | None = None) -> bool:
    """Guard → render (number post-check) → log → queue. False when a guard blocked it."""
    ctx = await _ctx(session, listing, thread, first)
    lang: Lang = buyer.preferred_language  # type: ignore[assignment]
    try:
        guard_act(act, ctx)
        r = await render(act, lang, ctx, await renderer_for(session, listing, deps.renderer),
                         honorific=buyer.honorific)
    except GuardViolation as e:
        _event(session, "guard_blocked", listing, thread, rule=e.rule, detail=e.detail,
               act=act.model_dump(mode="json", exclude_none=True))
        return False
    speak = await wants_voice(session, buyer)
    session.add(Message(thread_id=thread.id, listing_id=listing.id, user_id=buyer.id, direction="out",
                        modality="voice" if speak else "text", language=lang,
                        text_original=r.text, act=act.model_dump(mode="json", exclude_none=True),
                        simulated=thread.is_simulated))
    session.add(AgentEvent(listing_id=listing.id, thread_id=thread.id, node="render",
                           decision={"act": act.act, "source": r.source, "violations": r.violations},
                           cost_usd=r.cost_usd))
    if act.act in PRICE_ACTS and act.price_ngn is not None:
        session.add(Offer(thread_id=thread.id, by="agent", amount_ngn=act.price_ngn, unit=listing.unit or "",
                          conditions=act.conditions))
        if act.act == "counter":
            thread.last_agent_ask_ngn = act.price_ngn
            thread.status = "countered"
    thread.last_activity_at = deps.now()
    outbox.add(buyer, Reply(r.text, buttons=buttons or [], speak=speak,
                            document=document[0] if document else None,
                            document_name=document[1] if document else ""))
    if act.act in ("ask_price", "counter"):  # we spoke and wait for them: follow up if they go quiet
        mins = _policy(listing).followup_after_minutes
        if mins > 0:
            outbox.schedule("followup", mins * 60, f"followup:{thread.id}:{thread.last_activity_at.timestamp()}",
                            thread_id=str(thread.id))
    return True


# --- start ----------------------------------------------------------------------------------------

async def start_market(session: AsyncSession, listing: Listing, deps: AgentDeps, outbox: Outbox) -> None:
    policy = _policy(listing)
    owner = await session.get(User, listing.owner_id)
    assert owner is not None
    now = deps.now()
    ref = await get_reference_price(session, listing.commodity_id or "", listing.unit or "", listing.state)
    listing.opening_ask_ngn = opening_price(_mode(listing), _limit(listing), listing.target_price_ngn,
                                            ref.price_ngn if ref else None)
    listing.activated_at = now
    listing.deadline_at = now + timedelta(hours=policy.deadline_hours)
    if _mode(listing) == "buy":
        buyers = await _screened_vendors(session, listing, policy.max_counterparties)
    else:
        buyers = await match_buyers(session, listing, policy.max_counterparties)
    _event(session, "match", listing, matched=len(buyers), opening_ask_ngn=listing.opening_ask_ngn,
           reference_price_id=ref.id if ref else None, deadline_at=listing.deadline_at.isoformat())
    schedule_deadline(listing, outbox, deps)
    if policy.nudge_owner_minutes > 0:
        outbox.schedule("nudge_owner", policy.nudge_owner_minutes * 60, f"nudge:{listing.id}:1",
                        listing_id=str(listing.id), n="1")
    if not buyers:
        key = "no_vendors" if _mode(listing) == "buy" else "no_buyers"
        outbox.add(owner, Reply(t(key, owner.preferred_language)))
        return
    first_name = (owner.display_name or "").split(" ")[0] or None
    for buyer, profile in buyers:
        thread = Thread(listing_id=listing.id, counterparty_id=buyer.id, status="invited",
                        is_simulated=profile.is_demo, last_activity_at=now)
        session.add(thread)
        await session.flush()
        act = _lot_act(listing, "ask_price", disclose_ai=True, owner_first_name=first_name)
        await send_act(session, listing, thread, buyer, act, deps, outbox, first=True)


async def _screened_vendors(session: AsyncSession, listing: Listing, limit: int) -> list[tuple[User, Any]]:
    """Shopper mode: matching vendors minus those whose profile risk is already >= EXCLUDE (§10)."""
    out = []
    for vendor, profile in await match_vendors(session, listing, limit * 2):
        r = await risk.before_invite(session, vendor, profile)
        if r.excluded:
            _event(session, "risk_excluded", listing, vendor_id=str(vendor.id), stage="invite", score=r.score,
                   signals=r.signals)
            continue
        out.append((vendor, profile))
    return out[:limit]


def schedule_deadline(listing: Listing, outbox: Outbox, deps: AgentDeps) -> None:
    delay = (listing.deadline_at - deps.now()).total_seconds()
    outbox.schedule("deadline", delay, f"deadline:{listing.id}:{listing.deadline_at.timestamp()}",
                    listing_id=str(listing.id), deadline=listing.deadline_at.isoformat())


# --- inbound from a buyer ------------------------------------------------------------------------

async def _open_thread(session: AsyncSession, user: User) -> tuple[Thread, Listing] | None:
    row = (await session.execute(
        select(Thread, Listing).join(Listing, Thread.listing_id == Listing.id)
        .where(Thread.counterparty_id == user.id, Listing.status.in_(("active", "closing")),
               Thread.status.in_((*OPEN_THREAD, "paused")))
        .order_by(Thread.last_activity_at.desc().nulls_last(), Thread.created_at.desc()).limit(1)
    )).first()
    return (row[0], row[1]) if row else None


async def _declined_live(session: AsyncSession, user: User) -> bool:
    row = (await session.execute(
        select(Thread.id).join(Listing, Thread.listing_id == Listing.id)
        .where(Thread.counterparty_id == user.id, Thread.status == "declined",
               Listing.status.in_(("active", "closing"))).limit(1))).first()
    return row is not None


def normalize_offer(amount: int, per_unit: str | None, listing: Listing) -> tuple[int, str | None] | None:
    """Buyer's price → price per the listing's unit. None = ambiguous, ask to clarify (§6.7)."""
    qty = float(listing.quantity or 0)
    if per_unit == "total":
        return (round(amount / qty), "total") if qty > 0 else None
    if per_unit in (None, listing.unit):
        opening = listing.opening_ask_ngn or _limit(listing)
        if per_unit is None and qty > 1 and opening and amount >= opening * TOTAL_LOOKS_LIKE:
            return None  # far above any per-unit price: probably the whole lot
        return amount, None
    theirs, ours = unit_kg(per_unit), (float(listing.unit_kg_estimate) if listing.unit_kg_estimate else None)
    if not theirs or not ours:
        return None
    return round(amount * ours / theirs), per_unit


async def _competing(session: AsyncSession, listing: Listing) -> list[Competing]:
    """Each live thread's best counterparty offer: the only offers we may cite."""
    best: dict[Any, Offer] = {}
    for o, th in await _ledger(session, listing):
        if o.by != "counterparty" or th.status in ("declined", "released", "timeout"):
            continue
        cur = best.get(th.id)
        if cur is None or not at_least_as_good(_mode(listing), cur.amount_ngn, o.amount_ngn):
            best[th.id] = o
    return [Competing(str(o.id), str(o.thread_id), o.amount_ngn) for o in best.values()]


async def on_buyer_message(session: AsyncSession, user: User, msg: Message, result: InboundResult,
                           deps: AgentDeps, outbox: Outbox) -> list[Reply]:
    lang: Lang = user.preferred_language  # type: ignore[assignment]
    found = await _open_thread(session, user)
    if found is None:
        if await _declined_live(session, user):
            return []  # they said stop on a live listing: stay silent (§9.5 rule 7)
        return [Reply(t("received", lang))]
    thread, listing = found
    msg.thread_id, msg.listing_id, msg.simulated = thread.id, listing.id, thread.is_simulated
    thread.last_activity_at = deps.now()
    intent = result.intent
    assert intent is not None

    # 1. "stop" in any language: never message again, opt out of this commodity (§9.5 rule 7)
    if is_stop_message(msg.text_original or "", lang):
        await _stop(session, user, listing, thread, deps, outbox)
        return []
    # 2. hostility: count, pause the thread at the limit (an admin can resume it)
    if intent.sentiment == "hostile":
        thread.hostile_count += 1
        if thread.hostile_count >= HOSTILE_LIMIT:
            thread.status = "paused"
            _event(session, "hostile_pause", listing, thread, count=thread.hostile_count)
            return []
    if thread.agent_paused or thread.status == "paused":
        _event(session, "inbound_while_paused", listing, thread, message_id=str(msg.id))
        return []

    # 3. the winner answering our confirmation in words
    if listing.status == "closing" and listing.winner_thread_id == thread.id:
        if intent.kind == "accept":
            await confirm_deal(session, listing, thread, deps, outbox)
            return []
        if intent.kind in ("reject", "cancel"):
            await backed_out(session, listing, thread, deps, outbox)
            return []

    # 4. an offer (an "accept" without a price accepts our last ask)
    amount: int | None = None
    per_unit: str | None = None
    if intent.price and intent.price.amount_ngn:
        amount, per_unit = intent.price.amount_ngn, intent.price.per_unit
    elif intent.kind == "accept" and thread.last_agent_ask_ngn:
        amount, per_unit = thread.last_agent_ask_ngn, listing.unit
    if amount is None or intent.kind not in ("offer", "counter_offer", "vendor_quote", "accept", "other", "question"):
        if thread.status in ("invited", "countered"):
            thread.status = "engaged"  # they spoke; a follow-up would be nagging
        await send_act(session, listing, thread, user, Act(act="hold"), deps, outbox)
        return []
    norm = normalize_offer(amount, per_unit, listing)
    if norm is None:
        _event(session, "clarify_unit", listing, thread, amount=amount, per_unit=per_unit)
        await send_act(session, listing, thread, user, _lot_act(listing, "clarify"), deps, outbox)
        return []
    price, converted_from = norm
    session.add(Offer(thread_id=thread.id, by="counterparty", amount_ngn=price, unit=listing.unit or "",
                      converted_from=converted_from, conditions=intent.conditions, message_id=msg.id))
    if thread.best_offer_ngn is None or not at_least_as_good(_mode(listing), thread.best_offer_ngn, price):
        thread.best_offer_ngn = price
    thread.offer_unit = listing.unit
    thread.rounds += 1
    thread.status = "offer_made"
    _event(session, "offer_recorded", listing, thread, amount_ngn=price, said=amount, per_unit=per_unit,
           converted_from=converted_from)
    await session.flush()

    # 5. market first (it may close, possibly with this buyer), then this thread's move
    await evaluate(session, listing, deps, outbox)
    if listing.status != "active":
        if listing.winner_thread_id != thread.id and thread.status not in CLOSED_THREAD:
            await send_act(session, listing, thread, user, Act(act="hold"), deps, outbox)
        return []
    await _move(session, listing, thread, user, price, deps, outbox)
    return []


async def _move(session: AsyncSession, listing: Listing, thread: Thread, buyer: User, offer: int,
                deps: AgentDeps, outbox: Outbox) -> None:
    policy, mode = _policy(listing), _mode(listing)
    opening = listing.opening_ask_ngn or opening_price(mode, _limit(listing), listing.target_price_ngn)
    move = respond(mode=mode, offer_ngn=offer, thread_id=str(thread.id), opening_ngn=opening,
                   limit_ngn=_limit(listing), t=elapsed(listing, deps.now()), rounds=thread.rounds,
                   last_ask_ngn=thread.last_agent_ask_ngn, competing=await _competing(session, listing),
                   policy=policy)
    _event(session, "strategy", listing, thread, move=move.kind, price_ngn=move.price_ngn, reason=move.reason,
           competitor_offer_id=move.competitor.offer_id if move.competitor else None)
    if move.kind == "hold" and thread.last_agent_ask_ngn is not None \
            and at_least_as_good(mode, offer, thread.last_agent_ask_ngn):
        # they took the price we asked them for: that is our word, so close with them now
        # (a better live offer elsewhere still wins: the farmer gets the most)
        await _close_on_accept(session, listing, thread, buyer, offer, deps, outbox)
        return
    if move.kind == "hold":
        act = Act(act="hold")
    elif move.kind == "final":
        ask = current_ask(mode, opening, _limit(listing), elapsed(listing, deps.now()), policy)
        price = min(ask, thread.last_agent_ask_ngn) if thread.last_agent_ask_ngn and mode == "sell" else ask
        act = _lot_act(listing, "counter", price_ngn=price, reason="final_offer")
    else:
        comp = move.competitor
        act = _lot_act(listing, "counter", price_ngn=move.price_ngn, reason=move.reason,
                       competitor_price_ngn=comp.amount_ngn if comp else None,
                       references=ActReferences(competitor_offer_id=comp.offer_id if comp else None))
    await send_act(session, listing, thread, buyer, act, deps, outbox)


async def _close_on_accept(session: AsyncSession, listing: Listing, thread: Thread, buyer: User, offer: int,
                           deps: AgentDeps, outbox: Outbox) -> None:
    await _lock(session, listing)
    if listing.status != "active":
        return
    views, by_id, _, _ = await _views(session, listing)
    mode, limit = _mode(listing), _limit(listing)
    ranked = rank([v for v in views if acceptable(v, mode, limit) and v.risk_score < 0.7], mode, _policy(listing))
    best = ranked[0] if ranked else None
    if best and best.thread_id != str(thread.id) and not at_least_as_good(mode, offer, best.amount_ngn):
        _event(session, "accept_outbid", listing, thread, price_ngn=offer, best_thread=best.thread_id,
               best_ngn=best.amount_ngn)
        await begin_close(session, listing, by_id[best.thread_id], best.amount_ngn, deps, outbox)
        if listing.status == "closing":
            await send_act(session, listing, thread, buyer, Act(act="hold"), deps, outbox)
        return
    _event(session, "accepted_our_ask", listing, thread, price_ngn=offer)
    await begin_close(session, listing, thread, offer, deps, outbox)


async def _stop(session: AsyncSession, user: User, listing: Listing, thread: Thread, deps: AgentDeps,
                outbox: Outbox) -> None:
    was_winner = listing.status == "closing" and listing.winner_thread_id == thread.id
    thread.status = "declined"
    profile = await session.get(BuyerProfile, user.id)
    if profile is not None and listing.commodity_id and listing.commodity_id not in (profile.opted_out or []):
        profile.opted_out = [*(profile.opted_out or []), listing.commodity_id]
    _event(session, "stop", listing, thread, opted_out=listing.commodity_id)
    if was_winner:
        await _next_best(session, listing, deps, outbox)


# --- market ----------------------------------------------------------------------------------------

async def _lock(session: AsyncSession, listing: Listing) -> None:
    """Serialize market decisions per listing (§8.1: exactly one winner)."""
    await session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"listing:{listing.id}"})
    await session.refresh(listing)


async def _views(session: AsyncSession, listing: Listing) -> tuple[list[OfferView], dict[str, Thread], int, int]:
    """Live best offers, minus (shopper mode) vendors whose risk is >= EXCLUDE (§10)."""
    views, by_id, engaged, invited = await _views_all(session, listing)
    if _mode(listing) == "buy":
        views = [v for v in views if not (await _vendor_risk(session, listing, by_id[v.thread_id], views)).excluded]
    return views, by_id, engaged, invited


async def _views_all(session: AsyncSession, listing: Listing) -> tuple[list[OfferView], dict[str, Thread], int, int]:
    threads = (await session.execute(select(Thread).where(Thread.listing_id == listing.id))).scalars().all()
    by_id = {str(th.id): th for th in threads}
    best = {c.thread_id: c for c in await _competing(session, listing)}
    first_offer: dict[str, datetime] = {}
    for o, th in await _ledger(session, listing):
        if o.by == "counterparty":
            first_offer.setdefault(str(th.id), o.created_at)
    profiles = {p.user_id: p for p in (await session.execute(
        select(BuyerProfile).where(BuyerProfile.user_id.in_([th.counterparty_id for th in threads])))).scalars()}
    views = []
    for tid, c in best.items():
        th = by_id[tid]
        p = profiles.get(th.counterparty_id)
        speed = (first_offer[tid] - th.created_at).total_seconds() if tid in first_offer else 1e9
        views.append(OfferView(tid, c.amount_ngn, float(p.reliability_score) if p else 0.5,
                               bool(p.can_pickup) if p else False, speed))
    invited = sum(1 for th in threads if th.status != "declined")
    engaged = len(best)
    return views, by_id, engaged, invited


async def _vendor_risk(session: AsyncSession, listing: Listing, thread: Thread, views: list[OfferView]) -> risk.Risk:
    vendor = await session.get(User, thread.counterparty_id)
    assert vendor is not None
    profile = await session.get(VendorProfile, vendor.id)
    quote = next((v.amount_ngn for v in views if v.thread_id == str(thread.id)), None)
    others = [v.amount_ngn for v in views if v.thread_id != str(thread.id)]
    r = await risk.before_recommend(session, vendor, profile, thread.id, quote, others)
    if r.signals:
        _event(session, "risk_excluded" if r.excluded else "risk_scored", listing, thread, stage="recommend",
               score=r.score, signals=r.signals, evidence=r.evidence)
    return r


async def evaluate(session: AsyncSession, listing: Listing, deps: AgentDeps, outbox: Outbox,
                   *, at_deadline: bool = False) -> str | None:
    await _lock(session, listing)
    if listing.status != "active":
        return None
    views, by_id, engaged, invited = await _views(session, listing)
    t_now = 1.0 if at_deadline else elapsed(listing, deps.now())
    d = decide(views, _mode(listing), _limit(listing), listing.target_price_ngn, t_now, engaged, invited,
               _policy(listing))
    _event(session, "market_decide", listing, decision=d.decision, reason=d.reason, t=round(t_now, 3),
           engaged=engaged, invited=invited, best_thread=d.best.thread_id if d.best else None,
           best_ngn=d.best.amount_ngn if d.best else None)
    if d.decision == "close" and d.best:
        await begin_close(session, listing, by_id[d.best.thread_id], d.best.amount_ngn, deps, outbox)
    elif d.decision == "no_deal":
        await no_deal(session, listing, deps, outbox)
    return d.decision


async def begin_close(session: AsyncSession, listing: Listing, thread: Thread, price: int, deps: AgentDeps,
                      outbox: Outbox) -> None:
    buyer = await session.get(User, thread.counterparty_id)
    assert buyer is not None
    listing.status, listing.winner_thread_id = "closing", thread.id
    lang = buyer.preferred_language
    act = _lot_act(listing, "confirm", price_ngn=price, pickup=t("pickup_default", lang))
    buttons = [[Button(t("answer_yes", lang), f"deal:yes:{thread.id}"),
                Button(t("answer_no", lang), f"deal:no:{thread.id}")]]
    _event(session, "close_begin", listing, thread, price_ngn=price)
    if not await send_act(session, listing, thread, buyer, act, deps, outbox, buttons=buttons):
        listing.status, listing.winner_thread_id = "active", None
        return
    owner = await session.get(User, listing.owner_id)
    if owner is not None:  # the farmer hears it the moment a buyer agrees, not only after the deal
        ol = owner.preferred_language
        info = _lot_act(listing, "confirm", price_ngn=price, total_ngn=round(price * float(listing.quantity or 0)))
        key = "closing_owner_buy" if _mode(listing) == "buy" else "closing_owner"
        outbox.add(owner, Reply(t(key, ol, **slots(info, ol))))
    mins = _policy(listing).confirm_timeout_minutes
    if mins > 0:
        outbox.schedule("confirm_timeout", mins * 60, f"confirm:{thread.id}", thread_id=str(thread.id))


async def _confirmed_price(session: AsyncSession, thread: Thread) -> int | None:
    o = (await session.execute(select(Offer).where(Offer.thread_id == thread.id, Offer.by == "agent")
                               .order_by(Offer.created_at.desc()).limit(1))).scalar_one_or_none()
    return o.amount_ngn if o else None


async def confirm_deal(session: AsyncSession, listing: Listing, thread: Thread, deps: AgentDeps,
                       outbox: Outbox) -> bool:
    await _lock(session, listing)
    if listing.status != "closing" or listing.winner_thread_id != thread.id:
        return False
    price = await _confirmed_price(session, thread)
    if price is None or not acceptable(OfferView(str(thread.id), price), _mode(listing), _limit(listing)):
        _event(session, "deal_refused", listing, thread, price_ngn=price)
        return False
    qty = float(listing.quantity or 0)
    total = round(price * qty)
    deal = Deal(listing_id=listing.id, thread_id=thread.id, price_ngn=price, unit=listing.unit or "",
                quantity=qty, total_ngn=total, pickup_window=t("pickup_default", "en"))
    session.add(deal)
    await session.flush()
    if _mode(listing) == "sell":  # shopper items have no commodity: they don't feed market prices
        session.add(ReferencePriceRow(commodity_id=listing.commodity_id or "", unit=listing.unit or "",
                                      state=listing.state, price_ngn=price, source="deal", observed_on=date.today()))
    listing.status = "closed_won"
    _event(session, "deal_closed", listing, thread, price_ngn=price, total_ngn=total)
    buyer = await session.get(User, thread.counterparty_id)
    owner = await session.get(User, listing.owner_id)
    assert buyer is not None and owner is not None
    sheets = await _deal_sheets(session, deal, listing, thread, owner, buyer, deps)
    await send_act(session, listing, thread, buyer, _lot_act(listing, "accept", price_ngn=price), deps, outbox,
                   document=sheets.get(buyer.preferred_language))
    purchaser = owner if _mode(listing) == "buy" else buyer
    outbox.add(buyer, Reply(_next_steps(buyer, buyer is purchaser, listing)))
    thread.status = "accepted"
    await _release_others(session, listing, thread, deps, outbox)
    result = _lot_act(listing, "deal_result", price_ngn=price, total_ngn=total,
                      pickup=t("pickup_default", owner.preferred_language))
    reply = await say_to_owner(result, owner, listing, deps, session)
    if _mode(listing) == "buy":
        views, _, _, _ = await _views_all(session, listing)
        r = await _vendor_risk(session, listing, thread, views)
        if r.warn:
            reasons = ", ".join(t(f"risk_{k}", owner.preferred_language) for k in r.signals)
            reply.text += "\n\n" + t("risk_warning", owner.preferred_language, reasons=reasons)
    if doc := sheets.get(owner.preferred_language):
        reply.document, reply.document_name = doc
    outbox.add(owner, reply)
    outbox.add(owner, Reply(_next_steps(owner, owner is purchaser, listing)))
    pairs = ((owner, buyer), (buyer, owner))
    for party, other in pairs:  # numbers swap only now, after a confirmed deal (§9.5 rule 4)
        if party.phone:
            outbox.add(other, Reply(t("contact_forward", other.preferred_language, name=_name(party),
                                      phone=party.phone)))
            _event(session, "contact_shared", listing, thread, from_user=str(party.id))
    for party, _ in pairs:
        if not party.phone:
            outbox.add(party, Reply(t("share_phone_ask", party.preferred_language), request_contact=True))
    return True


def _next_steps(user: User, paying: bool, listing: Listing) -> str:
    """What happens after the handshake. Ọjà never handles money: the buyer pays the seller directly."""
    lang = user.preferred_language
    text = t("next_steps_buyer" if paying else "next_steps_seller", lang)
    if paying and _mode(listing) == "sell" and listing.location_text:
        text += "\n" + t("next_steps_where", lang, location=listing.location_text)
    return text


def _name(user: User) -> str:
    return (user.display_name or "").split(" ")[0] or "Ọjà user"


async def _deal_sheets(session: AsyncSession, deal: Deal, listing: Listing, thread: Thread, owner: User,
                       buyer: User, deps: AgentDeps) -> dict[str, tuple[bytes, str]]:
    """One sheet per party language; stored under deals/<id>/. Returns lang → (pdf, filename)."""
    data = DealSheetData(
        deal_id=str(deal.id), created_at=deps.now(), commodity_id=listing.commodity_id or "",
        quantity=float(deal.quantity), unit=deal.unit, price_ngn=deal.price_ngn, total_ngn=deal.total_ngn,
        location=listing.location_text or "", seller=Party(_name(owner), owner.phone),
        buyer=Party(_name(buyer), buyer.phone), conditions=list(deal.conditions or []),
        simulated=thread.is_simulated, item=listing.item_description or "")
    if _mode(listing) == "buy":  # the owner is the buyer; the counterparty (vendor) sells
        from dataclasses import replace as _replace

        data = _replace(data, seller=data.buyer, buyer=data.seller)
    out: dict[str, tuple[bytes, str]] = {}
    for lang in dict.fromkeys((owner.preferred_language, buyer.preferred_language)):
        files = build_sheet(data, lang)
        name = f"oja-deal-{str(deal.id)[:8]}-{lang}.pdf"
        if deps.storage is not None:
            base = f"deals/{deal.id}/{lang}"
            await deps.storage.put(f"{base}.pdf", files.pdf)
            await deps.storage.put(f"{base}.png", files.png)
            await deps.storage.put(f"{base}.txt", files.text.encode())
        out[lang] = (files.pdf, name)
    if deps.storage is not None:  # the public board's copy: owner language, no phone numbers (§5.2)
        from dataclasses import replace

        public = replace(data, seller=Party(data.seller.name), buyer=Party(data.buyer.name))
        await deps.storage.put(f"deals/{deal.id}/public.png", build_sheet(public, owner.preferred_language).png)
    deal.deal_sheet_path = f"deals/{deal.id}"
    _event(session, "deal_sheet", listing, thread, deal_id=str(deal.id), langs=list(out))
    return out


async def _release_others(session: AsyncSession, listing: Listing, keep: Thread | None, deps: AgentDeps,
                          outbox: Outbox) -> None:
    threads = (await session.execute(select(Thread).where(Thread.listing_id == listing.id))).scalars().all()
    for th in threads:
        if (keep is not None and th.id == keep.id) or th.status in CLOSED_THREAD:
            continue
        buyer = await session.get(User, th.counterparty_id)
        assert buyer is not None
        if th.status != "paused":
            await send_act(session, listing, th, buyer, _lot_act(listing, "release"), deps, outbox)
        th.status = "released"


async def backed_out(session: AsyncSession, listing: Listing, thread: Thread, deps: AgentDeps,
                     outbox: Outbox) -> None:
    await _lock(session, listing)
    if listing.status != "closing" or listing.winner_thread_id != thread.id:
        return
    thread.status = "declined"
    _event(session, "winner_backed_out", listing, thread)
    await _next_best(session, listing, deps, outbox)


async def _next_best(session: AsyncSession, listing: Listing, deps: AgentDeps, outbox: Outbox) -> None:
    listing.status, listing.winner_thread_id = "active", None
    views, by_id, _, _ = await _views(session, listing)
    mode, limit = _mode(listing), _limit(listing)
    ranked = rank([v for v in views if acceptable(v, mode, limit)], mode, _policy(listing))
    owner = await session.get(User, listing.owner_id)
    assert owner is not None
    outbox.add(owner, Reply(t("deal_backed_out", owner.preferred_language)))
    if ranked:
        await begin_close(session, listing, by_id[ranked[0].thread_id], ranked[0].amount_ngn, deps, outbox)
    elif elapsed(listing, deps.now()) >= 1.0:
        await no_deal(session, listing, deps, outbox)


async def no_deal(session: AsyncSession, listing: Listing, deps: AgentDeps, outbox: Outbox) -> None:
    """Nobody reached the floor. Buyers are kept warm while the owner chooses:
    more time, a lower price, or end (no answer = end, via the end_no_deal timer)."""
    listing.status = "closed_no_deal"
    _event(session, "no_deal", listing)
    owner = await session.get(User, listing.owner_id)
    assert owner is not None
    lg = owner.preferred_language
    buttons = [[Button(t("nodeal_extend", lg), f"nodeal:extend:{listing.id}")],
                [Button(t("nodeal_raise" if _mode(listing) == "buy" else "nodeal_lower", lg),
                        f"nodeal:lower:{listing.id}")],
                [Button(t("nodeal_end", lg), f"nodeal:end:{listing.id}")]]
    act = _lot_act(listing, "no_deal", price_ngn=_limit(listing))
    outbox.add(owner, await say_to_owner(act, owner, listing, deps, session, buttons))
    mins = _policy(listing).no_deal_answer_minutes
    if mins > 0:
        outbox.schedule("end_no_deal", mins * 60, f"end_no_deal:{listing.id}:{listing.deadline_at.timestamp()}",
                        listing_id=str(listing.id))


async def reopen(session: AsyncSession, listing: Listing, deps: AgentDeps, outbox: Outbox,
                 new_floor: int | None = None) -> None:
    policy = dict(listing.policy or {})
    policy.pop("awaiting_new_floor", None)
    listing.policy = policy
    if new_floor:
        listing.floor_price_ngn = new_floor
    now = deps.now()
    listing.status, listing.activated_at = "active", now
    listing.deadline_at = now + timedelta(hours=_policy(listing).deadline_hours)
    _event(session, "reopen", listing, new_floor=new_floor, deadline_at=listing.deadline_at.isoformat())
    schedule_deadline(listing, outbox, deps)
    owner = await session.get(User, listing.owner_id)
    assert owner is not None
    outbox.add(owner, Reply(t("market_reopened", owner.preferred_language)))


async def end_market(session: AsyncSession, listing: Listing, deps: AgentDeps, outbox: Outbox,
                     tell_owner: bool) -> None:
    policy = dict(listing.policy or {})
    policy.pop("awaiting_new_floor", None)
    listing.policy = policy
    _event(session, "market_ended", listing, by="owner" if tell_owner else "timer")
    await _release_others(session, listing, None, deps, outbox)
    if tell_owner:
        owner = await session.get(User, listing.owner_id)
        assert owner is not None
        outbox.add(owner, Reply(t("market_ended", owner.preferred_language)))


async def on_deadline(session: AsyncSession, listing_id: Any, deps: AgentDeps, outbox: Outbox) -> str | None:
    listing = await session.get(Listing, listing_id)
    if listing is None or listing.status != "active":
        return None
    return await evaluate(session, listing, deps, outbox, at_deadline=True)


async def _owner_nodeal_button(session: AsyncSession, user: User, data: str, deps: AgentDeps,
                               outbox: Outbox) -> list[Reply]:
    _, choice, lid = (data.split(":", 2) + ["", ""])[:3]
    listing = await session.get(Listing, lid) if lid else None
    if listing is None or listing.owner_id != user.id or listing.status != "closed_no_deal":
        return []
    if choice == "extend":
        await reopen(session, listing, deps, outbox)
    elif choice == "lower":
        listing.policy = {**(listing.policy or {}), "awaiting_new_floor": True}
        ask = "ask_budget" if _mode(listing) == "buy" else "ask_floor"
        outbox.add(user, await say_to_owner(_lot_act(listing, ask), user, listing, deps, session))
    elif choice == "end":
        await end_market(session, listing, deps, outbox, tell_owner=True)
    return []


async def on_owner_message(session: AsyncSession, user: User, intent: Intent | None, deps: AgentDeps,
                           outbox: Outbox) -> list[Reply] | None:
    """A new floor after the owner chose "lower my price". None = not for us (→ intake)."""
    listing = (await session.execute(
        select(Listing).where(Listing.owner_id == user.id, Listing.status == "closed_no_deal")
        .order_by(Listing.created_at.desc()).limit(1))).scalar_one_or_none()
    if listing is None or not (listing.policy or {}).get("awaiting_new_floor") or intent is None:
        return None
    money = intent.floor_price or intent.price
    if not money or not money.amount_ngn:
        return None
    await reopen(session, listing, deps, outbox, new_floor=money.amount_ngn)
    return []


async def on_contact(session: AsyncSession, user: User, phone: str, own: bool, deps: AgentDeps,
                     outbox: Outbox) -> list[Reply]:
    """A shared Telegram contact. Forwarded only to counterparties of this user's confirmed deals."""
    lang = user.preferred_language
    if not own:
        return [Reply(t("contact_not_own", lang), remove_keyboard=True)]
    user.phone = phone
    since = deps.now() - timedelta(days=7)
    rows = (await session.execute(
        select(Deal, Listing, Thread).join(Listing, Deal.listing_id == Listing.id)
        .join(Thread, Deal.thread_id == Thread.id)
        .where(Deal.created_at >= since, (Listing.owner_id == user.id) | (Thread.counterparty_id == user.id))
    )).all()
    for _deal, listing, thread in rows:
        other_id = thread.counterparty_id if listing.owner_id == user.id else listing.owner_id
        other = await session.get(User, other_id)
        if other is None:
            continue
        outbox.add(other, Reply(t("contact_forward", other.preferred_language, name=_name(user), phone=phone)))
        _event(session, "contact_shared", listing, thread, from_user=str(user.id))
    key = "contact_received" if rows else "contact_saved"
    return [Reply(t(key, lang), remove_keyboard=True)]


async def on_button(session: AsyncSession, user: User, data: str, deps: AgentDeps,
                    outbox: Outbox) -> list[Reply] | None:
    if data.startswith("nodeal:"):
        return await _owner_nodeal_button(session, user, data, deps, outbox)
    if not data.startswith("deal:"):
        return None
    _, answer, tid = (data.split(":", 2) + ["", ""])[:3]
    thread = await session.get(Thread, tid) if tid else None
    if thread is None or thread.counterparty_id != user.id:
        return []
    listing = await session.get(Listing, thread.listing_id)
    assert listing is not None
    if answer == "yes":
        await confirm_deal(session, listing, thread, deps, outbox)
    elif answer == "no":
        await backed_out(session, listing, thread, deps, outbox)
    return []
