from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.routers.api.v1.health import router as health_router


def create_app() -> FastAPI:
    settings = get_settings()
    settings.ensure_data_dirs()

    app = FastAPI(title=settings.app_name)
    static_dir = Path(__file__).resolve().parent / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

    app.include_router(health_router, prefix="/api/v1", tags=["health"])
    return app


app = create_app()
