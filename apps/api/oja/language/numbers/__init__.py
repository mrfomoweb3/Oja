"""Public number API (spec §6.8).

parse_amounts(text, lang) -> list[Candidate]   every money/quantity mention
verbalize_ngn(amount, lang, style) -> str       words a TTS voice should say
speakable(text, lang, style) -> str             replace ₦32,500 with words before TTS
"""

from __future__ import annotations

import re
from typing import Literal

from . import en, ha, ig, yo
from .core import Candidate, merge, strip_marks

Lang = Literal["yo", "ha", "ig", "pcm", "en"]
Style = Literal["native", "trader"]

__all__ = ["Candidate", "Lang", "Style", "parse_amounts", "verbalize_ngn", "speakable", "strip_marks"]

_NATIVE = {"yo": yo.parse_amounts, "ha": ha.parse_amounts, "ig": ig.parse_amounts}
_CURRENCY_WORD = {"yo": "náírà", "ig": "naịra", "ha": "naira", "pcm": "naira", "en": "naira"}


def parse_amounts(text: str, lang: Lang) -> list[Candidate]:
    """English numerals/words are always parsed (code-switching is the norm)."""
    lists = [en.parse_amounts(text)]
    if lang in _NATIVE:
        lists.append(_NATIVE[lang](text))
    return merge(*lists)


def money_values(text: str, lang: Lang) -> set[int]:
    return {int(c.value) for c in parse_amounts(text, lang) if c.kind == "money" and c.value.is_integer()}


def verbalize_ngn(amount: int, lang: Lang, style: Style = "trader") -> str:
    if style == "native":
        if lang == "ha":
            return ha.verbalize_ngn(amount)
        if lang == "ig":
            return ig.verbalize_ngn(amount)
        if lang == "yo":
            native = yo.verbalize_ngn(amount)
            if native is not None:
                return native
    return en.verbalize_ngn(amount, _CURRENCY_WORD[lang])


_NAIRA_RE = re.compile(r"(?:₦|NGN\s?|N(?=\d))\s?(\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(\s?[kK](?![^\W\d_]))?")


def speakable(text: str, lang: Lang, style: Style = "trader") -> str:
    def repl(m: re.Match[str]) -> str:
        amount = int(m.group(1).replace(",", ""))
        if m.group(2):
            amount *= 1000
        return verbalize_ngn(amount, lang, style)

    return _NAIRA_RE.sub(repl, text)
