from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.appointment import AppointmentStatus
from app.schemas.appointment import AppointmentCreate, AppointmentRead, AppointmentUpdate
from app.services import appointment_service

router = APIRouter()


@router.post("/appointments", response_model=AppointmentRead)
def create_appointment(data: AppointmentCreate, db: Session = Depends(get_db)):
    try:
        return appointment_service.create_appointment(db, data)
    except appointment_service.AppointmentValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/appointments", response_model=list[AppointmentRead])
def list_appointments(day: datetime | None = Query(default=None), db: Session = Depends(get_db)):
    return appointment_service.list_appointments(db, day=day)


@router.get("/appointments/{appointment_id}", response_model=AppointmentRead)
def get_appointment(appointment_id: int, db: Session = Depends(get_db)):
    appointment = appointment_service.get_appointment(db, appointment_id)
    if appointment is None:
        raise HTTPException(status_code=404, detail="Appointment not found")
    return appointment


@router.put("/appointments/{appointment_id}", response_model=AppointmentRead)
def update_appointment(appointment_id: int, data: AppointmentUpdate, db: Session = Depends(get_db)):
    try:
        return appointment_service.update_appointment(db, appointment_id, data)
    except appointment_service.AppointmentValidationError as exc:
        detail = str(exc)
        status = 404 if detail == "Appointment not found" else 400
        raise HTTPException(status_code=status, detail=detail) from exc


@router.patch("/appointments/{appointment_id}/status", response_model=AppointmentRead)
def set_appointment_status(
    appointment_id: int, status: AppointmentStatus, db: Session = Depends(get_db)
):
    try:
        return appointment_service.set_appointment_status(db, appointment_id, status)
    except appointment_service.AppointmentValidationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
