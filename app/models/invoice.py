from __future__ import annotations

from datetime import UTC, date, datetime
from enum import StrEnum

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class InvoiceStatus(StrEnum):
    DRAFT = "draft"
    ISSUED = "issued"


class Invoice(Base):
    __tablename__ = "invoice"

    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str | None] = mapped_column(String(20), nullable=True, unique=True, index=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("client.id"), nullable=False, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicle.id"), nullable=False, index=True)
    quote_id: Mapped[int | None] = mapped_column(ForeignKey("quote.id"), nullable=True)
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    with_vat: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    vat_rate: Mapped[int] = mapped_column(Integer, nullable=False, default=21)
    vat_exempt_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    subtotal_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    vat_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=InvoiceStatus.DRAFT.value
    )
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    pdf_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    rectifies_invoice_id: Mapped[int | None] = mapped_column(
        ForeignKey("invoice.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

    client = relationship("Client")
    vehicle = relationship("Vehicle")
    quote = relationship("Quote")
    rectifies_invoice = relationship("Invoice", remote_side="Invoice.id")
    lines = relationship(
        "InvoiceLine",
        back_populates="invoice",
        cascade="all, delete-orphan",
        order_by="InvoiceLine.position",
    )
