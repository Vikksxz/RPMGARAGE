from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.invoice import InvoiceCreate, InvoiceLineIn, InvoiceUpdate
from app.services import client_service, invoice_service, service_catalog_service, vehicle_service
from app.utils.money import cents_to_euros, euros_to_cents
from app.utils.plates import format_plate

router = APIRouter()


def _euros_input(cents: int) -> str:
    whole = abs(cents) // 100
    frac = abs(cents) % 100
    sign = "-" if cents < 0 else ""
    return f"{sign}{whole},{frac:02d}"


templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))
templates.env.filters["euros"] = cents_to_euros
templates.env.filters["euros_input"] = _euros_input
templates.env.filters["plate"] = format_plate

def _parse_lines(form) -> list[InvoiceLineIn]:
    concepts = form.getlist("line_concept")
    qtys = form.getlist("line_quantity")
    prices = form.getlist("line_unit_price_euros")
    lines: list[InvoiceLineIn] = []
    for concept, qty, price in zip(concepts, qtys, prices, strict=False):
        if not str(concept).strip():
            continue
        lines.append(
            InvoiceLineIn(
                concept=str(concept),
                quantity=int(qty or 1),
                unit_price_cents=euros_to_cents(str(price or "0")),
            )
        )
    return lines


def _form_data(form) -> dict:
    return {
        "client_id": form.get("client_id"),
        "vehicle_id": form.get("vehicle_id"),
        "with_vat": form.get("with_vat") == "on",
        "vat_rate": form.get("vat_rate") or "21",
        "vat_exempt_reason": form.get("vat_exempt_reason") or "",
        "notes": form.get("notes") or "",
        "line_concept": form.getlist("line_concept"),
        "line_quantity": form.getlist("line_quantity"),
        "line_unit_price_euros": form.getlist("line_unit_price_euros"),
    }


@router.get("/facturas", response_class=HTMLResponse)
def facturas_page(request: Request, db: Session = Depends(get_db)):
    return templates.TemplateResponse(request, "facturas/index.html", {
        "active_nav": "facturas",
        "invoices": invoice_service.list_invoices(db),
        "msg": request.query_params.get("msg"),
        "error": request.query_params.get("error"),
    })


@router.get("/facturas/nueva", response_class=HTMLResponse)
def nueva_factura_page(request: Request, db: Session = Depends(get_db)):
    form_data = None
    client_id = request.query_params.get("client_id")
    vehicle_id = request.query_params.get("vehicle_id")
    if client_id or vehicle_id:
        form_data = {"client_id": client_id or "", "vehicle_id": vehicle_id or ""}
    return templates.TemplateResponse(request, "facturas/form.html", {
        "active_nav": "facturas",
        "invoice": None,
        "clients": client_service.list_clients(db),
        "vehicles": vehicle_service.list_vehicles(db),
        "catalog_services": service_catalog_service.list_services(db, active_only=True),
        "error": None,
        "form_data": form_data,
    })


@router.post("/facturas/nueva")
async def nueva_factura(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    fd = _form_data(form)
    try:
        data = InvoiceCreate(
            client_id=int(form["client_id"]),
            vehicle_id=int(form["vehicle_id"]),
            with_vat=form.get("with_vat") == "on",
            vat_rate=int(form.get("vat_rate") or "21"),
            vat_exempt_reason=str(form.get("vat_exempt_reason") or ""),
            notes=str(form.get("notes") or ""),
            lines=_parse_lines(form),
        )
        invoice = invoice_service.create_invoice(db, data)
        return RedirectResponse(f"/facturas/{invoice.id}?msg=Factura+guardada", status_code=303)
    except Exception as exc:
        return templates.TemplateResponse(request, "facturas/form.html", {
            "active_nav": "facturas", "invoice": None,
            "clients": client_service.list_clients(db),
            "vehicles": vehicle_service.list_vehicles(db),
            "catalog_services": service_catalog_service.list_services(db, active_only=True),
            "error": str(exc), "form_data": fd,
        }, status_code=400)


@router.get("/facturas/{invoice_id}", response_class=HTMLResponse)
def factura_detalle_page(request: Request, invoice_id: int, db: Session = Depends(get_db)):
    invoice = invoice_service.get_invoice(db, invoice_id)
    if invoice is None:
        return RedirectResponse("/facturas", status_code=303)
    return templates.TemplateResponse(request, "facturas/detail.html", {
        "active_nav": "facturas", "inv": invoice,
        "msg": request.query_params.get("msg"),
        "error": request.query_params.get("error"),
    })


@router.get("/facturas/{invoice_id}/editar", response_class=HTMLResponse)
def editar_factura_page(request: Request, invoice_id: int, db: Session = Depends(get_db)):
    invoice = invoice_service.get_invoice(db, invoice_id)
    if invoice is None:
        return RedirectResponse("/facturas", status_code=303)
    if invoice.status != "draft":
        return RedirectResponse(
            f"/facturas/{invoice_id}?error=Factura+emitida+no+editable", status_code=303
        )
    return templates.TemplateResponse(request, "facturas/form.html", {
        "active_nav": "facturas", "invoice": invoice,
        "clients": client_service.list_clients(db),
        "vehicles": vehicle_service.list_vehicles(db),
        "catalog_services": service_catalog_service.list_services(db, active_only=True),
        "error": request.query_params.get("error"), "form_data": None,
    })


@router.post("/facturas/{invoice_id}/editar")
async def editar_factura(request: Request, invoice_id: int, db: Session = Depends(get_db)):
    form = await request.form()
    fd = _form_data(form)
    try:
        data = InvoiceUpdate(
            client_id=int(form["client_id"]),
            vehicle_id=int(form["vehicle_id"]),
            with_vat=form.get("with_vat") == "on",
            vat_rate=int(form.get("vat_rate") or "21"),
            vat_exempt_reason=str(form.get("vat_exempt_reason") or ""),
            notes=str(form.get("notes") or ""),
            lines=_parse_lines(form),
        )
        invoice_service.update_invoice(db, invoice_id, data)
        return RedirectResponse(f"/facturas/{invoice_id}?msg=Factura+guardada", status_code=303)
    except Exception as exc:
        invoice = invoice_service.get_invoice(db, invoice_id)
        return templates.TemplateResponse(request, "facturas/form.html", {
            "active_nav": "facturas", "invoice": invoice,
            "clients": client_service.list_clients(db),
            "vehicles": vehicle_service.list_vehicles(db),
            "catalog_services": service_catalog_service.list_services(db, active_only=True),
            "error": str(exc), "form_data": fd,
        }, status_code=400)


@router.post("/facturas/{invoice_id}/emitir")
async def emitir_factura(invoice_id: int, db: Session = Depends(get_db)):
    try:
        await invoice_service.issue_invoice(db, invoice_id)
        return RedirectResponse(f"/facturas/{invoice_id}?msg=Factura+emitida", status_code=303)
    except Exception as exc:
        return RedirectResponse(f"/facturas/{invoice_id}?error={exc}", status_code=303)


@router.post("/facturas/{invoice_id}/rectificar")
def rectificar_factura(invoice_id: int, db: Session = Depends(get_db)):
    try:
        inv = invoice_service.create_rectifying_invoice(db, invoice_id)
        return RedirectResponse(
            f"/facturas/{inv.id}?msg=Borrador+de+rectificativa+creado", status_code=303
        )
    except Exception as exc:
        return RedirectResponse(f"/facturas/{invoice_id}?error={exc}", status_code=303)


@router.post("/facturas/{invoice_id}/pdf")
async def factura_generar_pdf(invoice_id: int, db: Session = Depends(get_db)):
    try:
        await invoice_service.generate_invoice_pdf_file(db, invoice_id)
    except invoice_service.InvoiceValidationError as exc:
        return RedirectResponse(f"/facturas/{invoice_id}?error={exc}", status_code=303)
    return RedirectResponse(f"/facturas/{invoice_id}?msg=PDF+generado", status_code=303)


@router.get("/facturas/{invoice_id}/pdf")
def factura_descargar_pdf(invoice_id: int, db: Session = Depends(get_db)):
    invoice = invoice_service.get_invoice(db, invoice_id)
    if invoice is None or not invoice.pdf_path:
        raise HTTPException(status_code=404, detail="PDF not found")
    path = Path(invoice.pdf_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="PDF not found")
    return FileResponse(path, media_type="application/pdf", filename=path.name)
