"""Owner policy, opening anchor, concession curve, and market decisions (spec §9.2–9.4)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

Mode = Literal["sell", "buy"]
Decision = Literal["wait", "close", "no_deal"]


class Policy(BaseModel):
    deadline_hours: float = 6
    min_counterparties: int = 3
    auto_accept_at_or_above_target: bool = True
    close_on_deadline_if_above_floor: bool = True
    max_rounds_per_thread: int = 5
    concession_curve: Literal["boulware", "linear"] = "boulware"
    concession_floor_buffer_pct: float = 0
    prefer_pickup: bool = True
    tie_break: list[str] = Field(default_factory=lambda: ["price", "reliability_score", "pickup", "response_speed"])
    max_counterparties: int = 10
    allow_credit: bool = False
    allow_pay_after_pickup: bool = False
    allow_delivery: bool = False
    # timers (§8.3); minutes, 0 = off
    followup_after_minutes: float = 120
    followup_min_gap_minutes: float = 60  # §9.5 rule 6: max 1 follow-up per silent thread per hour
    confirm_timeout_minutes: float = 120  # winner silent this long after "confirm" → next best
    nudge_owner_minutes: float = 30
    no_deal_answer_minutes: float = 120  # owner silent after "no deal" → release buyers

    @classmethod
    def demo(cls) -> Policy:
        return cls(deadline_hours=3 / 60, followup_after_minutes=1.5, confirm_timeout_minutes=2,
                   nudge_owner_minutes=0, no_deal_answer_minutes=5)

    def allowed_conditions(self) -> set[str]:
        allowed = set()
        if self.allow_credit:
            allowed.add("credit")
        if self.allow_pay_after_pickup:
            allowed.add("pay_after_pickup")
        if self.allow_delivery:
            allowed.add("delivery")
        return allowed


def round_clean(x: float, mode: Mode = "sell") -> int:
    """Nearest ₦500 under ₦50k, nearest ₦1,000 above. Sell rounds up, buy rounds down."""
    step = 500 if x < 50_000 else 1_000
    q = x / step
    return int((math.ceil(q) if mode == "sell" else math.floor(q)) * step)


def opening_price(mode: Mode, limit: int, target: int | None = None, reference: int | None = None) -> int:
    """limit = floor (sell) or ceiling (buy)."""
    if mode == "sell":
        cands = [limit * 1.2]
        if target:
            cands.append(target)
        if reference:
            cands.append(reference * 1.15)
        return round_clean(max(cands), "sell")
    cands = [limit * 0.75]
    if target:
        cands.append(target)
    if reference:
        cands.append(reference * 0.8)
    return round_clean(min(cands), "buy")


def concession_fraction(t: float, curve: str = "boulware") -> float:
    t = min(max(t, 0.0), 1.0)
    return t**3 if curve == "boulware" else t


def current_ask(mode: Mode, opening: int, limit: int, t: float, policy: Policy) -> int:
    """Price the agent may ask at elapsed fraction t; never crosses the limit (§9.5 rule 2)."""
    buffer = limit * policy.concession_floor_buffer_pct / 100
    f = concession_fraction(t, policy.concession_curve)
    if mode == "sell":
        floor = limit + buffer
        raw = opening - (opening - floor) * f
        return max(round_clean(raw, "sell"), int(math.ceil(floor)))
    ceiling = limit - buffer
    raw = opening + (ceiling - opening) * f
    return min(round_clean(raw, "buy"), int(math.floor(ceiling)))


@dataclass(frozen=True)
class OfferView:
    thread_id: str
    amount_ngn: int
    reliability_score: float = 0.5
    pickup: bool = True
    response_seconds: float = 60.0
    risk_score: float = 0.0  # shopper mode


def rank(offers: list[OfferView], mode: Mode, policy: Policy) -> list[OfferView]:
    def key(o: OfferView) -> tuple[float, ...]:
        parts: list[float] = []
        for k in policy.tie_break:
            if k == "price":
                parts.append(-o.amount_ngn if mode == "sell" else o.amount_ngn)
            elif k == "reliability_score":
                parts.append(-o.reliability_score)
            elif k == "pickup":
                parts.append(0 if (o.pickup or not policy.prefer_pickup) else 1)
            elif k == "response_speed":
                parts.append(o.response_seconds)
        return tuple(parts)

    return sorted(offers, key=key)


def acceptable(o: OfferView, mode: Mode, limit: int) -> bool:
    return o.amount_ngn >= limit if mode == "sell" else o.amount_ngn <= limit


def meets_target(o: OfferView, mode: Mode, target: int | None) -> bool:
    if target is None:
        return False
    return o.amount_ngn >= target if mode == "sell" else o.amount_ngn <= target


@dataclass(frozen=True)
class MarketDecision:
    decision: Decision
    best: OfferView | None
    reason: str


def decide(
    offers: list[OfferView],
    mode: Mode,
    limit: int,
    target: int | None,
    t: float,
    engaged: int,
    invited: int,
    policy: Policy,
) -> MarketDecision:
    """Orchestrator rule (§3.1 step 7, §9.4)."""
    valid = [o for o in offers if acceptable(o, mode, limit) and o.risk_score < 0.7]
    ranked = rank(valid, mode, policy)
    best = ranked[0] if ranked else None
    enough = engaged >= min(policy.min_counterparties, invited)
    if best and policy.auto_accept_at_or_above_target and meets_target(best, mode, target) and enough:
        return MarketDecision("close", best, "target_met")
    if t >= 1.0:
        if best and policy.close_on_deadline_if_above_floor:
            return MarketDecision("close", best, "deadline_above_limit")
        return MarketDecision("no_deal", rank(offers, mode, policy)[0] if offers else None, "deadline_no_valid_offer")
    return MarketDecision("wait", best, "negotiating")
