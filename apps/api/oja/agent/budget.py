"""Per-listing LLM cost guard (spec §16): above MAX_COST_USD_PER_LISTING, messages for that
listing are rendered from the hand-written templates instead of the LLM. Templates pass the
same guards, so the market keeps running; it just stops spending."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..db.models import AgentEvent, Listing


async def spent_usd(session: AsyncSession, listing_id: Any) -> float:
    total = (await session.execute(select(func.coalesce(func.sum(AgentEvent.cost_usd), 0))
                                   .where(AgentEvent.listing_id == listing_id))).scalar_one()
    return float(total)


async def renderer_for(session: AsyncSession, listing: Listing | None, renderer: Any) -> Any:
    """The LLM renderer, or None (templates) once this listing is over budget."""
    if renderer is None or listing is None or listing.id is None:
        return renderer
    cap = settings().max_cost_usd_per_listing
    if cap <= 0:
        return renderer
    spent = await spent_usd(session, listing.id)
    if spent < cap:
        return renderer
    tripped = (await session.execute(select(AgentEvent.id).where(
        AgentEvent.listing_id == listing.id, AgentEvent.node == "cost_guard").limit(1))).first()
    if tripped is None:
        session.add(AgentEvent(listing_id=listing.id, node="cost_guard",
                               decision={"spent_usd": round(spent, 4), "cap_usd": cap, "now": "templates"}))
    return None
