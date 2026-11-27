from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.appointment import AppointmentStatus
from app.schemas.client import ClientRead
from app.schemas.vehicle import VehicleRead


class AppointmentCreate(BaseModel):
    client_id: int
    vehicle_id: int
    starts_at: datetime
    description: str = Field(min_length=1)
    status: AppointmentStatus = AppointmentStatus.PENDING


class AppointmentUpdate(BaseModel):
    client_id: int
    vehicle_id: int
    starts_at: datetime
    description: str = Field(min_length=1)
    status: AppointmentStatus


class AppointmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    vehicle_id: int
    starts_at: datetime
    description: str
    status: AppointmentStatus
    created_at: datetime
    client: ClientRead | None = None
    vehicle: VehicleRead | None = None
