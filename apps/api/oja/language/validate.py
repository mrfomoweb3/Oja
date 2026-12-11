"""Code-level post-validation of an LLM Intent (spec §6.6–6.7).

The LLM is never the only source of a number: every amount must be found by
the deterministic parser in the original text (or in the quoted evidence).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .lexicon import commodities, default_unit, units
from .numbers import Lang, parse_amounts
from .schemas import Intent, Money

READBACK_FIELD_THRESHOLD = 0.75
SANITY_LOW, SANITY_HIGH = 0.4, 2.5
INTAKE_KINDS = {"create_listing", "set_policy", "shopper_request"}


@dataclass
class Validation:
    intent: Intent
    reasons: list[str] = field(default_factory=list)

    @property
    def needs_readback(self) -> bool:
        return self.intent.needs_readback


def _corroborated(value: float, text: str, evidence: str | None, lang: Lang) -> bool:
    found = {c.value for c in parse_amounts(text, lang)}
    if evidence:
        found |= {c.value for c in parse_amounts(evidence, lang)}
    return value in found


def validate_intent(
    intent: Intent,
    original_text: str,
    lang: Lang,
    *,
    reference_price_ngn: int | None = None,
    stt_words: int | None = None,
    audio_seconds: float | None = None,
) -> Validation:
    v = Validation(intent.model_copy(deep=True))
    it = v.intent

    # 1. Every money amount must be corroborated by the deterministic parser.
    for name in ("price", "floor_price", "target_price"):
        money: Money | None = getattr(it, name)
        if money and money.amount_ngn is not None:
            if not _corroborated(money.amount_ngn, original_text, money.evidence, lang):
                money.confidence = min(money.confidence, 0.3)
                it.field_confidence[name] = 0.3
                v.reasons.append(f"{name}_not_corroborated")

    if it.quantity is not None and not _corroborated(it.quantity, original_text, it.evidence.get("quantity"), lang):
        it.field_confidence["quantity"] = min(it.field_confidence.get("quantity", 1.0), 0.3)
        v.reasons.append("quantity_not_corroborated")

    # 2. Lexicon validation.
    if it.commodity_id is not None and it.commodity_id not in commodities().ids:
        v.reasons.append("unknown_commodity")
        it.commodity_id = None
    if it.unit is None and it.commodity_id:
        it.unit = default_unit(it.commodity_id)
    if it.unit is not None and it.unit not in units().ids:
        v.reasons.append("unknown_unit")

    # 3. Price sanity vs reference (§6.6): outside [0.4x, 2.5x] → read back.
    probe = it.floor_price or it.price
    if reference_price_ngn and probe and probe.amount_ngn:
        ratio = probe.amount_ngn / reference_price_ngn
        if not SANITY_LOW <= ratio <= SANITY_HIGH:
            v.reasons.append("price_out_of_range")

    # 4. Read-back triggers (§6.7) — intake only; counterparties are clarified in-thread.
    if it.kind in INTAKE_KINDS:
        for f in ("commodity_id", "quantity", "unit", "floor_price"):
            if it.field_confidence.get(f, 1.0) < READBACK_FIELD_THRESHOLD:
                v.reasons.append(f"low_confidence_{f}")
        if stt_words is not None and audio_seconds is not None and stt_words < 3 and audio_seconds > 4:
            v.reasons.append("stt_too_short")
        it.needs_readback = bool(v.reasons)
    return v
