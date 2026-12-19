"""Native-speaker review sheets for every message Ọjà sends, one workbook per language.

    uv run --with openpyxl python scripts/review_sheets.py export          # → docs/review/oja-review-<lang>.xlsx
    uv run --with openpyxl python scripts/review_sheets.py import <file>   # apply the "Correction" column

Export: sheet "Messages" (bot templates + negotiation acts) and sheet "Words" (produce and unit
names, read-only: fix those by hand in the lexicon). Import rewrites only lines that have a
correction, keeps {slots} checks, and prints what changed. Run the tests afterwards.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

API = Path(__file__).resolve().parents[1]
LEX = API / "oja" / "language" / "lexicon"
OUT = API.parents[1] / "docs" / "review"
FILES = {"templates": LEX / "templates.yaml", "acts": LEX / "acts.yaml"}
LANGS = {"yo": "Yorùbá", "ha": "Hausa", "ig": "Igbo", "pcm": "Nigerian Pidgin"}
SLOT = re.compile(r"\{[a-z_]+\}")

WHERE = {  # prefix → who reads it, so the reviewer knows the tone needed
    "acts": "Negotiation message (to a buyer or vendor, or the farmer's result)",
    "ds_": "Printed on the Deal Sheet (PDF)", "prices_": "/prices market rates reply",
    "risk_": "Scam-risk warning to a shopper", "next_steps": "After a confirmed deal",
    "closing_owner": "To the farmer when a buyer agrees", "nodeal": "Button when no buyer reached the price",
    "share_phone": "After a deal: asks to share phone", "contact_": "Phone number exchange",
    "onboard": "Sign-up", "consent": "Sign-up: privacy notice", "help": "/help reply",
}

HOW = [
    "Thank you for checking Ọjà's messages.",
    "",
    "Ọjà is a Telegram bot that negotiates crop sales for farmers. Farmers and buyers read these messages.",
    "Column C is what the bot says now. Column B is the meaning in English.",
    "",
    "For each row:",
    "• If column C is correct and natural, type Y in column D.",
    "• If not, type N in column D and write the corrected sentence in column E.",
    "• Keep anything in {curly brackets} exactly as it is: the bot fills in prices, names and numbers there.",
    "• \\n means a new line. Keep it where you want a line break.",
    "• Say it the way a trader at the market would understand: plain, polite, not bookish.",
    "",
    "The 'Words' sheet lists produce and unit names. Tell us in column D if a word is wrong or missing.",
]


def _where(file: str, key: str) -> str:
    if file == "acts":
        return WHERE["acts"]
    for p, label in WHERE.items():
        if key.startswith(p):
            return label
    return "Bot reply"


def export() -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    OUT.mkdir(parents=True, exist_ok=True)
    data = {f: yaml.safe_load(p.read_text(encoding="utf-8")) for f, p in FILES.items()}
    comm = yaml.safe_load((LEX / "commodities.yaml").read_text(encoding="utf-8"))
    units = yaml.safe_load((LEX / "units.yaml").read_text(encoding="utf-8"))
    head = Font(bold=True, color="FFFFFF")
    fill = PatternFill("solid", fgColor="2F5D3A")
    wrap = Alignment(wrap_text=True, vertical="top")
    for lang, name in LANGS.items():
        wb = Workbook()
        how = wb.active
        how.title = "How to review"
        for i, line in enumerate(HOW, 1):
            how.cell(i, 1, line)
        how.column_dimensions["A"].width = 110
        ws = wb.create_sheet("Messages")
        cols = ["ID", "Meaning (English)", f"Ọjà says now ({name})", "Correct? Y/N", "Your correction", "Notes",
                "Where it appears"]
        ws.append(cols)
        n = 0
        for f, entries in data.items():
            for key, entry in entries.items():
                if "all" in entry or not entry.get(lang):
                    continue
                ws.append([f"{f}:{key}", entry.get("en", ""), entry[lang], "", "", "", _where(f, key)])
                n += 1
        for c, w in zip("ABCDEFG", (26, 60, 60, 12, 60, 30, 34), strict=True):
            ws.column_dimensions[c].width = w
        words = wb.create_sheet("Words")
        words.append(["Kind", "English", f"{name} words Ọjà understands", "Wrong or missing? (write the fix)"])
        for cid, e in comm.items():
            words.append(["produce", ", ".join(e.get("en", []) or [cid]), ", ".join(e.get(lang, []) or []), ""])
        for uid, e in units.items():
            words.append(["unit", ", ".join(e.get("en", []) or [uid]), ", ".join(e.get(lang, []) or []), ""])
        for c, w in zip("ABCD", (12, 36, 50, 50), strict=True):
            words.column_dimensions[c].width = w
        for sheet in (ws, words):
            for cell in sheet[1]:
                cell.font, cell.fill = head, fill
            sheet.freeze_panes = "A2"
            for row in sheet.iter_rows(min_row=2):
                for cell in row:
                    cell.alignment = wrap
        path = OUT / f"oja-review-{lang}.xlsx"
        wb.save(path)
        print(f"{path.relative_to(API.parents[1])}: {n} messages, {words.max_row - 1} words")


def apply(xlsx: Path) -> None:
    from openpyxl import load_workbook

    m = re.search(r"oja-review-([a-z]+)\.xlsx$", xlsx.name)
    lang = m.group(1) if m else ""
    if lang not in LANGS:
        sys.exit(f"can't tell the language from {xlsx.name} (expected oja-review-<lang>.xlsx)")
    ws = load_workbook(xlsx)["Messages"]
    texts = {f: p.read_text(encoding="utf-8") for f, p in FILES.items()}
    data = {f: yaml.safe_load(t) for f, t in texts.items()}
    changed, skipped = 0, []
    for row in ws.iter_rows(min_row=2, values_only=True):
        rid, fix = row[0], row[4]
        if not rid or not fix or not str(fix).strip():
            continue
        f, key = str(rid).split(":", 1)
        fix = str(fix).strip().replace("\r\n", "\n").replace("\\n", "\n")
        old = data[f][key][lang]
        if sorted(SLOT.findall(fix)) != sorted(SLOT.findall(old)):
            skipped.append(f"{rid}: the {{slots}} differ from the original, fix by hand")
            continue
        block = re.compile(rf"(^{re.escape(key)}:\n(?:  .*\n)*?  {lang}: ).*$", re.M)
        quoted = json.dumps(fix, ensure_ascii=False)
        new_text, k = block.subn(lambda mm, q=quoted: mm.group(1) + q, texts[f], count=1)
        if k:
            texts[f], changed = new_text, changed + 1
        else:
            skipped.append(f"{rid}: line not found")
    for f, p in FILES.items():
        yaml.safe_load(texts[f])  # still valid YAML
        p.write_text(texts[f], encoding="utf-8")
    print(f"{changed} lines updated for {lang}")
    for s in skipped:
        print("  skipped", s)


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "export":
        export()
    elif len(sys.argv) >= 3 and sys.argv[1] == "import":
        apply(Path(sys.argv[2]))
    else:
        sys.exit(__doc__)
