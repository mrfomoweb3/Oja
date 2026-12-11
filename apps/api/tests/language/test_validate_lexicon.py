from __future__ import annotations

from oja.language.lexicon import commodities, units
from oja.language.schemas import Intent, Money
from oja.language.validate import validate_intent

HA = "Ina da buhu ashirin na masara a Zaria. Ba zan sayar ƙasa da naira dubu talatin a buhu ba."


def test_lexicon_matches_without_diacritics() -> None:
    assert commodities().best("Mo ni apo agbado", "yo") == "maize"
    assert commodities().best("I get guinea corn", "pcm") == "sorghum"  # multi-word wins
    assert units().best("buhu ashirin", "ha") == "bag_100kg"
    assert commodities().best("akpa ọka", "ig") == "maize"


def _intent(floor: int, qty: float = 20) -> Intent:
    return Intent(
        kind="create_listing", language_detected="ha", gloss_en="...", commodity_id="maize", quantity=qty,
        unit="bag_100kg", floor_price=Money(amount_ngn=floor, per_unit="bag_100kg", confidence=0.95),
        field_confidence={"commodity_id": 0.95, "quantity": 0.95, "unit": 0.9, "floor_price": 0.95},
    )


def test_clean_listing_needs_no_readback() -> None:
    v = validate_intent(_intent(30_000), HA, "ha", reference_price_ngn=32_000)
    assert not v.needs_readback, v.reasons


def test_hallucinated_number_forces_readback() -> None:
    v = validate_intent(_intent(35_000), HA, "ha")
    assert v.needs_readback and "floor_price_not_corroborated" in v.reasons


def test_hallucinated_quantity_forces_readback() -> None:
    v = validate_intent(_intent(30_000, qty=25), HA, "ha")
    assert "quantity_not_corroborated" in v.reasons


def test_price_sanity_forces_readback() -> None:
    text = "I get 20 bags of maize, no go below ₦3,000 per bag"
    v = validate_intent(_intent(3_000), text, "pcm", reference_price_ngn=32_000)
    assert "price_out_of_range" in v.reasons


def test_counterparty_offer_never_triggers_readback() -> None:
    it = Intent(kind="offer", language_detected="pcm", gloss_en="I can pay 31k",
                price=Money(amount_ngn=99_000, confidence=0.9))
    v = validate_intent(it, "I fit pay 31k per bag", "pcm")
    assert not v.needs_readback and "price_not_corroborated" in v.reasons
