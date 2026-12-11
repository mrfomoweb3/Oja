"""Builds the production Services from settings."""

from __future__ import annotations

from functools import lru_cache

from .agent import router
from .agent.deps import AgentDeps
from .channels.telegram import TelegramAdapter
from .config import settings
from .dispatch import Services
from .language import speech
from .language.render import ClaudeRenderer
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
    deps = router.deps_with_market(AgentDeps(renderer=ClaudeRenderer()))
    return Services(
        adapter=TelegramAdapter(s.telegram_bot_token, s.telegram_webhook_secret_token),
        speech=SpitchSpeech(),
        understander=ClaudeUnderstander(),
        storage=LocalStorage(),
        on_understood=lambda session, user, msg, res, outbox: router.on_understood(session, user, msg, res, outbox, deps),
        on_button=lambda session, user, data, outbox: router.on_button(session, user, data, outbox, deps),
        tts=lambda text, lang: speech.synthesize(text, lang),
    )
