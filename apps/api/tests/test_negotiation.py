"""Multi-buyer negotiation scenarios (spec §3.1 steps 4–9, §9, §21 acceptance) through the real
dispatcher + Postgres, with fake Telegram/Spitch/Claude and a controllable clock."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select

from oja.agent import negotiation, router
from oja.agent.acts import Act, ActReferences
from oja.agent.deps import AgentDeps
from oja.db.models import AgentEvent, BuyerProfile, Deal, Listing, Message, Offer, Thread, User
from oja.dispatch import Services, send
from oja.language.schemas import Intent, Money
from oja.outbox import Outbox
from oja.storage import LocalStorage
from tests.test_dispatch import HA_INTENT, HA_TEXT, FakeAdapter, FakeSpeech, ev, onboard_farmer
from tests.test_dispatch import dispatch as _dispatch
from tests.test_intake import SeqUnderstander

pytestmark = pytest.mark.asyncio
FLOOR = 30_000


class Clock:
    def __init__(self) -> None:
        self.now = datetime.now(UTC)

    def __call__(self) -> datetime:
        return self.now


def svc(tmp_path: Path, clock: Clock) -> tuple[Services, SeqUnderstander, AgentDeps]:
    und = SeqUnderstander()
    deps = router.deps_with_market(AgentDeps(renderer=None, now=clock))

    async def tts(text: str, lang: str) -> bytes:
        return b"OggS"

    s = Services(
        adapter=FakeAdapter(), speech=FakeSpeech(), understander=und, storage=LocalStorage(tmp_path),
        on_understood=lambda se, u, m, r, o: router.on_understood(se, u, m, r, o, deps),
        on_button=lambda se, u, d, o: router.on_button(se, u, d, o, deps), tts=tts,
    )
    return s, und, deps


async def add_buyer(session: Any, chat: str, lang: str, *, states: list[str] | None = None,
                    reliability: float = 0.5, opted_out: list[str] | None = None, commodity: str = "maize") -> User:
    u = User(channel="telegram", channel_user_id=chat, role="buyer", preferred_language=lang,
             consent_at=datetime.now(UTC), onboarding={"step": "done", "lang": lang})
    session.add(u)
    await session.flush()
    session.add(BuyerProfile(user_id=u.id, buyer_type="aggregator", commodities=[commodity],
                             states_served=states if states is not None else ["Kaduna"],
                             reliability_score=reliability, opted_out=opted_out or []))
    await session.flush()
    return u


def offer(lang: str, amount: int | None, per_unit: str | None = "bag_100kg", kind: str = "offer",
          sentiment: str = "neutral") -> Intent:
    return Intent(kind=kind, language_detected=lang, gloss_en="offer",  # type: ignore[arg-type]
                  price=Money(amount_ngn=amount, per_unit=per_unit, confidence=0.9) if amount else None,
                  sentiment=sentiment)  # type: ignore[arg-type]


async def say(session: Any, s: Services, und: SeqUnderstander, chat: str, intent: Intent, text: str = "...") -> None:
    und.q.append(intent)
    await _dispatch(session, s, ev("text", chat=chat, text=text))


def to(s: Services, chat: str) -> list[str]:
    return [txt for c, txt, _ in s.adapter.sent if c == chat]  # type: ignore[attr-defined]


async def thread_of(session: Any, user: User) -> Thread:
    return (await session.execute(select(Thread).where(Thread.counterparty_id == user.id))).scalar_one()


async def setup_market(session: Any, tmp_path: Path) -> tuple[Services, SeqUnderstander, AgentDeps, Clock,
                                                              dict[str, User]]:
    clock = Clock()
    s, und, deps = svc(tmp_path, clock)
    buyers = {
        "b1": await add_buyer(session, "b1", "yo", reliability=0.6),
        "b2": await add_buyer(session, "b2", "ig", reliability=0.5),
        "b3": await add_buyer(session, "b3", "pcm", reliability=0.9),
        "lagos": await add_buyer(session, "lagos", "en", states=["Lagos"]),
        "optout": await add_buyer(session, "optout", "en", opted_out=["maize"]),
        "rice": await add_buyer(session, "rice", "en", commodity="rice"),
    }
    und.q.append(HA_INTENT)
    await onboard_farmer(session, s)
    await _dispatch(session, s, ev("text", text=HA_TEXT))
    return s, und, deps, clock, buyers


async def the_listing(session: Any) -> Listing:
    li = (await session.execute(select(Listing))).scalar_one()
    await session.refresh(li)
    return li


async def test_outreach_matches_and_discloses_ai_in_each_language(session: Any, tmp_path: Path) -> None:
    s, _, _, _, _ = await setup_market(session, tmp_path)
    li = await the_listing(session)
    assert li.status == "active" and li.opening_ask_ngn == 36_000 and li.activated_at is not None
    threads = (await session.execute(select(Thread))).scalars().all()
    assert len(threads) == 3  # Lagos-only, opted-out and rice buyers are not contacted
    assert "olùrànlọ́wọ́ AI" in to(s, "b1")[0]  # Yoruba
    assert "onye enyemaka AI" in to(s, "b2")[0]  # Igbo
    assert "AI assistant" in to(s, "b3")[0]  # Pidgin
    assert not to(s, "lagos") and not to(s, "optout") and not to(s, "rice")
    assert all(str(FLOOR) not in t and "30,000" not in t for c in ("b1", "b2", "b3") for t in to(s, c))


async def test_full_market_closes_with_best_buyer(session: Any, tmp_path: Path) -> None:
    s, und, deps, clock, b = await setup_market(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=1)  # type: ignore[operator]

    await say(session, s, und, "b1", offer("yo", 28_000))  # below floor
    assert "₦36,000" in to(s, "b1")[-1]  # opening anchor, no competitor yet
    await say(session, s, und, "b2", offer("ig", 31_000))
    await say(session, s, und, "b1", offer("yo", 30_000))
    last = to(s, "b1")[-1]
    assert "₦31,000" in last  # b2's real offer, cited as leverage
    sent_act = (await session.execute(select(Message).where(Message.user_id == b["b1"].id, Message.direction == "out")
                                      .order_by(Message.created_at.desc()).limit(1))).scalar_one().act
    b2_offer = (await session.execute(select(Offer).where(Offer.thread_id == (await thread_of(session, b["b2"])).id,
                                                          Offer.by == "counterparty"))).scalar_one()
    assert sent_act["references"]["competitor_offer_id"] == str(b2_offer.id)
    await say(session, s, und, "b3", offer("pcm", 33_000))

    clock.now = li.deadline_at + timedelta(seconds=1)
    out = Outbox()
    assert await negotiation.on_deadline(session, li.id, deps, out) == "close"
    await send(s, ev("text", chat="sys"), [], None, out)
    assert "₦33,000" in to(s, "b3")[-1]
    th3 = await thread_of(session, b["b3"])
    await _dispatch(session, s, ev("button", chat="b3", button_data=f"deal:yes:{th3.id}"))

    li = await the_listing(session)
    deal = (await session.execute(select(Deal))).scalar_one()
    assert li.status == "closed_won" and li.winner_thread_id == th3.id
    assert (deal.price_ngn, deal.total_ngn, float(deal.quantity)) == (33_000, 660_000, 20.0)
    statuses = {c: (await thread_of(session, b[c])).status for c in ("b1", "b2", "b3")}
    assert statuses == {"b1": "released", "b2": "released", "b3": "accepted"}
    assert any("Albishir" in m and "₦660,000" in m for m in to(s, "77"))  # told when the buyer agreed
    result = next(m for m in to(s, "77") if "₦660,000" in m and "sayar" in m)
    assert "₦33,000" in result and "sayar" in result  # Hausa deal result with total
    docs = {(c, name[-7:]) for c, name, data in s.adapter.docs if data.startswith(b"%PDF")}  # type: ignore[attr-defined]
    assert docs == {("77", "-ha.pdf"), ("b3", "pcm.pdf")}  # Deal Sheet in each party's language
    assert "📞" in to(s, "77")[-1] and "📞" in to(s, "b3")[-1]  # phone swap offered only now
    await assert_honest(session, li)


async def assert_honest(session: Any, li: Listing) -> None:
    """Every agent price ≥ floor; every cited competitor offer is a real, other-thread ledger offer."""
    rows = (await session.execute(select(Message).where(Message.listing_id == li.id, Message.direction == "out")))
    for m in rows.scalars():
        act = m.act or {}
        if act.get("act") in ("counter", "confirm", "accept"):
            assert act["price_ngn"] >= FLOOR
        oid = (act.get("references") or {}).get("competitor_offer_id")
        if oid:
            o = await session.get(Offer, oid)
            assert o is not None and o.by == "counterparty" and o.thread_id != m.thread_id
            assert o.amount_ngn == act["competitor_price_ngn"]
    assert len((await session.execute(select(Deal))).scalars().all()) <= 1


async def test_winner_backs_out_next_best_accepts_in_words(session: Any, tmp_path: Path) -> None:
    s, und, deps, clock, b = await setup_market(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=1)  # type: ignore[operator]
    await say(session, s, und, "b2", offer("ig", 31_000))
    await say(session, s, und, "b3", offer("pcm", 33_000))
    clock.now = li.deadline_at + timedelta(seconds=1)
    out = Outbox()
    await negotiation.on_deadline(session, li.id, deps, out)
    await send(s, ev("text", chat="sys"), [], None, out)
    th3 = await thread_of(session, b["b3"])
    await _dispatch(session, s, ev("button", chat="b3", button_data=f"deal:no:{th3.id}"))
    li = await the_listing(session)
    th2 = await thread_of(session, b["b2"])
    assert li.status == "closing" and li.winner_thread_id == th2.id
    assert "₦31,000" in to(s, "b2")[-1]
    await say(session, s, und, "b2", offer("ig", None, kind="accept"))
    li = await the_listing(session)
    deal = (await session.execute(select(Deal))).scalar_one()
    assert li.status == "closed_won" and deal.price_ngn == 31_000 and deal.thread_id == th2.id
    await assert_honest(session, li)


async def test_stop_opts_out_and_silences(session: Any, tmp_path: Path) -> None:
    s, und, _, _, b = await setup_market(session, tmp_path)
    n_before = len(to(s, "b3"))
    await say(session, s, und, "b3", offer("pcm", None, kind="other"), text="abeg stop")
    th = await thread_of(session, b["b3"])
    prof = await session.get(BuyerProfile, b["b3"].id)
    await session.refresh(prof)
    assert th.status == "declined" and prof.opted_out == ["maize"]  # type: ignore[union-attr]
    assert len(to(s, "b3")) == n_before  # nothing sent back
    await say(session, s, und, "b3", offer("pcm", 40_000))
    assert len(to(s, "b3")) == n_before  # declined thread is closed: never messaged again


async def test_deadline_without_valid_offer_then_owner_ends(session: Any, tmp_path: Path) -> None:
    s, und, deps, clock, b = await setup_market(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=1)  # type: ignore[operator]
    await say(session, s, und, "b1", offer("yo", 25_000))
    clock.now = li.deadline_at + timedelta(seconds=1)
    out = Outbox()
    assert await negotiation.on_deadline(session, li.id, deps, out) == "no_deal"
    await send(s, ev("text", chat="sys"), [], None, out)
    li = await the_listing(session)
    assert li.status == "closed_no_deal" and not (await session.execute(select(Deal))).scalars().all()
    assert "₦30,000" in to(s, "77")[-1]  # owner may hear their own floor
    buttons = [b_.data for row in s.adapter.sent[-1][2].buttons for b_ in row]  # type: ignore[attr-defined]
    assert buttons == [f"nodeal:extend:{li.id}", f"nodeal:lower:{li.id}", f"nodeal:end:{li.id}"]
    assert "released" not in {(await thread_of(session, b[c])).status for c in ("b1", "b2", "b3")}  # kept warm
    await _dispatch(session, s, ev("button", button_data=f"nodeal:end:{li.id}"))
    assert {(await thread_of(session, b[c])).status for c in ("b1", "b2", "b3")} == {"released"}
    assert "Ẹ ṣé gan-an" in to(s, "b1")[-1]  # polite Yoruba release


async def test_total_price_converted_and_ambiguous_clarified(session: Any, tmp_path: Path) -> None:
    s, und, _, clock, b = await setup_market(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=1)  # type: ignore[operator]
    await say(session, s, und, "b3", offer("pcm", 620_000, per_unit="total"))
    o = (await session.execute(select(Offer).where(Offer.by == "counterparty"))).scalar_one()
    assert (o.amount_ngn, o.converted_from) == (31_000, "total")
    await say(session, s, und, "b2", offer("ig", 640_000, per_unit=None))
    assert "ọ bụ maka otu" in to(s, "b2")[-1]  # Igbo clarify: per bag or for all?
    assert len((await session.execute(select(Offer).where(Offer.by == "counterparty"))).scalars().all()) == 1


async def test_target_met_closes_early(session: Any, tmp_path: Path) -> None:
    clock = Clock()
    s, und, _ = svc(tmp_path, clock)
    for c, lg in (("b1", "yo"), ("b2", "ig"), ("b3", "pcm")):
        await add_buyer(session, c, lg)
    und.q.append(HA_INTENT.model_copy(update={"target_price": Money(amount_ngn=34_000, per_unit="bag_100kg",
                                                                    confidence=0.9)}))
    await onboard_farmer(session, s)
    await _dispatch(session, s, ev("text", text=HA_TEXT))
    if (await the_listing(session)).status == "awaiting_readback":  # target has no evidence span → read-back
        await _dispatch(session, s, ev("button", button_data="readback:yes"))
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=1)  # type: ignore[operator]
    await say(session, s, und, "b1", offer("yo", 31_000))
    await say(session, s, und, "b2", offer("ig", 32_000))
    assert (await the_listing(session)).status == "active"
    await say(session, s, und, "b3", offer("pcm", 34_000))  # third engaged buyer, at target
    li = await the_listing(session)
    assert li.status == "closing" and "₦34,000" in to(s, "b3")[-1]


async def test_guard_blocks_fabricated_competitor(session: Any, tmp_path: Path) -> None:
    s, _, deps, _, b = await setup_market(session, tmp_path)
    li = await the_listing(session)
    th = await thread_of(session, b["b1"])
    act = Act(act="counter", price_ngn=35_000, unit="bag_100kg", competitor_price_ngn=34_000,
              references=ActReferences(competitor_offer_id="00000000-0000-0000-0000-000000000000"))
    out = Outbox()
    assert await negotiation.send_act(session, li, th, b["b1"], act, deps, out) is False
    assert out.items == []
    ev_ = (await session.execute(select(AgentEvent).where(AgentEvent.node == "guard_blocked"))).scalar_one()
    assert ev_.decision["rule"] == "fabricated_offer"


async def test_hostile_buyer_paused_after_limit(session: Any, tmp_path: Path) -> None:
    s, und, _, _, b = await setup_market(session, tmp_path)
    for _ in range(negotiation.HOSTILE_LIMIT):
        await say(session, s, und, "b1", offer("yo", None, kind="other", sentiment="hostile"))
    assert (await thread_of(session, b["b1"])).status == "paused"
    n = len(to(s, "b1"))
    await say(session, s, und, "b1", offer("yo", 35_000))
    assert len(to(s, "b1")) == n


async def test_buyer_accepting_our_ask_closes_now_and_tells_both(session: Any, tmp_path: Path) -> None:
    """A buyer who says yes to our counter gets a confirmation at once (not a 6h wait), the farmer is
    told the same moment, and after the handshake both get next steps: pay the seller directly."""
    s, und, deps, clock, b = await setup_market(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=1)  # type: ignore[operator]
    await say(session, s, und, "b1", offer("yo", 28_000))
    assert "₦36,000" in to(s, "b1")[-1]
    await say(session, s, und, "b1", offer("yo", None, kind="accept"))  # "yes we can"
    li = await the_listing(session)
    th1 = await thread_of(session, b["b1"])
    assert li.status == "closing" and li.winner_thread_id == th1.id
    assert "₦36,000" in to(s, "b1")[-1]  # the confirmation, with Yes/No
    assert any("Albishir" in m and "₦36,000" in m and "₦720,000" in m for m in to(s, "77"))
    await _dispatch(session, s, ev("button", chat="b1", button_data=f"deal:yes:{th1.id}"))
    li = await the_listing(session)
    deal = (await session.execute(select(Deal))).scalar_one()
    assert li.status == "closed_won" and deal.price_ngn == 36_000
    assert any("san owó fún olùtà ní tààrà" in m for m in to(s, "b1"))  # Yoruba buyer: pay the seller direct
    assert any("Mai saye zai biya ka kai tsaye" in m for m in to(s, "77"))  # Hausa farmer: buyer pays you
    await assert_honest(session, li)


async def test_accept_loses_to_a_better_live_offer(session: Any, tmp_path: Path) -> None:
    s, und, deps, clock, b = await setup_market(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=1)  # type: ignore[operator]
    await say(session, s, und, "b1", offer("yo", 28_000))  # we ask b1 ₦36,000
    await say(session, s, und, "b3", offer("pcm", 37_000))  # above our ask: held for the market
    await say(session, s, und, "b1", offer("yo", None, kind="accept"))
    li = await the_listing(session)
    th3 = await thread_of(session, b["b3"])
    assert li.status == "closing" and li.winner_thread_id == th3.id  # the farmer gets the most
    assert "₦37,000" in to(s, "b3")[-1]
