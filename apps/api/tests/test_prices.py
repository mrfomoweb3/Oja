"""/prices (spec §11): Ọjà deal prices + labelled NBS shop prices, text and chart."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select

from oja.db.models import ReferencePrice
from oja.dispatch import dispatch
from oja.language.i18n import LANGS
from oja.market.prices import prices_chart, prices_text
from oja.market.rates import ZONE_OF, market_rates, nbs_table
from tests.test_dispatch import FakeAdapter, ev, onboard_farmer, services

TODAY = date(2026, 12, 19)


def deal(cid: str, unit: str, price: int, state: str | None, days_ago: int = 1) -> ReferencePrice:
    return ReferencePrice(commodity_id=cid, unit=unit, state=state, price_ngn=price, source="deal",
                          observed_on=TODAY - timedelta(days=days_ago))


def test_nbs_table_is_the_shipped_october_2024_release() -> None:
    table, month, url = nbs_table()
    assert month == date(2024, 10, 1)
    assert url == "https://nigerianstat.gov.ng/resource/selected_food_oct_2024.xlsx"
    # national averages as published by NBS (Average of Oct-24), rounded to the naira
    assert table[("maize", "national")].price_kg == 1080
    assert table[("rice_paddy", "national")].price_kg == 1945
    assert table[("yam", "national")].price_kg == 1706
    assert {a for (c, a) in table if c == "maize"} == {"national"} | {f"zone:{z}" for z in set(ZONE_OF.values())}


def test_every_state_has_a_zone() -> None:
    from oja.language.places import all_states

    assert set(all_states()) == set(ZONE_OF)


@pytest.mark.asyncio
async def test_nbs_never_enters_the_negotiation_reference_table(session: Any) -> None:
    await market_rates(session, "Kaduna", TODAY)
    n = (await session.execute(select(func.count()).select_from(ReferencePrice)
                               .where(ReferencePrice.source != "deal"))).scalar_one()
    assert n == 0


@pytest.mark.asyncio
async def test_deals_prefer_the_members_state_and_skip_old_ones(session: Any) -> None:
    session.add_all([
        deal("maize", "bag_100kg", 34_000, "Kaduna"), deal("maize", "bag_100kg", 35_000, "Kaduna"),
        deal("maize", "bag_100kg", 30_000, "Oyo"),
        deal("maize", "bag_100kg", 99_000, "Kaduna", days_ago=90),  # outside the 60-day window
        deal("sorghum", "bag_100kg", 40_000, "Kano"),  # no NBS row: still listed from deals
    ])
    await session.flush()
    r = await market_rates(session, "Kaduna", TODAY)
    maize = next(x for x in r.rows if x.commodity_id == "maize")
    assert maize.deal is not None and maize.deal.state == "Kaduna"
    assert (maize.deal.median_ngn, maize.deal.count) == (34_500, 2)
    assert maize.deal.per_kg == 345
    assert maize.nbs is not None and maize.nbs.area == "zone:north_west"
    sorghum = next(x for x in r.rows if x.commodity_id == "sorghum")
    assert sorghum.deal is not None and sorghum.deal.state is None and sorghum.nbs is None


@pytest.mark.asyncio
async def test_unknown_state_falls_back_to_national_nbs(session: Any) -> None:
    r = await market_rates(session, None, TODAY)
    assert all(x.nbs and x.nbs.area == "national" for x in r.rows)
    assert all(x.deal is None for x in r.rows)


@pytest.mark.asyncio
@pytest.mark.parametrize("lang", LANGS)
async def test_text_and_chart_in_every_language(session: Any, lang: str) -> None:
    session.add(deal("maize", "bag_100kg", 34_500, "Kaduna"))
    await session.flush()
    r = await market_rates(session, "Kaduna", TODAY)
    text = prices_text(r, lang, "Kaduna")
    assert "₦34,500" in text and "₦880" in text and "10/2024" in text
    png = prices_chart(r, lang, None)
    assert png is not None and png[:8] == b"\x89PNG\r\n\x1a\n"


def test_english_wording_marks_nbs_as_old_and_rice_as_milled() -> None:
    table, month, url = nbs_table()
    from oja.market.rates import MarketRates, Rate

    r = MarketRates([Rate("rice_paddy", None, table[("rice_paddy", "national")])], month, url)
    text = prices_text(r, "en", None)
    assert "No Ọjà deals in the last 60 days yet" in text
    assert "These are old: a guide only, not today's price" in text
    assert "Rice (milled): about ₦1,945 a kg" in text


@pytest.mark.asyncio
async def test_prices_command_sends_text_and_chart(session: Any, tmp_path: Path) -> None:
    adapter = FakeAdapter()
    svc = services(tmp_path, adapter=adapter)
    await onboard_farmer(session, svc, lang="en")
    adapter.sent.clear()
    await dispatch(session, svc, ev("command", command="prices"))
    text = adapter.sent[-1][1]
    assert "Shop prices per kg (NBS, 10/2024)" in text
    assert adapter.docs and adapter.docs[-1][1] == "chart.png"  # FakeAdapter has no send_photo
    assert adapter.docs[-1][2][:4] == b"\x89PNG"


@pytest.mark.asyncio
async def test_help_lists_prices(session: Any, tmp_path: Path) -> None:
    adapter = FakeAdapter()
    svc = services(tmp_path, adapter=adapter)
    await onboard_farmer(session, svc, lang="en")
    await dispatch(session, svc, ev("command", command="help"))
    assert "/prices – market prices" in adapter.sent[-1][1]
