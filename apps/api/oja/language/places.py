"""Resolve a typed town / LGA / state to a Nigerian state (diacritic-insensitive)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from .numbers.core import strip_marks


@dataclass(frozen=True)
class Place:
    text: str
    state: str


@lru_cache
def _index() -> list[tuple[str, str, str]]:
    data = yaml.safe_load((Path(__file__).parent / "lexicon" / "places.yaml").read_text(encoding="utf-8"))
    rows: list[tuple[str, str, str]] = []
    for state, aliases in data["states"].items():
        for a in [state, *aliases]:
            rows.append((strip_marks(a), state, state))
    for town, state in data["towns"].items():
        rows.append((strip_marks(town), town, state))
    rows.sort(key=lambda r: -len(r[0]))  # longest first: "port harcourt" before "port"
    return rows


def resolve(text: str) -> Place | None:
    norm = strip_marks(text)
    for key, label, state in _index():
        if re.search(rf"(?<!\w){re.escape(key)}(?!\w)", norm):
            return Place(label, state)
    return None


def resolve_all_states(text: str) -> list[str]:
    norm = strip_marks(text)
    found: list[str] = []
    for key, _label, state in _index():
        if re.search(rf"(?<!\w){re.escape(key)}(?!\w)", norm) and state not in found:
            found.append(state)
    return found


def all_states() -> list[str]:
    data = yaml.safe_load((Path(__file__).parent / "lexicon" / "places.yaml").read_text(encoding="utf-8"))
    return list(data["states"])
