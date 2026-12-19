# Ojà: one agent that haggles for you, in your language

A farmer sends **one voice note** in Yoruba, Hausa, Igbo, Pidgin or English. Ojà contacts many buyers at once, negotiates with all of them in parallel in each buyer's own language, and closes the best deal within the farmer's rules.

> Built for **Zura Hack: Beta Edition** (Social impact track). **Read the write-up: [WRITEUP.md](WRITEUP.md).**

**Try it:** Telegram [@ojafarmers_bot](https://t.me/ojafarmers_bot) · Live Board replay (simulated buyers, labelled): https://web-production-96d2274b.up.railway.app/live/demo · Sign up: https://web-production-96d2274b.up.railway.app/join

## What works today
- **Deterministic money understanding** in 5 languages (`apps/api/oja/language/numbers/`): "dubu talatin da biyu" → ₦32,000, "ẹgbẹ̀rún lọ́nà ọgbọ̀n" → ₦30,000, "puku iri atọ na abụọ" → ₦32,000, "30k" → ₦30,000, with or without diacritics. Plus speaking amounts back in native or trader style for TTS.
- **Honesty guards** (`apps/api/oja/agent/guards.py`): never below floor, never a fabricated competing offer or market price, AI disclosure, no floor leakage, no commitments beyond policy, "stop" in every language, kill switch. Each has tests.
- **Negotiation policy** (`apps/api/oja/agent/policy.py`): opening anchors, Boulware concession curve, tie-breaks, close / no-deal decisions.
- **Commodity and unit lexicons** with diacritic-insensitive matching; LLM intent schema with code-level read-back rules.
- **Telegram bot end to end** (`apps/api/oja/dispatch.py`): webhook with secret checks, duplicate-update protection, onboarding for farmers, buyers, vendors and shoppers in all five languages, consent, `/delete` (rows + voice files), language switching.
- **Inbound language pipeline** (`apps/api/oja/language/pipeline.py`): voice note → ffmpeg → Spitch STT → Yoruba tone marks → Claude structured extraction → code validation (read-back when a number isn't really in what was said).
- **Intake + read-back** (`apps/api/oja/agent/intake.py`): voice note → listing; asks for missing produce or floor; reads back (voice + text, yes/no buttons) only when confidence is low or the price looks wrong vs the market; corrections replace the draft.
- **Outbound renderer** (`apps/api/oja/language/render.py`): agent decides *what* (canonical act), Claude decides *how* in the target language; every money amount is checked against the act, re-rendered once, then falls back to hand-written templates in all five languages.
- **Eval harness** (`apps/api/oja/eval/run.py`, `data/eval/`): per-language accuracy for intent, commodity, quantity and exact money.
- **Market + parallel negotiation** (`apps/api/oja/agent/negotiation.py`, `oja/market/`): buyer matching by commodity, state and reliability; one thread per buyer; counters, real-competitor nudges checked against the offers ledger; per-listing lock so there is exactly one winner.
- **Timers, Deal Sheet, phone exchange** (`oja/agent/timers.py`, `oja/deals/`): deadline close, follow-ups, confirmation timeout → next best, no-deal choices; Deal Sheet PNG/PDF per party language; phones swapped only after a confirmed deal.
- **Live Board + admin** (`apps/web`, `oja/api/`): a public board per listing (anonymised buyers, original text + English gloss, best-offer ribbon, decision tape, Deal Sheet without phone numbers) over REST + SSE; a recorded six-buyer replay at `/live/demo`; landing page; token-gated admin with transcripts, pause/resume, cancel and block.
- **Voice everywhere** (`apps/api/oja/agent/voice.py`): farmers always get a voice note with every text; buyers get one when they prefer it (`/voice`) or spoke to Ọjà by voice in their last 3 messages. Amounts are spoken as words; if speech fails, the text still goes.
- **Sign-up and profiles** (`apps/api/oja/profile.py`, `oja/accounts.py`, `oja/api/me.py`, `apps/web/app/join`, `apps/web/app/me`): a `/join` page with Telegram deep links per role; `/profile`, `/language`, `/help` in the bot; `/web` sends a one-time sign-in link to a web profile where people edit their details (crops, states, pickup for buyers; categories and handle for vendors), see their markets, sign out, or delete everything.
- **Retention and abuse limits** (`apps/api/oja/retention.py`): nightly purge of voice audio after 90 days and everything else after 2 years, as the consent notice promises; 20 messages a minute per person, checked before any paid speech or LLM call. Security headers, a 404 and error pages on the web.
- **Shopper mode** (`listing.mode = "buy"`): a shopper sends one request with a budget; Ọjà finds matching vendors and haggles the price down with the same engine, guards and Deal Sheet.
- **Vendor risk score** (`apps/api/oja/market/risk.py`): deterministic signals (name mismatch, new account, suspiciously low price, pressure, refuses pay-on-delivery, reports); ≥ 0.7 excluded, ≥ 0.5 the shopper sees the reasons.
- **Prompt-injection tests** in all five languages (`apps/api/tests/test_injection.py`): buyer messages are data; a fooled model still can't close below the floor, leak it, or change the farmer's rules.
- **Production setup** (`apps/api/Dockerfile`, `apps/api/start.sh`, [`.railway/railway.ts`](.railway/railway.ts), [docs/DEPLOY.md](docs/DEPLOY.md)): Railway in Amsterdam (API + arq worker from one image, Next.js web, Postgres, Redis, a private S3-compatible bucket), privacy-safe Sentry, per-listing LLM cost cap, `/health/ready`.
- **After the handshake** (`negotiation.confirm_deal`): when a buyer accepts our ask, the deal goes straight to confirmation and the farmer is told at once; both sides then get next steps (arrange pickup, the buyer pays the seller directly, Ọjà never handles money) and saved phone numbers are swapped.
- **Market rates** (`/prices`, `oja/market/rates.py`, `oja/market/prices.py`): Ọjà's own recent deals plus NBS Selected Food Prices Watch (Oct 2024) zone averages, labelled with source and date, with a per-kg bar chart.
- **Native-speaker review sheets** (`apps/api/scripts/review_sheets.py`, `docs/review/`): every bot message per language in one workbook; corrections go back into the lexicon with one command.
- **Native-speaker voice eval kit** (`apps/api/scripts/eval_recording_kit.py`, `data/eval/recording/`).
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
uv run uvicorn oja.main:app --port 8000   # API for the Live Board + admin

cd ../web && pnpm install && pnpm dev     # http://localhost:3000, /live/demo, /admin
# translation review: export sheets, then apply a reviewer's corrections
# cd apps/api && uv run --with openpyxl python scripts/review_sheets.py export
# cd apps/api && uv run --with openpyxl python scripts/review_sheets.py import ../../docs/review/oja-review-yo.xlsx
# re-record the demo replay (real engine, simulated buyers, oja_test DB):
# cd apps/api && DATABASE_URL=postgresql+asyncpg://localhost/oja_test uv run python scripts/record_demo_board.py
```

## Repo layout
See spec §4.2. `apps/api` (FastAPI + agent), `apps/web` (Next.js Live Board, landing page, admin), `data/` (lexicon seeds, eval sets, demo personas), `docs/`.

## Licence
MIT. Credits in [CREDITS.md](CREDITS.md).
