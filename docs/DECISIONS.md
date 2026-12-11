# Decisions log

Every deviation from OJA_BUILD_SPEC.md is recorded here with its reason.

| Date | Decision | Why |
|---|---|---|
| 2026-12-11 | Tone-mark Yoruba only (spec said yo + ig) | Spitch SDK `tone_mark` docstring says only Yoruba is supported. Igbo text keeps whatever marks STT returns; display is unchanged |
| 2026-12-11 | Day 1 echo bot uses Telegram long polling, not a webhook | No public URL needed for the spike. The production channel adapter uses the webhook + secret token per §5.1 |
| 2026-12-11 | Number parser is a deterministic grammar engine (pre-order for ha/ig/yo, post-order for en/pcm), diacritic-insensitive | STT and phone keyboards often drop tone marks and hooked letters; the LLM is never the only source of a money amount (§6.8) |
| 2026-12-11 | Additive join rule: a connector ("da", "na", "àti", "and") joins only into an empty lower place value | Makes "dubu talatin da biyu da ɗari biyar" = 32,500 and stops "buhu biyar da naira dubu" being glued into 1,005 |
| 2026-12-11 | Yoruba native verbalizer covers ₦1–₦99,999; above that falls back to trader style | Traditional large Yoruba numbers are rarely used by traders; VERIFY with native speakers |
| 2026-12-11 | Guard `check_rendered_numbers` requires the rendered text to contain exactly the act's money slots | One check covers renderer drift (§6.10), floor leakage (§9.5 rule 4) and acceptance criterion §21.3 |
| 2026-12-12 | `users.geo` stored as `lat`/`lng` floats; no PostGIS | Spec allows it; distance matching needs only state + rough coordinates for the MVP |
| 2026-12-12 | Added `users.onboarding` (JSONB), `users.blocked`, `users.phone`, `threads.rounds`, `threads.hostile_count`, `messages.audio_seconds`, `listings.source_message_id`, and a `reports` table | Onboarding state, abuse controls (§15.6), max-rounds policy, hostile-message rule (§6.11), and the vendor-risk "reported" signal (§10) |
| 2026-12-12 | A user row is created at first `/start` (to hold onboarding state); it is deleted if consent is declined | "Keep nothing" promise in the consent message; no messages are stored before consent |
| 2026-12-12 | Understanding uses `client.beta.messages.parse` (structured outputs, Pydantic schema with fixed keys), effort `low`, prompt caching, and the server-side refusal fallback (`fallbacks: "default"`) | Schema-constrained output per §6.6; extraction is a low-effort task; a refusal re-runs on a fallback model instead of failing the farmer's message |
| 2026-12-12 | Outbound Telegram text is sent without `parse_mode` | Plain text needs no MarkdownV2 escaping, so user-supplied text can never break formatting; `escape_markdown_v2` exists for when formatting is added |
| 2026-12-12 | Rate limiter is in-process for now | One API process in the MVP; a Redis bucket shared with the worker replaces it on Day 5 |
| 2026-12-12 | Onboarding and system strings live in `lexicon/templates.yaml` (all 5 languages); a test fails if any language is missing | §0.6: no hard-coded English reaches a user. All non-English lines are DRAFT pending native-speaker review |
| 2026-12-12 | Intake is plain async functions with node names logged to `agent_events`; LangGraph is used for the Market and Negotiation graphs (Day 4) | Intake is one linear step per message with no parallel branches or long-lived state; LangGraph's checkpointing and fan-out pay off in the multi-thread negotiation |
| 2026-12-12 | Renderer output is constrained to `{text}` via structured outputs; fallback templates live in `lexicon/acts.yaml` and a test renders every act in every language through the number guard | No preamble leaks into messages; the template fallback is proven safe before it is ever needed |
| 2026-12-12 | English templates use a singular `{unit_one}` after "per" | "per bag", not "per bags" |
| 2026-12-12 | Shopper messages are acknowledged but not yet turned into buy listings | Shopper mode is Day 8 in the build plan |
| 2026-12-12 | Eval runner has a deterministic `--numbers-only` mode run in CI (no API key in CI) | Spec wants the text subset in CI; the LLM part runs locally / nightly with a key |
| 2026-12-12 | **Market and Negotiation are plain async code over Postgres, not LangGraph** (supersedes the Day 3 note above). Node names are still logged to `agent_events` | The `offers` ledger is what the honesty guards check against, so it must be the single source of truth; a LangGraph checkpoint store would duplicate that state and could drift from it. Per-listing `pg_advisory_xact_lock` serializes market decisions (exactly one winner), and Day 5 timers re-enter through `on_deadline`. LangGraph stays out of `pyproject.toml` |
| 2026-12-12 | `created_at` defaults use `clock_timestamp()` instead of `now()` | `now()` is fixed for a whole transaction, so a counter and a confirm written in one transaction tied on time, and "latest agent offer" was ambiguous |
| 2026-12-12 | Array filters use the Postgres `ARRAY` type with `@>` (`contains`) | Generic `ARRAY.any()` is deprecated in SQLAlchemy 2.1; `@>` also uses the GIN index on `buyer_profiles.commodities` |
| 2026-12-12 | A buyer amount with no unit that is ≥ 2.5× our opening ask triggers a "per bag or for everything?" clarify instead of being recorded | Guessing would put a wrong price in the ledger; §6.7 says ask when unsure |
| 2026-12-12 | After "stop", Ojà sends nothing more to that buyer about a live listing, not even an acknowledgement; 3 hostile messages pause the thread for an admin | §9.5 rule 7 is absolute; pausing (not declining) lets a human decide on hostility |
