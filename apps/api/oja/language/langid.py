"""Text language identification heuristic (spec §6.3). The user's profile language
is the default; this only decides when a message is clearly in another language.
The LLM's `language_detected` is the fallback when this returns None."""

from __future__ import annotations

import re

from .numbers.core import strip_marks

_STOP = {
    "yo": {"mo", "ni", "ti", "ko", "fe", "won", "awa", "emi", "eyin", "si", "ati", "naa", "yii", "ki", "lati",
           "jowo", "e", "se", "bawo", "owo", "apo", "egberun", "ogun", "ogbon", "mi", "o", "wa"},
    "ha": {"ina", "da", "na", "ba", "zan", "kuma", "don", "allah", "sannu", "yaya", "naira", "dubu", "buhu",
           "ne", "ce", "wannan", "kai", "ni", "mu", "su", "akwai", "nawa", "kudi", "sayar", "saya", "a"},
    "ig": {"m", "na", "nke", "ka", "ga", "bu", "ihe", "enwere", "ego", "akpa", "puku", "iri", "biko", "kedu",
           "ndewo", "otu", "ya", "anyi", "unu", "ha", "agaghi", "ruo", "maka", "nwere"},
    "pcm": {"dey", "wey", "abeg", "na", "una", "wetin", "oga", "fit", "go", "no", "don", "sabi", "pikin",
            "wahala", "comot", "collect", "how", "far", "make", "am", "dem"},
    "en": {"the", "is", "are", "i", "have", "will", "not", "below", "per", "bag", "bags", "price", "sell",
           "buy", "and", "of", "for", "my", "want", "can", "you", "what", "please", "thanks"},
}
_YO_MARKS = re.compile(r"[ẹọṣẸỌṢ]")
_HA_MARKS = re.compile(r"[ɗƙɓƴƊƘƁƳ]")
_IG_MARKS = re.compile(r"[ịụṅỊỤṄ]")


def detect(text: str) -> tuple[str | None, float]:
    """-> (lang or None, confidence 0..1)."""
    if not text.strip():
        return None, 0.0
    scores = {lg: 0.0 for lg in _STOP}
    scores["yo"] += 3 * len(_YO_MARKS.findall(text))
    scores["ha"] += 3 * len(_HA_MARKS.findall(text))
    scores["ig"] += 3 * len(_IG_MARKS.findall(text))
    words = re.findall(r"\w+", strip_marks(text))
    for w in words:
        for lg, stop in _STOP.items():
            if w in stop:
                scores[lg] += 1
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    (best, s1), (_, s2) = ranked[0], ranked[1]
    if s1 < 2:
        return None, 0.0
    conf = (s1 - s2) / s1
    return (best, round(conf, 2)) if conf >= 0.35 else (None, round(conf, 2))
