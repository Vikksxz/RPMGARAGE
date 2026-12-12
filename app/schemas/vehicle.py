from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class VehicleCreate(BaseModel):
    client_id: int
    plate: str = Field(min_length=1, max_length=20)
    make_model: str = Field(min_length=1, max_length=200)
    year: int | None = Field(default=None, ge=1900, le=2100)
    color: str | None = Field(default=None, max_length=80)
    last_km: int | None = Field(default=None, ge=0)


class VehicleUpdate(BaseModel):
    plate: str = Field(min_length=1, max_length=20)
    make_model: str = Field(min_length=1, max_length=200)
    year: int | None = Field(default=None, ge=1900, le=2100)
    color: str | None = Field(default=None, max_length=80)
    last_km: int | None = Field(default=None, ge=0)


class VehicleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_id: int
    plate: str
    make_model: str
    year: int | None
    color: str | None
    last_km: int | None
    archived: bool
    created_at: datetime
