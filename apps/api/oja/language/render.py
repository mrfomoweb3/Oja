"""Canonical act -> target-language text (spec §6.10).

1. Build slots (digits only: "₦34,500").
2. LLM render (style guide per language), then the number post-check
   (guards.guard_render): every money amount in the text must be an act slot.
3. Mismatch -> re-render once -> fall back to the hand-written template.
The template must also pass the guard; if it does not, that is a bug and we raise.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, Protocol

import yaml
from pydantic import BaseModel

from .. import llm
from ..agent.acts import Act
from ..agent.guards import GuardContext, GuardViolation, guard_render
from ..config import settings
from .lexicon import commodities, units
from .numbers import Lang

_LEX = Path(__file__).parent / "lexicon"
_PROMPTS = Path(__file__).resolve().parents[1] / "agent" / "prompts"
MAX_CHARS = 280
OWNER_LONG_ACTS = {"deal_result", "readback", "status", "no_deal"}


def naira(n: int | None) -> str:
    return f"₦{n:,}" if n is not None else ""


def qty_str(q: float | None) -> str:
    if q is None:
        return ""
    return str(int(q)) if float(q).is_integer() else f"{q:g}"


def unit_label(unit: str | None, lang: str, qty: float | None = None) -> str:
    if not unit:
        return ""
    terms = units().entries.get(unit, {}).get(lang) or units().entries.get(unit, {}).get("en") or [unit]
    label = str(terms[0])
    if lang == "en" and qty is not None and qty != 1 and not label.endswith("s"):
        label += "s"
    return label


def commodity_label(cid: str | None, lang: str) -> str:
    if not cid:
        return ""
    terms = commodities().entries.get(cid, {}).get(lang) or commodities().entries.get(cid, {}).get("en") or [cid]
    return str(terms[0])


def slots(act: Act, lang: str) -> dict[str, str]:
    return {
        "price": naira(act.price_ngn), "competitor_price": naira(act.competitor_price_ngn),
        "reference_price": naira(act.reference_price_ngn), "total": naira(act.total_ngn),
        "qty": qty_str(act.quantity), "unit": unit_label(act.unit, lang, act.quantity),
        "unit_one": unit_label(act.unit, lang, 1),
        "commodity": commodity_label(act.commodity_id, lang), "location": act.location or "",
        "owner": act.owner_first_name or "", "pickup": act.pickup or "",
        "item": act.item or commodity_label(act.commodity_id, lang),
    }


@lru_cache
def _templates() -> dict[str, dict[str, str]]:
    data: dict[str, dict[str, str]] = yaml.safe_load((_LEX / "acts.yaml").read_text(encoding="utf-8"))
    return data


def template_key(act: Act) -> str:
    if act.act == "counter" and act.competitor_price_ngn:
        key = "counter_competing"
    elif act.act == "counter" and act.reference_price_ngn:
        key = "counter_reference"
    else:
        key = act.act
    if act.mode == "buy" and f"{key}_buy" in _templates():  # shopper mode wording, where it differs
        return f"{key}_buy"
    return key


def template_render(act: Act, lang: str) -> str:
    entry = _templates()[template_key(act)]
    text = entry.get(lang) or entry["en"]
    return re.sub(r"\s{2,}", " ", text.format(**slots(act, lang))).strip()


class RenderOut(BaseModel):
    text: str


@lru_cache
def _prompt(lang: str) -> tuple[str, str]:
    raw = (_PROMPTS / "render.md").read_text(encoding="utf-8")
    m = re.match(r"---\nversion:\s*(\S+)\n---\n", raw)
    body = raw[m.end():] if m else raw
    style = (_PROMPTS / f"style_{lang}.md").read_text(encoding="utf-8")
    return body + "\n\n## Language style guide\n" + style, (m.group(1) if m else "unversioned")


class Renderer(Protocol):
    async def render_text(self, act: Act, lang: str, honorific: str | None) -> tuple[str, float]: ...


class ClaudeRenderer:
    def __init__(self, api: Any = None, model: str | None = None):
        self.api = api
        self.model = model or settings().llm_model

    async def render_text(self, act: Act, lang: str, honorific: str | None) -> tuple[str, float]:
        system, _version = _prompt(lang)
        payload = {
            "target_language": lang,
            "act": act.model_dump(exclude_none=True, exclude={"references", "note"}),
            "slots": {k: v for k, v in slots(act, lang).items() if v},
            "recipient_honorific": honorific,
            "example": template_render(act, lang),
        }
        parsed, resp = await llm.parse(self.model, system, json.dumps(payload, ensure_ascii=False), RenderOut,
                                       api=self.api)
        return str(parsed.text).strip(), llm.cost_usd(resp.model, resp.usage)


@dataclass
class Rendered:
    text: str
    source: Literal["llm", "template"]
    attempts: int
    cost_usd: float = 0.0
    violations: list[str] | None = None


async def render(
    act: Act,
    lang: Lang,
    ctx: GuardContext,
    renderer: Renderer | None = None,
    honorific: str | None = None,
    use_llm: bool = True,
) -> Rendered:
    cost = 0.0
    violations: list[str] = []
    if renderer is not None and use_llm:
        for attempt in (1, 2):
            try:
                text, c = await renderer.render_text(act, lang, honorific)
            except llm.LLMUnavailable as e:
                violations.append(f"llm_unavailable: {e}")
                break
            cost += c
            if act.act not in OWNER_LONG_ACTS and len(text) > MAX_CHARS:
                violations.append("too_long")
                continue
            try:
                guard_render(text, act, lang, ctx)
                return Rendered(text, "llm", attempt, cost, violations or None)
            except GuardViolation as e:
                violations.append(e.rule)
    text = template_render(act, lang)
    guard_render(text, act, lang, ctx)  # a failing template is a bug: let it raise
    return Rendered(text, "template", 0 if not violations else 3, cost, violations or None)
