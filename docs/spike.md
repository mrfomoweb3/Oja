# Day 1 feasibility spike (11 Dec 2026)

Status: **code ready, live runs pending API keys** (`SPITCH_API_KEY`, `TELEGRAM_BOT_TOKEN`).
Go / pivot decision is due by midnight; the pivot rule is in spec §20.

## How to run

```bash
cp .env.example .env            # fill SPITCH_API_KEY and TELEGRAM_BOT_TOKEN
# drop 3 real voice notes per language into data/spike/audio/{yo,ha,ig,pcm,en}/
cd apps/api
uv run python scripts/spike_spitch.py        # STT, tone_mark, TTS voice map, translate
uv run python scripts/number_speech_test.py  # native vs trader number speech samples
uv run python scripts/echo_bot.py            # Telegram: voice → transcript + amounts + TTS reply
```

Paste `data/spike/out/summary.md` below once it has run.

## Verified from the installed SDK (`spitch` package, before any live call)

| Item | Spec assumption | What the SDK says |
|---|---|---|
| STT params | `content`, `language`, `timestamp` | Same, plus `url`, `special_words`; `model` is deprecated |
| TTS formats | includes `ogg_opus` | `mp3, wav, ogg_opus, webm_opus, mulaw, alaw, flac, pcm_s16le` |
| TTS Accept header | — | SDK hard-codes `Accept: audio/wav`; we override to `*/*` when requesting `ogg_opus` (check the spike result) |
| `tone_mark` languages | Yoruba **and Igbo** | Docstring: **"Only Yoruba is supported at the moment."** The pipeline tone-marks Yoruba only; the spike probes Igbo to confirm |
| Voices | 20 listed | 28 in SDK: spec's 20 + `ufoma, tega, justice, boma` + Amharic `hana, haile, tena, tesfaye`. The spike maps the 7 unknown Nigerian-sounding voices against all 5 languages |
| Pidgin (`pcm`) | probably not an STT code | Unknown: docs site is client-rendered and couldn't be read. Spike tries `pcm` then `en` |

## Deterministic number layer (done; no keys needed)

`oja/language/numbers/`: parsers + verbalizers for yo / ha / ig / pcm / en, 108 tests passing,
including verbalize→parse round trips (hypothesis) for 1–10,000,000 (en, ha, ig) and 1–99,999 (yo native).

Known limitation: in Hausa and Igbo speech, "thousands + 1–99" (e.g. ₦30,005) is
indistinguishable from a larger thousands count, so it is read as the thousands count
(₦35,000), which is the usual trader meaning. Text messages always show digits too.

## Results

_(pending live run)_

## Number speech style decision

_(pending listening test with native speakers; defaults: yo=trader, ha=native, ig=trader)_

## Go / pivot

_(pending)_
