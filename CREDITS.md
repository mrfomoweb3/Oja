# Credits

Ojà is built on the following tools, libraries, data and AI services. All code was written during Zura Hack: Beta Edition (7–20 Dec 2026).

## AI and speech
- **Spitch**: Nigerian-language speech-to-text, text-to-speech, Yoruba tone marking, translation. https://spitch.app
- **Anthropic Claude**: language understanding, negotiation reasoning, rendering. Also used as a coding assistant (Claude Code) during the build.

## Libraries
- FastAPI, Pydantic, pydantic-settings, Uvicorn, HTTPX, PyYAML
- SQLAlchemy, Alembic, asyncpg, PostgreSQL
- structlog
- Hypothesis, pytest, Ruff, mypy, uv
- ffmpeg (audio conversion)
- arq (Redis job queue for timers), MIT
- Pillow (Deal Sheet PNG/PDF), MIT-CMU (HPND)
- DejaVu Sans fonts (Deal Sheet; vendored in `apps/api/oja/deals/fonts/` with their licence), Bitstream Vera licence + public domain

## Platforms
- Telegram Bot API

_To be completed as components land: Mem0, Redis/Upstash, Supabase, Next.js, shadcn/ui, Tailwind, TanStack Query, Sentry, Langfuse, NBS Selected Food Price Watch data, N-ATLaS (if evaluated), Noto Sans / Inter fonts._
