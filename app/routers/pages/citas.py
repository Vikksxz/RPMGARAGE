from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.appointment import AppointmentStatus
from app.schemas.appointment import AppointmentCreate, AppointmentUpdate
from app.schemas.client import ClientCreate
from app.schemas.vehicle import VehicleCreate
from app.services import appointment_service, client_service, vehicle_service
from app.utils.plates import format_plate

MADRID = ZoneInfo("Europe/Madrid")
STATUS_LABELS = {
    "pending": "Pendiente",
    "confirmed": "Confirmada",
    "completed": "Completada",
    "cancelled": "Cancelada",
}

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))
router = APIRouter()


def _view_items(appointments):
    items = []
    for appt in appointments:
        local_dt = appt.starts_at.astimezone(MADRID)
        items.append(
            {
                "id": appt.id,
                "client_id": appt.client_id,
                "vehicle_id": appt.vehicle_id,
                "starts_at_local": local_dt.strftime("%H:%M"),
                "starts_at_value": local_dt.strftime("%Y-%m-%dT%H:%M"),
                "description": appt.description,
                "status": appt.status,
                "status_label": STATUS_LABELS.get(appt.status, appt.status),
                "plate_label": format_plate(appt.vehicle.plate) if appt.vehicle else "",
                "client": appt.client,
                "vehicle": appt.vehicle,
            }
        )
    return items


def _render_citas(request: Request, db: Session, day: datetime | None = None):
    now_local = day.astimezone(MADRID) if day else datetime.now(MADRID)
    appointments = appointment_service.list_appointments(db, day=now_local)
    clients = client_service.list_clients(db)
    vehicles = vehicle_service.list_vehicles(db)
    return templates.TemplateResponse(
        request,
        "citas/index.html",
        {
            "active_nav": "citas",
            "today_label": now_local.strftime("Agenda · %d/%m/%Y"),
            "selected_day": now_local.strftime("%Y-%m-%d"),
            "appointments": _view_items(appointments),
            "clients": clients,
            "vehicles": vehicles,
            "statuses": list(AppointmentStatus),
            "status_labels": STATUS_LABELS,
        },
    )


@router.get("/", response_class=HTMLResponse)
def citas_page(request: Request, day: str | None = None, db: Session = Depends(get_db)):
    selected = None
    if day:
        try:
            selected = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=MADRID)
        except ValueError:
            selected = None
    return _render_citas(request, db, day=selected)


@router.post("/citas")
def create_cita(
    client_id: int = Form(...),
    vehicle_id: int = Form(...),
    starts_at: str = Form(...),
    description: str = Form(...),
    status: str = Form(AppointmentStatus.PENDING.value),
    db: Session = Depends(get_db),
):
    dt = datetime.strptime(starts_at, "%Y-%m-%dT%H:%M").replace(tzinfo=MADRID)
    appointment_service.create_appointment(
        db,
        AppointmentCreate(
            client_id=client_id,
            vehicle_id=vehicle_id,
            starts_at=dt,
            description=description,
            status=AppointmentStatus(status),
        ),
    )
    return RedirectResponse(url=f"/?day={dt.strftime('%Y-%m-%d')}", status_code=303)


@router.post("/citas/{appointment_id}/edit")
def edit_cita(
    appointment_id: int,
    client_id: int = Form(...),
    vehicle_id: int = Form(...),
    starts_at: str = Form(...),
    description: str = Form(...),
    status: str = Form(...),
    db: Session = Depends(get_db),
):
    dt = datetime.strptime(starts_at, "%Y-%m-%dT%H:%M").replace(tzinfo=MADRID)
    appointment_service.update_appointment(
        db,
        appointment_id,
        AppointmentUpdate(
            client_id=client_id,
            vehicle_id=vehicle_id,
            starts_at=dt,
            description=description,
            status=AppointmentStatus(status),
        ),
    )
    return RedirectResponse(url=f"/?day={dt.strftime('%Y-%m-%d')}", status_code=303)


@router.post("/citas/{appointment_id}/status")
def change_status(
    appointment_id: int,
    status: str = Form(...),
    day: str = Form(""),
    db: Session = Depends(get_db),
):
    appointment_service.set_appointment_status(db, appointment_id, AppointmentStatus(status))
    target = f"/?day={day}" if day else "/"
    return RedirectResponse(url=target, status_code=303)


@router.post("/citas/clientes")
def quick_create_client(
    full_name: str = Form(...),
    phone: str = Form(...),
    day: str = Form(""),
    db: Session = Depends(get_db),
):
    client_service.create_client(db, ClientCreate(full_name=full_name, phone=phone))
    target = f"/?day={day}" if day else "/"
    return RedirectResponse(url=target, status_code=303)


@router.post("/citas/vehiculos")
def quick_create_vehicle(
    client_id: int = Form(...),
    plate: str = Form(...),
    make_model: str = Form(...),
    day: str = Form(""),
    db: Session = Depends(get_db),
):
    vehicle_service.create_vehicle(
        db,
        VehicleCreate(client_id=client_id, plate=plate, make_model=make_model),
    )
    target = f"/?day={day}" if day else "/"
    return RedirectResponse(url=target, status_code=303)
