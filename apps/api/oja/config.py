"""Settings from env / .env (spec §15.1). Secrets never logged."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(ROOT / ".env", ".env"), extra="ignore")

    app_env: str = "development"
    demo_mode: bool = True
    public_base_url: str = ""
    database_url: str = "postgresql+asyncpg://oja:oja@localhost:5432/oja"
    redis_url: str = "redis://localhost:6379/0"
    scheduler_backend: str = "inprocess"
    admin_api_token: str = ""  # bearer token for /api/admin/*, /api/threads/* (admin console)
    web_origin: str = "http://localhost:3000"  # CORS for the Next.js app  # "arq" in deployment (Redis + worker)
    telegram_bot_token: str = ""
    telegram_webhook_secret_path: str = ""
    telegram_webhook_secret_token: str = ""
    anthropic_api_key: str = ""
    llm_model: str = "claude-sonnet-5-5"
    llm_model_fast: str = ""
    spitch_api_key: str = ""
    share_token_secret: str = ""
    whatsapp_enabled: bool = False
    number_speech_style_yo: str = "trader"
    number_speech_style_ha: str = "native"
    number_speech_style_ig: str = "trader"
    max_cost_usd_per_listing: float = 0.50

    def number_style(self, lang: str) -> str:
        return {"yo": self.number_speech_style_yo, "ha": self.number_speech_style_ha,
                "ig": self.number_speech_style_ig}.get(lang, "trader")


@lru_cache
def settings() -> Settings:
    return Settings()
