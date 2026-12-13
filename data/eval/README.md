# Language eval sets (spec §6.9)

`core.jsonl`: one case per line: `{id, lang, role, text | audio_path, expected: {kind, commodity_id, quantity, unit, price_ngn, floor_ngn}}`.

**Status: DRAFT seed set (40 text cases, 8 per language).** Native speakers must correct every yo / ha / ig line, then the set grows to the spec minimum: 20 yo, 20 ha, 20 ig, 15 pcm, 10 en, at least half recorded as real voice notes (`audio_path`, relative to this folder).

Run from `apps/api`:
```bash
uv run python -m oja.eval.run --set ../../data/eval/core.jsonl --numbers-only   # deterministic, free (CI)
uv run python -m oja.eval.run --set ../../data/eval/core.jsonl                  # full: Claude understanding + validation
```
Results go to `data/eval/results/` (`latest.json`, `latest.md`).

## Voice notes (Day 7)
1. `uv run python scripts/eval_recording_kit.py kit` writes `recording/<lang>.md`: a sheet per language to send to a native speaker.
2. They return one recording per line, named by its code (`yo-03.ogg`, any audio format). Put them in `data/eval/audio/` (git-ignored: these are people's voices; don't commit them without the speaker's written OK).
3. `uv run python scripts/eval_recording_kit.py import` writes `voice.jsonl` (one voice case per recording, same expected answers as the text case).
4. `uv run python -m oja.eval.run --set ../../data/eval/voice.jsonl` runs Spitch STT + understanding on them (needs keys).
