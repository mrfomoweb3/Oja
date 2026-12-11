"""Per-thread negotiation moves (spec §9.2–9.4). Pure functions; the guards still
check every resulting act before it is sent.

Sell mode (buy mode mirrors it):
* our ask follows the concession curve from the opening anchor toward the floor;
* we never ask a buyer for MORE than we last asked them (consistency) and
  never less than the floor;
* if another buyer's REAL offer beats this buyer's, we cite it (leverage) and,
  when that offer already meets our ask, we ask a step above it;
* an offer at or above our ask is a close candidate: we hold and let the
  market orchestrator decide (it may be waiting for more buyers).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .policy import Mode, Policy, current_ask, round_clean

MoveKind = Literal["counter", "hold", "clarify", "final"]
STEP_LOW, STEP_HIGH = 500, 1_000


@dataclass(frozen=True)
class Competing:
    offer_id: str
    thread_id: str
    amount_ngn: int


@dataclass(frozen=True)
class Move:
    kind: MoveKind
    price_ngn: int | None = None
    competitor: Competing | None = None
    reason: str = ""


def at_least_as_good(mode: Mode, a: int, b: int) -> bool:
    """Is price a at least as good for us as b? (sell: higher; buy: lower)"""
    return a >= b if mode == "sell" else a <= b


def _step(amount: int) -> int:
    return STEP_LOW if amount < 50_000 else STEP_HIGH


def best_competing(mode: Mode, thread_id: str, offers: list[Competing]) -> Competing | None:
    others = [o for o in offers if o.thread_id != thread_id]
    if not others:
        return None
    return max(others, key=lambda o: o.amount_ngn) if mode == "sell" else min(others, key=lambda o: o.amount_ngn)


def respond(
    *,
    mode: Mode,
    offer_ngn: int,
    thread_id: str,
    opening_ngn: int,
    limit_ngn: int,
    t: float,
    rounds: int,
    last_ask_ngn: int | None,
    competing: list[Competing],
    policy: Policy,
) -> Move:
    def better(a: int, b: int) -> bool:
        return at_least_as_good(mode, a, b)

    ask = current_ask(mode, opening_ngn, limit_ngn, t, policy)
    if last_ask_ngn is not None:
        ask = min(ask, last_ask_ngn) if mode == "sell" else max(ask, last_ask_ngn)

    if better(offer_ngn, ask):
        return Move("hold", reason="offer_meets_ask")
    if rounds >= policy.max_rounds_per_thread:
        return Move("final", reason="max_rounds")

    comp = best_competing(mode, thread_id, competing)
    if comp and (comp.amount_ngn > offer_ngn if mode == "sell" else comp.amount_ngn < offer_ngn):
        price = ask
        if better(comp.amount_ngn, ask):  # competitor already at our ask: step above them
            raw = comp.amount_ngn + _step(comp.amount_ngn) if mode == "sell" else comp.amount_ngn - _step(comp.amount_ngn)
            price = round_clean(raw, mode)
            if last_ask_ngn is not None:
                price = min(price, last_ask_ngn) if mode == "sell" else max(price, last_ask_ngn)
        price = max(price, limit_ngn) if mode == "sell" else min(price, limit_ngn)
        if better(offer_ngn, price):
            return Move("hold", reason="offer_meets_ask")
        return Move("counter", price, comp, "competing_offer")

    return Move("counter", ask, None, "concession")
