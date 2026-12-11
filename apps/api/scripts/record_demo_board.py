"""Record a Live Board replay from a REAL engine run (fake channel, simulated buyers).

Runs the negotiation engine against the TEST database with five simulated buyers in
five languages, captures the board snapshot after every step, and writes
apps/web/public/demo/replay.json. Every thread is is_simulated=True, so the board
shows the SIMULATED label: this replay is never presented as a live market.

    cd apps/api && uv run python scripts/record_demo_board.py
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

API = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API))
TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://localhost/oja_test")
OUT = API.parent / "web" / "public" / "demo" / "replay.json"


async def main() -> None:
    from sqlalchemy import select, text
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    from oja.board import snapshot
    from oja.db.models import BuyerProfile, Thread, User
    from oja.jobs import run_job
    from tests.test_dispatch import dispatch as _dispatch
    from tests.test_dispatch import ev
    from tests.test_negotiation import add_buyer, offer, say, the_listing, thread_of
    
    subprocess.run(["uv", "run", "alembic", "upgrade", "head"], cwd=API, check=True, capture_output=True,
                   env={**os.environ, "DATABASE_URL": TEST_DB})
    engine = create_async_engine(TEST_DB)
    async with engine.begin() as c:
        await c.execute(text("TRUNCATE users, buyer_profiles, vendor_profiles, listings, threads, messages, offers, "
                             "deals, agent_events, reference_prices, lexicon_terms, telegram_updates, reports "
                             "RESTART IDENTITY CASCADE"))
    frames: list[dict[str, object]] = []
    async with AsyncSession(engine, expire_on_commit=False) as session:
        import shutil

        import tests.test_negotiation as tn
        from oja.storage import LocalStorage
        from tests.test_dispatch import HA_INTENT, HA_TEXT, onboard_farmer
        from tests.test_negotiation import Clock
        from tests.test_timers import FakeScheduler

        tmp = Path("/tmp/oja-replay")
        shutil.rmtree(tmp, ignore_errors=True)
        clock = Clock()
        s, und, deps = tn.svc(tmp, clock)
        s.scheduler = FakeScheduler()
        deps.storage = LocalStorage(tmp / "store")
        b = {}
        for chat, lang, rel in (("b1", "yo", 0.9), ("b2", "ig", 0.85), ("b3", "pcm", 0.8), ("b4", "ha", 0.7),
                                ("b5", "en", 0.6), ("b6", "yo", 0.5)):
            u = await add_buyer(session, chat, lang, reliability=rel)
            prof = await session.get(BuyerProfile, u.id)
            prof.is_demo = True  # type: ignore[union-attr]
            b[chat] = u
        # Full English gloss for the board (the test fixture's is abbreviated).
        und.q.append(HA_INTENT.model_copy(update={"gloss_en": "I have twenty bags of maize in Zaria. I won't sell for less than thirty thousand naira a bag."}))
        await onboard_farmer(session, s)
        await _dispatch(session, s, ev("text", text=HA_TEXT))
        owner = (await session.execute(select(User).where(User.role == "farmer"))).scalar_one()
        owner.display_name = "Musa"
        li = await the_listing(session)

        async def cap(label: str) -> None:
            await session.flush()
            board = await snapshot(session, await the_listing(session))
            frames.append({"label": label, "board": board})

        await cap("market opened: six buyers invited in five languages")
        start = li.activated_at
        # Scripted buyer lines (simulated). Non-English lines are queued for native-speaker review
        # with the rest of the lexicon; the gloss is what the board shows underneath.
        def o(lang: str, amount: int | None, gloss: str, **kw: object):  # type: ignore[no-untyped-def]
            return offer(lang, amount, **kw).model_copy(update={"gloss_en": gloss})  # type: ignore[arg-type]

        steps = [
            (15, "b2", o("ig", 27_000, "I can pay ₦27,000 a bag."), "Igbo buyer offers ₦27,000",
             "Enwere m ike ịkwụ ₦27,000 otu akpa."),
            (25, "b4", o("ha", 560_000, "I'll pay ₦560,000 for all the bags.", per_unit="total"),
             "Hausa buyer quotes ₦560,000 for the lot", "Zan biya ₦560,000 duka buhunan."),
            (35, "b1", o("yo", 28_500, "I'll pay ₦28,500 a bag."), "Yoruba buyer offers ₦28,500",
             "Màá san ₦28,500 fún àpò kan."),
            (45, "b5", o("en", None, "stop", kind="other"), "English buyer says stop", "stop"),
            (55, "b3", o("pcm", 29_000, "I can pay ₦29,000 a bag."), "Pidgin buyer offers ₦29,000",
             "I fit pay ₦29,000 per bag."),
            (70, "b2", o("ig", 31_000, "All right, ₦31,000 a bag."), "Igbo buyer raises to ₦31,000",
             "Ọ dị mma, ₦31,000 otu akpa."),
            (85, "b6", o("yo", 30_000, "₦30,000 a bag is what I can pay."), "Second Yoruba buyer offers ₦30,000",
             "₦30,000 ni mo lè san fún àpò kan."),
            (95, "b1", o("yo", 32_000, "Fine, I'll pay ₦32,000."), "Yoruba buyer raises to ₦32,000",
             "Ó dáa, màá san ₦32,000."),
            (110, "b3", o("pcm", 33_000, "Let's do ₦33,000, please."), "Pidgin buyer raises to ₦33,000",
             "Make we do ₦33,000 abeg."),
            (130, "b2", o("ig", 33_500, "I'll pay ₦33,500."), "Igbo buyer raises to ₦33,500",
             "M ga-akwụ ₦33,500."),
            (150, "b1", o("yo", 34_500, "Fine, I'll pay ₦34,500."), "Yoruba buyer raises to ₦34,500",
             "Ó dáa, màá san ₦34,500."),
        ]
        for secs, chat, intent, label, said in steps:
            clock.now = start + timedelta(seconds=secs)  # type: ignore[operator]
            await say(session, s, und, chat, intent, text=said)
            await cap(label)
        clock.now = li.deadline_at + timedelta(seconds=1)
        await run_job(session, s, deps, "deadline", {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()})
        await cap("deadline: confirm with the best buyer")
        t1 = await thread_of(session, b["b1"])
        await _dispatch(session, s, ev("button", chat="b1", button_data=f"deal:yes:{t1.id}"))
        await cap("deal closed")
        assert all(th.is_simulated for th in (await session.execute(select(Thread))).scalars())
        sheet = next((tmp / "store" / "deals").iterdir()) / "public.png"
        shutil.copy(sheet, OUT.parent / "deal-sheet.png")
    await engine.dispose()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"simulated": True, "note": "Recorded from a real engine run with simulated buyers.",
                               "frames": frames}, ensure_ascii=False, indent=1, default=str))
    print(f"wrote {len(frames)} frames to {OUT}")


asyncio.run(main())
