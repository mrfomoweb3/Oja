"""Deal Sheet (spec §3.1 step 9, §9.6): price, quantity, location, pickup window, both
parties and who pays whom, as text, PNG and PDF, in the recipient's language
(labels also in English so both parties can read each other's copy).

Built only from the Deal row and the ledger-confirmed price, never from LLM output.
Pillow renders with libraqm shaping when present, so Yoruba tone marks sit correctly;
DejaVu Sans covers ẹ ọ ṣ ɓ ɗ ƙ ụ ị ń and ₦.
"""

from __future__ import annotations

import io
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..language.i18n import t
from ..language.render import commodity_label, naira, qty_str, unit_label

FONTS = Path(__file__).parent / "fonts"
WAT = timezone(timedelta(hours=1))
W, H, M = 1240, 1754, 90  # A4 at 150 dpi
INK, MUTED, LINE, ACCENT, ALERT = "#1d2320", "#5b6660", "#d9dfdb", "#1f6f43", "#b3261e"


@dataclass
class Party:
    name: str
    phone: str | None = None


@dataclass
class DealSheetData:
    deal_id: str
    created_at: datetime
    commodity_id: str
    quantity: float
    unit: str
    price_ngn: int
    total_ngn: int
    location: str
    seller: Party
    buyer: Party
    conditions: list[str] = field(default_factory=list)
    simulated: bool = False
    item: str = ""  # shopper mode: the item as described (replaces the commodity row)


def _rows(d: DealSheetData, lang: str) -> list[tuple[str, str, str]]:
    """(label in lang, label in English, value)."""
    def lab(key: str) -> tuple[str, str]:
        return t(key, lang), t(key, "en")

    def party(p: Party) -> str:
        return f"{p.name} · {p.phone}" if p.phone else f"{p.name} · {t('ds_phone_pending', lang)}"

    rows = [
        (*lab("ds_commodity"), d.item or commodity_label(d.commodity_id, lang)),
        (*lab("ds_quantity"), f"{qty_str(d.quantity)} {unit_label(d.unit, lang, d.quantity)}"),
        (*lab("ds_price"), f"{naira(d.price_ngn)} / {unit_label(d.unit, lang, 1)}"),
        (*lab("ds_total"), naira(d.total_ngn)),
        (*lab("ds_location"), d.location),
        (*lab("ds_pickup"), t("pickup_default", lang)),
        (*lab("ds_seller"), party(d.seller)),
        (*lab("ds_buyer"), party(d.buyer)),
        (*lab("ds_conditions"), ", ".join(d.conditions) or t("ds_none", lang)),
    ]
    if d.item:  # shopper deal: one lot, no farm pickup window
        rows = [r for r in rows if r[1] not in (t("ds_quantity", "en"), t("ds_pickup", "en"))]
        rows[1] = (*lab("ds_price"), naira(d.price_ngn))
    return [(unicodedata.normalize("NFC", a), b, unicodedata.normalize("NFC", c)) for a, b, c in rows]


def _when(d: DealSheetData) -> str:
    return d.created_at.astimezone(WAT).strftime("%d %b %Y, %H:%M WAT")


def text_sheet(d: DealSheetData, lang: str) -> str:
    head = f"Ọjà · {t('ds_title', lang)} #{d.deal_id[:8]} · {_when(d)}"
    lines = [head]
    if d.simulated:
        lines.append(f"⚠️ {t('ds_simulated', lang)}")
    lines += [f"{a}: {c}" for a, _, c in _rows(d, lang)]
    lines.append(t("ds_payment", lang))
    return "\n".join(lines)


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, width: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=font) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    return [*lines, cur] if cur else lines


def png_sheet(d: DealSheetData, lang: str) -> bytes:
    img = Image.new("RGB", (W, H), "white")
    dr = ImageDraw.Draw(img)
    y = M
    dr.text((M, y), "Ọjà", font=_font(64, True), fill=ACCENT)
    title = t("ds_title", lang) + ("" if lang == "en" else " · Deal Sheet")
    dr.text((M + 170, y + 18), title, font=_font(40, True), fill=INK)
    y += 100
    dr.text((M, y), f"#{d.deal_id[:8]} · {_when(d)}", font=_font(26), fill=MUTED)
    y += 60
    if d.simulated:
        dr.rounded_rectangle((M, y, W - M, y + 70), radius=12, fill=ALERT)
        dr.text((M + 24, y + 18), t("ds_simulated", lang), font=_font(28, True), fill="white")
        y += 100
    dr.line((M, y, W - M, y), fill=LINE, width=3)
    y += 30
    label_w = 380
    for label, label_en, value in _rows(d, lang):
        dr.text((M, y), label, font=_font(28, True), fill=INK)
        if lang != "en":
            dr.text((M, y + 38), label_en, font=_font(20), fill=MUTED)
        big = label_en in ("Total", "Price per unit")
        vfont = _font(40 if label_en == "Total" else 32, big)
        lines = _wrap(dr, value, vfont, W - 2 * M - label_w)
        for i, ln in enumerate(lines):
            dr.text((M + label_w, y + i * (vfont.size + 10)), ln, font=vfont,
                    fill=ACCENT if label_en == "Total" else INK)
        y += int(max(80, len(lines) * (vfont.size + 10) + 30))
        dr.line((M, y - 15, W - M, y - 15), fill=LINE, width=1)
    y += 20
    for ln in _wrap(dr, t("ds_payment", lang), _font(28, True), W - 2 * M):
        dr.text((M, y), ln, font=_font(28, True), fill=INK)
        y += 42
    if lang != "en":
        for ln in _wrap(dr, t("ds_payment", "en"), _font(22), W - 2 * M):
            dr.text((M, y), ln, font=_font(22), fill=MUTED)
            y += 32
    dr.text((M, H - M), "Ọjà · AI negotiation agent", font=_font(20), fill=MUTED)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def pdf_from_png(png: bytes) -> bytes:
    buf = io.BytesIO()
    Image.open(io.BytesIO(png)).convert("RGB").save(buf, "PDF", resolution=150.0)
    return buf.getvalue()


@dataclass
class DealSheetFiles:
    text: str
    png: bytes
    pdf: bytes


def build(d: DealSheetData, lang: str) -> DealSheetFiles:
    png = png_sheet(d, lang)
    return DealSheetFiles(text_sheet(d, lang), png, pdf_from_png(png))
