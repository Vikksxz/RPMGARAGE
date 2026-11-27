from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.client import Client
from app.schemas.client import ClientCreate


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


def list_clients(db: Session) -> list[Client]:
    return list(db.scalars(select(Client).order_by(Client.full_name)))
