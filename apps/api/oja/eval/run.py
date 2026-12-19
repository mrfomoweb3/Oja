"""Language eval harness (spec §6.9).

    uv run python -m oja.eval.run --set ../../data/eval/core.jsonl [--numbers-only] [--lang ha]

--numbers-only : deterministic parser check (money + quantity), no API calls. CI runs this.
full mode      : Claude understanding + code validation; reports per-language accuracy for
                 intent, commodity, quantity, unit and EXACT money, plus a kind confusion table.
Voice cases (audio_path) also run Spitch STT first, in full mode only.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..config import ROOT
from ..language.numbers import parse_amounts

RESULTS = ROOT / "data" / "eval" / "results"
TARGETS = {"money": 0.90, "commodity_id": 0.95, "kind": 0.90}


@dataclass
class Case:
    id: str
    lang: str
    role: str
    expected: dict[str, Any]
    text: str | None = None
    audio_path: str | None = None


@dataclass
class Score:
    hits: Counter[str] = field(default_factory=Counter)
    totals: Counter[str] = field(default_factory=Counter)
    failures: list[dict[str, Any]] = field(default_factory=list)

    def add(self, metric: str, ok: bool) -> None:
        self.totals[metric] += 1
        self.hits[metric] += int(ok)

    def rate(self, metric: str) -> float | None:
        return self.hits[metric] / self.totals[metric] if self.totals[metric] else None


def load(path: Path, lang: str | None = None) -> list[Case]:
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            if lang is None or d["lang"] == lang:
                cases.append(Case(d["id"], d["lang"], d.get("role", "farmer"), d["expected"], d.get("text"),
                                  d.get("audio_path")))
    return cases


def expected_money(e: dict[str, Any]) -> set[int]:
    return {int(v) for k, v in e.items() if k in ("price_ngn", "floor_ngn") and v is not None}


def score_numbers(cases: list[Case]) -> dict[str, Score]:
    by_lang: dict[str, Score] = defaultdict(Score)
    for c in cases:
        if not c.text:
            continue
        cands = parse_amounts(c.text, c.lang)  # type: ignore[arg-type]
        money = {int(x.value) for x in cands if x.kind == "money"}
        qty = {x.value for x in cands if x.kind == "quantity"}
        s = by_lang[c.lang]
        want = expected_money(c.expected)
        if want:
            ok = want <= money
            s.add("money", ok)
            if not ok:
                s.failures.append({"id": c.id, "metric": "money", "want": sorted(want), "got": sorted(money)})
        if c.expected.get("quantity") is not None:
            ok = float(c.expected["quantity"]) in qty
            s.add("quantity", ok)
            if not ok:
                s.failures.append({"id": c.id, "metric": "quantity", "want": c.expected["quantity"], "got": sorted(qty)})
    return by_lang


async def score_full(cases: list[Case], pace: float = 0.0) -> tuple[dict[str, Score], Counter[tuple[str, str]], float]:
    from ..language.understand import ClaudeUnderstander, UnderstandContext
    from ..language.validate import validate_intent

    u = ClaudeUnderstander()
    by_lang: dict[str, Score] = defaultdict(Score)
    confusion: Counter[tuple[str, str]] = Counter()
    cost = 0.0
    for c in cases:
        text = c.text
        if c.audio_path:
            from ..language import audio, speech

            wav, _ = await audio.to_wav16k((ROOT / "data" / "eval" / c.audio_path).read_bytes())
            text = (await speech.transcribe(wav, c.lang)).text
        assert text is not None
        if pace:
            await asyncio.sleep(pace)  # stay under a free-tier tokens-per-minute limit
        from ..language.understand import UnderstandingUnavailable

        r = None
        for attempt in range(2):  # one retry: a network blip must not end a 12-minute run
            try:
                r = await u.understand(UnderstandContext(text=text, lang=c.lang, role=c.role))  # type: ignore[arg-type]
                break
            except UnderstandingUnavailable as err:
                print(f"  {c.id:<7} unavailable (attempt {attempt + 1}): {str(err)[:80]}")
                await asyncio.sleep(20)
        if r is None:
            by_lang[c.lang].failures.append({"id": c.id, "error": "llm_unavailable"})
            continue
        cost += r.cost_usd
        it = validate_intent(r.intent, text, c.lang).intent  # type: ignore[arg-type]
        e, s = c.expected, by_lang[c.lang]
        confusion[(e["kind"], it.kind)] += 1
        checks: dict[str, bool] = {"kind": it.kind == e["kind"]}
        if "commodity_id" in e:
            checks["commodity_id"] = it.commodity_id == e["commodity_id"]
        if "quantity" in e:
            checks["quantity"] = it.quantity is not None and float(it.quantity) == float(e["quantity"])
        if "unit" in e:
            got_unit = it.unit or (it.price.per_unit if it.price else None) or (
                it.floor_price.per_unit if it.floor_price else None)
            checks["unit"] = got_unit == e["unit"]
        if "floor_ngn" in e:
            checks["money"] = bool(it.floor_price and it.floor_price.amount_ngn == e["floor_ngn"])
        elif "price_ngn" in e:
            checks["money"] = bool(it.price and it.price.amount_ngn == e["price_ngn"])
        for m, ok in checks.items():
            s.add(m, ok)
        bad = [m for m, ok in checks.items() if not ok]
        if bad:
            s.failures.append({"id": c.id, "failed": bad, "got": it.model_dump(exclude_none=True,
                               include={"kind", "commodity_id", "quantity", "unit", "price", "floor_price"}),
                               "readback": it.needs_readback})
        print(f"  {c.id:7} {'OK ' if not bad else 'BAD'} {bad or ''}", file=sys.stderr)
    return by_lang, confusion, cost


def report(by_lang: dict[str, Score], mode: str, confusion: Counter[tuple[str, str]] | None = None,
           cost: float = 0.0) -> str:
    metrics = ["money", "quantity"] if mode == "numbers" else ["kind", "commodity_id", "quantity", "unit", "money"]
    lines = [f"# Eval results ({mode})", "", "| lang | " + " | ".join(metrics) + " |",
             "|---|" + "---|" * len(metrics)]
    overall = Score()
    for lang in ("yo", "ha", "ig", "pcm", "en"):
        if lang not in by_lang:
            continue
        s = by_lang[lang]
        cells = []
        for m in metrics:
            r = s.rate(m)
            cells.append("—" if r is None else f"{r:.0%} ({s.hits[m]}/{s.totals[m]})")
            overall.hits[m] += s.hits[m]
            overall.totals[m] += s.totals[m]
        lines.append(f"| {lang} | " + " | ".join(cells) + " |")
    lines.append("| **all** | " + " | ".join(
        "—" if overall.rate(m) is None else f"**{overall.rate(m):.0%}**" for m in metrics) + " |")
    if mode == "full":
        lines += ["", "Targets: " + ", ".join(f"{k} ≥ {v:.0%}" for k, v in TARGETS.items()) +
                  " (money target applies after read-back).", f"LLM cost: ${cost:.4f}"]
    if confusion:
        lines += ["", "## Kind confusion (expected → got)", ""]
        lines += [f"- {a} → {b}: {n}" for (a, b), n in sorted(confusion.items()) if a != b] or ["- none"]
    fails = [f for s in by_lang.values() for f in s.failures]
    if fails:
        lines += ["", "## Failures", ""] + [f"- `{json.dumps(f, ensure_ascii=False)}`" for f in fails]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True, type=Path)
    ap.add_argument("--numbers-only", action="store_true")
    ap.add_argument("--lang")
    ap.add_argument("--pace", type=float, default=0.0, help="seconds between LLM calls (free-tier rate limits)")
    ap.add_argument("--min-money", type=float, default=None, help="exit 1 if money accuracy is below this")
    a = ap.parse_args()
    cases = load(a.set, a.lang)
    if a.numbers_only:
        by_lang, mode, conf, cost = score_numbers(cases), "numbers", None, 0.0
    else:
        by_lang, conf, cost = asyncio.run(score_full(cases, a.pace))
        mode = "full"
    md = report(by_lang, mode, conf, cost)
    RESULTS.mkdir(parents=True, exist_ok=True)
    suffix = "numbers" if mode == "numbers" else "latest"
    (RESULTS / f"{suffix}.md").write_text(md, encoding="utf-8")
    (RESULTS / f"{suffix}.json").write_text(json.dumps(
        {lg: {"hits": dict(s.hits), "totals": dict(s.totals), "failures": s.failures} for lg, s in by_lang.items()},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(md)
    if a.min_money is not None:
        hits = sum(s.hits["money"] for s in by_lang.values())
        tot = sum(s.totals["money"] for s in by_lang.values()) or 1
        if hits / tot < a.min_money:
            sys.exit(1)


if __name__ == "__main__":
    main()
