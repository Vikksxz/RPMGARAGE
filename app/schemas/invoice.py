from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class InvoiceLineIn(BaseModel):
    concept: str = Field(min_length=1, max_length=300)
    quantity: int = Field(default=1, ge=1)
    unit_price_cents: int = Field(default=0)
    catalog_id: int | None = None


class InvoiceCreate(BaseModel):
    client_id: int
    vehicle_id: int
    quote_id: int | None = None
    with_vat: bool = True
    vat_rate: int = Field(default=21, ge=0, le=100)
    vat_exempt_reason: str = ""
    notes: str = ""
    lines: list[InvoiceLineIn] = Field(default_factory=list)


class InvoiceUpdate(BaseModel):
    client_id: int
    vehicle_id: int
    quote_id: int | None = None
    with_vat: bool = True
    vat_rate: int = Field(default=21, ge=0, le=100)
    vat_exempt_reason: str = ""
    notes: str = ""
    lines: list[InvoiceLineIn] = Field(default_factory=list)


class InvoiceLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int
    concept: str
    quantity: int
    unit_price_cents: int
    line_total_cents: int
    catalog_id: int | None


class InvoiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: str | None
    client_id: int
    vehicle_id: int
    quote_id: int | None
    issue_date: date | None
    with_vat: bool
    vat_rate: int
    vat_exempt_reason: str
    subtotal_cents: int
    vat_cents: int
    total_cents: int
    status: str
    notes: str
    pdf_path: str | None
    rectifies_invoice_id: int | None
    created_at: datetime
    lines: list[InvoiceLineRead] = []
