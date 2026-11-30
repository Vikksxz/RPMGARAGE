from __future__ import annotations

from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.appointment import Appointment, AppointmentStatus
from app.models.vehicle import Vehicle
from app.schemas.appointment import AppointmentCreate, AppointmentUpdate

MADRID = ZoneInfo("Europe/Madrid")


class AppointmentValidationError(ValueError):
    pass


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=MADRID)
    return dt.astimezone(UTC)


def create_appointment(db: Session, data: AppointmentCreate) -> Appointment:
    vehicle = db.get(Vehicle, data.vehicle_id)
    if vehicle is None:
        raise AppointmentValidationError("Vehicle not found")
    if vehicle.client_id != data.client_id:
        raise AppointmentValidationError("Vehicle does not belong to client")

    appointment = Appointment(
        client_id=data.client_id,
        vehicle_id=data.vehicle_id,
        starts_at=_to_utc(data.starts_at),
        description=data.description.strip(),
        status=data.status.value,
    )
    db.add(appointment)
    db.commit()
    return get_appointment(db, appointment.id)


def get_appointment(db: Session, appointment_id: int) -> Appointment | None:
    stmt = (
        select(Appointment)
        .options(selectinload(Appointment.client), selectinload(Appointment.vehicle))
        .where(Appointment.id == appointment_id)
    )
    return db.scalar(stmt)


def list_appointments(db: Session, day: datetime | None = None) -> list[Appointment]:
    stmt = select(Appointment).options(
        selectinload(Appointment.client), selectinload(Appointment.vehicle)
    )
    if day is not None:
        local_day = day.astimezone(MADRID) if day.tzinfo else day.replace(tzinfo=MADRID)
        start_local = datetime.combine(local_day.date(), time.min, tzinfo=MADRID)
        end_local = datetime.combine(local_day.date(), time.max, tzinfo=MADRID)
        stmt = stmt.where(
            Appointment.starts_at >= start_local.astimezone(UTC),
            Appointment.starts_at <= end_local.astimezone(UTC),
        )
    stmt = stmt.order_by(Appointment.starts_at)
    return list(db.scalars(stmt))


def update_appointment(db: Session, appointment_id: int, data: AppointmentUpdate) -> Appointment:
    appointment = db.get(Appointment, appointment_id)
    if appointment is None:
        raise AppointmentValidationError("Appointment not found")

    vehicle = db.get(Vehicle, data.vehicle_id)
    if vehicle is None:
        raise AppointmentValidationError("Vehicle not found")
    if vehicle.client_id != data.client_id:
        raise AppointmentValidationError("Vehicle does not belong to client")

    appointment.client_id = data.client_id
    appointment.vehicle_id = data.vehicle_id
    appointment.starts_at = _to_utc(data.starts_at)
    appointment.description = data.description.strip()
    appointment.status = data.status.value
    db.commit()
    return get_appointment(db, appointment_id)


def set_appointment_status(
    db: Session, appointment_id: int, status: AppointmentStatus
) -> Appointment:
    appointment = db.get(Appointment, appointment_id)
    if appointment is None:
        raise AppointmentValidationError("Appointment not found")
    appointment.status = status.value
    db.commit()
    return get_appointment(db, appointment_id)


def appointment_days_in_month(db: Session, year: int, month: int) -> set[int]:
    start_local = datetime(year, month, 1, tzinfo=MADRID)
    if month == 12:
        end_local = datetime(year + 1, 1, 1, tzinfo=MADRID)
    else:
        end_local = datetime(year, month + 1, 1, tzinfo=MADRID)
    rows = db.scalars(
        select(Appointment.starts_at).where(
            Appointment.starts_at >= start_local.astimezone(UTC),
            Appointment.starts_at < end_local.astimezone(UTC),
        )
    )
    return {row.astimezone(MADRID).day for row in rows}
