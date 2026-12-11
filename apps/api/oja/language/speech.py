"""Spitch STT / TTS / tone-mark wrappers with retry (spec §6.2, §6.10, §6.11).

Facts verified from the installed SDK (see docs/spike.md):
* speech.transcribe(content=bytes, language=..., timestamp="word"|"sentence")
* speech.generate(text, voice, language, format="ogg_opus") -> binary response
* text.tone_mark(language, text) — the SDK docstring says ONLY Yoruba is supported.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from ..config import settings

RETRY_DELAYS = (0.5, 2.0)
TONE_MARK_LANGS = {"yo"}
STT_LANG = {"yo": "yo", "ha": "ha", "ig": "ig", "en": "en", "pcm": "en"}  # VERIFY pcm in spike


class SpeechUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str
    latency_ms: int
    words: int


@lru_cache
def _client() -> Any:
    from spitch import AsyncSpitch

    key = settings().spitch_api_key
    if not key:
        raise SpeechUnavailable("SPITCH_API_KEY not set")
    return AsyncSpitch(api_key=key, timeout=30)


async def _retry(fn: Any) -> Any:
    last: Exception | None = None
    for delay in (0.0, *RETRY_DELAYS):
        if delay:
            await asyncio.sleep(delay)
        try:
            return await fn()
        except SpeechUnavailable:
            raise
        except Exception as e:  # timeouts, 5xx, network
            last = e
    raise SpeechUnavailable(str(last))


async def transcribe(wav: bytes, lang: str) -> Transcript:
    stt_lang = STT_LANG.get(lang, "en")
    t0 = time.perf_counter()
    res = await _retry(lambda: _client().speech.transcribe(content=wav, language=stt_lang, timestamp="word"))
    text = (res.text or "").strip()
    return Transcript(text, stt_lang, int((time.perf_counter() - t0) * 1000), len(text.split()))


async def tone_mark(text: str, lang: str) -> str:
    if lang not in TONE_MARK_LANGS or not text:
        return text
    res = await _retry(lambda: _client().text.tone_mark(language=lang, text=text))
    return str(res.text)


@lru_cache
def voices() -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load((Path(__file__).parent / "voices.yaml").read_text(encoding="utf-8"))
    return data


def pick_voice(lang: str, gender: str = "female") -> tuple[str, str]:
    """-> (voice, spitch_language)."""
    v = voices()
    entry = v.get(lang, {})
    if "use" in entry:
        target = entry["use"]
        return v[target][gender][0], target
    return entry[gender][0], lang


async def synthesize(text: str, lang: str, gender: str = "female", fmt: str = "ogg_opus") -> bytes:
    voice, tts_lang = pick_voice(lang, gender)

    async def call() -> bytes:
        resp = await _client().speech.generate(
            text=text, voice=voice, language=tts_lang, format=fmt, extra_headers={"Accept": "*/*"}
        )
        return bytes(await resp.read())

    data: bytes = await _retry(call)
    return data
