"""Yoruba numbers — the subset traders actually use (pre-order grammar).

VERIFY every form with a native speaker before the demo (spec §6.8).

Covered:
* counting 1–10, 11–14 (-lá), 15 (ẹẹ́dógún), 25 (mẹ́ẹ̀ẹ́dọ́gbọ̀n), 35 (mẹ́ẹ̀ẹ́dógójì), tens 20–100, igba 200;
* additive/subtractive compounds: méjìlélọ́gbọ̀n 32 (2 + 30), mẹ́tàdínlógójì 37 (40 − 3);
* ẹgbẹ̀rún 1,000 (ẹgbẹ̀rún mẹ́wàá = 10,000; ẹgbẹ̀rún lọ́nà ọgbọ̀n = 30,000),
  ẹgbàá 2,000, ọ̀kẹ́ 20,000, mílíọ̀nù 1,000,000; "àti" joins terms;
* English numerals inside Yoruba speech are handled by the English parser.
"""

from __future__ import annotations

import re

from .core import Base, Candidate, LangLexicon, scan

# value -> (standalone counting form, combining form used in compounds)
UNIT_FORMS = {
    1: ("ọ̀kan", "mọ́kàn"), 2: ("méjì", "méjì"), 3: ("mẹ́ta", "mẹ́tà"), 4: ("mẹ́rin", "mẹ́rìn"),
    5: ("márùn-ún", "márùn"), 6: ("mẹ́fà", ""), 7: ("méje", ""), 8: ("mẹ́jọ", ""), 9: ("mẹ́sàn-án", ""),
}
TENS = {20: "ogún", 30: "ọgbọ̀n", 40: "ogójì", 50: "àádọ́ta", 60: "ọgọ́ta", 70: "àádọ́rin", 80: "ọgọ́rin",
        90: "àádọ́rùn-ún", 100: "ọgọ́rùn-ún"}
# "l" + tens, as it appears inside compounds (…lé-l-ógún / …dín-l-ọ́gbọ̀n)
L_TENS = {20: "lógún", 30: "lọ́gbọ̀n", 40: "lógójì", 50: "láàádọ́ta", 60: "lọ́gọ́ta", 70: "láàádọ́rin",
          80: "lọ́gọ́rin", 90: "láàádọ́rùn-ún", 100: "lọ́gọ́rùn-ún"}
TEENS = {10: "mẹ́wàá", 11: "mọ́kànlá", 12: "méjìlá", 13: "mẹ́tàlá", 14: "mẹ́rìnlá", 15: "mẹ́ẹ̀ẹ́dógún"}

ATOMS: dict[str, float] = {
    # standalone counting forms (with and without the m- prefix)
    "okan": 1, "ookan": 1, "kan": 1, "meji": 2, "eeji": 2, "eji": 2, "meta": 3, "eeta": 3,
    "merin": 4, "eerin": 4, "marun": 5, "marunun": 5, "aarun": 5, "aarunun": 5, "mefa": 6, "eefa": 6,
    "meje": 7, "eeje": 7, "mejo": 8, "eejo": 8, "mesan": 9, "mesanan": 9, "eesan": 9, "eesanan": 9,
    "mewa": 10, "mewaa": 10, "eewa": 10, "eewaa": 10,
    "mokanla": 11, "mejila": 12, "metala": 13, "merinla": 14,
    "meeedogun": 15, "eedogun": 15, "medogun": 15,
    # contracted "five less than" forms traders use for 25 and 35 (márùn-dín-lọ́gbọ̀n → mẹ́ẹ̀ẹ́dọ́gbọ̀n)
    "meeedogbon": 25, "meedogbon": 25, "medogbon": 25, "eedogbon": 25,
    "meeedogoji": 35, "meedogoji": 35, "medogoji": 35, "eedogoji": 35,
    "ogun": 20, "ogbon": 30, "ogoji": 40, "aadota": 50, "ogota": 60, "aadorin": 70, "ogorin": 80,
    "aadorun": 90, "aadorunun": 90, "igba": 200,
}

_TENS_STRIPPED = {
    "ogun": 20, "ogbon": 30, "ogoji": 40, "aadota": 50, "aaadota": 50, "ogota": 60, "aadorin": 70,
    "aaadorin": 70, "ogorin": 80, "aadorun": 90, "aaadorun": 90, "aadorunun": 90, "aaadorunun": 90,
    "ogorun": 100, "ogorunun": 100,
}
_COMB = {"mokan": 1, "okan": 1, "meji": 2, "meta": 3, "merin": 4, "marun": 5}
_COMPOUND_RE = re.compile(r"^(mokan|okan|meji|meta|merin|marun)(le|din)l(.+)$")


def compound(key: str) -> int | None:
    m = _COMPOUND_RE.match(key)
    if not m:
        return None
    tens = _TENS_STRIPPED.get(m.group(3))
    if tens is None:
        return None
    unit = _COMB[m.group(1)]
    return tens + unit if m.group(2) == "le" else tens - unit


LEX = LangLexicon(
    atoms={k: float(v) for k, v in ATOMS.items()},
    bases={
        "ogorun": Base(100, 10), "ogorunun": Base(100, 10),
        "egberun": Base(1_000, 1_000), "egbeerun": Base(1_000, 1_000),
        "egbaa": Base(2_000, 1_000), "egba": Base(2_000, 1_000),
        "oke": Base(20_000, 1_000),
        "milionu": Base(1_000_000, 1_000), "milion": Base(1_000_000, 1_000),
    },
    connectors={"ati"},
    currency={"naira", "nairaa", "ngn"},
    fillers={"lona"},
    count_only={"kan", "eji"},
    collision={"ogun", "ogbon", "igba", "meji", "oke", "egba"},
    compound=compound,
)


def parse_amounts(text: str) -> list[Candidate]:
    return scan(text, LEX, "pre")


def count_words(n: int) -> str:
    """1–99 as a Yoruba counting word."""
    if not 1 <= n <= 99:
        raise ValueError(n)
    if n < 10:
        return UNIT_FORMS[n][0]
    if n in TEENS:
        return TEENS[n]
    if n in TENS:
        return TENS[n]
    upper = (n // 10 + 1) * 10 if n % 10 >= 5 else None
    if n < 20:
        return UNIT_FORMS[20 - n][1] + "dín" + L_TENS[20]
    lower = (n // 10) * 10
    if upper is None:  # 1–4 above a ten: additive
        return UNIT_FORMS[n - lower][1] + "lé" + L_TENS[lower]
    return UNIT_FORMS[upper - n][1] + "dín" + L_TENS[upper]


def words(n: int) -> str | None:
    """Native words for 1..99,999 (None when outside the supported subset)."""
    if not 1 <= n <= 99_999:
        return None
    parts: list[str] = []
    k, r = divmod(n, 1_000)
    if k:
        parts.append("ẹgbẹ̀rún kan" if k == 1 else f"ẹgbẹ̀rún {count_words(k)}" if k < 20 else f"ẹgbẹ̀rún lọ́nà {count_words(k)}")
    h, r = divmod(r, 100)
    if h:
        parts.append("ọgọ́rùn-ún" if h == 1 else f"ọgọ́rùn-ún {UNIT_FORMS[h][0]}")
    if r:
        parts.append(count_words(r))
    return " àti ".join(parts)


def verbalize_ngn(amount: int) -> str | None:
    w = words(amount)
    return None if w is None else f"{w} náírà"
