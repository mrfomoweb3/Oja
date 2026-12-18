# Deploying Ọjà

Production layout (spec §19):

| Piece | Where | What it needs |
|---|---|---|
| API + Telegram webhook | Fly.io app `oja-api`, process `web` | Postgres, Redis, the secrets below |
| Timer worker (nudges, deadlines, follow-ups) | same Fly app, process `worker` (`arq`) | same image, same secrets |
| Postgres | Supabase | a database URL |
| Voice notes + Deal Sheets | Supabase Storage, one **private** bucket | service key (server only) |
| Redis (timer queue) | Upstash | a `rediss://` URL |
| Live Board, landing, admin | Vercel (`apps/web`) | `NEXT_PUBLIC_API_BASE` |
| Errors | Sentry (optional) | a DSN |

Nothing here handles money, and no bank account numbers are stored anywhere.

## 1. Supabase

1. Create a project in the region closest to Nigeria (e.g. `eu-west`, or `af-south-1` if offered).
2. **Database URL:** Project Settings → Database → connection string, **Session pooler** (port 5432).
   Change the scheme to `postgresql+asyncpg://`. Don't use the transaction pooler (6543): asyncpg's
   prepared statements break behind it.
3. **Storage:** Storage → New bucket → name `oja-private`, **Public: off**. Ọjà reads and writes it with the
   service key and never hands out public URLs. The Live Board's public Deal Sheet goes through the API,
   which checks the share token first.
4. Copy the project URL and the `service_role` key. The service key is server-only: never put it in the web
   app or in any `NEXT_PUBLIC_*` variable.

## 2. Upstash Redis

Create a Redis database (region close to the Fly region). Copy the `rediss://…` URL.

## 3. Fly.io (API + worker)

```bash
cd apps/api
fly launch --no-deploy --copy-config     # keeps fly.toml; pick your own app name if oja-api is taken
fly secrets set \
  DATABASE_URL='postgresql+asyncpg://…' \
  REDIS_URL='rediss://…' \
  PUBLIC_BASE_URL='https://<app>.fly.dev' \
  WEB_ORIGIN='https://<your-vercel-domain>' \
  WEB_BASE_URL='https://<your-vercel-domain>' \
  TELEGRAM_BOT_TOKEN='…' \
  TELEGRAM_WEBHOOK_SECRET_PATH="$(openssl rand -hex 16)" \
  TELEGRAM_WEBHOOK_SECRET_TOKEN="$(openssl rand -hex 32)" \
  ANTHROPIC_API_KEY='…' \
  SPITCH_API_KEY='…' \
  SUPABASE_URL='https://<project>.supabase.co' \
  SUPABASE_SERVICE_KEY='…' \
  SHARE_TOKEN_SECRET="$(openssl rand -hex 32)" \
  ADMIN_API_TOKEN="$(openssl rand -hex 24)" \
  SENTRY_DSN='…'                          # optional
fly deploy
fly scale count web=1 worker=1
```

`fly.toml` already sets `APP_ENV=production`, `SCHEDULER_BACKEND=arq` and `DEMO_MODE=false`. Migrations run
on each `web` start (`alembic upgrade head`).

Check:

```bash
curl https://<app>.fly.dev/health          # {"status":"ok"}
curl https://<app>.fly.dev/health/ready    # {"status":"ok"} once Postgres answers; 503 otherwise
fly logs                                    # web and worker output
```

## 4. Telegram webhook

From a machine that has the same secrets in `.env` (or with `fly ssh console`):

```bash
cd apps/api && uv run python scripts/set_webhook.py
```

It prints `webhook set` and never prints the secret path. Telegram also sends the secret token in a
header, which the API checks on every request.

## 5. Vercel (web)

Import the repo, set **Root Directory** to `apps/web`, framework Next.js, and add:

- `NEXT_PUBLIC_API_BASE=https://<app>.fly.dev`
- `NEXT_PUBLIC_TELEGRAM_BOT=<bot username>` (without the @). The sign-up page (`/join`) uses it for
  "Start in Telegram" deep links (`t.me/<bot>?start=farmer|buyer|vendor|shop`); without it the page
  tells people which command to send instead.
- `API_BASE` (optional): the API URL the web *server* uses for profile pages; defaults to `NEXT_PUBLIC_API_BASE`.

Then put the Vercel domain in the API's `WEB_ORIGIN` and `WEB_BASE_URL` secrets and redeploy the API.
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
- **Readiness:** `/health/ready` runs `SELECT 1`, and Fly takes a machine out of rotation when it fails.
- **Retention (spec §15.4):** the worker runs `oja/retention.py` every night at 03:17 UTC: voice audio
  older than `VOICE_RETENTION_DAYS` (90) is deleted from Storage (the transcript stays); markets,
  messages, offers, deals, Deal Sheets and agent decisions older than `DATA_RETENTION_DAYS` (730) are
  deleted; expired sign-in links, web sessions and old Telegram update ids are cleared. Look for the
  `retention_purge` log line. To run it by hand: `DATABASE_URL=… SUPABASE_URL=… SUPABASE_SERVICE_KEY=…
  uv run python scripts/purge.py`. These numbers are the ones the consent notice states: change both
  together.
- **Rate limit (spec §15.6):** more than `MAX_MESSAGES_PER_MINUTE` (20) texts or voice notes a minute
  from one person are dropped before speech-to-text or the LLM runs (`rate_limited` log line).
- **Web security headers** (`apps/web/next.config.ts`): a Content-Security-Policy that allows network,
  audio and images only from the site and `NEXT_PUBLIC_API_BASE`, no framing, HSTS in production.
  `/me`, `/signin`, `/admin` and real boards send `noindex`, `no-store` and `no-referrer` (share tokens
  live in board URLs). If the API moves to another domain, rebuild the web app so the policy follows.

## Verify on the first deploy

- The Supabase Storage calls (`oja/storage.py`, `SupabaseStorage`) are written against the Storage REST API
  and tested against a fake. Upload, fetch and delete one voice note on the real bucket before the demo.
- The Docker image is built in CI (`docker` job). It wasn't built on the dev machine.
