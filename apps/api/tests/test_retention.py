"""Retention purge (spec §15.4) and the per-user message limit (spec §15.6)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select, update

from oja.config import settings
from oja.db.models import (
    AgentEvent,
    Deal,
    Listing,
    Message,
    Offer,
    TelegramUpdate,
    Thread,
    User,
    WebLogin,
    WebSession,
)
from oja.dispatch import dispatch
from oja.retention import purge
from oja.storage import LocalStorage
from tests.test_api import played_market
from tests.test_dispatch import HA_TEXT, FakeAdapter, FakeSpeech, _ogg, ev, onboard_farmer, services

pytestmark = pytest.mark.asyncio


async def count(session: Any, model: Any) -> int:
    return int((await session.execute(select(func.count()).select_from(model))).scalar_one())


async def test_voice_audio_goes_after_90_days_text_stays(session: Any, tmp_path: Path) -> None:
    svc = services(tmp_path, adapter=FakeAdapter(_ogg(tmp_path, 2)), speech=FakeSpeech(HA_TEXT))
    await onboard_farmer(session, svc)
    await dispatch(session, svc, ev("voice", media_ref="F1"))
    await dispatch(session, svc, ev("voice", media_ref="F2"))
    old, new = (await session.execute(select(Message).order_by(Message.created_at))).scalars().all()
    await session.execute(update(Message).where(Message.id == old.id)
                          .values(created_at=datetime.now(UTC) - timedelta(days=91)))
    old_path, new_path = old.audio_path, new.audio_path
    got = await purge(session, LocalStorage(tmp_path), datetime.now(UTC))
    assert got.voice_files == 1
    assert not (tmp_path / old_path).exists() and (tmp_path / new_path).exists()
    await session.refresh(old)
    assert old.audio_path is None and old.text_original  # the transcript is kept for 2 years
    assert (await purge(session, LocalStorage(tmp_path), datetime.now(UTC))).voice_files == 0  # idempotent


async def test_markets_older_than_two_years_are_removed(session: Any, tmp_path: Path) -> None:
    await played_market(session, tmp_path)
    assert await count(session, Offer) > 0
    long_ago = datetime.now(UTC) - timedelta(days=731)
    await session.execute(update(Listing).values(created_at=long_ago))
    await session.execute(update(Message).values(created_at=long_ago))
    await session.execute(update(AgentEvent).values(created_at=long_ago))
    got = await purge(session, LocalStorage(tmp_path / "store"), datetime.now(UTC))
    assert got.listings == 1
    for model in (Listing, Thread, Offer, Deal, Message, AgentEvent):
        assert await count(session, model) == 0, model
    assert await count(session, User) > 0  # profiles stay until the person deletes them


async def test_recent_data_and_live_sessions_survive(session: Any, tmp_path: Path) -> None:
    await played_market(session, tmp_path)
    before = {m: await count(session, m) for m in (Listing, Thread, Offer, Message)}
    user = (await session.execute(select(User).limit(1))).scalar_one()
    now = datetime.now(UTC)
    session.add_all([
        WebSession(token_hash="live", user_id=user.id, expires_at=now + timedelta(days=1)),
        WebSession(token_hash="dead", user_id=user.id, expires_at=now - timedelta(seconds=1)),
        WebLogin(token_hash="open", user_id=user.id, expires_at=now + timedelta(minutes=5)),
        WebLogin(token_hash="used", user_id=user.id, expires_at=now + timedelta(minutes=5), used_at=now),
        TelegramUpdate(update_id=987654321, received_at=now - timedelta(days=8)),
    ])
    await session.flush()
    got = await purge(session, LocalStorage(tmp_path / "store"), now)
    assert (got.web_sessions, got.web_logins, got.telegram_updates) == (1, 1, 1)
    assert {m: await count(session, m) for m in before} == before
    assert (await session.execute(select(WebSession.token_hash))).scalars().all() == ["live"]


async def test_more_than_the_limit_per_minute_is_dropped(session: Any, tmp_path: Path,
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings(), "max_messages_per_minute", 3)
    svc = services(tmp_path)
    await onboard_farmer(session, svc)
    for i in range(5):
        await dispatch(session, svc, ev("text", text=f"how far {i}"))
    assert await count(session, Message) == 3
    await session.execute(update(Message).values(created_at=datetime.now(UTC) - timedelta(minutes=2)))
    await dispatch(session, svc, ev("text", text="how far again"))
    assert await count(session, Message) == 4  # a minute later it works again
