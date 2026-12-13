"""Routes understood messages and button presses to the right flow by role."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from ..channels.base import Reply
from ..db.models import Message, User
from ..language.i18n import t
from ..language.pipeline import InboundResult
from ..outbox import Outbox
from . import intake, negotiation
from .deps import AgentDeps


def deps_with_market(deps: AgentDeps) -> AgentDeps:
    """Wire start_market as the intake's on_listing_active hook."""
    deps.on_listing_active = lambda session, listing, outbox: negotiation.start_market(session, listing, deps, outbox)
    return deps


async def on_understood(session: AsyncSession, user: User, msg: Message, result: InboundResult,
                        outbox: Outbox, deps: AgentDeps) -> list[Reply]:
    if user.role in ("farmer", "shopper"):  # listing owners: sellers, and shoppers buying (mode "buy")
        handled = await negotiation.on_owner_message(session, user, result.intent, deps, outbox)
        if handled is not None:
            return handled
        return await intake.on_understood(session, user, msg, result, deps, outbox)
    if user.role in ("buyer", "vendor"):  # counterparties
        return await negotiation.on_buyer_message(session, user, msg, result, deps, outbox)
    return [Reply(t("received", user.preferred_language))]


async def on_button(session: AsyncSession, user: User, data: str, outbox: Outbox,
                    deps: AgentDeps) -> list[Reply] | None:
    out = await intake.on_button(session, user, data, deps, outbox)
    if out is not None:
        return out
    return await negotiation.on_button(session, user, data, deps, outbox)
