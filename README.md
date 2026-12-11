# Ojà: one agent that haggles for you, in your language

A farmer sends **one voice note** in Yoruba, Hausa, Igbo, Pidgin or English. Ojà contacts many buyers at once, negotiates with all of them in parallel in each buyer's own language, and closes the best deal within the farmer's rules.

> Built for **Zura Hack: Beta Edition** (Social impact track). Status: **Day 2 of 10**. See [docs/spike.md](docs/spike.md).

## What works today
- **Deterministic money understanding** in 5 languages (`apps/api/oja/language/numbers/`): "dubu talatin da biyu" → ₦32,000, "ẹgbẹ̀rún lọ́nà ọgbọ̀n" → ₦30,000, "puku iri atọ na abụọ" → ₦32,000, "30k" → ₦30,000, with or without diacritics. Plus speaking amounts back in native or trader style for TTS.
- **Honesty guards** (`apps/api/oja/agent/guards.py`): never below floor, never a fabricated competing offer or market price, AI disclosure, no floor leakage, no commitments beyond policy, "stop" in every language, kill switch. Each has tests.
- **Negotiation policy** (`apps/api/oja/agent/policy.py`): opening anchors, Boulware concession curve, tie-breaks, close / no-deal decisions.
- **Commodity and unit lexicons** with diacritic-insensitive matching; LLM intent schema with code-level read-back rules.
- **Telegram bot end to end** (`apps/api/oja/dispatch.py`): webhook with secret checks, duplicate-update protection, onboarding for farmers, buyers, vendors and shoppers in all five languages, consent, `/delete` (rows + voice files), language switching.
- **Inbound language pipeline** (`apps/api/oja/language/pipeline.py`): voice note → ffmpeg → Spitch STT → Yoruba tone marks → Claude structured extraction → code validation (read-back when a number isn't really in what was said).
- **Postgres schema** (spec §7) with Alembic migrations and row-level security.
- **Day 1 spike tooling**: Spitch probe, number-speech listening test, Telegram echo bot.

## Run
```bash
cd apps/api
uv sync --python 3.12
uv run pytest -q
cp ../../.env.example ../../.env   # add keys
createdb oja && uv run alembic upgrade head
uv run python scripts/run_polling.py      # full bot, no public URL needed
```

## Repo layout
See spec §4.2. `apps/api` (FastAPI + agent), `apps/web` (Next.js live board, coming Day 6), `data/` (lexicon seeds, eval sets, demo personas), `docs/`.

## Licence
MIT. Credits in [CREDITS.md](CREDITS.md).
