"""LLM structured extraction (spec §6.6).

One call per inbound message with schema-constrained output (structured outputs
via the Anthropic SDK's messages.parse). The result is then post-validated in
code (validate.py) — the LLM is never the only source of a number.

Provider interface: `Understander`. ClaudeUnderstander is the default; tests use
a fake. Prompt-injection posture (§15.3): the message is wrapped in delimiters
and the prompt says it is data; guards block any out-of-policy action anyway.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel

from ..config import settings
from .lexicon import commodities, units
from .numbers import Lang, parse_amounts
from .schemas import Intent, IntentKind, Money

PROMPT_PATH = Path(__file__).resolve().parents[1] / "agent" / "prompts" / "understand.md"

# Prices per million tokens for cost logging (claude-api skill table, cached 2026-11-03).
PRICE_PER_MTOK = {"claude-sonnet-5-5": (2.0, 10.0), "claude-opus-5-5": (4.0, 20.0), "claude-haiku-5-5": (0.10, 0.50)}


class UnderstandingUnavailable(Exception):
    """LLM down, refused, or returned nothing usable. The caller must NOT guess (§17.4)."""


# ---- LLM-facing schema: fixed keys only (structured outputs; no free-form dicts) -------------

class LLMMoney(BaseModel):
    amount_ngn: int | None
    per_unit: str | None
    confidence: float


class LLMEvidence(BaseModel):
    commodity: str | None
    quantity: str | None
    unit: str | None
    location: str | None
    price: str | None
    floor_price: str | None
    target_price: str | None
    deadline: str | None


class LLMConfidence(BaseModel):
    kind: float
    commodity_id: float
    quantity: float
    unit: float
    location: float


class LLMIntent(BaseModel):
    kind: IntentKind
    language_detected: Literal["yo", "ha", "ig", "pcm", "en", "mixed"]
    gloss_en: str
    commodity_id: str | None
    commodity_raw: str | None
    item_description: str | None
    quantity: float | None
    unit: str | None
    location_raw: str | None
    price: LLMMoney | None
    floor_price: LLMMoney | None
    target_price: LLMMoney | None
    deadline_raw: str | None
    conditions: list[str]
    questions: list[str]
    sentiment: Literal["positive", "neutral", "negative", "hostile"]
    evidence: LLMEvidence
    confidence: LLMConfidence


def to_intent(x: LLMIntent) -> Intent:
    ev = x.evidence

    def money(m: LLMMoney | None, evidence: str | None) -> Money | None:
        if m is None or m.amount_ngn is None:
            return None
        return Money(amount_ngn=m.amount_ngn, per_unit=m.per_unit, evidence=evidence,
                     confidence=min(max(m.confidence, 0.0), 1.0))

    fc: dict[str, float] = {
        "kind": x.confidence.kind, "commodity_id": x.confidence.commodity_id,
        "quantity": x.confidence.quantity, "unit": x.confidence.unit, "location": x.confidence.location,
    }
    price, floor, target = money(x.price, ev.price), money(x.floor_price, ev.floor_price), money(
        x.target_price, ev.target_price)
    for name, m in (("price", price), ("floor_price", floor), ("target_price", target)):
        if m is not None:
            fc[name] = m.confidence
    evidence = {k: v for k, v in ev.model_dump().items() if v}
    return Intent(
        kind=x.kind, language_detected=x.language_detected, gloss_en=x.gloss_en,
        commodity_id=x.commodity_id if x.commodity_id is not None else None,
        commodity_raw=x.commodity_raw or x.item_description, quantity=x.quantity, unit=x.unit,
        location_raw=x.location_raw, price=price, floor_price=floor, target_price=target,
        deadline_raw=x.deadline_raw, conditions=x.conditions, questions=x.questions, sentiment=x.sentiment,
        field_confidence={k: min(max(v, 0.0), 1.0) for k, v in fc.items()}, evidence=evidence,
    )


# ---- context --------------------------------------------------------------------------------

@dataclass
class Turn:
    direction: Literal["in", "out"]
    text: str
    gloss_en: str | None = None


@dataclass
class UnderstandContext:
    text: str
    lang: Lang
    role: str
    location: str | None = None
    history: list[Turn] = field(default_factory=list)  # last 6 turns of this thread
    today_wat: str = ""
    transcript_alternatives: list[str] = field(default_factory=list)


def build_user_content(ctx: UnderstandContext) -> str:
    hints_c = {h.canonical_id for h in commodities().find(ctx.text)}
    hints_u = {h.canonical_id for h in units().find(ctx.text)}
    numbers = [{"value": c.value, "kind": c.kind, "span": c.text, "ambiguous": c.ambiguous}
               for c in parse_amounts(ctx.text, ctx.lang)]
    context = {
        "speaker_role": ctx.role,
        "speaker_preferred_language": ctx.lang,
        "speaker_location": ctx.location,
        "today_wat": ctx.today_wat,
        "commodity_ids": sorted(commodities().ids),
        "unit_ids": sorted(units().ids),
        "lexicon_matches": {"commodities": sorted(hints_c), "units": sorted(hints_u)},
        "numbers_found": numbers,
        "recent_turns": [{"direction": t.direction, "text": t.text, "gloss_en": t.gloss_en}
                         for t in ctx.history[-6:]],
        "other_transcript_candidates": ctx.transcript_alternatives,
    }
    # Delimit untrusted text; strip any attempt to close our delimiter.
    safe = ctx.text.replace("</message>", "")
    return (
        "<context>\n" + json.dumps(context, ensure_ascii=False, indent=1) + "\n</context>\n\n"
        "<message>\n" + safe + "\n</message>\n\n"
        "Return the structured record for the message above."
    )


@lru_cache
def load_prompt() -> tuple[str, str]:
    raw = PROMPT_PATH.read_text(encoding="utf-8")
    m = re.match(r"---\nversion:\s*(\S+)\n---\n", raw)
    version = m.group(1) if m else "unversioned"
    return (raw[m.end():] if m else raw), version


@dataclass
class UnderstandResult:
    intent: Intent
    prompt_version: str
    model: str
    latency_ms: int
    cost_usd: float
    request_id: str | None = None


class Understander(Protocol):
    async def understand(self, ctx: UnderstandContext) -> UnderstandResult: ...


class ClaudeUnderstander:
    def __init__(self, client: Any = None, model: str | None = None):
        self._client = client
        self.model = model or settings().llm_model

    def client(self) -> Any:
        if self._client is None:
            import anthropic

            key = settings().anthropic_api_key
            # No key set: the SDK falls back to ANTHROPIC_AUTH_TOKEN / an `ant auth login` profile.
            self._client = anthropic.AsyncAnthropic(api_key=key) if key else anthropic.AsyncAnthropic()
        return self._client

    async def understand(self, ctx: UnderstandContext) -> UnderstandResult:
        import anthropic

        system, version = load_prompt()
        t0 = time.perf_counter()
        try:
            resp = await self.client().beta.messages.parse(
                model=self.model,
                max_tokens=16000,
                system=[{"type": "text", "text": system}],
                cache_control={"type": "ephemeral"},
                messages=[{"role": "user", "content": build_user_content(ctx)}],
                output_format=LLMIntent,
                output_config={"effort": "low"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except (anthropic.APIConnectionError, anthropic.RateLimitError, anthropic.InternalServerError) as e:
            raise UnderstandingUnavailable(f"{type(e).__name__}: {e}") from e
        except anthropic.APIStatusError as e:
            raise UnderstandingUnavailable(f"API {e.status_code}: {e.message}") from e
        latency = int((time.perf_counter() - t0) * 1000)
        if resp.stop_reason == "refusal":
            raise UnderstandingUnavailable("refusal")
        parsed = resp.parsed_output
        if parsed is None:
            raise UnderstandingUnavailable(f"no parsed output (stop_reason={resp.stop_reason})")
        pin, pout = PRICE_PER_MTOK.get(resp.model, PRICE_PER_MTOK.get(self.model, (0.0, 0.0)))
        u = resp.usage
        cost = ((u.input_tokens + (u.cache_creation_input_tokens or 0) * 1.25
                 + (u.cache_read_input_tokens or 0) * 0.1) * pin + u.output_tokens * pout) / 1e6
        return UnderstandResult(to_intent(parsed), version, resp.model, latency, round(cost, 6),
                                getattr(resp, "_request_id", None))
