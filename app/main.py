from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.db import init_db
from app.routers.api.v1.appointments import router as appointments_router
from app.routers.api.v1.clients import router as clients_router
from app.routers.api.v1.diagnostics import router as diagnostics_router
from app.routers.api.v1.health import router as health_router
from app.routers.api.v1.invoices import router as invoices_router
from app.routers.api.v1.quotes import router as quotes_router
from app.routers.api.v1.service_catalog import router as service_catalog_router
from app.routers.api.v1.vehicles import router as vehicles_router
from app.routers.pages.ajustes import router as ajustes_page_router
from app.routers.pages.citas import router as citas_page_router
from app.routers.pages.clientes import router as clientes_page_router
from app.routers.pages.diagnosticos import router as diagnosticos_page_router
from app.routers.pages.facturas import router as facturas_page_router
from app.routers.pages.presupuestos import router as presupuestos_page_router


def create_app() -> FastAPI:
    settings = get_settings()
    settings.ensure_data_dirs()
    init_db()
    try:
        from app.services.backup_service import maybe_run_auto_backup
        maybe_run_auto_backup()
    except Exception:
        pass

    app = FastAPI(title=settings.app_name)
    static_dir = Path(__file__).resolve().parent / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

    app.include_router(health_router, prefix="/api/v1", tags=["health"])
    app.include_router(clients_router, prefix="/api/v1", tags=["clients"])
    app.include_router(vehicles_router, prefix="/api/v1", tags=["vehicles"])
    app.include_router(appointments_router, prefix="/api/v1", tags=["appointments"])
    app.include_router(diagnostics_router, prefix="/api/v1", tags=["diagnostics"])
    app.include_router(quotes_router, prefix="/api/v1", tags=["quotes"])
    app.include_router(service_catalog_router, prefix="/api/v1", tags=["catalog"])
    app.include_router(invoices_router, prefix="/api/v1", tags=["invoices"])
    app.include_router(citas_page_router, tags=["pages"])
    app.include_router(clientes_page_router, tags=["pages"])
    app.include_router(diagnosticos_page_router, tags=["pages"])
    app.include_router(presupuestos_page_router, tags=["pages"])
    app.include_router(facturas_page_router, tags=["pages"])
    app.include_router(ajustes_page_router, tags=["pages"])
    return app


app = create_app()
