from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.db import get_db
from app.services import appointment_service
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


@router.get("/", response_class=HTMLResponse)
def citas_today(request: Request, db: Session = Depends(get_db)):
    now_local = datetime.now(MADRID)
    appointments = appointment_service.list_appointments(db, day=now_local)
    view_items = []
    for appt in appointments:
        local_dt = appt.starts_at.astimezone(MADRID)
        view_items.append(
            {
                "id": appt.id,
                "starts_at_local": local_dt.strftime("%H:%M"),
                "description": appt.description,
                "status": appt.status,
                "status_label": STATUS_LABELS.get(appt.status, appt.status),
                "plate_label": format_plate(appt.vehicle.plate) if appt.vehicle else "",
                "client": appt.client,
                "vehicle": appt.vehicle,
            }
        )

    return templates.TemplateResponse(
        request,
        "citas/index.html",
        {
            "active_nav": "citas",
            "today_label": now_local.strftime("Agenda de hoy · %d/%m/%Y"),
            "appointments": view_items,
        },
    )
