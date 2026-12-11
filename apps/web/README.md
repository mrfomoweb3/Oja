# Ọjà web

Next.js app for the Live Board (`/live/[listingId]?t=<share token>`), the recorded demo (`/live/demo`), the landing page (`/`) and the admin console (`/admin`).

```bash
pnpm install
NEXT_PUBLIC_API_BASE=http://localhost:8000 pnpm dev
```

Optional: `NEXT_PUBLIC_TELEGRAM_BOT=<bot username>` shows a "Try it on Telegram" button on the landing page.

The demo replay in `public/demo/` is recorded from the real engine with simulated buyers by `apps/api/scripts/record_demo_board.py`. Design notes: `.impeccable/surfaces/apps-web-app-live.md` at the repo root.
