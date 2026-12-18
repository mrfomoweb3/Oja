# Deploying Ọjà

Production layout (spec §19). Everything, the web app included, runs in one Railway project, `oja`, in
Amsterdam (`europe-west4-drams3a`): the nearest Railway region to Nigeria, and next to Telegram's Bot API.

| Piece | Where | What it needs |
|---|---|---|
| API + Telegram webhook | Railway service `api` | Postgres, Redis, the bucket, the secrets below |
| Timer worker (nudges, deadlines, follow-ups, nightly retention purge) | Railway service `worker` (`arq`) | same image, `OJA_PROCESS=worker` |
| Postgres | Railway Postgres | `${{Postgres.DATABASE_URL}}` (private network) |
| Redis (timer queue) | Railway Redis | `${{Redis.REDIS_URL}}` (private network) |
| Voice notes + Deal Sheets | Railway Bucket `oja-private` (S3-compatible, private, `ams`) | `S3_*` variables (server only) |
| Live Board, landing, sign-up, profiles, admin | Railway `web` (`apps/web`) | `NEXT_PUBLIC_API_BASE` |
| Errors | Sentry (optional) | a DSN |

Nothing here handles money, and no bank account numbers are stored anywhere.

The infrastructure is code: [`.railway/railway.ts`](../.railway/railway.ts) declares the databases, the
bucket, both services, their region, Dockerfile build, the API's health check and restart policies.
Variables are deliberately **not** in that file (secrets never go in git).

```bash
npm install                # once, at the repo root: Railway's IaC SDK
railway config plan        # what would change (safe)
railway config apply       # apply it
```

## 1. Create the project (first time only)

The `oja` project already exists. To rebuild it from nothing in another account:

```bash
railway init --name oja                       # from the repo root
railway add --database postgres
railway add --database redis
railway bucket create oja-private --region ams
railway add --service api
railway add --service worker
railway config apply                          # region, build, health check, restart policy
```

## 2. Variables

Set on **both** `api` and `worker` (Railway resolves the `${{…}}` references to private-network URLs; the
app converts `postgresql://` to the asyncpg driver itself):

```bash
for s in api worker; do
  railway variable set --service $s --skip-deploys \
    'DATABASE_URL=${{Postgres.DATABASE_URL}}' 'REDIS_URL=${{Redis.REDIS_URL}}' \
    APP_ENV=production SCHEDULER_BACKEND=arq DEMO_MODE=false OJA_ROOT=/app
done
railway variable set --service worker --skip-deploys OJA_PROCESS=worker
railway variable set --service api --skip-deploys PORT=8080
```

Bucket credentials, on both services. `railway bucket credentials --bucket oja-private --json` prints
`endpoint`, `bucketName`, `region`, `accessKeyId` and `secretAccessKey`; map them to `S3_ENDPOINT`,
`S3_BUCKET`, `S3_REGION`, `S3_ACCESS_KEY_ID` and `S3_SECRET_ACCESS_KEY`. Pipe secret values in with
`--stdin` so they never land in shell history:

```bash
printf %s '<value>' | railway variable set --service api --skip-deploys --stdin S3_SECRET_ACCESS_KEY
```

Secrets (on both services unless noted; generate random ones with `openssl rand -hex 32`):

| Variable | Notes |
|---|---|
| `TELEGRAM_BOT_TOKEN` | from @BotFather |
| `TELEGRAM_WEBHOOK_SECRET_PATH`, `TELEGRAM_WEBHOOK_SECRET_TOKEN` | random; `api` only |
| `LLM_PROVIDER` | `groq` or `anthropic` |
| `GROQ_API_KEY` (or `ANTHROPIC_API_KEY`), `SPITCH_API_KEY` | |
| `ADMIN_API_TOKEN` | random; `api` only (already set) |
| `PUBLIC_BASE_URL` | the API's public URL; `api` only |
| `WEB_ORIGIN`, `WEB_BASE_URL` | the `web` service URL |
| `SENTRY_DSN` | optional |

## 3. Deploy

```bash
cd apps/api
railway up --service api --ci       # builds the Dockerfile, migrates, then serves on $PORT
railway up --service worker --ci    # same image; start.sh runs arq when OJA_PROCESS=worker
```

A deploy only goes live once `/health/ready` answers (Postgres reachable). Migrations run on each `api`
start, before uvicorn. Railway skips a deploy when none of the watched files changed (`oja/**`,
`pyproject.toml`, `uv.lock`, `Dockerfile`, `start.sh`, `alembic.ini`).

Check:

```bash
curl https://<api-domain>/health          # {"status":"ok"}
curl https://<api-domain>/health/ready    # {"status":"ok"} once Postgres answers; 503 otherwise
railway logs --service api                # or --service worker: "Starting worker for 2 functions"
```

Public API domain: create it with `railway domain --service api --port 8080`. Uvicorn listens on
`0.0.0.0:$PORT` (IPv4) for Railway's edge.

## 4. Telegram webhook

With the `api` service's variables injected locally:

```bash
cd apps/api && railway run --service api uv run python scripts/set_webhook.py
```

It prints `webhook and command menu set` and never prints the secret path. Telegram also sends the
secret token in a header, which the API checks on every request.

## 5. Web (Railway service `web`)

The site is a third Railway service, `web`, built from `apps/web/Dockerfile` (Next.js standalone
server, Amsterdam). Live at https://web-production-96d2274b.up.railway.app. Its variables:

- `NEXT_PUBLIC_API_BASE=https://api-production-2977d625.up.railway.app` (the `api` service's domain)
- `NEXT_PUBLIC_TELEGRAM_BOT=<bot username>` (without the @). The sign-up page (`/join`) uses it for
  "Start in Telegram" deep links (`t.me/<bot>?start=farmer|buyer|vendor|shop`); without it the page
  tells people which command to send instead.
- `API_BASE`: the API URL the web *server* uses for profile pages; defaults to `NEXT_PUBLIC_API_BASE`.
- `PORT=8080`, `RAILWAY_DOCKERFILE_PATH=Dockerfile`.

`NEXT_PUBLIC_*` values are baked in at build time, so after changing one, rebuild:

    railway up apps/web --path-as-root --service web --detach

The web domain is in the API's `WEB_ORIGIN` and `WEB_BASE_URL` (both set on `api` and `worker`).
`WEB_BASE_URL` is where the bot's `/web` sign-in links point; while it is empty the bot says web
sign-in isn't set up and everything else still works in the chat.

### Sign-up and profiles

- People sign up in the bot (`/start`, or a deep link from `/join`). Telegram is the identity: there
  are no passwords and no emails.
- `/profile` shows a profile in the chat; `/language` changes language; `/web` sends a one-time
  sign-in link (`/signin#<token>`, 15 minutes, works once). The token is in the URL fragment, so it
  never reaches server logs or Telegram's link preview, and the page only exchanges it when the person
  presses Continue.
- The web app keeps the 30-day session token in an httpOnly cookie and calls `/api/me*` from its
  server. Only SHA-256 hashes of link and session tokens are stored. `/delete` (bot) or "Delete your
  data" (web) removes everything and signs out every browser.
- `scripts/set_webhook.py` also sets the bot's command menu (`/start`, `/profile`, `/web`, …).

## 6. Smoke test (do it in a private/incognito window)

1. Message the bot from a fresh Telegram account. Onboarding should start in the language you write in.
2. As a farmer, send a voice note listing produce. You should get the read-back as voice + text.
3. Open the Live Board link it gives you in a private window: no login, no phone numbers.
4. `/admin` with `ADMIN_API_TOKEN`: the listing and its threads are there.
5. `/live/demo` still plays and is labelled **Simulated · demo buyers**.
6. Open `/join`: each "Start in Telegram" button opens the bot with the role already chosen.
7. In the bot send `/web`, open the link, press Continue: `/me` shows your profile. Change a detail,
   save, then sign out. Opening the same link again must say it has expired or was used.

## Observability and privacy

- **Sentry** is errors only: no tracing, no request bodies, headers, cookies, query strings, local variables,
  database query data or LLM inputs/outputs (`oja/observability.py`). It is off when `SENTRY_DSN` is empty.
- **Cost guard:** when a listing's LLM spend reaches `MAX_COST_USD_PER_LISTING` (default $0.50), its replies
  switch to the fixed templates. Look for a `cost_guard` event in the admin timeline.
- **Readiness:** `/health/ready` runs `SELECT 1`, and Railway only switches traffic to a new deploy once it passes.
- **Retention (spec §15.4):** the worker runs `oja/retention.py` every night at 03:17 UTC: voice audio
  older than `VOICE_RETENTION_DAYS` (90) is deleted from Storage (the transcript stays); markets,
  messages, offers, deals, Deal Sheets and agent decisions older than `DATA_RETENTION_DAYS` (730) are
  deleted; expired sign-in links, web sessions and old Telegram update ids are cleared. Look for the
  `retention_purge` log line. To run it by hand inside the worker:
  `railway ssh --service worker -- python -c "import asyncio; from oja.worker import nightly_purge; print(asyncio.run(nightly_purge({})))"`. These numbers are the ones the consent notice states: change both
  together.
- **Rate limit (spec §15.6):** more than `MAX_MESSAGES_PER_MINUTE` (20) texts or voice notes a minute
  from one person are dropped before speech-to-text or the LLM runs (`rate_limited` log line).
- **Web security headers** (`apps/web/next.config.ts`): a Content-Security-Policy that allows network,
  audio and images only from the site and `NEXT_PUBLIC_API_BASE`, no framing, HSTS in production.
  `/me`, `/signin`, `/admin` and real boards send `noindex`, `no-store` and `no-referrer` (share tokens
  live in board URLs). If the API moves to another domain, rebuild the web app so the policy follows.

## Verified on Railway (18 Dec 2026)

- The Docker image builds on Railway; `api` migrates and passes `/health/ready`; `worker` starts with
  `run_timer` and `cron:nightly_purge` and reaches Redis.
- `S3Storage` round-trip on the real `oja-private` bucket: upload, download, missing key →
  `FileNotFoundError`, prefix delete.
- Still to check once the keys are in: a real Telegram voice note end to end (webhook → Spitch →
  Claude → reply), and a Deal Sheet written by the worker and served by the API.
- `SupabaseStorage` remains as a fallback (used only when the `S3_*` variables are empty and
  `SUPABASE_*` are set); it is tested against a fake only.
