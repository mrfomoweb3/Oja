"""User-facing strings (spec §0.6). Never hard-code text that reaches a user."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

_FILE = Path(__file__).parent / "lexicon" / "templates.yaml"
LANGS = ("yo", "ha", "ig", "pcm", "en")


@lru_cache
def _templates() -> dict[str, dict[str, str]]:
    data: dict[str, dict[str, str]] = yaml.safe_load(_FILE.read_text(encoding="utf-8"))
    return data


def t(key: str, lang: str, **slots: Any) -> str:
    entry = _templates()[key]
    text = entry.get("all") or entry.get(lang) or entry["en"]
    return text.format(**slots) if slots else text


def missing() -> list[tuple[str, str]]:
    """(key, lang) pairs without a translation — CI fails on any."""
    out = []
    for key, entry in _templates().items():
        if "all" in entry:
            continue
        out += [(key, lg) for lg in LANGS if not entry.get(lg)]
    return out
