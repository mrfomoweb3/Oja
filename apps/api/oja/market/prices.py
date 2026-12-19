"""/prices: the member's market rates as text plus a bar chart (spec §11).

Text lists Ọjà deal prices (real, recent) and then NBS shop prices (old, per kg, always labelled).
The chart puts both on one per-kg scale: NBS as a pale bar, Ọjà deals as a deep green bar when the
deal unit has a known weight (bags); deals in units without a weight (tubers, baskets) stay in the text.
"""

from __future__ import annotations

import io
from datetime import date

from PIL import Image, ImageDraw, ImageFont

from ..deals.deal_sheet import FONTS
from ..language.i18n import t
from ..language.render import commodity_label, naira, unit_label
from .rates import DEAL_DAYS, MarketRates

FIELD, CARD, INK, MUTE, FAINT = "#f3f5ef", "#ffffff", "#10261a", "#4a5a50", "#8a968e"
LEAF, PALE, LINE, LIME = "#12452b", "#c9cfc3", "#e1e5dc", "#c9f158"


def nbs_crop(cid: str, lang: str) -> str:
    """NBS rows are shop prices; for rice that is milled local rice, not the paddy farmers sell."""
    return t("prices_rice_milled", lang) if cid == "rice_paddy" else commodity_label(cid, lang).capitalize()


def month_str(d: date | None) -> str:
    return d.strftime("%m/%Y") if d else ""


def prices_text(r: MarketRates, lang: str, state: str | None) -> str:
    if not r.rows:
        return t("prices_none", lang)
    area = state if state and any(x.deal and x.deal.state for x in r.rows) else t("prices_area_all", lang)
    parts = [t("prices_deals_head", lang, days=DEAL_DAYS, area=area)]
    deals = [x for x in r.rows if x.deal]
    if deals:
        for x in deals:
            d = x.deal
            assert d is not None
            parts.append(t("prices_deal_line", lang, crop=commodity_label(x.commodity_id, lang).capitalize(),
                           price=naira(d.median_ngn), unit=unit_label(d.unit, lang, 1), count=d.count,
                           date=d.last_on.strftime("%d/%m")))
    else:
        parts.append(t("prices_no_deals", lang, days=DEAL_DAYS))
    nbs = [x for x in r.rows if x.nbs]
    if nbs:
        parts.append("")
        parts.append(t("prices_nbs_head", lang, month=month_str(r.nbs_month)))
        for x in nbs:
            assert x.nbs is not None
            parts.append(t("prices_nbs_line", lang, crop=nbs_crop(x.commodity_id, lang),
                           price=naira(x.nbs.price_kg)))
    parts += ["", t("prices_footer", lang)]
    return "\n".join(parts)


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)


def prices_chart(r: MarketRates, lang: str, area: str | None) -> bytes | None:
    """PNG bar chart, per kg. None when there is nothing to draw."""
    rows = [x for x in r.rows if x.nbs or (x.deal and x.deal.per_kg)]
    if not rows:
        return None
    W, pad, row_h, label_w = 1080, 56, 88, 300
    top, legend_h = 190, 150
    H = top + row_h * len(rows) + legend_h
    img = Image.new("RGB", (W, H), FIELD)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([24, 24, W - 24, H - 24], radius=36, fill=CARD)

    # header: lime tile + name, then the title in the member's language
    d.rounded_rectangle([pad, 52, pad + 44, 96], radius=12, fill=LIME)
    d.ellipse([pad + 12, 58, pad + 32, 78], outline=LEAF, width=5)
    d.ellipse([pad + 19, 82, pad + 25, 88], fill=LEAF)
    d.text((pad + 60, 56), "Ọjà", font=_font(30, True), fill=INK)
    d.text((pad, 116), t("prices_chart_title", lang) + (f" · {area}" if area else ""), font=_font(40, True), fill=INK)

    vmax = max(max(x.nbs.price_kg if x.nbs else 0, (x.deal.per_kg or 0) if x.deal else 0) for x in rows)
    bar_x0, bar_x1 = pad + label_w, W - pad - 150
    span = bar_x1 - bar_x0
    f_val = _font(24)
    y = top
    for x in rows:
        label = nbs_crop(x.commodity_id, lang) if x.nbs and not (x.deal and x.deal.per_kg) else commodity_label(x.commodity_id, lang).capitalize()
        size = 28
        while size > 18 and d.textlength(label, font=_font(size, True)) > label_w - 20:
            size -= 1
        d.text((pad, y + row_h // 2), label, font=_font(size, True), fill=INK, anchor="lm")
        bars = []
        if x.nbs:
            bars.append((x.nbs.price_kg, PALE, MUTE))
        if x.deal and x.deal.per_kg:
            bars.append((x.deal.per_kg, LEAF, LEAF))
        bh = 26 if len(bars) == 2 else 34
        by = y + (row_h - bh * len(bars) - 6 * (len(bars) - 1)) // 2
        for v, color, text_color in bars:
            w = max(8, round(span * v / vmax))
            d.rounded_rectangle([bar_x0, by, bar_x0 + w, by + bh], radius=bh // 2, fill=color)
            d.text((bar_x0 + w + 12, by + bh // 2), naira(v), font=f_val, fill=text_color, anchor="lm")
            by += bh + 6
        d.line([pad, y + row_h - 1, W - pad, y + row_h - 1], fill=LINE, width=2)
        y += row_h

    # legend
    ly = y + 34
    f_leg = _font(24)
    d.rounded_rectangle([pad, ly + 4, pad + 36, ly + 24], radius=10, fill=PALE)
    d.text((pad + 50, ly), t("prices_chart_nbs", lang, month=month_str(r.nbs_month)), font=f_leg, fill=MUTE)
    if any(x.deal and x.deal.per_kg for x in rows):
        d.rounded_rectangle([pad, ly + 50, pad + 36, ly + 70], radius=10, fill=LEAF)
        d.text((pad + 50, ly + 46), t("prices_chart_deal", lang, days=DEAL_DAYS), font=f_leg, fill=MUTE)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()
