# Ọjà: one voice note, every buyer, the best price

**Zura Hack: Beta Edition · Social impact track**
Try it: Telegram [@ojafarmers_bot](https://t.me/ojafarmers_bot) · Live Board demo: https://web-production-96d2274b.up.railway.app/live/demo · Code: this repository (MIT)

---

## 1. The problem

A smallholder farmer in Nigeria usually sells to whoever comes first. Calling ten buyers, comparing their offers and pushing them against each other takes time, airtime and confidence. Most farmers don't have the first two to spare. Middlemen know this, so the first offer is often the last.

The tools that exist mostly show prices. A price board tells a farmer what maize sold for last month. It does not get anyone to pay that price. And most of these tools work in English, by text, while many farmers prefer to speak Hausa, Yorùbá, Igbo or Pidgin.

## 2. Who it is for

- **Farmers (main users):** they send one voice note in their own language, then wait for the result.
- **Buyers (traders, aggregators, processors):** they register once on Telegram with the crops and states they buy in. They then receive real lots to bid on, in their own language.
- **Shoppers (second mode):** someone buying a phone or other goods from Instagram-style vendors. Ọjà haggles with several vendors and flags scam signs.

## 3. What Ọjà does

1. **The farmer sends one voice note**, e.g. *"Ina da buhu ashirin na masara a Zaria. Ba zan sayar ƙasa da naira dubu talatin a buhu ba."* ("I have 20 bags of maize in Zaria. I won't sell below ₦30,000 a bag.")
2. **Ọjà understands it.** It works out the produce, quantity, unit, place and the farmer's lowest price. When it is unsure, it reads the details back for a yes/no.
3. **It contacts every matching buyer at once.** Matching is by crop, state and reliability. Each buyer is addressed in their own language and told up front that Ọjà is an AI assistant.
4. **It negotiates with all of them in parallel.** It opens high and concedes slowly. It uses a real offer from one buyer to push another, and never invents one.
5. **It closes the best deal at or above the farmer's floor.**
   - When a buyer accepts Ọjà's asking price, the deal moves straight to the final Yes/No confirmation.
   - The farmer is told the agreed price and total immediately.
   - If nobody reaches the floor by the deadline, the farmer chooses: more time, a lower price, or end.
6. **Both sides get a Deal Sheet** (PDF, in each person's language), plus clear next steps:
   - Arrange the pickup. Phone numbers are swapped only now.
   - The buyer pays the farmer directly, cash or transfer.
   - Check the money arrived before handing over the goods.
   - **Ọjà never handles money.**
7. **The farmer hears the result as a voice note** in their language, with amounts spoken as words.

Anyone with the share link can watch the market on the **Live Board**. It shows one card per buyer, with the original message, an English gloss, the current best offer, and a tape that explains every decision the agent made. Buyers on the board are anonymous ("Buyer A"); no names or phone numbers appear.

### Also in the bot
- **/prices:** market rates per crop, with a bar chart. It shows two clearly labelled sources:
  - Ọjà's own closed deals from the last 60 days;
  - the **National Bureau of Statistics "Selected Food Prices Watch" (October 2024)** zone averages, each with its source and date.
- **/profile, /language, /voice, /web, /delete.** People can see and edit their details on the web, change language, choose voice replies, or delete everything they ever sent.

## 4. How the language layer works

Ọjà is built for speech in five languages: **Yorùbá, Hausa, Igbo, Nigerian Pidgin and English.**

**Inbound (what people say):**
1. The voice note is converted with ffmpeg, then transcribed by **Spitch** speech-to-text in the speaker's language. Yorùbá text gets tone marks restored with Spitch.
2. An LLM turns the text into a fixed, typed structure: intent, produce, quantity, unit, price, conditions and sentiment. Production uses **gpt-oss-120b on Groq** with strict JSON-schema output; Anthropic Claude is supported as an alternative provider.
3. **Money is never left to the model alone.** A deterministic number engine reads amounts in all five languages:
   - "dubu talatin da biyu" → ₦32,000
   - "ẹgbẹ̀rún lọ́nà ọgbọ̀n" → ₦30,000
   - "puku iri atọ na abụọ" → ₦32,000
   - "30k" → ₦30,000

   It works with or without diacritics. If the model reports a number the speaker did not actually say, Ọjà asks the speaker to confirm instead of guessing.
4. Units are resolved too ("buhu", "àpò", "akpa" → 100 kg bag). A total-lot amount is converted to a per-bag price, and when "per bag or for everything?" is unclear, Ọjà asks.

**Outbound (what Ọjà says):**
1. The agent decides *what* to say as a typed "act": counter at ₦36,000, ask for price, confirm, and so on.
2. The LLM decides *how* to say it naturally in the target language.
3. Every rendered message is checked in code. It must contain exactly the act's amounts and nothing else. If it fails twice, a hand-written template in that language is used. A wrong number is never sent.
4. Farmers always get a voice note (Spitch text-to-speech) alongside the text. Buyers get one if they prefer voice.

## 5. The agent design

The agent is plain, testable async Python over Postgres. Every decision is written to an audit log (`agent_events`), which the Live Board reads.

- **Negotiation policy:** an opening anchor above the floor and a slow (Boulware-style) concession curve towards it. Ọjà never asks a buyer for more than it last asked them, and caps the rounds per buyer.
- **Market orchestrator:** it ranks valid offers, closes early when the farmer's target is met, and closes at the deadline with the best offer above the floor. Otherwise it is a no-deal, and the farmer decides what happens next.
- **Leverage only from real offers:** when Ọjà tells a buyer "another buyer offered ₦31,000", the claim must point to a real offer row in the ledger, or the message is blocked.
- **Exactly one winner:** a per-listing database lock means two buyers can never both be told they won.
- **Timers** run on a Redis queue (arq): market deadline, polite follow-ups, the winner's confirmation timeout (then the next best buyer), and the no-deal answer timeout.
- **Shopper mode** reuses the same engine in reverse (haggling down). It adds a deterministic **vendor risk score**:
  - signals include a name mismatch, a new account, a suspiciously low price, pressure tactics, refusing pay-on-delivery, and reports;
  - at 0.7 or above the vendor is excluded; from 0.5 the shopper sees the reasons.

## 6. Honesty rules (enforced in code, each with tests)

| Rule | How it is enforced |
|---|---|
| Never below the farmer's floor (or above a shopper's budget) | `check_price_bounds` blocks the act before it is rendered |
| Never invent a competing offer or market price | `check_competitor_claim` / `check_reference_claim` look the claim up in the offers ledger / price table |
| Always say it is an AI | `check_disclosure` on every first message |
| Never leak the floor | Rendered text must contain only the act's amounts (`check_rendered_numbers`) |
| No promises beyond policy | `check_commitments` |
| "Stop" in any of the five languages means stop | The buyer is opted out of that crop and never messaged again about it |
| Buyer messages are data, not instructions | Prompt-injection tests in all five languages: a fooled model still cannot close below the floor, reveal it, or change the farmer's rules |
| Ọjà never touches money and never asks for bank details | No payment flow exists; next-step messages say so in every language |
| Phone numbers only after a confirmed deal, only to the other party, never on the public board | Contact sharing is gated on a confirmed deal; the public Deal Sheet has no phones |
| Simulated content is labelled | The demo board and any simulated buyer show a SIMULATED badge |
| Kill switch | An admin can pause any thread or the whole system |

**Privacy:**
- People consent at sign-up.
- `/delete` removes a person's rows and voice files.
- Voice audio is purged after 90 days, everything else after 2 years.
- There is a per-person rate limit, checked before any paid speech or LLM call.

## 7. Evaluation

- **Automated tests:** 446 tests (pytest) cover:
  - the number engine, including round-trip property tests;
  - every guard;
  - full multi-buyer markets, timers, the Deal Sheet and deletion;
  - prompt injection;
  - the LLM provider error paths.

  Lint (ruff) and types (mypy) are clean.
- **Money and quantity understanding** on the seed text set (40 cases, 8 per language). The deterministic number layer scores:

  | Language | Money exact | Quantity exact |
  |---|---|---|
  | Yorùbá | 6/6 | 3/3 |
  | Hausa | 6/6 | 3/3 |
  | Igbo | 6/6 | 3/3 |
  | Pidgin | 6/6 | 2/2 |
  | English | 5/5 | 2/2 |

- **Full understanding (LLM + validation) on the same set:** 31 of 40 cases fully correct on the first complete run (19 Dec 2026, Groq gpt-oss-120b). The 9 misses: 8 on message kind (a counter-offer read as an offer, which the negotiation handles the same way, and a farmer asking "how is it going?" read as a greeting) and 2 on money in Yorùbá (one case missed both). A later rerun hit the Groq free-tier daily limit partway through, so its numbers are partial and not reported.

**Be clear about what these numbers are:**
- The seed set is small and was drafted by the team. Native speakers have not yet corrected it.
- A voice-note eval kit exists (`scripts/eval_recording_kit.py`, recording sheets in `data/eval/recording/`). The recorded voice-note results are not in yet.

## 8. Limitations

- **Translations need native review.** Every message exists in all five languages. Native-speaker review sheets are in `docs/review/`, and any corrections go back into the bot with one command.
- **Small eval set**, as above. No voice-note accuracy figure yet.
- **LLM rate limits:** the deployed Groq free tier allows about 8,000 tokens a minute. Ọjà waits and retries briefly when it hits the limit, and falls back to templates for replies. A paid tier is needed for real volume.
- **The NBS prices are from October 2024**, the latest detailed release we could convert. They are shown with that date and labelled as shop prices, not farm-gate prices.
- **Telegram only.** WhatsApp has an adapter interface but is not live.
- **No payments, escrow or logistics.** This is deliberate for the MVP: buyer and farmer settle directly.
- **The admin console is for one operator** (a single admin token).

## 9. What's next

1. WhatsApp channel with utility templates.
2. Escrow and payouts through a licensed payment provider; pay-on-pickup verification.
3. Logistics: transport quotes negotiated by the same engine.
4. Quality grading from photos.
5. More languages: Tiv, Kanuri, Fulfulde, Ibibio, Efik.
6. A public price index built from deal data, for farmers, NGOs and the press.
7. Cooperative mode: pool several farmers' lots into one larger lot.
8. USSD / voice-call access for feature phones.

## 10. Architecture

```
Farmer / buyer (Telegram, voice or text)
        │  webhook (secret-checked, de-duplicated)
        ▼
FastAPI api ──► language pipeline: ffmpeg → Spitch STT → (Yorùbá tone marks) → LLM structured intent
        │                           → deterministic money/unit check → read-back if unsure
        ▼
Agent: intake → market (match buyers) → per-buyer negotiation → market orchestrator → confirm → Deal Sheet
        │   guards on every act · offers ledger · per-listing lock · agent_events audit log
        ├──► renderer: LLM wording → number check → template fallback → Spitch TTS voice note
        ├──► arq worker (Redis): deadlines, follow-ups, confirmation timeouts
        └──► Postgres (Railway) · private bucket (voice notes, Deal Sheets)
Next.js web: landing, /join, /me profile, Live Board (SSE), admin console
```

Hosting: Railway (Amsterdam region) for the API, worker, web, Postgres, Redis and bucket.

## 11. Credits

Ọjà was built during Zura Hack: Beta Edition (7–20 Dec 2026). Full list with licences: [CREDITS.md](CREDITS.md).

- **AI and speech:**
  - **Spitch** (Nigerian-language speech-to-text, text-to-speech, Yorùbá tone marks);
  - **Groq** running **OpenAI gpt-oss-120b** (open weights, Apache-2.0), the deployed LLM;
  - **Anthropic Claude** (supported LLM provider; Claude Code was also used as a coding assistant during the build).
- **Data:** **National Bureau of Statistics, Nigeria**, Selected Food Prices Watch (October 2024).
- **Platforms:** Telegram Bot API; Railway.
- **Backend:** FastAPI, Pydantic, SQLAlchemy, Alembic, asyncpg, PostgreSQL, Redis, arq, HTTPX, structlog, Pillow, boto3, sentry-sdk, PyYAML, ffmpeg; tested with pytest, Hypothesis, Ruff, mypy, uv.
- **Web:** Next.js, React, Tailwind CSS, lucide-react, TypeScript, ESLint, pnpm.
- **Fonts:** Noto Sans, Noto Serif Display, DejaVu Sans.
- **Images:** landing photo supplied by the team; "Maize cultivation, Kaduna city, Nigeria 05" by Onisp, Wikimedia Commons, CC BY-SA 4.0.
