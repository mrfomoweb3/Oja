"""Public board API (spec §12): snapshot, live stream (SSE), farmer's voice note, Deal Sheet."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..board import EVENT_TYPE, snapshot
from ..db.models import AgentEvent, Deal, Listing, Message
from ..db.session import session_scope
from ..storage import Storage
from .deps import board_listing, get_session, get_storage

router = APIRouter(prefix="/api/listings")
POLL_S = 0.5  # spec §21: board updates within 1 s
HEARTBEAT_S = 15.0
SessionFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]


def session_factory() -> SessionFactory:
    return session_scope


@router.get("/{listing_id}")
async def get_board(listing: Listing = Depends(board_listing),
                    session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    return await snapshot(session, listing)


def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


async def board_events(listing_id: Any, sessions: SessionFactory, is_disconnected: Callable[[], Any],
                       max_events: int | None = None) -> AsyncIterator[str]:
    """Snapshot first, then a typed event whenever new agent events land for this listing.
    Polls Postgres (works across the web and worker processes without extra infrastructure)."""
    last_id = -1
    sent = 0
    idle = 0.0
    while True:
        async with sessions() as s:
            cur = (await s.execute(select(func.coalesce(func.max(AgentEvent.id), 0))
                                   .where(AgentEvent.listing_id == listing_id))).scalar_one()
            if cur != last_id:
                listing = await s.get(Listing, listing_id)
                if listing is None:
                    return
                nodes = list((await s.execute(select(AgentEvent.node).where(
                    AgentEvent.listing_id == listing_id, AgentEvent.id > last_id)
                    .order_by(AgentEvent.id))).scalars()) if last_id >= 0 else []
                kind = "snapshot" if last_id < 0 else _kind(nodes)
                board = await snapshot(s, listing)
                yield _sse(kind, board)
                last_id, idle, sent = cur, 0.0, sent + 1
                if max_events is not None and sent >= max_events:
                    return
        if await is_disconnected():
            return
        await asyncio.sleep(POLL_S)
        idle += POLL_S
        if idle >= HEARTBEAT_S:
            yield ": keep-alive\n\n"
            idle = 0.0


def _kind(nodes: list[str]) -> str:
    for preferred in ("deal_closed", "released", "status", "offer", "thread_opened"):
        if any(EVENT_TYPE.get(n) == preferred for n in nodes):
            return preferred
    return "message"


@router.get("/{listing_id}/stream")
async def stream(request: Request, listing: Listing = Depends(board_listing),
                 sessions: SessionFactory = Depends(session_factory)) -> StreamingResponse:
    return StreamingResponse(
        board_events(listing.id, sessions, request.is_disconnected),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/{listing_id}/source-audio")
async def source_audio(listing: Listing = Depends(board_listing), session: AsyncSession = Depends(get_session),
                       storage: Storage = Depends(get_storage)) -> Response:
    msg = await session.get(Message, listing.source_message_id) if listing.source_message_id else None
    if msg is None or not msg.audio_path:
        raise HTTPException(404)
    return Response(await storage.get(msg.audio_path), media_type="audio/ogg",
                    headers={"Cache-Control": "private, max-age=300"})


@router.get("/{listing_id}/deal-sheet.png")
async def deal_sheet(listing: Listing = Depends(board_listing), session: AsyncSession = Depends(get_session),
                     storage: Storage = Depends(get_storage)) -> Response:
    """The board's copy only: the parties' own copies carry phone numbers and are never served here."""
    deal = (await session.execute(select(Deal).where(Deal.listing_id == listing.id))).scalar_one_or_none()
    if deal is None or not deal.deal_sheet_path:
        raise HTTPException(404)
    try:
        data = await storage.get(f"{deal.deal_sheet_path}/public.png")
    except (FileNotFoundError, ValueError):
        raise HTTPException(404) from None
    return Response(data, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})
