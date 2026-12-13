"""Profiles and web sign-in: /profile, /web, /language, /help in the bot; /api/auth + /api/me."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select, update

from oja.config import settings
from oja.db.models import User, WebLogin, WebSession
from oja.dispatch import dispatch
from tests.test_api import client, played_market
from tests.test_dispatch import ev, onboard_farmer, services

pytestmark = pytest.mark.asyncio


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings(), "web_base_url", "https://oja.example")


def last_text(svc: Any) -> str:
    return str(svc.adapter.sent[-1][1])


async def link_token(session: Any, svc: Any, chat: str = "77") -> str:
    await dispatch(session, svc, ev("command", command="web", chat=chat))
    _, text, reply = svc.adapter.sent[-1]
    m = re.search(r"https://oja\.example/signin#([\w-]+)", text)
    assert m, text
    assert reply is not None and reply.no_preview  # a link preview must not fetch the sign-in page
    return m.group(1)


async def signed_in(session: Any, tmp_path: Path, svc: Any, chat: str = "77") -> dict[str, str]:
    raw = await link_token(session, svc, chat)
    async with await client(session, tmp_path) as c:
        r = await c.post("/api/auth/redeem", json={"token": raw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


async def test_web_link_signs_in_once(session: Any, tmp_path: Path, web: None) -> None:
    svc = services(tmp_path)
    await onboard_farmer(session, svc)
    raw = await link_token(session, svc)
    stored = (await session.execute(select(WebLogin))).scalar_one()
    assert raw not in stored.token_hash  # only the hash is kept
    async with await client(session, tmp_path) as c:
        first = await c.post("/api/auth/redeem", json={"token": raw})
        again = await c.post("/api/auth/redeem", json={"token": raw})
        assert first.status_code == 200 and again.status_code == 410
        auth = {"Authorization": f"Bearer {first.json()['session_token']}"}
        me = (await c.get("/api/me", headers=auth)).json()
        assert (me["role"], me["preferred_language"], me["state"]) == ("farmer", "ha", "Kaduna")
        assert me["voice_always"] is True
        assert (await c.get("/api/me")).status_code == 401
        assert (await c.get("/api/me", headers={"Authorization": "Bearer nope-nope-nope"})).status_code == 401
        assert (await c.post("/api/auth/logout", headers=auth)).status_code == 204
        assert (await c.get("/api/me", headers=auth)).status_code == 401


async def test_expired_link_and_blocked_user_are_refused(session: Any, tmp_path: Path, web: None) -> None:
    svc = services(tmp_path)
    await onboard_farmer(session, svc)
    raw = await link_token(session, svc)
    await session.execute(update(WebLogin).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    async with await client(session, tmp_path) as c:
        assert (await c.post("/api/auth/redeem", json={"token": raw})).status_code == 410
    auth = await signed_in(session, tmp_path, svc)
    await session.execute(update(User).values(blocked=True))
    async with await client(session, tmp_path) as c:
        assert (await c.get("/api/me", headers=auth)).status_code == 401


async def test_web_link_needs_the_web_app_url(session: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings(), "web_base_url", "")
    svc = services(tmp_path)
    await onboard_farmer(session, svc, lang="en")
    await dispatch(session, svc, ev("command", command="web"))
    assert "isn't set up yet" in last_text(svc)
    assert (await session.execute(select(func.count()).select_from(WebLogin))).scalar_one() == 0


async def test_profile_summary_and_language_switch(session: Any, tmp_path: Path, web: None) -> None:
    svc = services(tmp_path)
    await onboard_farmer(session, svc, lang="en")
    await dispatch(session, svc, ev("command", command="profile"))
    _, text, reply = svc.adapter.sent[-1]
    assert "Your Ọjà profile" in text and "Zaria" in text and "Voice notes: on" in text
    assert reply is not None
    assert [b.data for row in reply.buttons for b in row] == ["profile:language", "profile:web"]
    await dispatch(session, svc, ev("button", button_data="profile:language"))
    await dispatch(session, svc, ev("button", button_data="setlang:yo"))
    u = (await session.execute(select(User))).scalar_one()
    assert u.preferred_language == "yo" and "Yorùbá" in last_text(svc)
    await dispatch(session, svc, ev("command", command="help"))
    assert "/profile" in last_text(svc) and "/delete" in last_text(svc)


async def test_edit_profile_validates(session: Any, tmp_path: Path, web: None) -> None:
    svc = services(tmp_path)
    await onboard_farmer(session, svc)
    auth = await signed_in(session, tmp_path, svc)
    async with await client(session, tmp_path) as c:
        r = await c.patch("/api/me", headers=auth, json={
            "display_name": "  Musa   Bello ", "preferred_language": "pcm", "location_text": "Kano"})
        assert r.status_code == 200, r.text
        assert (r.json()["display_name"], r.json()["preferred_language"], r.json()["state"]) == (
            "Musa Bello", "pcm", "Kano")
        assert (await c.patch("/api/me", headers=auth, json={"location_text": "  "})).status_code == 422
        assert (await c.patch("/api/me", headers=auth, json={"preferred_language": "fr"})).status_code == 422
        # a farmer has no buyer details
        assert (await c.patch("/api/me", headers=auth, json={"buyer": {"can_pickup": False}})).status_code == 422


async def test_buyer_edits_commodities_and_sees_only_own_offers(session: Any, tmp_path: Path, web: None) -> None:
    s, _, _, _, b = await played_market(session, tmp_path)
    b1 = b["b1"]
    s.adapter.sent.clear()
    raw_auth = await signed_in(session, tmp_path, s, chat=b1.channel_user_id)
    async with await client(session, tmp_path) as c:
        bad = await c.patch("/api/me", headers=raw_auth, json={"buyer": {"commodities": ["unobtainium"]}})
        assert bad.status_code == 422
        bad = await c.patch("/api/me", headers=raw_auth, json={"buyer": {"states_served": ["Atlantis"]}})
        assert bad.status_code == 422
        ok = await c.patch("/api/me", headers=raw_auth, json={
            "buyer": {"commodities": ["maize", "beans", "maize"], "states_served": ["Kaduna"], "can_pickup": False}})
        assert ok.status_code == 200, ok.text
        assert ok.json()["buyer"]["commodities"] == ["maize", "beans"]
        assert ok.json()["buyer"]["can_pickup"] is False
        acts = (await c.get("/api/me/activity", headers=raw_auth)).json()
    assert len(acts) == 1 and acts[0]["kind"] == "invited"
    assert acts[0]["your_best_offer_ngn"] == 30_000
    assert "board_path" not in acts[0]  # a buyer never gets the farmer's board


async def test_farmer_sees_own_market_with_board_link(session: Any, tmp_path: Path, web: None) -> None:
    s, *_ = await played_market(session, tmp_path)
    farmer = (await session.execute(select(User).where(User.role == "farmer"))).scalar_one()
    auth = await signed_in(session, tmp_path, s, chat=farmer.channel_user_id)
    async with await client(session, tmp_path) as c:
        acts = (await c.get("/api/me/activity", headers=auth)).json()
    assert len(acts) == 1 and acts[0]["kind"] == "own"
    assert acts[0]["board_path"].startswith(f"/live/{acts[0]['id']}?t=")


async def test_delete_from_the_web_removes_everything(session: Any, tmp_path: Path, web: None) -> None:
    svc = services(tmp_path)
    await onboard_farmer(session, svc)
    auth = await signed_in(session, tmp_path, svc)
    async with await client(session, tmp_path) as c:
        assert (await c.post("/api/me/delete", headers=auth, json={"confirm": "yes"})).status_code == 422
        assert (await c.post("/api/me/delete", headers=auth, json={"confirm": "DELETE"})).status_code == 204
        assert (await c.get("/api/me", headers=auth)).status_code == 401
    for model in (User, WebSession, WebLogin):
        assert (await session.execute(select(func.count()).select_from(model))).scalar_one() == 0


async def test_profile_options_are_public(session: Any, tmp_path: Path) -> None:
    async with await client(session, tmp_path) as c:
        o = (await c.get("/api/profile-options")).json()
    assert {lg["id"] for lg in o["languages"]} == {"yo", "ha", "ig", "pcm", "en"}
    assert any(cm["id"] == "maize" for cm in o["commodities"]) and "Kaduna" in o["states"]
