from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.quote import QuoteStatus
from app.schemas.quote import QuoteCreate, QuoteLineIn, QuoteUpdate
from app.schemas.service_catalog import ServiceCatalogCreate, ServiceCatalogUpdate
from app.services import client_service, quote_service, service_catalog_service, vehicle_service
from app.utils.money import cents_to_euros, euros_to_cents
from app.utils.plates import format_plate

STATUS_LABELS = {
    "draft": "Borrador",
    "issued": "Emitido",
    "accepted": "Aceptado",
    "rejected": "Rechazado",
    "invoiced": "Facturado",
}

def _euros_input(cents: int) -> str:
    whole = abs(cents) // 100
    frac = abs(cents) % 100
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole},{frac:02d}"


templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))
templates.env.filters["euros"] = cents_to_euros
templates.env.filters["euros_input"] = _euros_input
templates.env.filters["plate"] = format_plate
router = APIRouter()


def _parse_lines(form) -> list[QuoteLineIn]:
    concepts = form.getlist("line_concept")
    qtys = form.getlist("line_quantity")
    prices = form.getlist("line_unit_price_euros")
    legacy_prices = form.getlist("line_unit_price_cents")
    catalog_ids = form.getlist("line_catalog_id")
    lines = []
    for i, concept in enumerate(concepts):
        concept = concept.strip()
        if not concept:
            continue
        qty = int(qtys[i] or "1") if i < len(qtys) else 1
        raw_price = (
            prices[i] if i < len(prices) else (legacy_prices[i] if i < len(legacy_prices) else "0")
        )
        price = euros_to_cents(raw_price)
        catalog_raw = catalog_ids[i] if i < len(catalog_ids) else ""
        catalog_id = int(catalog_raw) if catalog_raw else None
        lines.append(
            QuoteLineIn(
                concept=concept,
                quantity=max(1, qty),
                unit_price_cents=max(0, price),
                catalog_id=catalog_id,
            )
        )
    return lines


def _quote_ctx(quote):
    return {
        "quote": quote,
        "expired": quote_service.quote_is_expired(quote),
        "status_label": STATUS_LABELS.get(quote.status, quote.status),
    }


@router.get("/presupuestos", response_class=HTMLResponse)
def presupuestos_page(request: Request, db: Session = Depends(get_db)):
    quotes = quote_service.list_quotes(db)
    return templates.TemplateResponse(request, "presupuestos/index.html", {
        "active_nav": "presupuestos",
        "quotes": [_quote_ctx(q) for q in quotes],
        "msg": request.query_params.get("msg"),
    })


@router.get("/presupuestos/catalogo", response_class=HTMLResponse)
def catalogo_page(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(request, "presupuestos/catalogo.html", {
        "active_nav": "presupuestos",
        "services": service_catalog_service.list_services(db),
        "msg": request.query_params.get("msg"),
        "error": request.query_params.get("error"),
    })


@router.post("/presupuestos/catalogo/nuevo")
async def catalogo_nuevo(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    try:
        data = ServiceCatalogCreate(
            name=str(form.get("name") or ""),
            default_price_cents=euros_to_cents(str(form.get("default_price_euros") or "0")),
            active=True,
        )
        service_catalog_service.create_service(db, data)
        return RedirectResponse("/presupuestos/catalogo?msg=Servicio+guardado", status_code=303)
    except Exception as exc:
        return RedirectResponse(f"/presupuestos/catalogo?error={exc}", status_code=303)


@router.post("/presupuestos/catalogo/{service_id}/toggle")
def catalogo_toggle(service_id: int, db: Session = Depends(get_db)):
    item = service_catalog_service.get_service(db, service_id)
    if item is None:
        return RedirectResponse(
            "/presupuestos/catalogo?error=Servicio+no+encontrado", status_code=303
        )
    service_catalog_service.update_service(
        db,
        service_id,
        ServiceCatalogUpdate(
            name=item.name,
            default_price_cents=item.default_price_cents,
            active=not item.active,
        ),
    )
    return RedirectResponse("/presupuestos/catalogo?msg=Servicio+actualizado", status_code=303)


@router.get("/presupuestos/nuevo", response_class=HTMLResponse)
def nuevo_presupuesto_page(request: Request, db: Session = Depends(get_db)):
    form_data = None
    client_id = request.query_params.get("client_id")
    vehicle_id = request.query_params.get("vehicle_id")
    if client_id or vehicle_id:
        form_data = {"client_id": client_id or "", "vehicle_id": vehicle_id or ""}
    return templates.TemplateResponse(request, "presupuestos/form.html", {
        "active_nav": "presupuestos",
        "quote": None,
        "clients": client_service.list_clients(db),
        "vehicles": vehicle_service.list_vehicles(db),
        "catalog_services": service_catalog_service.list_services(db, active_only=True),
        "today": date.today().isoformat(),
        "error": None,
        "form_data": form_data,
    })


@router.post("/presupuestos/nuevo")
async def crear_presupuesto(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    form_data = {
        "client_id": form.get("client_id"),
        "vehicle_id": form.get("vehicle_id"),
        "with_vat": form.get("with_vat") == "on",
        "vat_rate": form.get("vat_rate") or "21",
        "notes": form.get("notes") or "",
        "valid_until": form.get("valid_until") or "",
        "line_concept": form.getlist("line_concept"),
        "line_quantity": form.getlist("line_quantity"),
        "line_unit_price_euros": form.getlist("line_unit_price_euros"),
    }
    try:
        data = QuoteCreate(
            client_id=int(form["client_id"]),
            vehicle_id=int(form["vehicle_id"]),
            with_vat=form.get("with_vat") == "on",
            vat_rate=int(form.get("vat_rate") or "21"),
            notes=str(form.get("notes") or ""),
            valid_until=(
                date.fromisoformat(str(form["valid_until"])) if form.get("valid_until") else None
            ),
            lines=_parse_lines(form),
        )
        quote = quote_service.create_quote(db, data)
        return RedirectResponse(
            f"/presupuestos/{quote.id}?msg=Presupuesto+guardado", status_code=303
        )
    except Exception as exc:
        return templates.TemplateResponse(
            request,
            "presupuestos/form.html",
            {
                "active_nav": "presupuestos",
                "quote": None,
                "clients": client_service.list_clients(db),
                "vehicles": vehicle_service.list_vehicles(db),
                "catalog_services": service_catalog_service.list_services(db, active_only=True),
                "today": date.today().isoformat(),
                "error": str(exc),
                "form_data": form_data,
            },
            status_code=400,
        )


@router.get("/presupuestos/{quote_id}", response_class=HTMLResponse)
def detalle_presupuesto(request: Request, quote_id: int, db: Session = Depends(get_db)):
    quote = quote_service.get_quote(db, quote_id)
    if quote is None:
        return RedirectResponse("/presupuestos", status_code=303)
    return templates.TemplateResponse(request, "presupuestos/detail.html", {
        "active_nav": "presupuestos",
        "q": quote,
        "expired": quote_service.quote_is_expired(quote),
        "status_label": STATUS_LABELS.get(quote.status, quote.status),
        "statuses": QuoteStatus,
        "error": request.query_params.get("error"),
        "msg": request.query_params.get("msg"),
    })


@router.get("/presupuestos/{quote_id}/editar", response_class=HTMLResponse)
def editar_presupuesto_page(request: Request, quote_id: int, db: Session = Depends(get_db)):
    quote = quote_service.get_quote(db, quote_id)
    if quote is None:
        return RedirectResponse("/presupuestos", status_code=303)
    return templates.TemplateResponse(request, "presupuestos/form.html", {
        "active_nav": "presupuestos",
        "quote": quote,
        "clients": client_service.list_clients(db),
        "vehicles": vehicle_service.list_vehicles(db),
        "catalog_services": service_catalog_service.list_services(db, active_only=True),
        "today": date.today().isoformat(),
        "error": request.query_params.get("error"),
        "form_data": None,
    })


@router.post("/presupuestos/{quote_id}/editar")
async def editar_presupuesto(request: Request, quote_id: int, db: Session = Depends(get_db)):
    form = await request.form()
    form_data = {
        "client_id": form.get("client_id"),
        "vehicle_id": form.get("vehicle_id"),
        "with_vat": form.get("with_vat") == "on",
        "vat_rate": form.get("vat_rate") or "21",
        "notes": form.get("notes") or "",
        "valid_until": form.get("valid_until") or "",
        "line_concept": form.getlist("line_concept"),
        "line_quantity": form.getlist("line_quantity"),
        "line_unit_price_euros": form.getlist("line_unit_price_euros"),
    }
    try:
        data = QuoteUpdate(
            client_id=int(form["client_id"]),
            vehicle_id=int(form["vehicle_id"]),
            with_vat=form.get("with_vat") == "on",
            vat_rate=int(form.get("vat_rate") or "21"),
            notes=str(form.get("notes") or ""),
            valid_until=(
                date.fromisoformat(str(form["valid_until"])) if form.get("valid_until") else None
            ),
            lines=_parse_lines(form),
        )
        quote_service.update_quote(db, quote_id, data)
        return RedirectResponse(
            f"/presupuestos/{quote_id}?msg=Presupuesto+guardado", status_code=303
        )
    except Exception as exc:
        quote = quote_service.get_quote(db, quote_id)
        return templates.TemplateResponse(
            request,
            "presupuestos/form.html",
            {
                "active_nav": "presupuestos",
                "quote": quote,
                "clients": client_service.list_clients(db),
                "vehicles": vehicle_service.list_vehicles(db),
                "catalog_services": service_catalog_service.list_services(db, active_only=True),
                "today": date.today().isoformat(),
                "error": str(exc),
                "form_data": form_data,
            },
            status_code=400,
        )


@router.post("/presupuestos/{quote_id}/emitir")
def emitir_presupuesto(quote_id: int, db: Session = Depends(get_db)):
    try:
        quote_service.issue_quote(db, quote_id)
    except Exception as exc:
        return RedirectResponse(f"/presupuestos/{quote_id}?error={exc}", status_code=303)
    return RedirectResponse(f"/presupuestos/{quote_id}?msg=Presupuesto+emitido", status_code=303)


@router.post("/presupuestos/{quote_id}/estado/{status}")
def estado_presupuesto(quote_id: int, status: str, db: Session = Depends(get_db)):
    try:
        quote_service.set_quote_status(db, quote_id, QuoteStatus(status))
    except Exception as exc:
        return RedirectResponse(f"/presupuestos/{quote_id}?error={exc}", status_code=303)
    msg = "Estado+actualizado"
    if status == QuoteStatus.ACCEPTED.value:
        msg = "Presupuesto+aceptado"
    elif status == QuoteStatus.REJECTED.value:
        msg = "Presupuesto+rechazado"
    return RedirectResponse(f"/presupuestos/{quote_id}?msg={msg}", status_code=303)


@router.post("/presupuestos/{quote_id}/convertir-factura")
def convertir_factura(request: Request, quote_id: int, db: Session = Depends(get_db)):
    quote = quote_service.get_quote(db, quote_id)
    if quote is None:
        return RedirectResponse("/presupuestos", status_code=303)
    try:
        data = quote_service.build_invoice_draft_data(quote)
    except Exception as exc:
        return RedirectResponse(f"/presupuestos/{quote_id}?error={exc}", status_code=303)
    return templates.TemplateResponse(request, "presupuestos/convert.html", {
        "active_nav": "presupuestos", "q": quote, "draft": data,
    })


@router.post("/presupuestos/{quote_id}/pdf")
async def presupuesto_generar_pdf(quote_id: int, db: Session = Depends(get_db)):
    try:
        await quote_service.generate_quote_pdf_file(db, quote_id)
    except quote_service.QuoteValidationError as exc:
        return RedirectResponse(f"/presupuestos/{quote_id}?error={exc}", status_code=303)
    return RedirectResponse(f"/presupuestos/{quote_id}?msg=PDF+generado", status_code=303)


@router.get("/presupuestos/{quote_id}/pdf")
def presupuesto_descargar_pdf(quote_id: int, db: Session = Depends(get_db)):
    quote = quote_service.get_quote(db, quote_id)
    if quote is None or not quote.pdf_path:
        return RedirectResponse(f"/presupuestos/{quote_id}", status_code=303)
    path = Path(quote.pdf_path)
    if not path.is_file():
        return RedirectResponse(
            f"/presupuestos/{quote_id}?error=PDF+no+encontrado", status_code=303
        )
    return FileResponse(
        path,
        filename=path.name,
        media_type="application/pdf",
        content_disposition_type="attachment",
    )


@router.post("/presupuestos/{quote_id}/pdf/abrir")
def presupuesto_abrir_pdf(quote_id: int, db: Session = Depends(get_db)):
    import os

    quote = quote_service.get_quote(db, quote_id)
    if quote and quote.pdf_path and Path(quote.pdf_path).is_file():
        os.startfile(quote.pdf_path)  # type: ignore[attr-defined]
    return RedirectResponse(f"/presupuestos/{quote_id}", status_code=303)
