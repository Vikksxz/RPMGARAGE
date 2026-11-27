from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.vehicle import Vehicle
from app.schemas.vehicle import VehicleCreate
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


def list_vehicles(db: Session) -> list[Vehicle]:
    return list(db.scalars(select(Vehicle).order_by(Vehicle.plate)))
