from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from re_agent.api.routes.chat import router as chat_router
from re_agent.api.routes.health import router as health_router
from re_agent.api.routes.llm import router as llm_router
from re_agent.api.routes.research import router as research_router


def create_app() -> FastAPI:
    app = FastAPI(title="Investment Research Agent", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:8000",
            "http://localhost:8000",
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:3000",
            "http://localhost:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(chat_router)
    app.include_router(health_router)
    app.include_router(llm_router)
    app.include_router(research_router)
    return app


app = create_app()
