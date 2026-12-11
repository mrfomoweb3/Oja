# Language eval sets (spec §6.9)

`core.jsonl`: one case per line: `{id, lang, role, text | audio_path, expected: {kind, commodity_id, quantity, unit, price_ngn, floor_ngn}}`.

**Status: DRAFT seed set (40 text cases, 8 per language).** Native speakers must correct every yo / ha / ig line, then the set grows to the spec minimum: 20 yo, 20 ha, 20 ig, 15 pcm, 10 en, at least half recorded as real voice notes (`audio_path`, relative to this folder).

Run from `apps/api`:
```bash
uv run python -m oja.eval.run --set ../../data/eval/core.jsonl --numbers-only   # deterministic, free (CI)
uv run python -m oja.eval.run --set ../../data/eval/core.jsonl                  # full: Claude understanding + validation
```
Results go to `data/eval/results/` (`latest.json`, `latest.md`).
