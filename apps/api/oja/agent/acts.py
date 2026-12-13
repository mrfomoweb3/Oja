"""Canonical outbound acts (spec §6.10, §26). The agent decides WHAT to say here;
the renderer decides HOW in the target language. Guards check acts and renders."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ActKind = Literal[
    # negotiation (counterparty-facing)
    "ask_price", "counter", "hold", "clarify", "confirm", "accept", "decline", "release", "followup",
    # owner-facing
    "readback", "readback_rejected", "ask_floor", "ask_commodity", "ask_budget", "listing_started",
    "listing_cancelled", "nothing_active", "status", "deal_result", "no_deal",
]
# Commitments the agent may only make when the owner's policy allows them (§9.5 rule 5).
RESTRICTED_CONDITIONS = {"credit", "pay_after_pickup", "delivery"}


class ActReferences(BaseModel):
    competitor_offer_id: str | None = None
    reference_price_id: int | None = None


class Act(BaseModel):
    act: ActKind
    price_ngn: int | None = None
    unit: str | None = None
    quantity: float | None = None
    reason: str | None = None  # e.g. "competing_offer", "reference_price", "deadline"
    total_ngn: int | None = None
    competitor_price_ngn: int | None = None
    reference_price_ngn: int | None = None
    references: ActReferences = Field(default_factory=ActReferences)
    conditions: list[str] = Field(default_factory=list)
    disclose_ai: bool = False
    owner_first_name: str | None = None
    commodity_id: str | None = None
    location: str | None = None
    pickup: str | None = None
    note: str | None = None  # free text for the renderer (no numbers allowed beyond slots)
    mode: Literal["sell", "buy"] = "sell"  # buy = shopper mode: the owner is buying from vendors
    item: str | None = None  # shopper mode: the item as the shopper described it

    def slot_amounts(self) -> set[int]:
        """Every money amount the rendered message may contain."""
        return {a for a in (self.price_ngn, self.competitor_price_ngn, self.reference_price_ngn, self.total_ngn) if a}
