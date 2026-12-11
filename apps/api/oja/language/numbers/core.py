"""Deterministic number parsing engine shared by every language (spec §6.8).

Two grammars cover the five MVP languages:

* **post-order** (English, Pidgin): the multiplier follows its count
  ("thirty *thousand*").
* **pre-order** (Hausa, Igbo, Yoruba): the multiplier precedes its count
  ("*dubu* talatin", "*puku* iri atọ", "*ẹgbẹ̀rún* lọ́nà ọgbọ̀n").

Words are matched diacritic-insensitively (STT and phone keyboards often drop
tone marks and hooked letters), so lexicon keys are stored *stripped*.

Additive connectors ("da", "na", "àti", "and") only join a following term
when the previous term is "round" and the new term is strictly smaller than
its place value: 30 + 2 → 32, 100 + 20 → 120, but 400 + 300 is two numbers
and 32 + 5 is two numbers. This rule keeps "dubu talatin da biyu da ɗari
biyar" = 32,500 unambiguous.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

Kind = Literal["money", "quantity"]

_HOOKED = str.maketrans({"ɗ": "d", "Ɗ": "d", "ɓ": "b", "Ɓ": "b", "ƙ": "k", "Ƙ": "k", "ƴ": "y", "Ƴ": "y"})


def strip_marks(s: str) -> str:
    """Lowercase, drop tone marks / under-dots / hooks / apostrophes / hyphens."""
    s = s.translate(_HOOKED)
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return re.sub(r"['’ʼ\-]", "", s.lower())


@dataclass(frozen=True)
class Candidate:
    value: float
    span: tuple[int, int]
    text: str
    kind: Kind
    ambiguous: bool = False


# --------------------------------------------------------------------------- tokens

_DIGIT_RE = (
    r"(?P<cur>₦|NGN\s?|N(?=\d))?"
    r"(?P<num>\d{1,3}(?:,\d{3})+(?!\d)|\d{1,3}(?:\.\d{3})+(?![\d.])|\d+(?:\.\d+)?)"
    r"(?P<suf>\s?(?:k|K|m|M)(?![^\W\d_]))?"
)
_L = r"(?:[^\W\d_]|[\u0300-\u036f\u1dc0-\u1dff])"  # letters incl. combining tone marks
_TOKEN_RE = re.compile(_DIGIT_RE + rf"|(?P<word>{_L}+(?:['’ʼ\-]{_L}+)*)|(?P<naira>₦)")


@dataclass
class Token:
    text: str
    start: int
    end: int
    key: str  # stripped form ("" for digit tokens)
    digit_value: float | None = None
    digit_currency: bool = False
    digit_suffix: bool = False


def _digit_value(num: str, suf: str | None) -> float:
    if re.fullmatch(r"\d{1,3}(?:[,.]\d{3})+", num):
        val = float(num.replace(",", "").replace(".", ""))
    else:
        val = float(num)
    if suf:
        s = suf.strip().lower()
        val *= 1_000 if s == "k" else 1_000_000
    return val


def tokenize(text: str) -> list[Token]:
    out: list[Token] = []
    for m in _TOKEN_RE.finditer(text):
        if m.group("num"):
            out.append(
                Token(
                    m.group(0), m.start(), m.end(), "",
                    digit_value=_digit_value(m.group("num"), m.group("suf")),
                    digit_currency=bool(m.group("cur")),
                    digit_suffix=bool(m.group("suf")),
                )
            )
        elif m.group("word"):
            # Split hyphenated words into parts; joined lookups re-merge them
            # (Yoruba "márùn-ún"), plain lookups see them separately ("thirty-two").
            w, base = m.group("word"), m.start()
            pos = 0
            for part in re.split(r"(-)", w):
                if part and part != "-":
                    out.append(Token(part, base + pos, base + pos + len(part), strip_marks(part)))
                pos += len(part)
        else:
            out.append(Token("₦", m.start(), m.end(), "naira"))
    return out


# --------------------------------------------------------------------------- lexicon

@dataclass(frozen=True)
class Base:
    value: int
    max_count: int  # count after/before this base must be < max_count


@dataclass
class LangLexicon:
    atoms: dict[str, float]  # stripped word -> value
    bases: dict[str, Base]
    connectors: set[str]
    currency: set[str]
    fillers: set[str] = field(default_factory=set)  # transparent inside a number ("lọ́nà")
    count_only: set[str] = field(default_factory=set)  # atoms valid only as a count ("kan")
    collision: set[str] = field(default_factory=set)  # atoms that are also common words
    quantity_only: set[str] = field(default_factory=set)
    compound: Callable[[str], int | None] | None = None  # e.g. Yoruba lé/dín compounds


@dataclass
class _Match:
    """A lexicon match at token position i spanning `n` tokens."""

    kind: Literal["atom", "base", "conn", "cur", "fill"]
    n: int
    value: float = 0.0
    base: Base | None = None
    key: str = ""
    digit: bool = False


def _lookup(tokens: list[Token], i: int, lex: LangLexicon) -> _Match | None:
    t = tokens[i]
    if t.digit_value is not None:
        return _Match("atom", 1, t.digit_value, digit=True)
    # longest match first: try joining up to 3 adjacent tokens (hyphen/space splits)
    for n in (3, 2, 1):
        if i + n > len(tokens) or any(tokens[j].digit_value is not None for j in range(i, i + n)):
            continue
        if n > 1 and any(tokens[j + 1].start - tokens[j].end > 1 for j in range(i, i + n - 1)):
            continue
        key = "".join(tokens[j].key for j in range(i, i + n))
        if key in lex.bases:
            return _Match("base", n, lex.bases[key].value, base=lex.bases[key], key=key)
        if key in lex.atoms:
            return _Match("atom", n, lex.atoms[key], key=key)
        if lex.compound and (cv := lex.compound(key)) is not None:
            return _Match("atom", n, float(cv), key=key)
        if n == 1:
            if key in lex.connectors:
                return _Match("conn", 1, key=key)
            if key in lex.currency:
                return _Match("cur", 1, key=key)
            if key in lex.fillers:
                return _Match("fill", 1, key=key)
    return None


def _lowest_place(v: float) -> float:
    """Place value of the lowest non-zero digit: 32000 -> 1000, 30 -> 10, 32 -> 1."""
    if v < 1 or not float(v).is_integer():
        return 1.0 if v >= 1 else 0.0
    n, p = int(v), 1
    while n % 10 == 0:
        n //= 10
        p *= 10
    return float(p)


def _can_add(total: float, new: float) -> bool:
    """Additive join only into an empty lower place: 30+2, 32000+500; never 32+5 or 400+300."""
    return new < _lowest_place(total)


@dataclass
class _Parse:
    value: float
    end: int  # exclusive token index
    saw_base_ge_1000: bool = False
    saw_currency: bool = False
    used: list[str] = field(default_factory=list)  # keys of words used
    ambiguous: bool = False


# --------------------------------------------------------------------------- pre-order (ha / ig / yo)

class PreOrderParser:
    def __init__(self, lex: LangLexicon):
        self.lex = lex

    def _skip_fill(self, tokens: list[Token], i: int, p: _Parse) -> int:
        while i < len(tokens):
            m = _lookup(tokens, i, self.lex)
            if m and m.kind in ("fill", "cur"):
                p.saw_currency |= m.kind == "cur"
                i += m.n
                continue
            break
        return i

    def term(self, tokens: list[Token], i: int, limit: float, as_count: bool) -> _Parse | None:
        if i >= len(tokens):
            return None
        m = _lookup(tokens, i, self.lex)
        if m is None or m.kind not in ("atom", "base"):
            return None
        if m.kind == "atom":
            if m.key in self.lex.count_only and not as_count:
                return None
            if m.value >= limit:
                return None
            return _Parse(m.value, i + m.n, used=[m.key])
        assert m.base is not None
        b = m.base
        if b.value >= limit:
            return None
        res = _Parse(b.value, i + m.n, saw_base_ge_1000=b.value >= 1000, used=[m.key])
        j = self._skip_fill(tokens, i + m.n, res)
        if b.max_count <= 10:  # tens/hundreds take a single unit count
            c = self.term(tokens, j, b.max_count, as_count=True)
            if c and c.value >= 1 and float(c.value).is_integer():
                res.value, res.end = b.value * c.value, c.end
                res.used += c.used
        else:
            c = self.number(tokens, j, b.max_count, as_count=True)
            if c and c.value >= 1:
                res.value, res.end = b.value * c.value, c.end
                res.saw_base_ge_1000 |= c.saw_base_ge_1000
                res.saw_currency |= c.saw_currency
                res.used += c.used
        if res.value >= limit:
            return None
        return res

    def number(self, tokens: list[Token], i: int, limit: float, as_count: bool = False) -> _Parse | None:
        first = self.term(tokens, i, limit, as_count)
        if first is None:
            return None
        total, p = first.value, first
        while p.end < len(tokens):
            m = _lookup(tokens, p.end, self.lex)
            if m is None or m.kind != "conn":
                break
            nxt = self.term(tokens, p.end + 1, limit, as_count=True)
            if nxt is None or not _can_add(total, nxt.value) or total + nxt.value >= limit:
                break
            total += nxt.value
            p = _Parse(
                total, nxt.end,
                p.saw_base_ge_1000 or nxt.saw_base_ge_1000,
                p.saw_currency or nxt.saw_currency,
                p.used + nxt.used,
            )
        p.value = total
        return p


# --------------------------------------------------------------------------- post-order (en / pcm)

class PostOrderParser:
    def __init__(self, lex: LangLexicon):
        self.lex = lex

    def number(self, tokens: list[Token], i: int) -> _Parse | None:
        total = 0.0
        current = 0.0
        last_atom: float | None = None  # previous atom in the current group
        p = _Parse(0, i)
        j = i
        while j < len(tokens):
            m = _lookup(tokens, j, self.lex)
            if m is None:
                break
            if m.kind == "atom":
                if m.key in self.lex.count_only:
                    break
                if last_atom is None:
                    current += m.value
                elif not m.digit and _can_add(current, m.value) and current + m.value < 1000:
                    current += m.value
                elif not m.digit and current >= 10 and m.value < 10 and total == 0:
                    # trader speech: "thirty-two five" = 32,500 (flagged ambiguous)
                    total, current = current * 1000 + m.value * 100, 0
                    p.ambiguous = True
                    p.used.append(m.key)
                    p.end = j + m.n
                    break
                else:
                    break
                last_atom = m.value
            elif m.kind == "base":
                if p.end == i:  # a number never starts with a bare multiplier here
                    break
                assert m.base is not None
                if m.base.value == 100:
                    current = (current or 1) * 100
                else:
                    total += (current or 1) * m.base.value
                    current = 0
                    p.saw_base_ge_1000 = True
                last_atom = None
            elif m.kind == "conn":
                nxt = _lookup(tokens, j + 1, self.lex) if j + 1 < len(tokens) else None
                if p.end == i or nxt is None or nxt.kind != "atom":
                    break
                j += 1
                continue
            else:
                break
            p.used.append(m.key)
            j += m.n
            p.end = j
        if p.end == i:
            return None
        p.value = total + current
        return p if p.value > 0 else None


# --------------------------------------------------------------------------- scanning

def _classify(tokens: list[Token], start: int, end: int, p: _Parse, lex: LangLexicon) -> tuple[Kind, int]:
    """Return (kind, new_end) — absorbs a trailing currency word into the span."""
    money = p.saw_base_ge_1000 or p.saw_currency or p.value >= 1000
    for t in tokens[start:end]:
        if t.digit_currency or t.digit_suffix:
            money = True
    if start > 0 and _is_currency(tokens[start - 1], lex):
        money = True
    if end < len(tokens) and _is_currency(tokens[end], lex):
        money = True
        end += 1
    if any(k in lex.quantity_only for k in p.used):
        money = False
    return ("money" if money else "quantity"), end


def _is_currency(t: Token, lex: LangLexicon) -> bool:
    return t.key in lex.currency


def scan(text: str, lex: LangLexicon, order: Literal["pre", "post"]) -> list[Candidate]:
    tokens = tokenize(text)
    parser_pre = PreOrderParser(lex) if order == "pre" else None
    parser_post = PostOrderParser(lex) if order == "post" else None
    out: list[Candidate] = []
    i = 0
    while i < len(tokens):
        if parser_pre:
            p = parser_pre.number(tokens, i, limit=10**10)
        else:
            assert parser_post
            p = parser_post.number(tokens, i)
        if p is None or p.end <= i:
            i += 1
            continue
        kind, end = _classify(tokens, i, p.end, p, lex)
        amb = p.ambiguous or (
            len(p.used) == 1 and p.used[0] in lex.collision and not p.saw_currency
        )
        s, e = tokens[i].start, tokens[end - 1].end
        out.append(Candidate(p.value, (s, e), text[s:e], kind, amb))
        i = end
    return out


def merge(*lists: list[Candidate]) -> list[Candidate]:
    """Union of candidate lists; overlapping spans keep the longest (then money)."""
    allc = sorted((c for lst in lists for c in lst), key=lambda c: (-(c.span[1] - c.span[0]), c.kind != "money"))
    kept: list[Candidate] = []
    for c in allc:
        if all(c.span[1] <= k.span[0] or c.span[0] >= k.span[1] for k in kept):
            kept.append(c)
    return sorted(kept, key=lambda c: c.span)
