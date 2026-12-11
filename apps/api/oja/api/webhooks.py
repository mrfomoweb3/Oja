"""POST /webhooks/telegram/{secret} (spec §5.1, §12). Returns 200 fast; work runs in the background."""

from __future__ import annotations

import hmac

import structlog
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request

from ..channels.base import InboundEvent
from ..config import settings
from ..db.session import session_scope
from ..dispatch import describe, dispatch
from ..wiring import services

router = APIRouter()
log = structlog.get_logger()


async def handle_event(ev: InboundEvent) -> None:
    try:
        async with session_scope() as session:
            await dispatch(session, services(), ev)
    except Exception:
        log.exception("dispatch_failed", **describe(ev))


@router.post("/webhooks/telegram/{secret}")
async def telegram_webhook(secret: str, request: Request, background: BackgroundTasks) -> dict[str, bool]:
    expected = settings().telegram_webhook_secret_path
    if not expected or not hmac.compare_digest(secret, expected):
        raise HTTPException(status_code=404)
    for ev in await services().adapter.parse_webhook(request):
        background.add_task(handle_event, ev)
    return {"ok": True}
