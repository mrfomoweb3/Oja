"""English + Nigerian Pidgin numbers (post-order grammar)."""

from __future__ import annotations

from .core import Base, Candidate, LangLexicon, scan

_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
         "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]

ATOMS: dict[str, float] = {w: float(i) for i, w in enumerate(_ONES) if i > 0}
ATOMS.update({w: float(i * 10) for i, w in enumerate(_TENS) if w})
ATOMS.update({"fourty": 40.0, "half": 0.5})

LEX = LangLexicon(
    atoms=ATOMS,
    bases={
        "hundred": Base(100, 10),
        "thousand": Base(1_000, 1_000),
        "k": Base(1_000, 1_000),
        "million": Base(1_000_000, 1_000),
        "m": Base(1_000_000, 1_000),
    },
    connectors={"and"},
    currency={"naira", "ngn", "n", "nairas"},
    collision={"one"},
    quantity_only={"half"},
)


def parse_amounts(text: str) -> list[Candidate]:
    return scan(text, LEX, "post")


def _below_1000(n: int) -> str:
    parts: list[str] = []
    h, r = divmod(n, 100)
    if h:
        parts.append(f"{_ONES[h]} hundred")
    if r:
        if r < 20:
            parts.append(_ONES[r])
        else:
            t, u = divmod(r, 10)
            parts.append(_TENS[t] + (f"-{_ONES[u]}" if u else ""))
    return " ".join(parts)


def words(n: int) -> str:
    if n == 0:
        return "zero"
    parts: list[str] = []
    for value, name in ((1_000_000_000, "billion"), (1_000_000, "million"), (1_000, "thousand")):
        q, n = divmod(n, value)
        if q:
            parts.append(f"{words(q)} {name}")
    if n:
        parts.append(_below_1000(n))
    return " ".join(parts)


def verbalize_ngn(amount: int, currency_word: str = "naira") -> str:
    return f"{words(amount)} {currency_word}"
