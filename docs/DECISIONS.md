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
