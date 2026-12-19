"""FastAPI app factory (spec §12)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .api.admin import router as admin
from .api.listings import router as listings
from .api.me import router as me
from .api.webhooks import router as webhooks
from .config import settings
from .db.session import session_scope
from .observability import init_sentry


def create_app() -> FastAPI:
    init_sentry("api")
    app = FastAPI(title="Ọjà API", version="0.1.0")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    async def ready() -> JSONResponse:
        """The process is up AND the database answers (deploy checks use this one)."""
        try:
            async with session_scope() as session:
                await session.execute(text("SELECT 1"))
        except Exception:  # noqa: BLE001 — any failure means "not ready"
            return JSONResponse({"status": "db_unavailable"}, status_code=503)
        return JSONResponse({"status": "ok"})

    app.add_middleware(CORSMiddleware, allow_origins=[o for o in settings().web_origin.split(",") if o],
                       allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"])
    app.include_router(webhooks)
    app.include_router(listings)
    app.include_router(admin)
    app.include_router(me)
    return app


app = create_app()
