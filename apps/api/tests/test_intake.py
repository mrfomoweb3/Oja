"""Intake flow (spec §3.1 steps 2–3, §6.7) through the real dispatcher + Postgres."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select

from oja.agent import intake
from oja.db.models import Listing, ReferencePrice
from oja.dispatch import Services
from oja.language.schemas import Intent, Money
from oja.storage import LocalStorage
from tests.test_dispatch import HA_INTENT, HA_TEXT, FakeAdapter, FakeSpeech, ev, onboard_farmer
from tests.test_dispatch import dispatch as _dispatch

pytestmark = pytest.mark.asyncio


class SeqUnderstander:
    """Returns the queued intents in order."""

    def __init__(self, *intents: Intent) -> None:
        self.q = list(intents)

    async def understand(self, ctx: Any) -> Any:
        from oja.language.understand import UnderstandResult

        return UnderstandResult(self.q.pop(0), "understand-v1", "fake", 5, 0.001)


def svc(tmp_path: Path, *intents: Intent, tts_fail: bool = False) -> tuple[Services, list[Listing]]:
    started: list[Listing] = []

    async def on_active(session: Any, listing: Listing, outbox: Any) -> None:
        started.append(listing)

    async def tts(text: str, lang: str) -> bytes:
        if tts_fail:
            raise RuntimeError("spitch down")
        return b"OggS-fake"

    deps = intake.IntakeDeps(renderer=None, on_listing_active=on_active)
    s = Services(
        adapter=FakeAdapter(), speech=FakeSpeech(), understander=SeqUnderstander(*intents),
        storage=LocalStorage(tmp_path),
        on_understood=lambda se, u, m, r, o: intake.on_understood(se, u, m, r, deps, o),
        on_button=lambda se, u, d, o: intake.on_button(se, u, d, deps, o), tts=tts,
    )
    return s, started


async def listing(session: Any) -> Listing:
    return (await session.execute(select(Listing))).scalar_one()


async def test_clean_listing_goes_active_with_hausa_voice_reply(session: Any, tmp_path: Path) -> None:
    s, started = svc(tmp_path, HA_INTENT)
    await onboard_farmer(session, s)
    await _dispatch(session, s, ev("text", text=HA_TEXT))
    li = await listing(session)
    assert (li.status, li.commodity_id, float(li.quantity), li.unit, li.floor_price_ngn) == (
        "active", "maize", 20.0, "bag_100kg", 30_000)
    assert li.state == "Kaduna" and li.share_token and started == [li]
    text = s.adapter.sent[-1][1]  # type: ignore[attr-defined]
    assert "masara" in text and "buhu" in text  # Hausa, from the template
    assert s.adapter.voices == [b"OggS-fake"]  # type: ignore[attr-defined]


async def test_low_confidence_reads_back_then_yes_activates(session: Any, tmp_path: Path) -> None:
    shaky = HA_INTENT.model_copy(update={"field_confidence": {**HA_INTENT.field_confidence, "quantity": 0.5}})
    s, started = svc(tmp_path, shaky)
    await onboard_farmer(session, s)
    await _dispatch(session, s, ev("text", text=HA_TEXT))
    li = await listing(session)
    assert li.status == "awaiting_readback" and not started
    _, text, reply = s.adapter.sent[-1]  # type: ignore[attr-defined]
    assert "₦30,000" in text and reply and [b.data for b in reply.buttons[0]] == ["readback:yes", "readback:no"]
    await _dispatch(session, s, ev("button", button_data="readback:yes"))
    await session.refresh(li)
    assert li.status == "active" and started == [li]


async def test_readback_no_then_correction(session: Any, tmp_path: Path) -> None:
    shaky = HA_INTENT.model_copy(update={"field_confidence": {**HA_INTENT.field_confidence, "floor_price": 0.4}})
    corrected = HA_INTENT.model_copy(update={"quantity": 25.0})
    s, _ = svc(tmp_path, shaky, corrected)
    await onboard_farmer(session, s)
    await _dispatch(session, s, ev("text", text=HA_TEXT))
    await _dispatch(session, s, ev("button", button_data="readback:no"))
    li = await listing(session)
    assert li.status == "draft"
    await _dispatch(session, s, ev("text", text=HA_TEXT.replace("ashirin", "ashirin da biyar")))
    await session.refresh(li)
    assert float(li.quantity) == 25 and li.status == "active"


async def test_missing_floor_is_asked_then_filled(session: Any, tmp_path: Path) -> None:
    no_floor = HA_INTENT.model_copy(update={"floor_price": None})
    reply = Intent(kind="set_policy", language_detected="ha", gloss_en="30 thousand",
                   floor_price=Money(amount_ngn=30_000, confidence=0.9))
    s, started = svc(tmp_path, no_floor, reply)
    await onboard_farmer(session, s)
    await _dispatch(session, s, ev("text", text="Ina da buhu ashirin na masara a Zaria."))
    li = await listing(session)
    assert li.status == "draft" and li.floor_price_ngn is None
    assert "farashi" in s.adapter.sent[-1][1]  # type: ignore[attr-defined]  (asks for the floor, in Hausa)
    await _dispatch(session, s, ev("text", text="naira dubu talatin"))
    await session.refresh(li)
    assert li.floor_price_ngn == 30_000 and li.status == "active" and started


async def test_price_sanity_vs_reference_forces_readback(session: Any, tmp_path: Path) -> None:
    session.add(ReferencePrice(commodity_id="maize", unit="bag_100kg", state="Kaduna", price_ngn=32_000,
                               source="manual", observed_on=date(2026, 12, 1)))
    cheap = HA_INTENT.model_copy(update={"floor_price": Money(amount_ngn=3_000, confidence=0.95)})
    s, _ = svc(tmp_path, cheap)
    await onboard_farmer(session, s)
    await _dispatch(session, s, ev("text", text="Ina da buhu ashirin na masara a Zaria, ba ƙasa da naira dubu uku ba"))
    li = await listing(session)
    assert li.status == "awaiting_readback" and "₦3,000" in s.adapter.sent[-1][1]  # type: ignore[attr-defined]


async def test_cancel(session: Any, tmp_path: Path) -> None:
    s, _ = svc(tmp_path, HA_INTENT, Intent(kind="cancel", language_detected="ha", gloss_en="stop"))
    await onboard_farmer(session, s)
    await _dispatch(session, s, ev("text", text=HA_TEXT))
    await _dispatch(session, s, ev("text", text="Dakata"))
    assert (await listing(session)).status == "cancelled"


async def test_tts_failure_still_sends_text(session: Any, tmp_path: Path) -> None:
    s, _ = svc(tmp_path, HA_INTENT, tts_fail=True)
    await onboard_farmer(session, s)
    await _dispatch(session, s, ev("text", text=HA_TEXT))
    assert s.adapter.voices == [] and "masara" in s.adapter.sent[-1][1]  # type: ignore[attr-defined]


async def test_buyer_messages_not_treated_as_listings(session: Any, tmp_path: Path) -> None:
    offer = Intent(kind="offer", language_detected="pcm", gloss_en="I can pay 31k",
                   price=Money(amount_ngn=31_000, confidence=0.9))
    s, _ = svc(tmp_path, offer)
    for e in [ev("command", command="start", command_arg="buyer", chat="9"), ev("button", button_data="lang:pcm", chat="9"),
              ev("button", button_data="btype:trader", chat="9"), ev("text", text="maize", chat="9"),
              ev("text", text="Kaduna", chat="9"), ev("text", text="20", chat="9"),
              ev("button", button_data="pickup:yes", chat="9"), ev("button", button_data="consent:yes", chat="9"),
              ev("text", text="I fit pay 31k per bag", chat="9")]:
        await _dispatch(session, s, e)
    assert (await session.execute(select(Listing))).scalar_one_or_none() is None
