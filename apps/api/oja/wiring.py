"""Builds the production Services from settings."""

from __future__ import annotations

from functools import lru_cache

from .channels.telegram import TelegramAdapter
from .config import settings
from .dispatch import Services
from .language import speech
from .language.speech import Transcript
from .language.understand import ClaudeUnderstander
from .storage import LocalStorage


class SpitchSpeech:
    async def transcribe(self, wav: bytes, lang: str) -> Transcript:
        return await speech.transcribe(wav, lang)

    async def tone_mark(self, text: str, lang: str) -> str:
        return await speech.tone_mark(text, lang)


@lru_cache
def services() -> Services:
    s = settings()
    return Services(
        adapter=TelegramAdapter(s.telegram_bot_token, s.telegram_webhook_secret_token),
        speech=SpitchSpeech(),
        understander=ClaudeUnderstander(),
        storage=LocalStorage(),
    )
