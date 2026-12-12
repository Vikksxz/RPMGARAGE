from __future__ import annotations

from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.client import ClientCreate, ClientUpdate
from app.schemas.vehicle import VehicleCreate, VehicleUpdate
from app.services import client_service, invoice_service, quote_service, vehicle_service
from app.utils.money import cents_to_euros
from app.utils.plates import format_plate

MADRID = ZoneInfo("Europe/Madrid")
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))
templates.env.filters["euros"] = cents_to_euros
router = APIRouter()


@router.get("/clientes", response_class=HTMLResponse)
def clientes_list(request: Request, q: str | None = None, db: Session = Depends(get_db)):
    clients = client_service.list_clients(db, q=q)
    return templates.TemplateResponse(
        request,
        "clientes/index.html",
        {
            "active_nav": "clientes",
            "clients": clients,
            "q": q or "",
            "msg": request.query_params.get("msg"),
        },
    )


@router.post("/clientes")
def clientes_create(
    full_name: str = Form(...),
    phone: str = Form(...),
    email: str = Form(""),
    notes: str = Form(""),
    db: Session = Depends(get_db),
):
    client_service.create_client(
        db,
        ClientCreate(
            full_name=full_name,
            phone=phone,
            email=email or None,
            notes=notes or None,
        ),
    )
    return RedirectResponse(url="/clientes", status_code=303)


@router.get("/clientes/{client_id}", response_class=HTMLResponse)
def cliente_detail(request: Request, client_id: int, db: Session = Depends(get_db)):
    client = client_service.get_client(db, client_id)
    if client is None:
        return RedirectResponse(url="/clientes", status_code=303)
    vehicles = []
    for v in client.vehicles:
        if v.archived:
            continue
        history = vehicle_service.get_vehicle_history(db, v.id)
        billed = invoice_service.sum_issued_total_cents(db, vehicle_id=v.id)
        vehicles.append(
            {
                "id": v.id,
                "plate_label": format_plate(v.plate),
                "make_model": v.make_model,
                "visits": len(history),
                "total_invoiced": cents_to_euros(billed),
            }
        )
    return templates.TemplateResponse(
        request,
        "clientes/detail.html",
        {
            "active_nav": "clientes",
            "client": client,
            "vehicles": vehicles,
            "msg": request.query_params.get("msg"),
            "error": request.query_params.get("error"),
        },
    )


@router.post("/clientes/{client_id}/editar")
def cliente_editar(
    client_id: int,
    full_name: str = Form(...),
    phone: str = Form(...),
    email: str = Form(""),
    notes: str = Form(""),
    db: Session = Depends(get_db),
):
    try:
        client_service.update_client(
            db,
            client_id,
            ClientUpdate(
                full_name=full_name, phone=phone, email=email or None, notes=notes or None
            ),
        )
        return RedirectResponse(url=f"/clientes/{client_id}?msg=Cliente+guardado", status_code=303)
    except Exception as exc:
        return RedirectResponse(url=f"/clientes/{client_id}?error={exc}", status_code=303)


@router.post("/clientes/{client_id}/archivar")
def cliente_archivar(client_id: int, db: Session = Depends(get_db)):
    client_service.set_client_archived(db, client_id, True)
    return RedirectResponse(url="/clientes?msg=Cliente+archivado", status_code=303)


@router.post("/clientes/{client_id}/desarchivar")
def cliente_desarchivar(client_id: int, db: Session = Depends(get_db)):
    client_service.set_client_archived(db, client_id, False)
    return RedirectResponse(url=f"/clientes/{client_id}?msg=Cliente+restaurado", status_code=303)


@router.post("/clientes/{client_id}/vehiculos")
def cliente_add_vehicle(
    client_id: int,
    plate: str = Form(...),
    make_model: str = Form(...),
    year: str = Form(""),
    color: str = Form(""),
    db: Session = Depends(get_db),
):
    try:
        vehicle_service.create_vehicle(
            db,
            VehicleCreate(
                client_id=client_id,
                plate=plate,
                make_model=make_model,
                year=int(year) if year.strip() else None,
                color=color or None,
            ),
        )
        return RedirectResponse(url=f"/clientes/{client_id}", status_code=303)
    except Exception as exc:
        return RedirectResponse(url=f"/clientes/{client_id}?error={exc}", status_code=303)


@router.get("/vehiculos/{vehicle_id}", response_class=HTMLResponse)
def vehiculo_detail(request: Request, vehicle_id: int, db: Session = Depends(get_db)):
    vehicle = vehicle_service.get_vehicle(db, vehicle_id)
    if vehicle is None:
        return RedirectResponse(url="/clientes", status_code=303)
    history = vehicle_service.get_vehicle_history(db, vehicle_id)
    items = []
    for appt in history:
        local_dt = appt.starts_at.astimezone(MADRID)
        items.append(
            {
                "date": local_dt.strftime("%d/%m/%Y %H:%M"),
                "description": appt.description,
                "status": appt.status,
            }
        )
    billed_cents = invoice_service.sum_issued_total_cents(db, vehicle_id=vehicle_id)
    quotes = quote_service.list_quotes(db, vehicle_id=vehicle_id)
    invoices = invoice_service.list_invoices(db, vehicle_id=vehicle_id)
    return templates.TemplateResponse(
        request,
        "vehiculos/detail.html",
        {
            "active_nav": "clientes",
            "vehicle": vehicle,
            "plate_label": format_plate(vehicle.plate),
            "history": items,
            "billed_cents": billed_cents,
            "quotes": quotes,
            "invoices": invoices,
            "msg": request.query_params.get("msg"),
            "error": request.query_params.get("error"),
        },
    )


@router.post("/vehiculos/{vehicle_id}/editar")
def vehiculo_editar(
    vehicle_id: int,
    plate: str = Form(...),
    make_model: str = Form(...),
    year: str = Form(""),
    color: str = Form(""),
    last_km: str = Form(""),
    db: Session = Depends(get_db),
):
    try:
        vehicle_service.update_vehicle(
            db,
            vehicle_id,
            VehicleUpdate(
                plate=plate,
                make_model=make_model,
                year=int(year) if year.strip() else None,
                color=color or None,
                last_km=int(last_km) if last_km.strip() else None,
            ),
        )
        return RedirectResponse(
            url=f"/vehiculos/{vehicle_id}?msg=Vehículo+guardado", status_code=303
        )
    except Exception as exc:
        return RedirectResponse(url=f"/vehiculos/{vehicle_id}?error={exc}", status_code=303)


@router.post("/vehiculos/{vehicle_id}/archivar")
def vehiculo_archivar(vehicle_id: int, db: Session = Depends(get_db)):
    vehicle = vehicle_service.get_vehicle(db, vehicle_id)
    if vehicle is None:
        return RedirectResponse(url="/clientes", status_code=303)
    vehicle_service.set_vehicle_archived(db, vehicle_id, True)
    return RedirectResponse(
        url=f"/clientes/{vehicle.client_id}?msg=Vehículo+archivado", status_code=303
    )


@router.post("/vehiculos/{vehicle_id}/desarchivar")
def vehiculo_desarchivar(vehicle_id: int, db: Session = Depends(get_db)):
    vehicle_service.set_vehicle_archived(db, vehicle_id, False)
    return RedirectResponse(url=f"/vehiculos/{vehicle_id}?msg=Vehículo+restaurado", status_code=303)
