from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.quote import QuoteStatus


class QuoteLineIn(BaseModel):
    concept: str = Field(min_length=1, max_length=300)
    quantity: int = Field(default=1, ge=1)
    unit_price_cents: int = Field(default=0, ge=0)
    catalog_id: int | None = None


class QuoteCreate(BaseModel):
    client_id: int
    vehicle_id: int
    appointment_id: int | None = None
    diagnostic_report_id: int | None = None
    with_vat: bool = True
    vat_rate: int = Field(default=21, ge=0, le=100)
    notes: str = ""
    valid_until: date | None = None
    lines: list[QuoteLineIn] = Field(default_factory=list)


class QuoteUpdate(BaseModel):
    client_id: int
    vehicle_id: int
    appointment_id: int | None = None
    diagnostic_report_id: int | None = None
    with_vat: bool = True
    vat_rate: int = Field(default=21, ge=0, le=100)
    notes: str = ""
    valid_until: date | None = None
    lines: list[QuoteLineIn] = Field(default_factory=list)


class QuoteLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int
    concept: str
    quantity: int
    unit_price_cents: int
    line_total_cents: int
    catalog_id: int | None = None


class QuoteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: str | None
    client_id: int
    vehicle_id: int
    appointment_id: int | None
    diagnostic_report_id: int | None
    issue_date: date | None
    valid_until: date | None
    with_vat: bool
    vat_rate: int
    subtotal_cents: int
    vat_cents: int
    total_cents: int
    status: QuoteStatus
    notes: str
    pdf_path: str | None
    invoice_id: int | None
    created_at: datetime
    lines: list[QuoteLineRead] = Field(default_factory=list)
