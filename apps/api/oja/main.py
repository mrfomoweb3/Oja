"""FastAPI app factory (spec §12)."""

from __future__ import annotations

from fastapi import FastAPI

from .api.webhooks import router as webhooks


def create_app() -> FastAPI:
    app = FastAPI(title="Ojà API", version="0.1.0")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(webhooks)
    return app


app = create_app()
