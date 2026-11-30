from __future__ import annotations

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class DiagnosticPhoto(Base):
    __tablename__ = "diagnostic_photo"
    __table_args__ = (
        UniqueConstraint("report_id", "position", name="uq_diagnostic_photo_report_position"),
        CheckConstraint("position >= 1 AND position <= 20", name="ck_diagnostic_photo_position"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(
        ForeignKey("diagnostic_report.id"), nullable=False, index=True
    )
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    caption: Mapped[str | None] = mapped_column(String(255), nullable=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)

    report = relationship("DiagnosticReport", back_populates="photos")
