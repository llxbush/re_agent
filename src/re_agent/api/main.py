from __future__ import annotations

from fastapi import FastAPI

from re_agent.api.routes.health import router as health_router


def create_app() -> FastAPI:
    app = FastAPI(title="Investment Research Agent", version="0.1.0")
    app.include_router(health_router)
    return app


app = create_app()
