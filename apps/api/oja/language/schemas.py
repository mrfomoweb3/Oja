"""Structured understanding output (spec §6.6). Canonical English, evidence for every field."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

LangCode = Literal["yo", "ha", "ig", "pcm", "en"]

IntentKind = Literal[
    "create_listing", "set_policy", "offer", "counter_offer", "accept", "reject",
    "question", "status_request", "cancel", "greeting", "onboarding_answer",
    "shopper_request", "vendor_quote", "other",
]


class Money(BaseModel):
    amount_ngn: int | None = None
    per_unit: str | None = None  # unit id from the units lexicon, or "total"
    evidence: str | None = None  # original-language span
    confidence: float = Field(default=0.0, ge=0, le=1)


class Intent(BaseModel):
    kind: IntentKind
    language_detected: Literal["yo", "ha", "ig", "pcm", "en", "mixed"]
    gloss_en: str
    commodity_id: str | None = None
    commodity_raw: str | None = None
    quantity: float | None = None
    unit: str | None = None
    location_raw: str | None = None
    price: Money | None = None
    floor_price: Money | None = None
    target_price: Money | None = None
    deadline_raw: str | None = None
    conditions: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)
    sentiment: Literal["positive", "neutral", "negative", "hostile"] = "neutral"
    needs_readback: bool = False  # set by code after validation, never by the LLM
    field_confidence: dict[str, float] = Field(default_factory=dict)
    evidence: dict[str, str] = Field(default_factory=dict)  # field -> original-language span


def intent_json_schema() -> dict[str, object]:
    """Schema for the LLM tool call; needs_readback is excluded (code-owned)."""
    schema = Intent.model_json_schema()
    props = schema.get("properties", {})
    if isinstance(props, dict):
        props.pop("needs_readback", None)
    return schema
