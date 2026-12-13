"""Voice policy (§6.10): farmers always get voice + text; others get voice only when they
prefer it or spoke to us by voice in their last 3 messages. Voice never replaces text."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select

from oja.db.models import BuyerProfile, Message
from tests.test_dispatch import dispatch as _dispatch
from tests.test_dispatch import ev
from tests.test_negotiation import offer, say, setup_market, the_listing, thread_of, to

pytestmark = pytest.mark.asyncio


def voiced(s: Any) -> list[str]:
    return s.adapter.voiced  # type: ignore[no-any-return]


async def record_tts(s: Any) -> list[tuple[str, str]]:
    said: list[tuple[str, str]] = []

    async def tts(text: str, lang: str) -> bytes:
        said.append((lang, text))
        return b"OggS"

    s.tts = tts
    return said


async def test_farmer_always_gets_voice_buyers_get_text_by_default(session: Any, tmp_path: Path) -> None:
    s, _, _, _, b = await setup_market(session, tmp_path)
    assert "77" in voiced(s)  # the farmer heard "your market is open"
    assert not {"b1", "b2", "b3"} & set(voiced(s))  # outreach to buyers is text only
    assert to(s, "b1") and to(s, "b2") and to(s, "b3")


async def test_buyer_who_sent_voice_recently_gets_voice_back(session: Any, tmp_path: Path) -> None:
    s, und, _, clock, b = await setup_market(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=1)  # type: ignore[operator]
    said = await record_tts(s)
    session.add(Message(user_id=b["b2"].id, direction="in", modality="voice", language="ig", text_original="..."))
    await session.flush()
    await say(session, s, und, "b2", offer("ig", 27_000))
    assert voiced(s).count("b2") == 1
    lang, text = said[-1]
    assert lang == "ig" and "₦" not in text and "36,000" not in text  # amounts spoken as words, not digits
    out = (await session.execute(select(Message).where(
        Message.thread_id == (await thread_of(session, b["b2"])).id, Message.direction == "out")
        .order_by(Message.created_at.desc()))).scalars().first()
    assert out is not None and out.modality == "voice"
    await say(session, s, und, "b1", offer("yo", 28_000))  # b1 only ever typed
    assert "b1" not in voiced(s)


async def test_prefers_voice_buyer_gets_voice(session: Any, tmp_path: Path) -> None:
    s, und, _, clock, b = await setup_market(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=1)  # type: ignore[operator]
    b["b3"].prefers_voice = True
    await session.flush()
    await say(session, s, und, "b3", offer("pcm", 29_000))
    assert "b3" in voiced(s)


async def test_voice_goes_quiet_after_three_typed_messages(session: Any, tmp_path: Path) -> None:
    s, und, _, clock, b = await setup_market(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=1)  # type: ignore[operator]
    session.add(Message(user_id=b["b1"].id, direction="in", modality="voice", language="yo", text_original="..."))
    await session.flush()
    for amount in (27_000, 28_000, 29_000):  # three typed messages push the voice note out of the window
        await say(session, s, und, "b1", offer("yo", amount))
    n, sent = voiced(s).count("b1"), len(to(s, "b1"))
    await say(session, s, und, "b1", offer("yo", 29_500))
    assert len(to(s, "b1")) == sent + 1  # we did reply...
    assert voiced(s).count("b1") == n  # ...in text only


async def test_tts_failure_never_loses_the_text(session: Any, tmp_path: Path) -> None:
    s, und, _, clock, b = await setup_market(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=1)  # type: ignore[operator]

    async def broken(text: str, lang: str) -> bytes:
        raise RuntimeError("spitch down")

    s.tts = broken
    b["b2"].prefers_voice = True
    await session.flush()
    before = len(to(s, "b2"))
    await say(session, s, und, "b2", offer("ig", 27_000))
    assert len(to(s, "b2")) == before + 1 and "b2" not in voiced(s)
    assert (await session.get(BuyerProfile, b["b2"].id)) is not None


async def test_voice_command_toggles_for_buyers_and_is_always_on_for_farmers(session: Any, tmp_path: Path) -> None:
    s, _, _, _, b = await setup_market(session, tmp_path)
    await _dispatch(session, s, ev("command", chat="b3", command="voice"))
    assert b["b3"].prefers_voice is True and "voice note plus text" in to(s, "b3")[-1]  # Pidgin
    assert "b3" in voiced(s)  # the confirmation itself is spoken
    await _dispatch(session, s, ev("command", chat="b3", command="voice", command_arg="off"))
    assert b["b3"].prefers_voice is False and "only text" in to(s, "b3")[-1]
    await _dispatch(session, s, ev("command", chat="77", command="voice", command_arg="off"))
    assert "kowane lokaci" in s.adapter.sent[-1][1]  # Hausa: "always"; farmers can't turn voice off
