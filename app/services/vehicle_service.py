from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.appointment import Appointment
from app.models.vehicle import Vehicle
from app.schemas.vehicle import VehicleCreate, VehicleUpdate
from app.utils.plates import normalize_plate


class PlateAlreadyExistsError(ValueError):
    pass


def create_vehicle(db: Session, data: VehicleCreate) -> Vehicle:
    plate = normalize_plate(data.plate)
    existing = db.scalar(select(Vehicle).where(Vehicle.plate == plate))
    if existing:
        raise PlateAlreadyExistsError(f"Plate already exists: {plate}")

    vehicle = Vehicle(
        client_id=data.client_id,
        plate=plate,
        make_model=data.make_model.strip(),
        year=data.year,
        color=data.color.strip() if data.color else None,
        last_km=data.last_km,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return vehicle


def list_vehicles(db: Session, *, include_archived: bool = False) -> list[Vehicle]:
    stmt = select(Vehicle).order_by(Vehicle.plate)
    if not include_archived:
        stmt = stmt.where(Vehicle.archived.is_(False))
    return list(db.scalars(stmt))


def get_vehicle(db: Session, vehicle_id: int) -> Vehicle | None:
    stmt = select(Vehicle).options(selectinload(Vehicle.client)).where(Vehicle.id == vehicle_id)
    return db.scalar(stmt)


def get_vehicle_history(db: Session, vehicle_id: int) -> list[Appointment]:
    stmt = (
        select(Appointment)
        .options(selectinload(Appointment.client), selectinload(Appointment.vehicle))
        .where(Appointment.vehicle_id == vehicle_id)
        .order_by(Appointment.starts_at.desc())
    )
    return list(db.scalars(stmt))


def update_vehicle(db: Session, vehicle_id: int, data: VehicleUpdate) -> Vehicle:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise ValueError("Vehicle not found")
    plate = normalize_plate(data.plate)
    existing = db.scalar(select(Vehicle).where(Vehicle.plate == plate, Vehicle.id != vehicle_id))
    if existing:
        raise PlateAlreadyExistsError(f"Plate already exists: {plate}")
    vehicle.plate = plate
    vehicle.make_model = data.make_model.strip()
    vehicle.year = data.year
    vehicle.color = data.color.strip() if data.color else None
    vehicle.last_km = data.last_km
    db.commit()
    db.refresh(vehicle)
    return vehicle


def set_vehicle_archived(db: Session, vehicle_id: int, archived: bool) -> Vehicle:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise ValueError("Vehicle not found")
    vehicle.archived = archived
    db.commit()
    db.refresh(vehicle)
    return vehicle
