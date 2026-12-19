"""Market rates for /prices (spec §11): real Ọjà deal prices first, then NBS shop prices as dated context.

Two sources, never mixed into one number:
- Ọjà deals: every closed deal writes a `reference_prices` row with source="deal". These are real
  farm-gate prices; we show the median per unit over the last `DEAL_DAYS` days, the member's state
  first when it has deals, otherwise all states.
- NBS "Selected Food Prices Watch": average shop (retail) prices per kg, read from the CSV shipped in
  market/data/. Always labelled with its month and as old. They are NOT in the reference_prices table,
  so the negotiator can never use them as an anchor.
"""

from __future__ import annotations

import csv
import statistics
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import ReferencePrice
from ..language.lexicon import unit_kg

DATA = Path(__file__).parent / "data"
DEAL_DAYS = 60
ORDER = ["maize", "rice_paddy", "beans", "yam", "garri", "tomato", "onion"]

ZONE_OF = {
    **dict.fromkeys(["Benue", "Kogi", "Kwara", "Nasarawa", "Niger", "Plateau", "FCT"], "north_central"),
    **dict.fromkeys(["Adamawa", "Bauchi", "Borno", "Gombe", "Taraba", "Yobe"], "north_east"),
    **dict.fromkeys(["Jigawa", "Kaduna", "Kano", "Katsina", "Kebbi", "Sokoto", "Zamfara"], "north_west"),
    **dict.fromkeys(["Abia", "Anambra", "Ebonyi", "Enugu", "Imo"], "south_east"),
    **dict.fromkeys(["Akwa Ibom", "Bayelsa", "Cross River", "Delta", "Edo", "Rivers"], "south_south"),
    **dict.fromkeys(["Ekiti", "Lagos", "Ogun", "Ondo", "Osun", "Oyo"], "south_west"),
}


@dataclass(frozen=True)
class NbsPrice:
    price_kg: int
    area: str  # "national" or "zone:north_west"
    description: str
    observed_on: date


@dataclass(frozen=True)
class DealRate:
    unit: str
    median_ngn: int
    count: int
    last_on: date
    state: str | None  # None = all states

    @property
    def per_kg(self) -> int | None:
        kg = unit_kg(self.unit)
        return round(self.median_ngn / kg) if kg else None


@dataclass
class Rate:
    commodity_id: str
    deal: DealRate | None = None
    nbs: NbsPrice | None = None


@dataclass
class MarketRates:
    rows: list[Rate] = field(default_factory=list)
    nbs_month: date | None = None
    nbs_url: str | None = None
    zone: str | None = None


@lru_cache
def nbs_table() -> tuple[dict[tuple[str, str], NbsPrice], date | None, str | None]:
    """Latest shipped NBS CSV: {(commodity_id, area): price}, its month, its source URL."""
    files = sorted(DATA.glob("nbs_food_price_watch_*.csv"))
    if not files:
        return {}, None, None
    out: dict[tuple[str, str], NbsPrice] = {}
    month = url = None
    with files[-1].open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            on = date.fromisoformat(r["observed_on"])
            out[(r["commodity_id"], r["area"])] = NbsPrice(int(r["price_ngn"]), r["area"], r["description"], on)
            month, url = on, r["source_url"]
    return out, month, url


async def _deal_rates(session: AsyncSession, state: str | None, today: date) -> dict[str, DealRate]:
    rows = (await session.execute(
        select(ReferencePrice).where(ReferencePrice.source == "deal",
                                     ReferencePrice.observed_on >= today - timedelta(days=DEAL_DAYS))
    )).scalars().all()
    by: dict[tuple[str, str], list[ReferencePrice]] = {}
    for r in rows:
        by.setdefault((r.commodity_id, r.unit), []).append(r)
    best: dict[str, DealRate] = {}
    for (cid, unit), rs in by.items():
        local = [r for r in rs if state and r.state == state]
        use = local or rs
        rate = DealRate(unit, round(statistics.median(r.price_ngn for r in use)), len(use),
                        max(r.observed_on for r in use), state if local else None)
        cur = best.get(cid)  # the unit with the most deals wins; local beats national on a tie
        if cur is None or (rate.count, rate.state is not None) > (cur.count, cur.state is not None):
            best[cid] = rate
    return best


async def market_rates(session: AsyncSession, state: str | None, today: date | None = None) -> MarketRates:
    today = today or date.today()
    table, month, url = nbs_table()
    zone = ZONE_OF.get(state or "")
    deals = await _deal_rates(session, state, today)
    ids = [c for c in ORDER if c in deals or any(k[0] == c for k in table)]
    ids += sorted(c for c in deals if c not in ids)
    rows = [Rate(c, deals.get(c), table.get((c, f"zone:{zone}")) if zone else None) for c in ids]
    for r in rows:
        if r.nbs is None:
            r.nbs = table.get((r.commodity_id, "national"))
    return MarketRates(rows, month, url, zone)
