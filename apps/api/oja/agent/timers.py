"""Timer handlers (spec §8.3). Each one re-checks state first, so a stale or
repeated timer is a no-op: handlers are idempotent and safe to run late."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import AgentEvent, Listing, Thread, User
from ..outbox import Outbox
from . import negotiation as neg
from .deps import AgentDeps
from .intake import say_to_owner

SLACK_S = 5  # timers may fire a little early


async def deadline(session: AsyncSession, deps: AgentDeps, outbox: Outbox, *, listing_id: str,
                   deadline: str) -> str | None:
    listing = await session.get(Listing, listing_id)
    if listing is None or listing.status != "active":
        return None
    if abs((listing.deadline_at - datetime.fromisoformat(deadline)).total_seconds()) > 1:
        return None  # the deadline moved (reopened); that deadline has its own timer
    return await neg.evaluate(session, listing, deps, outbox, at_deadline=True)


async def followup(session: AsyncSession, deps: AgentDeps, outbox: Outbox, *, thread_id: str) -> bool:
    thread = await session.get(Thread, thread_id)
    if thread is None or thread.status not in ("invited", "countered") or thread.agent_paused:
        return False  # they replied, declined, were released, or an admin paused it
    listing = await session.get(Listing, thread.listing_id)
    if listing is None or listing.status != "active":
        return False
    policy = neg._policy(listing)
    now = deps.now()
    if thread.last_activity_at and (now - thread.last_activity_at).total_seconds() < \
            policy.followup_after_minutes * 60 - SLACK_S:
        return False  # we spoke again since; that message set its own timer
    last = (await session.execute(select(func.max(AgentEvent.created_at)).where(
        AgentEvent.thread_id == thread.id, AgentEvent.node == "followup"))).scalar_one_or_none()
    if last is not None and (now - last).total_seconds() < policy.followup_min_gap_minutes * 60:
        return False  # §9.5 rule 6: at most one follow-up per silent thread per hour
    buyer = await session.get(User, thread.counterparty_id)
    assert buyer is not None
    act = neg._lot_act(listing, "followup")
    sent = await neg.send_act(session, listing, thread, buyer, act, deps, outbox)
    if sent:
        session.add(AgentEvent(listing_id=listing.id, thread_id=thread.id, node="followup",
                               decision={"at": now.isoformat()}, created_at=now))  # agent clock, for the rate rule
    return sent


async def confirm_timeout(session: AsyncSession, deps: AgentDeps, outbox: Outbox, *, thread_id: str) -> bool:
    thread = await session.get(Thread, thread_id)
    if thread is None:
        return False
    listing = await session.get(Listing, thread.listing_id)
    if listing is None:
        return False
    await neg._lock(session, listing)
    if listing.status != "closing" or listing.winner_thread_id != thread.id:
        return False
    thread.status = "timeout"
    session.add(AgentEvent(listing_id=listing.id, thread_id=thread.id, node="confirm_timeout", decision={}))
    await neg._next_best(session, listing, deps, outbox)
    return True


async def nudge_owner(session: AsyncSession, deps: AgentDeps, outbox: Outbox, *, listing_id: str,
                      n: str = "1") -> bool:
    listing = await session.get(Listing, listing_id)
    if listing is None or listing.status != "active":
        return False
    owner = await session.get(User, listing.owner_id)
    assert owner is not None
    buying = listing.mode == "buy"
    best = (await session.execute(select((func.min if buying else func.max)(Thread.best_offer_ngn)).where(
        Thread.listing_id == listing.id))).scalar_one_or_none()
    act = (neg._lot_act(listing, "status", price_ngn=best) if best else
           neg._lot_act(listing, "listing_started", price_ngn=listing.floor_price_ngn if buying else None))
    outbox.add(owner, await say_to_owner(act, owner, listing, deps, session))
    mins = neg._policy(listing).nudge_owner_minutes
    nxt = int(n) + 1
    if mins > 0 and listing.deadline_at - deps.now() > timedelta(minutes=mins):
        outbox.schedule("nudge_owner", mins * 60, f"nudge:{listing.id}:{nxt}", listing_id=str(listing.id), n=str(nxt))
    return True


async def end_no_deal(session: AsyncSession, deps: AgentDeps, outbox: Outbox, *, listing_id: str) -> bool:
    listing = await session.get(Listing, listing_id)
    if listing is None or listing.status != "closed_no_deal":
        return False
    open_threads = (await session.execute(select(Thread).where(
        Thread.listing_id == listing.id, Thread.status.not_in(neg.CLOSED_THREAD)))).scalars().all()
    if not open_threads:
        return False
    await neg.end_market(session, listing, deps, outbox, tell_owner=False)
    return True


JOBS: dict[str, Any] = {
    "deadline": deadline, "followup": followup, "confirm_timeout": confirm_timeout,
    "nudge_owner": nudge_owner, "end_no_deal": end_no_deal,
}
