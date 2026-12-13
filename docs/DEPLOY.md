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
- `NEXT_PUBLIC_TELEGRAM_BOT=<bot username>` (optional; shows "Try it on Telegram")

Then put the Vercel domain in the API's `WEB_ORIGIN` secret (CORS) and redeploy the API.

## 6. Smoke test (do it in a private/incognito window)

1. Message the bot from a fresh Telegram account. Onboarding should start in the language you write in.
2. As a farmer, send a voice note listing produce. You should get the read-back as voice + text.
3. Open the Live Board link it gives you in a private window: no login, no phone numbers.
4. `/admin` with `ADMIN_API_TOKEN`: the listing and its threads are there.
5. `/live/demo` still plays and is labelled **Simulated · demo buyers**.

## Observability and privacy

- **Sentry** is errors only: no tracing, no request bodies, headers, cookies, query strings, local variables,
  database query data or LLM inputs/outputs (`oja/observability.py`). It is off when `SENTRY_DSN` is empty.
- **Cost guard:** when a listing's LLM spend reaches `MAX_COST_USD_PER_LISTING` (default $0.50), its replies
  switch to the fixed templates. Look for a `cost_guard` event in the admin timeline.
- **Readiness:** `/health/ready` runs `SELECT 1`, and Fly takes a machine out of rotation when it fails.

## Verify on the first deploy

- The Supabase Storage calls (`oja/storage.py`, `SupabaseStorage`) are written against the Storage REST API
  and tested against a fake. Upload, fetch and delete one voice note on the real bucket before the demo.
- The Docker image is built in CI (`docker` job). It wasn't built on the dev machine.
