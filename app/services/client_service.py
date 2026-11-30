from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.client import Client
from app.models.vehicle import Vehicle
from app.schemas.client import ClientCreate
from app.utils.plates import normalize_plate


def create_client(db: Session, data: ClientCreate) -> Client:
    client = Client(
        full_name=data.full_name.strip(),
        phone=data.phone.strip(),
        email=data.email.strip() if data.email else None,
        notes=data.notes.strip() if data.notes else None,
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


def list_clients(db: Session, q: str | None = None) -> list[Client]:
    stmt = select(Client).options(selectinload(Client.vehicles)).order_by(Client.full_name)
    if q:
        q = q.strip()
        plate_q = normalize_plate(q)
        stmt = (
            stmt.outerjoin(Vehicle, Vehicle.client_id == Client.id)
            .where(
                or_(
                    Client.full_name.ilike(f"%{q}%"),
                    Client.phone.ilike(f"%{q}%"),
                    Vehicle.plate.ilike(f"%{plate_q}%"),
                )
            )
            .distinct()
        )
    return list(db.scalars(stmt))


def get_client(db: Session, client_id: int) -> Client | None:
    stmt = select(Client).options(selectinload(Client.vehicles)).where(Client.id == client_id)
    return db.scalar(stmt)
