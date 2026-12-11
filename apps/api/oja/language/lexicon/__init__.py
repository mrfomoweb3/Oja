"""Commodity / unit lexicon: hints for the LLM, validator afterwards (spec §6.4–6.5).

Matching is diacritic-insensitive and whole-word; multi-word terms win over
single words ("guinea corn" → sorghum, not maize).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from ..numbers.core import strip_marks

_DIR = Path(__file__).parent
LANGS = ("yo", "ha", "ig", "pcm", "en")


@dataclass(frozen=True)
class Hit:
    canonical_id: str
    term: str
    lang: str
    span: tuple[int, int]


@dataclass(frozen=True)
class Lexicon:
    entries: dict[str, dict[str, Any]]

    @property
    def ids(self) -> set[str]:
        return set(self.entries)

    def terms(self, canonical_id: str, lang: str) -> list[str]:
        return list(self.entries[canonical_id].get(lang, []))

    def find(self, text: str, lang: str | None = None) -> list[Hit]:
        """All non-overlapping term hits in text; longest term first."""
        norm, index = _normalise_with_index(text)
        pairs: list[tuple[str, str, str]] = []
        for cid, entry in self.entries.items():
            for lg in LANGS if lang is None else (lang, "en"):
                for term in entry.get(lg, []):
                    pairs.append((strip_marks(term).replace("'", ""), cid, lg))
        pairs.sort(key=lambda p: -len(p[0]))
        taken: list[tuple[int, int]] = []
        hits: list[Hit] = []
        for key, cid, lg in pairs:
            for m in re.finditer(rf"(?<!\w){re.escape(key)}(?!\w)", norm):
                s, e = m.span()
                if any(s < te and e > ts for ts, te in taken):
                    continue
                taken.append((s, e))
                os_, oe = index[s], index[e - 1] + 1
                hits.append(Hit(cid, text[os_:oe], lg, (os_, oe)))
        return sorted(hits, key=lambda h: h.span)

    def best(self, text: str, lang: str | None = None) -> str | None:
        hits = self.find(text, lang)
        return hits[0].canonical_id if hits else None


def _normalise_with_index(text: str) -> tuple[str, list[int]]:
    """strip_marks() char by char, keeping a map back to original offsets."""
    out: list[str] = []
    index: list[int] = []
    for i, ch in enumerate(text):
        for c in strip_marks(ch) if ch not in "-'’ʼ" else (" " if ch == "-" else ""):
            out.append(c)
            index.append(i)
    return "".join(out), index


@lru_cache
def commodities() -> Lexicon:
    return Lexicon(yaml.safe_load((_DIR / "commodities.yaml").read_text(encoding="utf-8")))


@lru_cache
def units() -> Lexicon:
    return Lexicon(yaml.safe_load((_DIR / "units.yaml").read_text(encoding="utf-8")))


def default_unit(commodity_id: str) -> str | None:
    return commodities().entries.get(commodity_id, {}).get("default_unit")


def unit_kg(unit_id: str) -> float | None:
    v = units().entries.get(unit_id, {}).get("kg")
    return float(v) if v is not None else None
