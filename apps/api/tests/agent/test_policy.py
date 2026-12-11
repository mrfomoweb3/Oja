from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from oja.agent.policy import OfferView, Policy, current_ask, decide, opening_price, round_clean


def test_round_clean() -> None:
    assert round_clean(34_120) == 34_500
    assert round_clean(34_120, "buy") == 34_000
    assert round_clean(51_200) == 52_000


def test_opening_sell_uses_max_anchor() -> None:
    # max(target 33k, ref 32k*1.15=36.8k, floor 30k*1.2=36k) -> 36.8k -> 37,000
    assert opening_price("sell", 30_000, target=33_000, reference=32_000) == 37_000


def test_opening_buy_uses_min_anchor() -> None:
    assert opening_price("buy", 400_000, target=380_000, reference=420_000) == 300_000


@given(st.integers(10_000, 500_000), st.floats(0, 1.5), st.sampled_from(["sell", "buy"]))
def test_ask_never_crosses_limit(limit: int, t: float, mode: str) -> None:
    opening = opening_price(mode, limit)  # type: ignore[arg-type]
    ask = current_ask(mode, opening, limit, t, Policy())  # type: ignore[arg-type]
    assert ask >= limit if mode == "sell" else ask <= limit


def test_boulware_concedes_slowly_early() -> None:
    p = Policy()
    early = current_ask("sell", 36_000, 30_000, 0.3, p)
    late = current_ask("sell", 36_000, 30_000, 0.9, p)
    assert early >= 35_500 and late < early


def offers() -> list[OfferView]:
    return [
        OfferView("A", 33_000, reliability_score=0.9),
        OfferView("B", 34_500, reliability_score=0.4),
        OfferView("C", 34_500, reliability_score=0.8),
        OfferView("D", 29_000),
    ]


def test_tie_break_prefers_reliability() -> None:
    d = decide(offers(), "sell", 30_000, 34_000, t=0.5, engaged=4, invited=6, policy=Policy())
    assert d.decision == "close" and d.best and d.best.thread_id == "C"


def test_no_early_close_without_enough_counterparties() -> None:
    d = decide(offers()[:2], "sell", 30_000, 34_000, t=0.5, engaged=2, invited=6, policy=Policy())
    assert d.decision == "wait"


def test_deadline_closes_above_floor() -> None:
    d = decide([OfferView("A", 31_000)], "sell", 30_000, 40_000, t=1.0, engaged=1, invited=5, policy=Policy())
    assert d.decision == "close"


def test_deadline_no_deal_below_floor() -> None:
    d = decide([OfferView("D", 29_000)], "sell", 30_000, None, t=1.0, engaged=1, invited=5, policy=Policy())
    assert d.decision == "no_deal" and d.best and d.best.amount_ngn == 29_000


def test_risky_vendor_excluded_in_buy_mode() -> None:
    o = [OfferView("V1", 300_000, risk_score=0.8), OfferView("V2", 350_000)]
    d = decide(o, "buy", 400_000, 360_000, t=0.5, engaged=3, invited=3, policy=Policy())
    assert d.best and d.best.thread_id == "V2"
