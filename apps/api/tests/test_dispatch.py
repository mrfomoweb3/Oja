"""Dispatcher integration tests: real Postgres, fake Telegram / Spitch / Claude."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select

from oja.channels.base import ChannelUserRef, InboundEvent, Reply, SentRef
from oja.db.models import AgentEvent, BuyerProfile, Message, TelegramUpdate, User
from oja.dispatch import Services, dispatch
from oja.language.schemas import Intent, Money
from oja.language.speech import SpeechUnavailable, Transcript
from oja.language.understand import UnderstandContext, UnderstandingUnavailable, UnderstandResult
from oja.storage import LocalStorage


class FakeAdapter:
    name = "telegram"

    def __init__(self, media: bytes = b"") -> None:
        self.sent: list[tuple[str, str, Reply | None]] = []
        self.acks: list[str] = []
        self.voices: list[bytes] = []
        self.voiced: list[str] = []  # recipient of each voice note
        self.docs: list[tuple[str, str, bytes]] = []
        self.media = media

    async def parse_webhook(self, request: Any) -> list[InboundEvent]:
        return []

    async def send_text(self, to: ChannelUserRef, text: str, reply: Reply | None = None) -> SentRef:
        self.sent.append((to.user_id, text, reply))
        return SentRef("1")

    async def send_voice(self, to: ChannelUserRef, ogg_bytes: bytes, caption: str | None) -> SentRef:
        self.voices.append(ogg_bytes)
        self.voiced.append(to.user_id)
        return SentRef("2")

    async def send_document(self, to: ChannelUserRef, file: bytes, filename: str, caption: str | None) -> SentRef:
        self.docs.append((to.user_id, filename, file))
        return SentRef("3")

    async def download_media(self, media_ref: str) -> bytes:
        return self.media

    async def ack_button(self, callback_id: str) -> None:
        self.acks.append(callback_id)


class FakeSpeech:
    def __init__(self, text: str = "", fail: bool = False) -> None:
        self.text, self.fail = text, fail

    async def transcribe(self, wav: bytes, lang: str) -> Transcript:
        if self.fail:
            raise SpeechUnavailable("down")
        return Transcript(self.text, lang, 120, len(self.text.split()))

    async def tone_mark(self, text: str, lang: str) -> str:
        return text


class FakeUnderstander:
    def __init__(self, intent: Intent | None = None, fail: bool = False) -> None:
        self.intent, self.fail = intent, fail
        self.contexts: list[UnderstandContext] = []

    async def understand(self, ctx: UnderstandContext) -> UnderstandResult:
        self.contexts.append(ctx)
        if self.fail or self.intent is None:
            raise UnderstandingUnavailable("down")
        return UnderstandResult(self.intent, "understand-v1", "fake", 5, 0.0012)


HA_TEXT = "Ina da buhu ashirin na masara a Zaria. Ba zan sayar ƙasa da naira dubu talatin a buhu ba."
HA_INTENT = Intent(
    kind="create_listing", language_detected="ha", gloss_en="I have 20 bags of maize in Zaria...",
    commodity_id="maize", quantity=20, unit="bag_100kg", location_raw="Zaria",
    floor_price=Money(amount_ngn=30_000, per_unit="bag_100kg", evidence="naira dubu talatin", confidence=0.95),
    field_confidence={"commodity_id": 0.95, "quantity": 0.95, "unit": 0.9, "floor_price": 0.95},
)

_uid = 1000


def ev(kind: str, **kw: Any) -> InboundEvent:
    global _uid
    _uid += 1
    return InboundEvent("telegram", _uid, ChannelUserRef("telegram", kw.pop("chat", "77")), kind, **kw)  # type: ignore[arg-type]


def services(tmp_path: Path, **kw: Any) -> Services:
    return Services(
        adapter=kw.get("adapter") or FakeAdapter(), speech=kw.get("speech") or FakeSpeech(),
        understander=kw.get("understander") or FakeUnderstander(HA_INTENT), storage=LocalStorage(tmp_path),
    )


async def onboard_farmer(session: Any, svc: Services, lang: str = "ha") -> None:
    for e in [ev("command", command="start", command_arg="farmer"), ev("button", button_data=f"lang:{lang}"),
              ev("text", text="Zaria"), ev("button", button_data="name:skip"),
              ev("button", button_data="consent:yes", callback_id="cb1")]:
        await dispatch(session, svc, e)


pytestmark = pytest.mark.asyncio


async def test_onboarding_creates_farmer(session: Any, tmp_path: Path) -> None:
    svc = services(tmp_path)
    await onboard_farmer(session, svc)
    u = (await session.execute(select(User))).scalar_one()
    assert (u.role, u.preferred_language, u.state) == ("farmer", "ha", "Kaduna")
    assert u.consent_at is not None and u.onboarding["step"] == "done"
    assert svc.adapter.acks == ["cb1"]  # type: ignore[attr-defined]


async def test_duplicate_update_ignored(session: Any, tmp_path: Path) -> None:
    svc = services(tmp_path)
    e = ev("command", command="start")
    await dispatch(session, svc, e)
    await dispatch(session, svc, e)
    assert len(svc.adapter.sent) == 1  # type: ignore[attr-defined]
    assert (await session.execute(select(func.count()).select_from(TelegramUpdate))).scalar_one() == 1


async def test_consent_declined_keeps_nothing(session: Any, tmp_path: Path) -> None:
    svc = services(tmp_path)
    for e in [ev("command", command="start", command_arg="farmer"), ev("button", button_data="lang:yo"),
              ev("text", text="Ibadan"), ev("button", button_data="name:skip"),
              ev("button", button_data="consent:no")]:
        await dispatch(session, svc, e)
    assert (await session.execute(select(func.count()).select_from(User))).scalar_one() == 0


async def test_buyer_profile_saved(session: Any, tmp_path: Path) -> None:
    svc = services(tmp_path)
    for e in [ev("command", command="start", command_arg="buyer", chat="88"), ev("button", button_data="lang:ig", chat="88"),
              ev("button", button_data="btype:processor", chat="88"), ev("text", text="ọka na soya", chat="88"),
              ev("text", text="Enugu na Benue", chat="88"), ev("text", text="iri ise", chat="88"),
              ev("button", button_data="pickup:yes", chat="88"), ev("button", button_data="consent:yes", chat="88")]:
        await dispatch(session, svc, e)
    bp = (await session.execute(select(BuyerProfile))).scalar_one()
    assert bp.commodities == ["maize", "soybean"] and set(bp.states_served) == {"Enugu", "Benue"}
    assert float(bp.max_qty) == 50


async def test_text_listing_understood_and_stored(session: Any, tmp_path: Path) -> None:
    svc = services(tmp_path)
    await onboard_farmer(session, svc)
    await dispatch(session, svc, ev("text", text=HA_TEXT))
    m = (await session.execute(select(Message))).scalar_one()
    assert m.direction == "in" and m.language == "ha" and m.intent["floor_price"]["amount_ngn"] == 30_000
    assert m.intent["needs_readback"] is False
    e = (await session.execute(select(AgentEvent))).scalar_one()
    assert e.node == "understand" and float(e.cost_usd) > 0
    assert svc.adapter.sent[-1][1].startswith("Na ji ka")  # type: ignore[attr-defined]


async def test_hallucinated_floor_forces_readback(session: Any, tmp_path: Path) -> None:
    bad = HA_INTENT.model_copy(update={"floor_price": Money(amount_ngn=35_000, confidence=0.9)})
    svc = services(tmp_path, understander=FakeUnderstander(bad))
    await onboard_farmer(session, svc)
    await dispatch(session, svc, ev("text", text=HA_TEXT))
    m = (await session.execute(select(Message))).scalar_one()
    assert m.intent["needs_readback"] is True


async def test_llm_down_never_guesses(session: Any, tmp_path: Path) -> None:
    svc = services(tmp_path, understander=FakeUnderstander(fail=True))
    await onboard_farmer(session, svc)
    await dispatch(session, svc, ev("text", text=HA_TEXT))
    assert (await session.execute(select(func.count()).select_from(Message))).scalar_one() == 0
    assert "matsala" in svc.adapter.sent[-1][1]  # type: ignore[attr-defined]  (Hausa "problem")


def _ogg(tmp_path: Path, seconds: float) -> bytes:
    p = tmp_path / "in.ogg"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=300:duration={seconds}",
                    "-c:a", "libopus", "-f", "ogg", str(p)], check=True)
    return p.read_bytes()


async def test_voice_note_stored_with_audio(session: Any, tmp_path: Path) -> None:
    svc = services(tmp_path, adapter=FakeAdapter(_ogg(tmp_path, 3)), speech=FakeSpeech(HA_TEXT))
    await onboard_farmer(session, svc)
    await dispatch(session, svc, ev("voice", media_ref="F1"))
    m = (await session.execute(select(Message))).scalar_one()
    assert m.modality == "voice" and m.audio_path and (tmp_path / m.audio_path).exists()
    assert 2.5 < m.audio_seconds < 3.5


async def test_voice_stt_down_asks_to_type(session: Any, tmp_path: Path) -> None:
    svc = services(tmp_path, adapter=FakeAdapter(_ogg(tmp_path, 2)), speech=FakeSpeech(fail=True))
    await onboard_farmer(session, svc, lang="yo")
    await dispatch(session, svc, ev("voice", media_ref="F1"))
    assert "kọ ọ́" in svc.adapter.sent[-1][1]  # type: ignore[attr-defined]


async def test_delete_removes_rows_and_audio(session: Any, tmp_path: Path) -> None:
    svc = services(tmp_path, adapter=FakeAdapter(_ogg(tmp_path, 2)), speech=FakeSpeech(HA_TEXT))
    await onboard_farmer(session, svc)
    await dispatch(session, svc, ev("voice", media_ref="F1"))
    audio = (await session.execute(select(Message.audio_path))).scalar_one()
    await dispatch(session, svc, ev("command", command="delete"))
    await dispatch(session, svc, ev("button", button_data="delete:yes"))
    assert (await session.execute(select(func.count()).select_from(User))).scalar_one() == 0
    assert (await session.execute(select(func.count()).select_from(Message))).scalar_one() == 0
    assert not (tmp_path / audio).exists()


async def test_language_switch_after_two_messages(session: Any, tmp_path: Path) -> None:
    pcm = HA_INTENT.model_copy(update={"language_detected": "pcm"})
    svc = services(tmp_path, understander=FakeUnderstander(pcm))
    await onboard_farmer(session, svc)
    await dispatch(session, svc, ev("text", text="I get 20 bags of maize, no go below 30k"))
    u = (await session.execute(select(User))).scalar_one()
    assert u.preferred_language == "ha"
    await dispatch(session, svc, ev("text", text="abeg how far, wetin dey happen"))
    await session.refresh(u)
    assert u.preferred_language == "pcm"


async def test_webhook_rejects_bad_secrets(monkeypatch: Any) -> None:
    from fastapi.testclient import TestClient

    from oja.config import settings
    from oja.main import create_app
    from oja.wiring import services as svc_factory

    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET_PATH", "pathsecret")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET_TOKEN", "headersecret")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    settings.cache_clear()
    svc_factory.cache_clear()
    try:
        c = TestClient(create_app())
        assert c.post("/webhooks/telegram/wrong", json={}).status_code == 404
        assert c.post("/webhooks/telegram/pathsecret", json={},
                      headers={"X-Telegram-Bot-Api-Secret-Token": "nope"}).status_code == 401
        ok = c.post("/webhooks/telegram/pathsecret", json={"update_id": 1},
                    headers={"X-Telegram-Bot-Api-Secret-Token": "headersecret"})
        assert ok.status_code == 200
    finally:
        settings.cache_clear()
        svc_factory.cache_clear()
