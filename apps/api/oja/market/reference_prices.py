"""Reference prices (spec §11): latest price for commodity+unit, state first, then national."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import ReferencePrice


@dataclass(frozen=True)
class RefPrice:
    id: int
    price_ngn: int
    source: str
    observed_on: date
    state: str | None


async def get_reference_price(session: AsyncSession, commodity_id: str, unit: str, state: str | None) -> RefPrice | None:
    for st in ([state] if state else []) + [None]:
        q = select(ReferencePrice).where(ReferencePrice.commodity_id == commodity_id, ReferencePrice.unit == unit)
        q = q.where(ReferencePrice.state == st) if st else q.where(ReferencePrice.state.is_(None))
        row = (await session.execute(q.order_by(ReferencePrice.observed_on.desc()).limit(1))).scalar_one_or_none()
        if row:
            return RefPrice(row.id, row.price_ngn, row.source, row.observed_on, row.state)
    return None
