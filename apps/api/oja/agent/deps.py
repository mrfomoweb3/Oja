"""Dependencies shared by the intake and negotiation flows."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

if TYPE_CHECKING:
    from ..db.models import Listing
    from ..language.render import Renderer
    from ..outbox import Outbox
    from ..storage import Storage

OnListingActive = Callable[[AsyncSession, "Listing", "Outbox"], Awaitable[None]]


def _utcnow() -> datetime:
    return datetime.now(UTC)


@dataclass
class AgentDeps:
    renderer: Renderer | None = None
    on_listing_active: OnListingActive | None = None
    now: Callable[[], datetime] = field(default=_utcnow)
    storage: Storage | None = None  # deal sheets
