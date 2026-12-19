# Credits

Ojà is built on the following tools, libraries, data and AI services. All code was written during Zura Hack: Beta Edition (7–20 Dec 2026).

## AI and speech
- **Spitch**: Nigerian-language speech-to-text, text-to-speech, Yoruba tone marking, translation. https://spitch.app
- **National Bureau of Statistics (NBS), Nigeria**: "Selected Food Prices Watch (October 2024)" national and zone average retail prices (https://nigerianstat.gov.ng/elibrary/read/1241592, tables: https://nigerianstat.gov.ng/resource/selected_food_oct_2024.xlsx). Shown in the bot's /prices as dated, labelled shop prices; converted by `apps/api/scripts/import_nbs_prices.py`.
- **Groq** (GroqCloud, `openai/gpt-oss-120b` by OpenAI, Apache-2.0 weights): the deployed LLM for language understanding and reply rendering, via Groq's OpenAI-compatible API with strict JSON-schema output.
- **Anthropic Claude**: language understanding, negotiation reasoning, rendering. Also used as a coding assistant (Claude Code) during the build.

## Libraries
- FastAPI, Pydantic, pydantic-settings, Uvicorn, HTTPX, PyYAML
- SQLAlchemy, Alembic, asyncpg, PostgreSQL
- structlog
- sentry-sdk (error reporting, optional), MIT
- urllib3 (sentry-sdk dependency), MIT
- Hypothesis, pytest, Ruff, mypy, uv
- ffmpeg (audio conversion)
- arq (Redis job queue for timers), MIT
- boto3 / botocore (S3-compatible bucket storage), Apache-2.0
- Pillow (Deal Sheet PNG/PDF), MIT-CMU (HPND)
- Next.js, React, MIT
- Tailwind CSS (v4), MIT
- lucide-react icons, ISC
- ESLint, TypeScript, pnpm
- Noto Sans + Noto Serif Display Italic (web app, via `next/font`), SIL Open Font License 1.1
- DejaVu Sans fonts (Deal Sheet; vendored in `apps/api/oja/deals/fonts/` with their licence), Bitstream Vera licence + public domain

## Platforms
- Telegram Bot API
- Railway (API + worker hosting, Postgres, Redis, Buckets storage; `railway` IaC SDK), Vercel (web), Sentry (errors). Supabase Storage supported as a fallback

_To be completed as components land: Mem0, Redis/Upstash, Supabase, Sentry, Langfuse, NBS Selected Food Price Watch data, N-ATLaS (if evaluated)._

## Photos
- Landing hero: farmer with tomatoes, image supplied by the project team.
- "Maize cultivation, Kaduna city, Nigeria 05" by Onisp, Wikimedia Commons, CC BY-SA 4.0 (landing rules section; resized). https://commons.wikimedia.org/wiki/File:Maize_cultivation,_Kaduna_city,_Nigeria_05.jpg
