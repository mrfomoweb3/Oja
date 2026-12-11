"""Request dependencies: DB session, storage, auth (share token or admin bearer)."""

from __future__ import annotations

import hmac
from collections.abc import AsyncIterator

from fastapi import Depends, Header, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..db.models import Listing
from ..db.session import session_scope
from ..storage import LocalStorage, Storage


async def get_session() -> AsyncIterator[AsyncSession]:
    async with session_scope() as s:
        yield s


def get_storage() -> Storage:
    return LocalStorage()


def is_admin(authorization: str | None) -> bool:
    token = settings().admin_api_token
    if not token or not authorization or not authorization.startswith("Bearer "):
        return False
    return hmac.compare_digest(authorization.removeprefix("Bearer ").strip(), token)


async def require_admin(authorization: str | None = Header(default=None)) -> None:
    if not settings().admin_api_token:
        raise HTTPException(503, "admin disabled: ADMIN_API_TOKEN not set")
    if not is_admin(authorization):
        raise HTTPException(401, "admin token required")


async def board_listing(listing_id: str, t: str | None = Query(default=None),
                        authorization: str | None = Header(default=None),
                        session: AsyncSession = Depends(get_session)) -> Listing:
    """A listing readable with its share token (?t=) or as admin. 404 either way otherwise,
    so a wrong token doesn't confirm that a listing exists."""
    try:
        listing = await session.get(Listing, listing_id)
    except Exception:  # noqa: BLE001 — malformed uuid
        listing = None
    if listing is None:
        raise HTTPException(404)
    ok = is_admin(authorization) or (
        t is not None and listing.share_token is not None and hmac.compare_digest(t, listing.share_token))
    if not ok:
        raise HTTPException(404)
    return listing
