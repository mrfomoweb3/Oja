"""Buyer matching (spec §9.1): buyers who trade this commodity in this state, have not
opted out of it, are not blocked, consented; most reliable first; capped by policy."""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import BuyerProfile, Listing, User, VendorProfile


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


# --- shopper mode: vendors (spec §3.4) -----------------------------------------------------------

_ITEM_STOP = {"a", "an", "the", "of", "for", "and", "or", "with", "new", "used", "fairly", "good", "one", "some",
              "i", "want", "need", "buy", "to", "in", "my", "me", "any", "pair", "set", "size"}


def _words(text: str | None) -> set[str]:
    import re

    from .risk import fold

    out = set()
    for w in re.findall(r"[a-z]+", fold(text or "")):
        if len(w) < 3 or w in _ITEM_STOP:
            continue
        out.add(w)
        if w.endswith("es") and len(w) > 4:
            out.add(w[:-2])
        if w.endswith("s") and len(w) > 3:
            out.add(w[:-1])
    return out


def category_match(item: str | None, categories: list[str]) -> bool:
    """A vendor matches when a word of one of their categories is a word of the item, or (4+
    letters) sits inside one: "phones" ~ "android phone", "phones" ~ "iPhone 12". No guessing beyond that."""
    item_words = _words(item)
    for c in categories:
        for cw in _words(c):
            if any(cw == iw or (len(cw) >= 4 and cw in iw) for iw in item_words):
                return True
    return False


async def match_vendors(session: AsyncSession, listing: Listing, limit: int) -> list[tuple[User, VendorProfile]]:
    """Vendors selling this kind of item in the shopper's state (or with no state given)."""
    q = (
        select(User, VendorProfile)
        .join(VendorProfile, VendorProfile.user_id == User.id)
        .where(User.role == "vendor", User.blocked.is_(False), User.consent_at.is_not(None),
               User.id != listing.owner_id)
        .order_by(VendorProfile.years_active.desc().nulls_last(), User.created_at)
    )
    if listing.state:
        q = q.where(or_(User.state == listing.state, User.state.is_(None)))
    rows = [(u, p) for u, p in (await session.execute(q)).all() if category_match(listing.item_description, p.categories)]
    return rows[:limit]
