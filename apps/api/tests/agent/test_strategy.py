from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from oja.agent.policy import Policy
from oja.agent.strategy import Competing, respond

P = Policy()


def r(**kw: object) -> object:
    base: dict[str, object] = dict(mode="sell", offer_ngn=31_000, thread_id="tB", opening_ngn=37_000,
                                   limit_ngn=30_000, t=0.2, rounds=1, last_ask_ngn=None, competing=[], policy=P)
    base.update(kw)
    return respond(**base)  # type: ignore[arg-type]


def test_counter_on_concession_curve() -> None:
    m = r()
    assert m.kind == "counter" and m.price_ngn == 37_000 and m.competitor is None  # early: barely concede


def test_leverage_cites_real_higher_offer() -> None:
    m = r(competing=[Competing("o1", "tA", 33_000), Competing("o2", "tC", 32_000)])
    assert m.kind == "counter" and m.competitor and m.competitor.offer_id == "o1"


def test_no_leverage_from_own_or_lower_offers() -> None:
    m = r(offer_ngn=34_000, competing=[Competing("o1", "tA", 33_000), Competing("o9", "tB", 36_000)])
    assert m.competitor is None


def test_step_above_competitor_already_at_ask() -> None:
    m = r(t=0.99, offer_ngn=30_000, competing=[Competing("o1", "tA", 34_000)])  # ask has fallen near floor
    assert m.kind == "counter" and m.price_ngn == 34_500 and m.competitor


def test_never_raise_ask_above_last_ask() -> None:
    m = r(t=0.0, last_ask_ngn=35_000)
    assert m.price_ngn == 35_000


def test_offer_meeting_ask_is_hold() -> None:
    assert r(offer_ngn=37_000).kind == "hold"


def test_max_rounds_is_final() -> None:
    assert r(rounds=5).kind == "final"


@given(st.integers(15_000, 60_000), st.integers(20_000, 50_000), st.floats(0, 1.2),
       st.lists(st.integers(10_000, 80_000), max_size=5), st.sampled_from(["sell", "buy"]))
def test_counter_never_crosses_limit(offer: int, limit: int, t: float, comps: list[int], mode: str) -> None:
    opening = int(limit * (1.3 if mode == "sell" else 0.7))
    m = r(mode=mode, offer_ngn=offer, limit_ngn=limit, opening_ngn=opening, t=t,
          competing=[Competing(f"o{i}", f"t{i}", a) for i, a in enumerate(comps)])
    if m.price_ngn is not None:  # type: ignore[attr-defined]
        assert m.price_ngn >= limit if mode == "sell" else m.price_ngn <= limit  # type: ignore[attr-defined]
