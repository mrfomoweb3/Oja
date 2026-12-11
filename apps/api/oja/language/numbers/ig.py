"""Igbo numbers (pre-order grammar). VERIFY with a native speaker.

puku iri atọ = 30,000 · puku iri atọ na abụọ = 32,000 · … na narị ise = 32,500
"""

from __future__ import annotations

from .core import Base, Candidate, LangLexicon, scan

UNITS = ["", "otu", "abụọ", "atọ", "anọ", "ise", "isii", "asaa", "asatọ", "itoolu"]

ATOMS: dict[str, float] = {
    "otu": 1, "abuo": 2, "ato": 3, "ano": 4, "ise": 5, "isii": 6, "asaa": 7, "asato": 8,
    "itoolu": 9, "iteghete": 9, "ogu": 20,
}

LEX = LangLexicon(
    atoms={k: float(v) for k, v in ATOMS.items()},
    bases={
        "iri": Base(10, 10),
        "nari": Base(100, 10),
        "puku": Base(1_000, 1_000),
        "nde": Base(1_000_000, 1_000),
    },
    connectors={"na"},
    currency={"naira", "ngn"},
    collision={"otu", "ano"},
)


def parse_amounts(text: str) -> list[Candidate]:
    return scan(text, LEX, "pre")


def _below_1000(n: int) -> str:
    parts: list[str] = []
    h, r = divmod(n, 100)
    if h:
        parts.append("narị" if h == 1 else f"narị {UNITS[h]}")
    t, u = divmod(r, 10)
    if t:
        parts.append("iri" if t == 1 else f"iri {UNITS[t]}")
    if u:
        parts.append(UNITS[u])
    return " na ".join(parts)


def words(n: int) -> str:
    if n == 0:
        return "efu"
    parts: list[str] = []
    m, n = divmod(n, 1_000_000)
    if m:
        parts.append(f"nde {_below_1000(m)}")
    k, n = divmod(n, 1_000)
    if k:
        parts.append(f"puku {_below_1000(k)}")
    if n:
        parts.append(_below_1000(n))
    return " na ".join(parts)


def verbalize_ngn(amount: int) -> str:
    return f"naịra {words(amount)}"
