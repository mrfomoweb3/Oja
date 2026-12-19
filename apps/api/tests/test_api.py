"""Board + admin API (spec §12, §13): share-token access, anonymisation, SSE events, kill switch."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from oja.api import admin as admin_api
from oja.api import deps as api_deps
from oja.api import listings as listings_api
from oja.config import settings
from oja.db.models import AgentEvent, Thread
from oja.jobs import run_job
from oja.main import create_app
from oja.storage import LocalStorage
from tests.test_dispatch import dispatch as _dispatch
from tests.test_dispatch import ev
from tests.test_negotiation import offer, say, the_listing, thread_of, to
from tests.test_timers import fresh

pytestmark = pytest.mark.asyncio
ADMIN = {"Authorization": "Bearer test-admin"}


@pytest.fixture
def admin_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings(), "admin_api_token", "test-admin")


async def client(session: Any, tmp_path: Path, services: Any = None, deps: Any = None) -> httpx.AsyncClient:
    app = create_app()

    async def _session() -> AsyncIterator[Any]:
        yield session

    @asynccontextmanager
    async def _factory() -> AsyncIterator[Any]:
        yield session

    app.dependency_overrides[api_deps.get_session] = _session
    app.dependency_overrides[api_deps.get_storage] = lambda: LocalStorage(tmp_path / "store")
    app.dependency_overrides[listings_api.session_factory] = lambda: _factory
    if services is not None:
        app.dependency_overrides[admin_api.get_services] = lambda: services
    if deps is not None:
        app.dependency_overrides[admin_api.get_agent_deps] = lambda: deps
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t")


async def played_market(session: Any, tmp_path: Path) -> tuple[Any, Any, Any, Any, dict[str, Any]]:
    s, und, deps, clock, b, _ = await fresh(session, tmp_path)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=5)  # type: ignore[operator]
    await say(session, s, und, "b2", offer("ig", 31_000))
    await say(session, s, und, "b1", offer("yo", 30_000))  # countered with Buyer B's real ₦31,000
    return s, und, deps, clock, b


async def test_board_requires_share_token_or_admin(session: Any, tmp_path: Path, admin_token: None) -> None:
    await played_market(session, tmp_path)
    li = await the_listing(session)
    async with await client(session, tmp_path) as c:
        assert (await c.get(f"/api/listings/{li.id}")).status_code == 404
        assert (await c.get(f"/api/listings/{li.id}?t=wrong")).status_code == 404
        assert (await c.get("/api/listings/not-a-uuid?t=x")).status_code == 404
        assert (await c.get(f"/api/listings/{li.id}?t={li.share_token}")).status_code == 200
        assert (await c.get(f"/api/listings/{li.id}", headers=ADMIN)).status_code == 200


async def test_board_is_anonymised_and_explains_decisions(session: Any, tmp_path: Path) -> None:
    _, _, _, _, b = await played_market(session, tmp_path)
    b["b3"].phone, b["b3"].display_name = "+2348000000003", "Chidinma Okafor"
    await session.flush()
    li = await the_listing(session)
    async with await client(session, tmp_path) as c:
        r = await c.get(f"/api/listings/{li.id}?t={li.share_token}")
    raw = r.text
    for secret in ("+2348000000003", "Chidinma", "Okafor", '"b1"', '"b2"', '"b3"'):
        assert secret not in raw
    board = r.json()
    assert [t["alias"] for t in board["threads"]] == ["Buyer A", "Buyer B", "Buyer C"]
    assert [t["lang"] for t in board["threads"]] == ["pcm", "yo", "ig"]  # outreach order: most reliable first
    assert board["listing"]["floor_ngn"] == 30_000 and board["listing"]["commodity"]["local"] == "masara"
    card_c = board["threads"][2]  # b2, Igbo
    assert card_c["status"] == "best" and card_c["best_offer_ngn"] == 31_000
    assert board["best"]["alias"] == "Buyer C" and board["best"]["vs_floor_pct"] == 3.3
    out = [m for m in board["threads"][1]["messages"] if m["dir"] == "out"][-1]  # b1, Yoruba
    assert "₦31,000" in out["text"] and out["gloss"].startswith("Another buyer has offered ₦31,000")  # Yoruba + en
    texts = [e["text"] for e in board["timeline"]]
    assert "Buyer C offered ₦31,000" in texts
    assert any(t.startswith("Countered Buyer B at") and "using Buyer C's real offer" in t for t in texts)


async def test_stream_sends_snapshot_then_typed_events(session: Any, tmp_path: Path) -> None:
    await played_market(session, tmp_path)
    li = await the_listing(session)

    @asynccontextmanager
    async def factory() -> AsyncIterator[Any]:
        yield session

    async def connected() -> bool:
        return False

    gen = listings_api.board_events(li.id, factory, connected)
    first = await gen.__anext__()
    assert first.startswith("event: snapshot\n") and json.loads(first.split("data: ", 1)[1])["listing"]["id"] == str(li.id)
    th = (await session.execute(select(Thread).limit(1))).scalar_one()
    session.add(AgentEvent(listing_id=li.id, thread_id=th.id, node="offer_recorded", decision={"amount_ngn": 32_000}))
    await session.flush()
    nxt = await gen.__anext__()
    assert nxt.startswith("event: offer\n")
    await gen.aclose()


async def test_public_deal_sheet_has_no_phone(session: Any, tmp_path: Path) -> None:
    s, und, deps, clock, b = await played_market(session, tmp_path)
    b["b3"].phone = "+2348000000003"
    li = await the_listing(session)
    await say(session, s, und, "b3", offer("pcm", 33_000))
    clock.now = li.deadline_at + timedelta(seconds=1)
    await run_job(session, s, deps, "deadline", {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()})
    t3 = await thread_of(session, b["b3"])
    await _dispatch(session, s, ev("button", chat="b3", button_data=f"deal:yes:{t3.id}"))
    async with await client(session, tmp_path) as c:
        r = await c.get(f"/api/listings/{li.id}/deal-sheet.png?t={li.share_token}")
        assert r.status_code == 200 and r.content.startswith(b"\x89PNG")
        assert (await c.get(f"/api/listings/{li.id}/deal-sheet.pdf?t={li.share_token}")).status_code == 404
        board = (await c.get(f"/api/listings/{li.id}?t={li.share_token}")).json()
    store = next((tmp_path / "store" / "deals").iterdir())
    assert "+2348000000003" in (store / "pcm.txt").read_text()  # the buyer's own copy has it
    assert (store / "public.png").read_bytes() == r.content and r.content != (store / "ha.png").read_bytes()
    assert board["deal"]["price_ngn"] == 33_000 and board["threads"][0]["status"] == "won"
    assert board["deal"]["uplift_pct"] == 6.5  # vs the first offer received (₦31,000)


async def test_admin_auth(session: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    async with await client(session, tmp_path) as c:
        monkeypatch.setattr(settings(), "admin_api_token", "")
        assert (await c.get("/api/admin/listings", headers=ADMIN)).status_code == 503  # disabled when unset
        monkeypatch.setattr(settings(), "admin_api_token", "test-admin")
        assert (await c.get("/api/admin/listings")).status_code == 401
        assert (await c.get("/api/admin/listings", headers={"Authorization": "Bearer nope"})).status_code == 401
        assert (await c.get("/api/admin/listings", headers=ADMIN)).status_code == 200


async def test_kill_switch_stops_replies(session: Any, tmp_path: Path, admin_token: None) -> None:
    s, und, _, _, b = await played_market(session, tmp_path)
    t1 = await thread_of(session, b["b1"])
    async with await client(session, tmp_path) as c:
        r = await c.post(f"/api/threads/{t1.id}/pause", json={"paused": True}, headers=ADMIN)
        assert r.json() == {"id": str(t1.id), "paused": True}
        n = len(to(s, "b1"))
        await say(session, s, und, "b1", offer("yo", 35_000))
        assert len(to(s, "b1")) == n  # nothing sent while paused
        detail = (await c.get(f"/api/threads/{t1.id}", headers=ADMIN)).json()
        assert detail["paused"] is True and detail["alias"] == "Buyer B"
        assert any(e["node"] == "admin_pause" and e["text"] == "Admin paused Buyer B" for e in detail["events"])
        assert [o["by"] for o in detail["offers"]][:2] == ["counterparty", "agent"]


async def test_admin_cancel_releases_buyers(session: Any, tmp_path: Path, admin_token: None) -> None:
    s, _, deps, _, b = await played_market(session, tmp_path)
    li = await the_listing(session)
    async with await client(session, tmp_path, services=s, deps=deps) as c:
        r = await c.post(f"/api/listings/{li.id}/cancel", headers=ADMIN)
        assert r.json()["status"] == "cancelled"
        assert (await c.post(f"/api/listings/{li.id}/cancel", headers=ADMIN)).status_code == 409
    assert {(await thread_of(session, b[x])).status for x in ("b1", "b2", "b3")} == {"released"}
    assert "Ẹ ṣé gan-an" in to(s, "b1")[-1]


async def test_metrics(session: Any, tmp_path: Path, admin_token: None) -> None:
    s, und, deps, clock, b = await played_market(session, tmp_path)
    li = await the_listing(session)
    await say(session, s, und, "b3", offer("pcm", 33_000))
    clock.now = li.deadline_at + timedelta(seconds=1)
    await run_job(session, s, deps, "deadline", {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()})
    t3 = await thread_of(session, b["b3"])
    await _dispatch(session, s, ev("button", chat="b3", button_data=f"deal:yes:{t3.id}"))
    async with await client(session, tmp_path) as c:
        m = (await c.get("/api/admin/metrics", headers=ADMIN)).json()
    assert m["listings"] == {"closed_won": 1} and m["deals"] == 1
    assert m["uplift_vs_first_offer_pct"] == 6.5  # ₦33,000 vs the first offer ₦31,000
    assert m["uplift_vs_floor_pct"] == 10.0


async def test_admin_deletes_a_test_market_and_its_deal_price(session: Any, tmp_path: Path, admin_token: None) -> None:
    from oja.db.models import Deal, Listing, Message, Offer, ReferencePrice

    s, und, deps, clock, b = await played_market(session, tmp_path)
    li = await the_listing(session)
    await say(session, s, und, "b3", offer("pcm", 33_000))
    clock.now = li.deadline_at + timedelta(seconds=1)
    await run_job(session, s, deps, "deadline", {"listing_id": str(li.id), "deadline": li.deadline_at.isoformat()})
    t3 = await thread_of(session, b["b3"])
    await _dispatch(session, s, ev("button", chat="b3", button_data=f"deal:yes:{t3.id}"))
    other = ReferencePrice(commodity_id="maize", unit="bag_100kg", state="Kaduna", price_ngn=33_000,
                           source="nbs_food_price_watch", observed_on=li.created_at.date())
    session.add(other)
    await session.flush()
    assert (await session.execute(select(ReferencePrice).where(ReferencePrice.source == "deal"))).scalars().all()
    async with await client(session, tmp_path, services=s, deps=deps) as c:
        r = await c.delete(f"/api/admin/listings/{li.id}", headers=ADMIN)
        assert r.status_code == 200 and r.json()["deal_prices_withdrawn"] == 1
        assert (await c.delete(f"/api/admin/listings/{li.id}", headers=ADMIN)).status_code == 404
        assert (await c.delete(f"/api/admin/listings/{li.id}")).status_code in (401, 403)
    for model in (Listing, Thread, Deal, Offer):
        assert not (await session.execute(select(model))).scalars().all()
    assert not (await session.execute(select(Message).where(Message.listing_id == li.id))).scalars().all()
    left = (await session.execute(select(ReferencePrice))).scalars().all()
    assert [r.source for r in left] == ["nbs_food_price_watch"]  # only the deal's own price went
    assert not [f for f in (tmp_path / "store").rglob("deals/**/*") if f.is_file()]  # sheets deleted


async def test_admin_delete_ends_a_live_market_first(session: Any, tmp_path: Path, admin_token: None) -> None:
    s, _, deps, _, b = await played_market(session, tmp_path)
    li = await the_listing(session)
    async with await client(session, tmp_path, services=s, deps=deps) as c:
        assert (await c.delete(f"/api/admin/listings/{li.id}", headers=ADMIN)).status_code == 200
    assert "Ẹ ṣé gan-an" in to(s, "b1")[-1]  # buyers were thanked, not left hanging
