"""FastAPI app factory (spec §12)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.admin import router as admin
from .api.listings import router as listings
from .api.webhooks import router as webhooks
from .config import settings


def create_app() -> FastAPI:
    app = FastAPI(title="Ojà API", version="0.1.0")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.add_middleware(CORSMiddleware, allow_origins=[o for o in settings().web_origin.split(",") if o],
                       allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])
    app.include_router(webhooks)
    app.include_router(listings)
    app.include_router(admin)
    return app


app = create_app()
