# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Next.js 15 (App Router, TypeScript, Tailwind) in `apps/web`, reading the FastAPI API in `apps/api` (spec §4, `docs/OJA_BUILD_SPEC.md`). The Telegram bot is the farmer's interface; the web app is the Live Board, landing page and admin console.

## Users

- **Farmers (primary product users, not web users):** Nigerian smallholders who sell produce (maize, rice, yams, tomatoes…) and speak Hausa, Yoruba, Igbo, Nigerian Pidgin or English. They send one voice note on Telegram and get the result back as voice + text + Deal Sheet. They do not need the web app.
- **Buyers:** aggregators, processors, traders and restaurants who negotiate with Ọjà on Telegram in their own language.
- **Live Board viewers (confirmed primary web audience):** hackathon judges and the demo audience, watching on a laptop or projector, often while the demo video plays. They must understand within seconds that one voice note started many real negotiations in several languages at once, and see the best deal win.
- **Admins:** the team running the demo and production: read transcripts, pause a thread (kill switch), cancel a listing, read metrics.

## Product Purpose

Ọjà is one AI agent that haggles for you, in your language. A farmer sends a single voice note; Ọjà negotiates with many buyers in parallel over Telegram and closes the best deal inside the farmer's rules (floor, deadline). Success: a higher price than the first offer (headline metric: price uplift vs the first offer received), reached honestly, quickly, and explained in the farmer's own language.

## Positioning

Negotiation as the product, in Nigerian languages, by voice. Every price Ọjà quotes is checked in code: it never goes below the floor, never invents a competing offer (leverage only cites real offers in the ledger), never leaks the floor or anyone's phone number, says it is an AI, and stops when told "stop" in any language. The Live Board shows those decisions as they happen.

## Operating Context

- Built for Zura Hack: Beta Edition (social impact track); submission Sun 20 Dec 2026. The Live Board is the demo screen in the video (spec §19).
- The board is public read-only via a signed share link (`/live/[listingId]?t=token`); it hides names and phone numbers (buyers appear as Buyer A/B/C with language and state) and updates live over SSE.
- Messages are shown in their original language with an English gloss.
- Ọjà never handles money; Deal Sheets state who pays whom.

## Capabilities and Constraints

- Languages: yo, ha, ig, pcm, en. All non-English copy is a draft pending native-speaker review.
- Demo markets run 3 minutes; production 6 hours.
- Anything simulated (demo buyers) must be labelled SIMULATED; never fake a live result.
- Admin auth is a bearer token for now (spec wants Supabase magic link later).

## Brand Commitments

- Name: **Ọjà** (Yoruba for "market"), always with its diacritics. No existing logo or assets (confirmed): the web app sets the identity with a typographic wordmark.
- Spec direction (binding): market-inspired but clean; warm neutrals; one accent colour, deep green; large numerals; a typeface with full Yoruba/Igbo/Hausa diacritic coverage; calm win state, no confetti.

## Evidence on Hand

- Real system behaviour from the test suite (multi-buyer scenarios, guard blocks, Deal Sheets in `apps/api/oja/deals/`).
- No real users, testimonials, press, or production metrics yet. Do not invent any; demo data must be labelled.

## Product Principles

1. Show the negotiation, not a dashboard about it: real messages, real offers, real decisions.
2. Honesty is visible: the guards' decisions are part of the story.
3. Every language is first-class; English is the gloss, not the original.
4. Calm confidence: firm, polite, fast, like a good market trader.

## Accessibility & Inclusion

WCAG AA contrast, keyboard navigable, `prefers-reduced-motion` respected (spec §13.1). Diacritics must render correctly everywhere.
