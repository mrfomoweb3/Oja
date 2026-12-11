"""Day 5: timers (§8.3), Deal Sheet (§3.1 step 9), no-deal choices, phone exchange after a deal."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select

from oja.agent.deps import AgentDeps
from oja.channels.base import InboundEvent
from oja.db.models import AgentEvent, BuyerProfile, Deal, User
from oja.dispatch import Services
from oja.jobs import InProcessScheduler, run_job
from oja.outbox import Job
from oja.storage import LocalStorage
from tests.test_dispatch import dispatch as _dispatch
from tests.test_dispatch import ev
from tests.test_negotiation import Clock, offer, say, setup_market, the_listing, thread_of, to

pytestmark = pytest.mark.asyncio


class FakeScheduler:
    def __init__(self) -> None:
        self.jobs: list[Job] = []

    async def schedule(self, job: Job) -> None:
        self.jobs.append(job)

    def named(self, name: str) -> list[Job]:
        return [j for j in self.jobs if j.name == name]


async def fresh(session: Any, tmp_path: Path) -> tuple[Services, Any, AgentDeps, Clock, dict[str, User],
                                                        FakeScheduler]:
    """Market with a recording scheduler attached from the start, and Deal Sheet storage."""
    import tests.test_negotiation as tn

    sched = FakeScheduler()
    orig = tn.svc

    def svc_with(tmp: Path, clock: Clock) -> Any:
        s, und, deps = orig(tmp, clock)
        s.scheduler = sched
        deps.storage = LocalStorage(tmp / "store")
        return s, und, deps

    tn.svc = svc_with
    try:
        s, und, deps, clock, b = await setup_market(session, tmp_path)
    finally:
        tn.svc = orig
    return s, und, deps, clock, b, sched


async def test_activation_schedules_deadline_and_followups(session: Any, tmp_path: Path) -> None:
    _, _, _, _, _, sched = await fresh(session, tmp_path)
    li = await the_listing(session)
    [dl] = sched.named("deadline")
    assert dl.kwargs == {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()}
    assert len(sched.named("followup")) == 3  # one per invited buyer
    assert all(j.delay_s == 90 for j in sched.named("followup"))  # demo policy: 1.5 min


async def test_followup_once_for_silent_buyer_only(session: Any, tmp_path: Path) -> None:
    s, und, deps, clock, b, sched = await fresh(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=30)  # type: ignore[operator]
    await say(session, s, und, "b2", offer("ig", 31_000))  # b2 answers; b1 stays silent
    t1 = await thread_of(session, b["b1"])
    t2 = await thread_of(session, b["b2"])
    clock.now = li.activated_at + timedelta(seconds=95)  # type: ignore[operator]
    n1, n2 = len(to(s, "b1")), len(to(s, "b2"))
    assert await run_job(session, s, deps, "followup", {"thread_id": str(t1.id)}) is True
    assert "Ṣé ẹ ṣì nífẹ̀ẹ́" in to(s, "b1")[-1] and len(to(s, "b1")) == n1 + 1
    # b2 was countered at t=30s: their own timer is not due yet
    assert await run_job(session, s, deps, "followup", {"thread_id": str(t2.id)}) is False
    # the same silent thread again, later but within the hour: rate rule blocks it
    clock.now += timedelta(minutes=5)
    t1.last_activity_at = clock.now - timedelta(minutes=3)
    assert await run_job(session, s, deps, "followup", {"thread_id": str(t1.id)}) is False
    assert len(to(s, "b1")) == n1 + 1 and len(to(s, "b2")) == n2


async def test_stale_deadline_is_noop_and_real_one_closes(session: Any, tmp_path: Path) -> None:
    s, und, deps, clock, b, _ = await fresh(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=5)  # type: ignore[operator]
    await say(session, s, und, "b3", offer("pcm", 33_000))
    stale = (li.deadline_at - timedelta(minutes=10)).isoformat()
    assert await run_job(session, s, deps, "deadline", {"listing_id": str(li.id), "deadline": stale}) is None
    clock.now = li.deadline_at + timedelta(seconds=1)
    res = await run_job(session, s, deps, "deadline", {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()})
    assert res == "close" and (await the_listing(session)).status == "closing"
    # running it twice does nothing more
    assert await run_job(session, s, deps, "deadline",
                         {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()}) is None


async def test_confirm_timeout_moves_to_next_best(session: Any, tmp_path: Path) -> None:
    s, und, deps, clock, b, sched = await fresh(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=5)  # type: ignore[operator]
    await say(session, s, und, "b2", offer("ig", 31_000))
    await say(session, s, und, "b3", offer("pcm", 33_000))
    clock.now = li.deadline_at + timedelta(seconds=1)
    await run_job(session, s, deps, "deadline", {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()})
    t3 = await thread_of(session, b["b3"])
    assert sched.named("confirm_timeout")[-1].kwargs == {"thread_id": str(t3.id)}
    assert await run_job(session, s, deps, "confirm_timeout", {"thread_id": str(t3.id)}) is True
    li = await the_listing(session)
    t2 = await thread_of(session, b["b2"])
    assert (await thread_of(session, b["b3"])).status == "timeout"
    assert li.status == "closing" and li.winner_thread_id == t2.id and "₦31,000" in to(s, "b2")[-1]
    # a late "yes" from the timed-out buyer cannot create a deal
    await _dispatch(session, s, ev("button", chat="b3", button_data=f"deal:yes:{t3.id}"))
    assert not (await session.execute(select(Deal))).scalars().all()


async def test_deal_sheet_stored_and_simulated_badge(session: Any, tmp_path: Path) -> None:
    s, und, deps, clock, b, _ = await fresh(session, tmp_path)
    prof = await session.get(BuyerProfile, b["b3"].id)
    li = await the_listing(session)
    t3 = await thread_of(session, b["b3"])
    t3.is_simulated = True  # a demo buyer
    prof.is_demo = True  # type: ignore[union-attr]
    clock.now = li.activated_at + timedelta(seconds=5)  # type: ignore[operator]
    await say(session, s, und, "b3", offer("pcm", 33_000))
    clock.now = li.deadline_at + timedelta(seconds=1)
    await run_job(session, s, deps, "deadline", {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()})
    await _dispatch(session, s, ev("button", chat="b3", button_data=f"deal:yes:{t3.id}"))
    deal = (await session.execute(select(Deal))).scalar_one()
    root = tmp_path / "store" / "deals" / str(deal.id)
    assert deal.deal_sheet_path == f"deals/{deal.id}"
    assert {p.name for p in root.iterdir()} == {"ha.pdf", "ha.png", "ha.txt", "pcm.pdf", "pcm.png", "pcm.txt", "public.png"}
    text = (root / "ha.txt").read_text()
    assert "SIMULATED" in text and "₦33,000" in text and "₦660,000" in text and "Ọjà ba ya karɓar kuɗi" in text


async def test_no_deal_lower_price_reopens_with_new_floor(session: Any, tmp_path: Path) -> None:
    s, und, deps, clock, b, sched = await fresh(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=5)  # type: ignore[operator]
    await say(session, s, und, "b2", offer("ig", 28_000))
    clock.now = li.deadline_at + timedelta(seconds=1)
    await run_job(session, s, deps, "deadline", {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()})
    assert sched.named("end_no_deal")
    await _dispatch(session, s, ev("button", button_data=f"nodeal:lower:{li.id}"))
    assert (await the_listing(session)).policy.get("awaiting_new_floor") is True
    await say(session, s, und, "77", offer("ha", 28_000, kind="set_policy"), text="dubu ashirin da takwas")
    li = await the_listing(session)
    assert li.status == "active" and li.floor_price_ngn == 28_000 and "awaiting_new_floor" not in li.policy
    assert li.deadline_at > clock.now and sched.named("deadline")[-1].kwargs["deadline"] == li.deadline_at.isoformat()
    # the old end_no_deal timer finds an active listing: no-op
    assert await run_job(session, s, deps, "end_no_deal", {"listing_id": str(li.id)}) is False


async def test_no_deal_unanswered_releases_buyers(session: Any, tmp_path: Path) -> None:
    s, und, deps, clock, b, _ = await fresh(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.deadline_at + timedelta(seconds=1)
    await run_job(session, s, deps, "deadline", {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()})
    assert await run_job(session, s, deps, "end_no_deal", {"listing_id": str(li.id)}) is True
    assert {(await thread_of(session, b[c])).status for c in ("b1", "b2", "b3")} == {"released"}
    assert await run_job(session, s, deps, "end_no_deal", {"listing_id": str(li.id)}) is False


def contact_ev(chat: str, phone: str, own: bool) -> InboundEvent:
    e = ev("text", chat=chat, text=phone)
    e.extra = {"contact": True, "own_contact": own}
    return e


async def test_phone_forwarded_only_after_deal(session: Any, tmp_path: Path) -> None:
    from oja.agent import negotiation

    s, und, deps, clock, b, _ = await fresh(session, tmp_path)
    s.on_contact = lambda se, u, p, o, ob: negotiation.on_contact(se, u, p, o, deps, ob)
    # before any deal: saved, sent to nobody
    await _dispatch(session, s, contact_ev("b3", "+2348000000003", True))
    assert "keep your number" in to(s, "b3")[-1] and not any("+234800" in m for m in to(s, "77"))
    # someone else's contact card is refused
    await _dispatch(session, s, contact_ev("b1", "+2348099999999", False))
    assert (await session.get(User, b["b1"].id)).phone is None  # type: ignore[union-attr]
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=5)  # type: ignore[operator]
    await say(session, s, und, "b3", offer("pcm", 33_000))
    clock.now = li.deadline_at + timedelta(seconds=1)
    await run_job(session, s, deps, "deadline", {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()})
    t3 = await thread_of(session, b["b3"])
    await _dispatch(session, s, ev("button", chat="b3", button_data=f"deal:yes:{t3.id}"))
    assert "📞" in to(s, "77")[-1]  # farmer has no phone yet: asked to share
    assert not any("📞" in m for m in to(s, "b3")[-1:])  # buyer's phone known: already on the sheet
    await _dispatch(session, s, contact_ev("77", "+2348011111111", True))
    assert to(s, "b3")[-1] == "Ọjà user number: +2348011111111"  # Pidgin; farmer has no display name
    assert not any("+2348011111111" in m for c in ("b1", "b2") for m in to(s, c))  # losers never see it


async def test_inprocess_scheduler_dedupes_and_runs(session: Any) -> None:
    ran: list[str] = []

    import oja.jobs as jobs

    async def fake_run(services: Any, deps: Any, name: str, kwargs: dict[str, str]) -> None:
        ran.append(kwargs["k"])

    orig = jobs.run_job_in_new_session
    jobs.run_job_in_new_session = fake_run  # type: ignore[assignment]
    try:
        sch = InProcessScheduler(lambda: None, AgentDeps())
        await sch.schedule(Job("followup", 0.01, "k1", {"k": "a"}))
        await sch.schedule(Job("followup", 0.01, "k1", {"k": "b"}))  # same key: ignored
        await sch.schedule(Job("followup", 0.01, "k2", {"k": "c"}))
        await asyncio.sleep(0.1)
    finally:
        jobs.run_job_in_new_session = orig
    assert sorted(ran) == ["a", "c"]


async def test_admin_paused_thread_gets_no_followup(session: Any, tmp_path: Path) -> None:
    s, _, deps, clock, b, _ = await fresh(session, tmp_path)
    li = await the_listing(session)
    t1 = await thread_of(session, b["b1"])
    t1.agent_paused = True
    clock.now = li.activated_at + timedelta(minutes=2)  # type: ignore[operator]
    assert await run_job(session, s, deps, "followup", {"thread_id": str(t1.id)}) is False
    assert not (await session.execute(select(AgentEvent).where(AgentEvent.node == "followup"))).scalars().all()

