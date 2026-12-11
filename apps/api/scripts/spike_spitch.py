"""Day 1 feasibility spike for Spitch (spec §20).

Put 3 real voice notes per language in data/spike/audio/{yo,ha,ig,pcm,en}/ (any
format ffmpeg reads: .ogg from Telegram, .m4a, .wav …), set SPITCH_API_KEY, then:

    cd apps/api && uv run python scripts/spike_spitch.py

Writes data/spike/out/results.json, TTS samples in data/spike/out/tts/, and a
markdown summary to paste into docs/spike.md. Nothing is invented: every row is
an actual API call result (ok / error text).
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from oja.config import ROOT, settings  # noqa: E402
from oja.language.audio import to_wav16k  # noqa: E402
from oja.language.numbers import parse_amounts  # noqa: E402

AUDIO = ROOT / "data/spike/audio"
OUT = ROOT / "data/spike/out"
LANGS = ["yo", "ha", "ig", "pcm", "en"]
SENTENCES = {
    "yo": "Ẹ kú àárọ̀. Mo ní àpò àgbàdo ogún láti tà.",
    "ha": "Sannu da safe. Ina da buhu ashirin na masara da zan sayar.",
    "ig": "Ndewo. Enwere m akpa ọka iri abụọ m ga-ere.",
    "pcm": "How far, oga. I get twenty bag of maize wey I wan sell.",
    "en": "Good morning. I have twenty bags of maize to sell.",
}
PROVISIONAL = {
    "yo": ["sade", "funmi", "segun", "femi"], "ha": ["amina", "zainab", "aliyu", "hasan"],
    "ig": ["ngozi", "amara", "obinna", "ebuka"], "en": ["lucy", "lina", "john", "jude", "henry"],
}
UNKNOWN_VOICES = ["kani", "remi", "kingsley", "ufoma", "tega", "justice", "boma"]


def client() -> Any:
    from spitch import AsyncSpitch

    if not settings().spitch_api_key:
        sys.exit("SPITCH_API_KEY is not set (put it in the repo-root .env)")
    return AsyncSpitch(api_key=settings().spitch_api_key, timeout=60)


async def timed(coro: Any) -> tuple[Any, int, str | None]:
    t0 = time.perf_counter()
    try:
        res = await coro
        return res, int((time.perf_counter() - t0) * 1000), None
    except Exception as e:  # record the real error, never hide it
        return None, int((time.perf_counter() - t0) * 1000), f"{type(e).__name__}: {e}"[:300]


async def stt_section(c: Any, results: dict[str, Any]) -> None:
    rows = []
    for lang in LANGS:
        files = sorted(p for p in (AUDIO / lang).glob("*") if p.is_file() and not p.name.startswith("."))
        for f in files:
            wav, secs = await to_wav16k(f.read_bytes())
            # pcm: try "pcm" then "en"; others: their own code
            for code in (["pcm", "en"] if lang == "pcm" else [lang]):
                res, ms, err = await timed(c.speech.transcribe(content=wav, language=code, timestamp="word"))
                text = (res.text or "") if res else ""
                row = {"lang": lang, "file": f.name, "stt_code": code, "seconds": round(secs, 1),
                       "latency_ms": ms, "error": err, "text": text,
                       "amounts": [(a.value, a.kind) for a in parse_amounts(text, lang)] if text else []}
                if lang == "yo" and text:
                    tm, tms, terr = await timed(c.text.tone_mark(language="yo", text=text))
                    row["tone_marked"] = tm.text if tm else None
                    row["tone_mark_error"] = terr
                    row["tone_mark_ms"] = tms
                rows.append(row)
                print(f"[stt] {lang}/{f.name} code={code} {ms}ms err={err} :: {text[:90]}")
    results["stt"] = rows


async def tone_mark_probe(c: Any, results: dict[str, Any]) -> None:
    probe = {}
    for lang, text in (("yo", "Mo ni apo agbado ogun"), ("ig", "Enwere m akpa oka iri abuo")):
        res, ms, err = await timed(c.text.tone_mark(language=lang, text=text))
        probe[lang] = {"ok": err is None, "latency_ms": ms, "error": err, "text": res.text if res else None}
        print(f"[tone_mark] {lang}: {probe[lang]}")
    results["tone_mark_probe"] = probe


async def tts_one(c: Any, voice: str, lang: str, text: str) -> dict[str, Any]:
    async def call() -> bytes:
        r = await c.speech.generate(text=text, voice=voice, language=lang, format="ogg_opus",
                                    extra_headers={"Accept": "*/*"})
        return bytes(await r.read())

    data, ms, err = await timed(call())
    row: dict[str, Any] = {"voice": voice, "lang": lang, "latency_ms": ms, "error": err}
    if data:
        path = OUT / "tts" / f"{voice}_{lang}.ogg"
        path.write_bytes(data)
        row["bytes"] = len(data)
        row["is_ogg"] = data[:4] == b"OggS"
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,sample_rate,channels",
             "-of", "json", str(path)], capture_output=True, text=True)
        row["ffprobe"] = probe.stdout.strip().replace("\n", " ")[:200]
    print(f"[tts] {voice}/{lang} {ms}ms err={err} ogg={row.get('is_ogg')}")
    return row


async def tts_section(c: Any, results: dict[str, Any]) -> None:
    (OUT / "tts").mkdir(parents=True, exist_ok=True)
    rows = []
    for lang, vs in PROVISIONAL.items():
        for v in vs:
            rows.append(await tts_one(c, v, lang, SENTENCES[lang]))
    for v in UNKNOWN_VOICES:
        for lang in ["pcm", "en", "yo", "ha", "ig"]:
            rows.append(await tts_one(c, v, lang, SENTENCES[lang]))
    results["tts"] = rows


async def translate_section(c: Any, results: dict[str, Any]) -> None:
    rows = []
    for target in ["yo", "ha", "ig", "pcm"]:
        res, ms, err = await timed(c.text.translate(text="I can sell 20 bags at ₦34,500 per bag.",
                                                    source="en", target=target))
        rows.append({"target": target, "latency_ms": ms, "error": err, "text": res.text if res else None})
        print(f"[translate] en->{target} {ms}ms err={err} :: {res.text if res else ''}")
    results["translate"] = rows


def summary(results: dict[str, Any]) -> str:
    lines = ["## Spike results (auto-generated by scripts/spike_spitch.py)", ""]
    lines += ["### STT", "", "| lang | file | code | secs | ms | ok | transcript | amounts |", "|---|---|---|---|---|---|---|---|"]
    for r in results.get("stt", []):
        lines.append(f"| {r['lang']} | {r['file']} | {r['stt_code']} | {r['seconds']} | {r['latency_ms']} | "
                     f"{'✅' if not r['error'] else '❌ ' + r['error'][:60]} | {r['text'][:80]} | {r['amounts']} |")
    lines += ["", "### tone_mark probe", ""]
    for lang, p in results.get("tone_mark_probe", {}).items():
        lines.append(f"- **{lang}**: {'✅ ' + str(p['text']) if p['ok'] else '❌ ' + str(p['error'])}")
    lines += ["", "### TTS (OGG/Opus)", "", "| voice | lang | ms | ok | OggS | ffprobe |", "|---|---|---|---|---|---|"]
    for r in results.get("tts", []):
        lines.append(f"| {r['voice']} | {r['lang']} | {r['latency_ms']} | {'✅' if not r['error'] else '❌ ' + r['error'][:60]} | "
                     f"{r.get('is_ogg', '')} | {r.get('ffprobe', '')} |")
    lines += ["", "### translate", ""]
    for r in results.get("translate", []):
        lines.append(f"- en→{r['target']}: {'✅ ' + str(r['text']) if not r['error'] else '❌ ' + r['error']}")
    return "\n".join(lines)


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    c = client()
    results: dict[str, Any] = {}
    await stt_section(c, results)
    await tone_mark_probe(c, results)
    await tts_section(c, results)
    await translate_section(c, results)
    (OUT / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "summary.md").write_text(summary(results), encoding="utf-8")
    print(f"\nwrote {OUT / 'results.json'} and {OUT / 'summary.md'}")


if __name__ == "__main__":
    asyncio.run(main())
