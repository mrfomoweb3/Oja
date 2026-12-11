"""Hausa numbers (pre-order grammar). VERIFY with a native speaker.

dubu talatin da biyu = 32,000 · dubu talatin da biyu da ɗari biyar = 32,500
Known limitation: "dubu X da <1–99>" is read as part of the thousands count
(the usual trader meaning); amounts like 30,005 should be spoken another way.
"""

from __future__ import annotations

from .core import Base, Candidate, LangLexicon, scan

UNITS = ["", "ɗaya", "biyu", "uku", "huɗu", "biyar", "shida", "bakwai", "takwas", "tara"]
TENS = ["", "goma", "ashirin", "talatin", "arbaʼin", "hamsin", "sittin", "sabaʼin", "tamanin", "casaʼin"]

ATOMS: dict[str, float] = {
    "daya": 1, "biyu": 2, "uku": 3, "hudu": 4, "biyar": 5, "shida": 6, "bakwai": 7, "takwas": 8, "tara": 9,
    "goma": 10, "ashirin": 20, "talatin": 30, "arbain": 40, "hamsin": 50, "sittin": 60, "sabain": 70,
    "tamanin": 80, "casain": 90, "chasain": 90,
}

LEX = LangLexicon(
    atoms={k: float(v) for k, v in ATOMS.items()},
    bases={"dari": Base(100, 10), "dubu": Base(1_000, 1_000), "miliyan": Base(1_000_000, 1_000)},
    connectors={"da", "sha"},
    currency={"naira", "ngn"},
    collision={"tara", "daya"},
)


def parse_amounts(text: str) -> list[Candidate]:
    return scan(text, LEX, "pre")


def _below_1000(n: int) -> str:
    parts: list[str] = []
    h, r = divmod(n, 100)
    if h:
        parts.append("ɗari" if h == 1 else f"ɗari {UNITS[h]}")
    t, u = divmod(r, 10)
    if t == 1 and u:
        parts.append(f"goma sha {UNITS[u]}")
    else:
        if t:
            parts.append(TENS[t])
        if u:
            parts.append(UNITS[u])
    return " da ".join(parts)


def words(n: int) -> str:
    if n == 0:
        return "sifili"
    parts: list[str] = []
    m, n = divmod(n, 1_000_000)
    if m:
        parts.append(f"miliyan {_below_1000(m)}")
    k, n = divmod(n, 1_000)
    if k:
        parts.append(f"dubu {_below_1000(k)}")
    if n:
        parts.append(_below_1000(n))
    return " da ".join(parts)


def verbalize_ngn(amount: int) -> str:
    return f"naira {words(amount)}"
