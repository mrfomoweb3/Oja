from __future__ import annotations

import pytest

from oja.agent.acts import Act, ActReferences
from oja.agent.guards import GuardContext, LedgerOffer
from oja.agent.policy import Policy
from oja.language.render import _templates, render, template_render

LANGS = ["yo", "ha", "ig", "pcm", "en"]
BASE = dict(quantity=20, unit="bag_100kg", commodity_id="maize", location="Zaria", owner_first_name="Musa",
            pickup="tomorrow before 12")
ACTS = [
    Act(act="readback", price_ngn=30_000, **BASE),
    Act(act="ask_floor", **BASE), Act(act="ask_commodity"), Act(act="ask_budget"),
    Act(act="listing_started", **BASE), Act(act="readback_rejected"), Act(act="listing_cancelled"),
    Act(act="nothing_active"), Act(act="status", price_ngn=33_000, **BASE),
    Act(act="ask_price", disclose_ai=True, **BASE),
    Act(act="counter", price_ngn=36_000, **BASE),
    Act(act="counter", price_ngn=35_000, competitor_price_ngn=33_000,
        references=ActReferences(competitor_offer_id="o1"), **BASE),
    Act(act="counter", price_ngn=36_000, reference_price_ngn=32_000, **BASE),
    Act(act="hold"), Act(act="clarify", **BASE), Act(act="confirm", price_ngn=34_500, **BASE),
    Act(act="accept", price_ngn=34_500), Act(act="release"), Act(act="decline"),
    Act(act="deal_result", price_ngn=34_500, total_ngn=690_000, **BASE),
    Act(act="no_deal", price_ngn=30_000, **BASE),
]
BUY = dict(mode="buy", item="iPhone 12 128GB", quantity=1, unit="piece", owner_first_name="Ada")
ACTS += [  # shopper mode variants (*_buy templates)
    Act(act="ask_commodity", **BUY), Act(act="readback", price_ngn=250_000, **BUY),
    Act(act="listing_started", price_ngn=250_000, **BUY), Act(act="ask_price", disclose_ai=True, **BUY),
    Act(act="counter", price_ngn=200_000, **BUY),
    Act(act="counter", price_ngn=210_000, competitor_price_ngn=230_000,
        references=ActReferences(competitor_offer_id="o1"), **BUY),
    Act(act="confirm", price_ngn=230_000, **BUY), Act(act="accept", price_ngn=230_000, **BUY),
    Act(act="release", **BUY), Act(act="followup", **BUY), Act(act="status", price_ngn=230_000, **BUY),
    Act(act="deal_result", price_ngn=230_000, total_ngn=230_000, **BUY), Act(act="no_deal", price_ngn=250_000, **BUY),
]
CTX = GuardContext("L1", "tB", "sell", 30_000, Policy(), [LedgerOffer("o1", "tA", "L1", "counterparty", 33_000)],
                   to_owner=True)


def test_every_act_has_every_language() -> None:
    for key, entry in _templates().items():
        assert all(entry.get(lg) for lg in LANGS), key


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("act", ACTS, ids=lambda a: a.act + ("_c" if a.competitor_price_ngn else "")
                         + ("_buy" if a.mode == "buy" else ""))
async def test_templates_pass_number_guard(act: Act, lang: str) -> None:
    r = await render(act, lang, CTX, renderer=None)  # type: ignore[arg-type]
    assert r.source == "template"
    for amount in act.slot_amounts():
        assert f"₦{amount:,}" in r.text
    assert "{" not in r.text


def test_english_plural_and_slots() -> None:
    assert template_render(ACTS[0], "en") == (
        "Here's what I heard: 20 bags of maize in Zaria, not below ₦30,000 per bag. Is that right?")
    assert "àgbàdo 20 àpò" in template_render(ACTS[0], "yo")


class FakeRenderer:
    def __init__(self, outputs: list[str]) -> None:
        self.outputs = outputs
        self.calls = 0

    async def render_text(self, act: Act, lang: str, honorific: str | None) -> tuple[str, float]:
        self.calls += 1
        return self.outputs.pop(0), 0.001


async def test_llm_render_used_when_numbers_match() -> None:
    act = Act(act="counter", price_ngn=36_000, **BASE)  # type: ignore[arg-type]
    fr = FakeRenderer(["Oga, we fit do ₦36,000 per bag. E sweet well well."])
    r = await render(act, "pcm", CTX, fr)
    assert r.source == "llm" and r.attempts == 1


async def test_drifted_number_rerendered_then_template() -> None:
    act = Act(act="counter", price_ngn=36_000, **BASE)  # type: ignore[arg-type]
    fr = FakeRenderer(["We fit do ₦35,000.", "We fit do ₦36,000 but floor na ₦30,000."])
    r = await render(act, "pcm", CTX, fr)
    assert fr.calls == 2 and r.source == "template" and "₦36,000" in r.text
    assert r.violations == ["number_mismatch", "number_mismatch"]


async def test_second_attempt_can_succeed() -> None:
    act = Act(act="counter", price_ngn=36_000, **BASE)  # type: ignore[arg-type]
    fr = FakeRenderer(["dubu talatin da biyar", "Za mu iya karɓar ₦36,000 a kowane buhu."])
    r = await render(act, "ha", CTX, fr)
    assert r.source == "llm" and r.attempts == 2


async def test_too_long_falls_back() -> None:
    act = Act(act="counter", price_ngn=36_000, **BASE)  # type: ignore[arg-type]
    long = "₦36,000 " + "x" * 300
    r = await render(act, "en", CTX, FakeRenderer([long, long]))
    assert r.source == "template"


def test_buy_mode_uses_buy_wording() -> None:
    from oja.language.render import template_key
    assert template_key(Act(act="ask_price", **BUY)) == "ask_price_buy"
    assert template_key(Act(act="hold", **BUY)) == "hold"  # no buy variant needed: shared wording
    assert "iPhone 12 128GB" in template_render(Act(act="ask_price", disclose_ai=True, **BUY), "yo")
    assert "another buyer" not in template_render(Act(act="release", **BUY), "en")
