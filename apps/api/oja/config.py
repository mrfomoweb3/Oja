"""Settings from env / .env (spec §15.1). Secrets never logged."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def project_root(here: Path) -> Path:
    """The repo root in a checkout (apps/api/oja/config.py), the app dir in a container (/app/oja/config.py)."""
    if os.environ.get("OJA_ROOT"):
        return Path(os.environ["OJA_ROOT"])
    return here.parents[3] if len(here.parents) > 3 else here.parents[1]


ROOT = project_root(Path(__file__).resolve())


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(ROOT / ".env", ".env"), extra="ignore")

    app_env: str = "development"
    demo_mode: bool = True
    sentry_dsn: str = ""  # errors only; empty = off
    public_base_url: str = ""
    database_url: str = "postgresql+asyncpg://oja:oja@localhost:5432/oja"
    redis_url: str = "redis://localhost:6379/0"
    scheduler_backend: str = "inprocess"  # "arq" in deployment (Redis + worker)
    admin_api_token: str = ""  # bearer token for /api/admin/*, /api/threads/* (admin console)
    web_origin: str = "http://localhost:3000"  # CORS for the Next.js app
    web_base_url: str = ""  # public URL of the web app, for /web sign-in links; empty = web sign-in off
    telegram_bot_token: str = ""
    telegram_webhook_secret_path: str = ""
    telegram_webhook_secret_token: str = ""
    anthropic_api_key: str = ""
    llm_provider: str = ""  # "anthropic" | "groq"; empty = groq when only GROQ_API_KEY is set, else anthropic
    llm_model: str = "claude-sonnet-5-5"  # Anthropic model
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"  # needs strict JSON-schema output on Groq
    groq_base_url: str = "https://api.groq.com/openai/v1"
    llm_model_fast: str = ""
    spitch_api_key: str = ""
    share_token_secret: str = ""
    whatsapp_enabled: bool = False
    number_speech_style_yo: str = "trader"
    number_speech_style_ha: str = "native"
    number_speech_style_ig: str = "trader"
    max_cost_usd_per_listing: float = 0.50
    voice_retention_days: int = 90  # spec §15.4; the consent notice states these numbers
    data_retention_days: int = 730
    max_messages_per_minute: int = 20  # per user (spec §15.6)
    # storage: Supabase Storage (private bucket) when both are set, else local disk
    supabase_url: str = ""
    supabase_service_key: str = ""
    storage_bucket: str = "oja-private"
    storage_dir: str = ""  # local storage root; default <repo>/data/storage
    # storage: any S3-compatible bucket (Railway Buckets, R2, AWS) when endpoint + keys are set; wins over Supabase
    s3_endpoint: str = ""
    s3_bucket: str = ""
    s3_access_key_id: str = ""
    s3_secret_access_key: str = ""
    s3_region: str = "auto"

    @field_validator("database_url")
    @classmethod
    def _asyncpg_url(cls, v: str) -> str:
        """Railway / Heroku-style postgres:// or postgresql:// URLs → the asyncpg driver."""
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+asyncpg://" + v[len(prefix):]
        return v

    def number_style(self, lang: str) -> str:
        return {"yo": self.number_speech_style_yo, "ha": self.number_speech_style_ha,
                "ig": self.number_speech_style_ig}.get(lang, "trader")


@lru_cache
def settings() -> Settings:
    return Settings()
