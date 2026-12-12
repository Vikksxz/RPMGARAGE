from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ServiceCatalogCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    default_price_cents: int = Field(default=0, ge=0)
    active: bool = True


class ServiceCatalogUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    default_price_cents: int = Field(default=0, ge=0)
    active: bool = True


class ServiceCatalogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    default_price_cents: int
    active: bool
