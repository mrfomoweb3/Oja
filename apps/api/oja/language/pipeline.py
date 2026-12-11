"""Inbound language pipeline (spec §6.2): voice/text -> transcript -> Intent -> validation.

Every external dependency (channel download, Spitch, LLM) is injected so the
pipeline is tested end-to-end with fakes. Failures map to a user-facing
`error_key` in the user's language (§6.11) — never to a guessed intent.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from . import audio
from .langid import detect
from .numbers import Lang
from .schemas import Intent
from .speech import SpeechUnavailable, Transcript
from .understand import Turn, UnderstandContext, Understander, UnderstandingUnavailable
from .validate import validate_intent

ErrorKey = Literal["resend_voice", "voice_too_long", "voice_unavailable", "llm_unavailable", "unsupported"]


class SpeechService(Protocol):
    async def transcribe(self, wav: bytes, lang: str) -> Transcript: ...

    async def tone_mark(self, text: str, lang: str) -> str: ...


class Downloader(Protocol):
    async def download_media(self, media_ref: str) -> bytes: ...


@dataclass
class InboundResult:
    modality: Literal["text", "voice"]
    lang: Lang
    text_original: str | None = None
    text_tonemarked: str | None = None
    audio_seconds: float | None = None
    audio_bytes: bytes | None = None
    stt_ms: int | None = None
    intent: Intent | None = None
    readback_reasons: list[str] = field(default_factory=list)
    prompt_version: str | None = None
    llm_cost_usd: float = 0.0
    llm_ms: int | None = None
    error_key: ErrorKey | None = None

    @property
    def needs_readback(self) -> bool:
        return bool(self.intent and self.intent.needs_readback)


async def process_inbound(
    *,
    kind: Literal["text", "voice"],
    text: str | None,
    media_ref: str | None,
    profile_lang: Lang,
    role: str,
    location: str | None,
    history: list[Turn],
    downloader: Downloader,
    speech: SpeechService,
    understander: Understander,
    today_wat: str = "",
    reference_price_ngn: int | None = None,
    understand: bool = True,
) -> InboundResult:
    lang: Lang = profile_lang
    res = InboundResult(modality=kind, lang=lang)
    alternatives: list[str] = []
    words: int | None = None
    seconds: float | None = None

    if kind == "voice":
        assert media_ref
        try:
            raw = await downloader.download_media(media_ref)
            wav, secs = await audio.to_wav16k(raw)
        except audio.AudioRejected as e:
            res.error_key = "voice_too_long" if e.reason in ("too_long", "too_large") else "resend_voice"
            return res
        res.audio_seconds, res.audio_bytes = secs, raw
        try:
            tr = await speech.transcribe(wav, lang)
        except SpeechUnavailable:
            res.error_key = "voice_unavailable"
            return res
        res.stt_ms = tr.latency_ms
        if not tr.text:
            res.error_key = "resend_voice"
            return res
        # Code-switch tolerance (§6.3): suspiciously short transcript for long audio → retry in English.
        if tr.words < 3 and secs > 4 and lang != "en":
            try:
                alt = await speech.transcribe(wav, "en")
                if alt.text:
                    alternatives.append(alt.text)
            except SpeechUnavailable:
                pass
        res.text_original = tr.text
        try:
            res.text_tonemarked = await speech.tone_mark(tr.text, lang)
        except SpeechUnavailable:
            res.text_tonemarked = None
        words, seconds = tr.words, secs
    else:
        if not text:
            res.error_key = "unsupported"
            return res
        res.text_original = text
        detected, conf = detect(text)
        if detected and conf >= 0.5:
            res.lang = lang = detected  # type: ignore[assignment]

    if not understand:
        return res

    used_text = res.text_tonemarked or res.text_original or ""
    ctx = UnderstandContext(text=used_text, lang=lang, role=role, location=location, history=history,
                            today_wat=today_wat, transcript_alternatives=alternatives)
    try:
        u = await understander.understand(ctx)
    except UnderstandingUnavailable:
        res.error_key = "llm_unavailable"
        return res
    res.prompt_version, res.llm_cost_usd, res.llm_ms = u.prompt_version, u.cost_usd, u.latency_ms
    # Validate against the raw transcript AND the tone-marked text (numbers may live in either).
    combined = " \n ".join(t for t in (res.text_original, res.text_tonemarked) if t)
    v = validate_intent(u.intent, combined, lang, reference_price_ngn=reference_price_ngn,
                        stt_words=words, audio_seconds=seconds)
    res.intent, res.readback_reasons = v.intent, v.reasons
    return res


def history_from_rows(rows: list[Any]) -> list[Turn]:
    return [Turn(r.direction, r.text_tonemarked or r.text_original or "", r.gloss_en) for r in rows]
