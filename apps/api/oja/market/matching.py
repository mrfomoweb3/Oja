"""Buyer matching (spec §9.1): buyers who trade this commodity in this state, have not
opted out of it, are not blocked, consented; most reliable first; capped by policy."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import BuyerProfile, Listing, User


async def match_buyers(session: AsyncSession, listing: Listing, limit: int) -> list[tuple[User, BuyerProfile]]:
    if not listing.commodity_id:
        return []
    q = (
        select(User, BuyerProfile)
        .join(BuyerProfile, BuyerProfile.user_id == User.id)
        .where(
            User.role == "buyer",
            User.blocked.is_(False),
            User.consent_at.is_not(None),
            User.id != listing.owner_id,
            BuyerProfile.commodities.contains([listing.commodity_id]),
            ~BuyerProfile.opted_out.contains([listing.commodity_id]),
        )
        .order_by(BuyerProfile.reliability_score.desc(), User.created_at)
        .limit(limit)
    )
    if listing.state:
        q = q.where(or_(BuyerProfile.states_served.contains([listing.state]),
                        BuyerProfile.states_served == []))  # no states given = serves everywhere
    return [(u, p) for u, p in (await session.execute(q)).all()]
