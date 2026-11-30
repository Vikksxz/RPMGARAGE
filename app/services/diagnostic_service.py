from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.diagnostic_photo import DiagnosticPhoto
from app.models.diagnostic_report import DiagnosticReport
from app.schemas.diagnostic import DiagnosticReportCreate
from app.utils.images import MAX_PHOTOS, process_diagnostic_photo, save_photo_bytes


class DiagnosticValidationError(ValueError):
    pass


def create_report(db: Session, data: DiagnosticReportCreate) -> DiagnosticReport:
    report = DiagnosticReport(
        vehicle_id=data.vehicle_id,
        appointment_id=data.appointment_id,
        km=data.km,
        entry_reason=data.entry_reason.strip(),
        findings=data.findings.strip(),
        recommended_work=data.recommended_work.strip(),
        customer_notes=data.customer_notes.strip(),
        status=data.status or "draft",
    )
    db.add(report)
    db.commit()
    return get_report(db, report.id)


def update_report(db: Session, report_id: int, data: DiagnosticReportCreate) -> DiagnosticReport:
    report = db.get(DiagnosticReport, report_id)
    if report is None:
        raise DiagnosticValidationError("Report not found")
    report.vehicle_id = data.vehicle_id
    report.appointment_id = data.appointment_id
    report.km = data.km
    report.entry_reason = data.entry_reason.strip()
    report.findings = data.findings.strip()
    report.recommended_work = data.recommended_work.strip()
    report.customer_notes = data.customer_notes.strip()
    report.status = data.status or report.status
    db.commit()
    return get_report(db, report_id)


def get_report(db: Session, report_id: int) -> DiagnosticReport | None:
    stmt = (
        select(DiagnosticReport)
        .options(selectinload(DiagnosticReport.photos), selectinload(DiagnosticReport.vehicle))
        .where(DiagnosticReport.id == report_id)
    )
    return db.scalar(stmt)


def add_photo(
    db: Session, report_id: int, data: bytes, content_type: str, base_dir: Path
) -> DiagnosticPhoto:
    report = db.get(DiagnosticReport, report_id)
    if report is None:
        raise DiagnosticValidationError("Report not found")

    count = db.scalar(
        select(func.count())
        .select_from(DiagnosticPhoto)
        .where(DiagnosticPhoto.report_id == report_id)
    )
    if (count or 0) >= MAX_PHOTOS:
        raise DiagnosticValidationError("Máximo 20 fotos por reporte")

    position = (count or 0) + 1
    processed = process_diagnostic_photo(data, content_type)
    file_path = save_photo_bytes(base_dir, report_id, position, processed)
    photo = DiagnosticPhoto(report_id=report_id, file_path=file_path, position=position)
    db.add(photo)
    db.commit()
    db.refresh(photo)
    return photo


def list_reports_for_vehicle(db: Session, vehicle_id: int) -> list[DiagnosticReport]:
    stmt = (
        select(DiagnosticReport)
        .options(selectinload(DiagnosticReport.photos), selectinload(DiagnosticReport.vehicle))
        .where(DiagnosticReport.vehicle_id == vehicle_id)
        .order_by(DiagnosticReport.created_at.desc())
    )
    return list(db.scalars(stmt))
