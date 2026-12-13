"""Native-speaker voice-note kit for the language eval (spec §6.9, Day 7).

  kit    -> data/eval/recording/<lang>.md: numbered lines to read aloud, with file names
  import -> data/eval/voice.jsonl: one voice case per recording found in data/eval/audio/

Speakers record each line as a Telegram voice note (or any .ogg/.m4a/.mp3/.wav) named
`<case id>.<ext>`, e.g. `yo-03.ogg`, and drop the files in data/eval/audio/. Saying the line
naturally (their own words for the same meaning) is fine and better than reading stiffly:
the expected kind and amounts are what the eval checks, not the exact words.

Run from apps/api:
  uv run python scripts/eval_recording_kit.py kit
  uv run python scripts/eval_recording_kit.py import
  uv run python -m oja.eval.run --set ../../data/eval/voice.jsonl
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

EVAL = Path(__file__).resolve().parents[3] / "data" / "eval"
AUDIO = EVAL / "audio"
EXTS = (".ogg", ".oga", ".opus", ".m4a", ".mp3", ".wav")
LANG_NAME = {"yo": "Yorùbá", "ha": "Hausa", "ig": "Igbo", "pcm": "Pidgin", "en": "English"}


def cases(src: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in src.read_text(encoding="utf-8").splitlines() if line.strip()]


def money(expected: dict[str, object]) -> str:
    amt = expected.get("price_ngn") or expected.get("floor_ngn")
    return f"₦{int(amt):,}" if isinstance(amt, int) else ""  # type: ignore[call-overload]


def kit(src: Path) -> None:
    out = EVAL / "recording"
    out.mkdir(parents=True, exist_ok=True)
    by_lang: dict[str, list[dict[str, object]]] = {}
    for c in cases(src):
        if c.get("text"):
            by_lang.setdefault(str(c["lang"]), []).append(c)
    for lang, cs in by_lang.items():
        lines = [
            f"# Ọjà voice-note recording: {LANG_NAME.get(lang, lang)}",
            "",
            "Thank you for helping. For each line below, record one voice note, the way you would say it",
            "in the market. Your own words are fine if they mean the same thing: **keep the amount the same.**",
            f"Name each recording with its code in bold (for example `{cs[0]['id']}`), in any audio format,",
            "and send them all back. Recordings are used only to test Ọjà and are not published.",
            "",
            "If a line is wrong or unnatural, please write the better version next to it.",
            "",
        ]
        for i, c in enumerate(cs, 1):
            exp = c.get("expected") or {}
            amount = money(exp)  # type: ignore[arg-type]
            who = "a farmer selling" if c.get("role") == "farmer" else "a buyer"
            lines += [f"{i}. **`{c['id']}`** ({who}{', amount ' + amount if amount else ''})",
                      f"   > {c['text']}", ""]
        (out / f"{lang}.md").write_text("\n".join(lines), encoding="utf-8")
        print(f"wrote {out / f'{lang}.md'} ({len(cs)} lines)")


def import_audio(src: Path, dest: Path) -> None:
    by_id = {str(c["id"]): c for c in cases(src)}
    found: list[dict[str, object]] = []
    unknown: list[str] = []
    for f in sorted(AUDIO.glob("*")) if AUDIO.exists() else []:
        if f.suffix.lower() not in EXTS:
            continue
        c = by_id.get(f.stem)
        if c is None:
            unknown.append(f.name)
            continue
        found.append({"id": f"{c['id']}-voice", "lang": c["lang"], "role": c["role"],
                      "audio_path": f"audio/{f.name}", "expected": c["expected"]})
    dest.write_text("".join(json.dumps(c, ensure_ascii=False) + "\n" for c in found), encoding="utf-8")
    print(f"wrote {dest} ({len(found)} voice cases)")
    if unknown:
        print("no matching case id for:", ", ".join(unknown))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["kit", "import"])
    ap.add_argument("--set", type=Path, default=EVAL / "core.jsonl")
    ap.add_argument("--out", type=Path, default=EVAL / "voice.jsonl")
    a = ap.parse_args()
    if a.cmd == "kit":
        kit(a.set)
    else:
        import_audio(a.set, a.out)


if __name__ == "__main__":
    main()
