from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.services import settings_service

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))


@router.get("/ajustes", response_class=HTMLResponse)
def ajustes_page(request: Request):
    issuer = settings_service.get_issuer()
    return templates.TemplateResponse(request, "ajustes.html", {
        "active_nav": "ajustes",
        "issuer": issuer,
        "msg": request.query_params.get("msg"),
        "error": request.query_params.get("error"),
    })


@router.post("/ajustes")
async def ajustes_guardar(request: Request):
    form = await request.form()
    settings_service.save_issuer({
        "name": str(form.get("name") or ""),
        "tax_id": str(form.get("tax_id") or ""),
        "address": str(form.get("address") or ""),
        "phone": str(form.get("phone") or ""),
        "email": str(form.get("email") or ""),
    })
    return RedirectResponse("/ajustes?msg=Ajustes+guardados", status_code=303)
