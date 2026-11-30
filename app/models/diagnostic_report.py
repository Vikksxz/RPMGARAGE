from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class DiagnosticReport(Base):
    __tablename__ = "diagnostic_report"

    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicle.id"), nullable=False, index=True)
    appointment_id: Mapped[int | None] = mapped_column(
        ForeignKey("appointment.id"), nullable=True, index=True
    )
    km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    entry_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    findings: Mapped[str] = mapped_column(Text, nullable=False, default="")
    recommended_work: Mapped[str] = mapped_column(Text, nullable=False, default="")
    customer_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    pdf_path: Mapped[str | None] = mapped_column(String(500), nullable=True)

    vehicle = relationship("Vehicle")
    appointment = relationship("Appointment")
    photos = relationship(
        "DiagnosticPhoto",
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="DiagnosticPhoto.position",
    )
