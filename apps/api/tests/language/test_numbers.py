"""Number parsing/speaking tests (spec §6.8, §18). Money is where mistakes hurt."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from oja.language.numbers import money_values, parse_amounts, speakable, verbalize_ngn


def amounts(text: str, lang: str) -> list[tuple[float, str]]:
    return [(c.value, c.kind) for c in parse_amounts(text, lang)]  # type: ignore[arg-type]


# --- spec §6.9 seed sentences -------------------------------------------------------------

def test_seed_yoruba_listing() -> None:
    t = "Mo ní àpò àgbàdo ogún ní Ògbómọ̀ṣọ́, mi ò ní tà ní ìsàlẹ̀ ẹgbẹ̀rún lọ́nà ọgbọ̀n."
    assert amounts(t, "yo") == [(20, "quantity"), (30_000, "money")]


def test_seed_hausa_listing() -> None:
    t = "Ina da buhu ashirin na masara a Zaria. Ba zan sayar ƙasa da naira dubu talatin a buhu ba."
    assert amounts(t, "ha") == [(20, "quantity"), (30_000, "money")]


def test_seed_igbo_listing() -> None:
    t = "Enwere m akpa ọka iri abụọ na Nsukka, agaghị m ere ya n'okpuru puku naira iri atọ otu akpa."
    got = amounts(t, "ig")
    assert got[:2] == [(20, "quantity"), (30_000, "money")]


def test_seed_pidgin_listing() -> None:
    t = "I get twenty bag of maize for Zaria, I no go collect anything below 30k per bag."
    assert amounts(t, "pcm") == [(20, "quantity"), (30_000, "money")]


def test_seed_pidgin_offer() -> None:
    assert money_values("I fit pay 31k per bag but na me go carry am.", "pcm") == {31_000}


def test_seed_yoruba_counter() -> None:
    assert money_values("Ẹgbẹ̀rún lọ́nà ọgbọ̀n àti ẹgbẹ̀rún kan ni mo lè san.", "yo") == {31_000}


# --- formats -------------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text,value",
    [
        ("₦32,500", 32_500), ("N30.000", 30_000), ("30000", 30_000), ("NGN 45,000", 45_000),
        ("32.5k", 32_500), ("30 k", 30_000), ("1.5m", 1_500_000), ("2 million naira", 2_000_000),
        ("thirty thousand naira", 30_000), ("thirty two thousand five hundred", 32_500),
        ("30 thousand", 30_000),
    ],
)
def test_english_formats(text: str, value: int) -> None:
    assert money_values(text, "en") == {value}


def test_trader_speech_is_flagged_ambiguous() -> None:
    [c] = parse_amounts("thirty-two five", "pcm")
    assert c.value == 32_500 and c.ambiguous


def test_k_suffix_does_not_eat_words() -> None:
    assert speakable("₦34,500 kowane buhu", "ha", "native").endswith("kowane buhu")


@pytest.mark.parametrize(
    "lang,text,value",
    [
        ("ha", "dubu talatin da biyu da ɗari biyar", 32_500),
        ("ha", "dubu ɗari da ashirin", 120_000),
        ("ha", "dubu 30", 30_000),
        ("ha", "dubu talatin da biyu", 32_000),
        ("ha", "dubu talatin da biyu", 32_000),
        ("ig", "puku iri atọ na abụọ", 32_000),
        ("ig", "puku iri ato na abuo", 32_000),  # no dots
        ("ig", "puku iri atọ na abụọ na narị ise", 32_500),
        ("yo", "ẹgbẹ̀rún méjìlélọ́gbọ̀n", 32_000),
        ("yo", "egberun lona ogbon", 30_000),  # no tone marks
        ("yo", "ẹgbẹ̀rún mẹ́wàá náírà", 10_000),
        ("yo", "ẹgbẹ̀rún mẹ́tàdínlógójì", 37_000),
        ("yo", "thirty thousand náírà", 30_000),  # trader code-switch
    ],
)
def test_native_money(lang: str, text: str, value: int) -> None:
    assert money_values(text, lang) == {value}  # type: ignore[arg-type]


def test_hausa_separate_numbers_not_glued() -> None:
    # "five bags and a thousand naira" must not become 1005
    vals = [c.value for c in parse_amounts("buhu biyar da naira dubu", "ha")]
    assert vals == [5, 1_000]


# --- round trips: verbalize -> parse ------------------------------------------------------

def _speakable_amount(n: int) -> bool:
    """Hausa/Igbo cannot distinguish 30,005 from 35,000 in speech; traders don't quote those."""
    r = n % 1000
    return n < 1000 or r == 0 or r >= 100


@settings(max_examples=400)
@given(st.integers(min_value=1, max_value=10_000_000))
def test_roundtrip_english(n: int) -> None:
    assert money_values(verbalize_ngn(n, "en"), "en") == {n}


@settings(max_examples=400)
@given(st.integers(min_value=1, max_value=10_000_000).filter(_speakable_amount))
def test_roundtrip_hausa_native(n: int) -> None:
    said = verbalize_ngn(n, "ha", "native")
    assert max(c.value for c in parse_amounts(said, "ha")) == n, said


@settings(max_examples=400)
@given(st.integers(min_value=1, max_value=10_000_000).filter(_speakable_amount))
def test_roundtrip_igbo_native(n: int) -> None:
    said = verbalize_ngn(n, "ig", "native")
    assert max(c.value for c in parse_amounts(said, "ig")) == n, said


@settings(max_examples=400)
@given(st.integers(min_value=1, max_value=99_999).filter(_speakable_amount))
def test_roundtrip_yoruba_native(n: int) -> None:
    said = verbalize_ngn(n, "yo", "native")
    assert max(c.value for c in parse_amounts(said, "yo")) == n, said


@pytest.mark.parametrize("lang", ["yo", "ha", "ig", "pcm", "en"])
@pytest.mark.parametrize("n", [500, 30_000, 32_500, 34_500, 400_000, 1_250_000])
def test_roundtrip_trader_style(lang: str, n: int) -> None:
    said = verbalize_ngn(n, lang, "trader")  # type: ignore[arg-type]
    assert n in money_values(said, lang)  # type: ignore[arg-type]


@pytest.mark.parametrize("text,value", [
    ("Ẹgbẹ̀rún mẹ́ẹ̀ẹ́dọ́gbọ̀n ni mo lè san.", 25_000),
    ("egberun meedogbon", 25_000),
    ("ẹgbẹ̀rún lọ́nà mẹ́ẹ̀ẹ́dógójì", 35_000),
])
def test_yoruba_twenty_five_and_thirty_five(text: str, value: int) -> None:
    assert money_values(text, "yo") == {value}
