"""Shopper mode (spec §3.4) + vendor risk score (§10): the same engine in "buy" mode."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select

from oja.db.models import AgentEvent, Deal, Listing, Report, Thread, User, VendorProfile
from oja.jobs import run_job
from oja.language.schemas import Intent, Money
from oja.market import risk
from oja.market.matching import category_match
from tests.test_dispatch import dispatch as _dispatch
from tests.test_dispatch import ev
from tests.test_negotiation import Clock, say, svc, to

BUDGET = 250_000


@pytest.mark.asyncio
async def add_shopper(session: Any, chat: str = "shop1", lang: str = "pcm") -> User:
    u = User(channel="telegram", channel_user_id=chat, role="shopper", preferred_language=lang,
             display_name="Ada", location_text="Ikeja", state="Lagos", consent_at=datetime.now(UTC),
             onboarding={"step": "done", "lang": lang})
    session.add(u)
    await session.flush()
    return u


@pytest.mark.asyncio
async def add_vendor(session: Any, chat: str, name: str, *, categories: list[str], account: str | None = None,
                     years: float = 3, state: str | None = "Lagos", lang: str = "en") -> User:
    u = User(channel="telegram", channel_user_id=chat, role="vendor", preferred_language=lang, display_name=name,
             state=state, consent_at=datetime.now(UTC), onboarding={"step": "done", "lang": lang})
    session.add(u)
    await session.flush()
    session.add(VendorProfile(user_id=u.id, categories=categories, account_name=account or name,
                              social_handle=None, years_active=years, is_demo=True))
    await session.flush()
    return u


def shop(item: str | None, budget: int | None, lang: str = "pcm") -> Intent:
    return Intent(kind="shopper_request", language_detected=lang, gloss_en=f"I want {item}",  # type: ignore[arg-type]
                  commodity_raw=item, floor_price=Money(amount_ngn=budget, per_unit="total", confidence=0.95)
                  if budget else None, field_confidence={"floor_price": 0.95})


def quote(amount: int) -> Intent:
    return Intent(kind="vendor_quote", language_detected="en", gloss_en="quote",
                  price=Money(amount_ngn=amount, per_unit=None, confidence=0.9))


@pytest.mark.asyncio
async def market(session: Any, tmp_path: Path) -> tuple[Any, Any, Any, Clock, dict[str, User]]:
    clock = Clock()
    s, und, deps = svc(tmp_path, clock)
    v = {
        "honest": await add_vendor(session, "v1", "Tunde Gadgets", categories=["phones", "laptops"],
                                   account="Tunde Adeyemi"),
        "plain": await add_vendor(session, "v2", "Bola Phones", categories=["phones"]),
        "risky": await add_vendor(session, "v3", "Gadget Plug", categories=["phones"], account="Chinedu Okafor",
                                  years=0.1),  # name mismatch + new: 0.5 before any message
        "reported": await add_vendor(session, "v4", "Cheap Phones", categories=["phones"], account="John Doe",
                                     years=0.1),
        "shoes": await add_vendor(session, "v5", "Kicks Lagos", categories=["shoes"]),
        "abuja": await add_vendor(session, "v6", "Abuja Phones", categories=["phones"], state="FCT"),
    }
    session.add(Report(reported_user_id=v["reported"].id, reason="never delivered"))  # 0.3 + 0.3 + 0.2 = 0.8
    await session.flush()
    await add_shopper(session)
    await say(session, s, und, "shop1", shop("iPhone 12 128GB", BUDGET), text="I wan buy iPhone 12, 250k max")
    return s, und, deps, clock, v


@pytest.mark.asyncio
async def the_listing(session: Any) -> Listing:
    li = (await session.execute(select(Listing))).scalar_one()
    await session.refresh(li)
    return li


@pytest.mark.asyncio
async def test_shopper_request_starts_a_buy_market_with_screened_vendors(session: Any, tmp_path: Path) -> None:
    s, _, _, _, v = await market(session, tmp_path)
    li = await the_listing(session)
    assert (li.mode, li.status, li.item_description, li.floor_price_ngn, li.unit) == (
        "buy", "active", "iPhone 12 128GB", BUDGET, "piece")
    assert li.opening_ask_ngn == 187_000  # 75% of the budget, rounded down to ₦1,000 (buy mode)
    assert "₦250,000" in to(s, "shop1")[-1]  # "asking sellers ... no pass ₦250,000" (Pidgin)
    for chat in ("v1", "v2", "v3"):
        first = to(s, chat)[0]
        assert "AI assistant helping Ada buy iPhone 12 128GB" in first
        assert "250,000" not in first  # the budget is never told to vendors
    assert not to(s, "v4")  # reported + mismatch + new: 0.8, screened out before inviting
    assert not to(s, "v5") and not to(s, "v6")  # wrong category / other state
    ev_ = (await session.execute(select(AgentEvent).where(AgentEvent.node == "risk_excluded"))).scalars().all()
    assert [e.decision["stage"] for e in ev_] == ["invite"] and ev_[0].decision["score"] == 0.8


@pytest.mark.asyncio
async def test_cheapest_risky_vendor_is_excluded_and_best_safe_deal_wins(session: Any, tmp_path: Path) -> None:
    s, und, deps, clock, v = await market(session, tmp_path)
    li = await the_listing(session)
    await say(session, s, und, "v1", quote(240_000), text="240k")
    await say(session, s, und, "v2", quote(230_000), text="230k last price")
    await say(session, s, und, "v3", quote(120_000),
              text="120k. Pay now or lose it, transfer only, no pay on delivery")
    clock.now = li.deadline_at
    await run_job(session, s, deps, "deadline", {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()})
    li = await the_listing(session)
    winner = await session.get(Thread, li.winner_thread_id)
    assert winner is not None and winner.counterparty_id == v["plain"].id  # ₦230,000, not the ₦120,000 risky quote
    risky = (await session.execute(select(AgentEvent).where(
        AgentEvent.node == "risk_excluded", AgentEvent.thread_id.is_not(None)))).scalars().first()
    assert risky is not None and set(risky.decision["signals"]) == {
        "name_mismatch", "new_account", "low_price", "pressure", "no_pod"}
    await _dispatch(session, s, ev("button", chat="v2", button_data=f"deal:yes:{winner.id}"))
    deal = (await session.execute(select(Deal))).scalar_one()
    assert deal.price_ngn == 230_000 and deal.total_ngn == 230_000
    shopper_msgs = to(s, "shop1")
    assert any("iPhone 12 128GB for ₦230,000" in m for m in shopper_msgs)
    assert not any("Risk signs" in m for m in shopper_msgs)  # the winner has no risk signs
    assert "we buy from another seller" not in " ".join(to(s, "v2"))
    assert any("another seller" in m for m in to(s, "v1"))  # released, in buy-mode words


@pytest.mark.asyncio
async def test_winner_with_risk_signs_comes_with_a_warning(session: Any, tmp_path: Path) -> None:
    clock = Clock()
    s, und, deps = svc(tmp_path, clock)
    risky = await add_vendor(session, "v3", "Gadget Plug", categories=["phones"], account="Chinedu Okafor", years=0.1)
    await add_shopper(session, lang="en")
    await say(session, s, und, "shop1", shop("android phone", 200_000, "en"), text="android phone, 200k max")
    li = await the_listing(session)
    await say(session, s, und, "v3", quote(190_000), text="190k")
    clock.now = li.deadline_at
    await run_job(session, s, deps, "deadline", {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()})
    li = await the_listing(session)
    await _dispatch(session, s, ev("button", chat="v3", button_data=f"deal:yes:{li.winner_thread_id}"))
    last = to(s, "shop1")
    warning = next(m for m in last if "Risk signs" in m)
    assert "bank account name doesn't match" in warning and "less than 3 months" in warning
    assert "scam" not in warning.lower()  # a signal, not a verdict (§10)
    assert risky.id is not None


@pytest.mark.asyncio
async def test_shopper_is_asked_for_missing_item_then_budget(session: Any, tmp_path: Path) -> None:
    clock = Clock()
    s, und, _ = svc(tmp_path, clock)
    await add_shopper(session, lang="en")
    await say(session, s, und, "shop1", shop(None, None, "en"), text="I want to buy something")
    assert to(s, "shop1")[-1] == "What would you like to buy?"
    await say(session, s, und, "shop1", shop("laptop", None, "en"), text="a laptop")
    assert to(s, "shop1")[-1] == "What is the most you're willing to pay?"
    await say(session, s, und, "shop1", shop(None, 400_000, "en"), text="400k")
    li = await the_listing(session)
    assert (li.status, li.item_description, li.floor_price_ngn) == ("active", "laptop", 400_000)
    assert "couldn't find a seller" in to(s, "shop1")[-1]  # no laptop vendors registered


# --- risk score units ---------------------------------------------------------------------------

def test_name_mismatch() -> None:
    assert not risk.name_mismatch("Tunde Adeyemi", "Tunde Gadgets")
    assert not risk.name_mismatch("ADEYEMI TUNDE", "Gadgets by Tunde")
    assert risk.name_mismatch("Chinedu Okafor", "Gadget Plug", "@gadgetplug")
    assert not risk.name_mismatch("Chinedu Okafor", "Gadget Plug", "@chinedu_okafor")  # handle matches
    assert not risk.name_mismatch(None, "Gadget Plug")  # unknown is not a mismatch
    assert not risk.name_mismatch("Ọlá Ventures Ltd", "Ola Stores")  # diacritics + company words


def test_phrases_and_price_signal() -> None:
    assert risk.phrases(["Pay NOW or lose it!!"], risk.PRESSURE) == ["pay now", "or lose it"]
    assert risk.phrases(["Abeg na transfer only o"], risk.PRESSURE)
    assert risk.phrases(["sorry, no pay on delivery"], risk.NO_POD)
    assert not risk.phrases(["you can pay when it arrives"], risk.PRESSURE + risk.NO_POD)
    assert risk.price_signal(100, [200, 240])
    assert not risk.price_signal(150, [200, 240])
    assert not risk.price_signal(10, [200])  # one other quote is not a market


def test_score_thresholds() -> None:
    assert risk.score(["name_mismatch", "new_account"]).warn
    assert not risk.score(["name_mismatch", "new_account"]).excluded
    assert risk.score(["name_mismatch", "new_account", "reported"]).excluded
    assert risk.score(list(risk.WEIGHTS)).score == 1.0


def test_category_match() -> None:
    assert category_match("iPhone 12 128GB", ["phones"])
    assert category_match("3 × bags of cement", ["building materials", "cement"])
    assert not category_match("laptop", ["phones"])
