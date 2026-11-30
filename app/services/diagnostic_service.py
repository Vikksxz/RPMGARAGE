from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.documents.diagnosis import generate_diagnosis_pdf
from app.models.diagnostic_photo import DiagnosticPhoto
from app.models.diagnostic_report import DiagnosticReport
from app.models.vehicle import Vehicle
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
        .options(
            selectinload(DiagnosticReport.photos),
            selectinload(DiagnosticReport.vehicle).selectinload(Vehicle.client),
        )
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

    max_pos = db.scalar(
        select(func.max(DiagnosticPhoto.position)).where(DiagnosticPhoto.report_id == report_id)
    )
    position = (max_pos or 0) + 1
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


def _renumber_photos(db: Session, report_id: int) -> None:
    photos = list(
        db.scalars(
            select(DiagnosticPhoto)
            .where(DiagnosticPhoto.report_id == report_id)
            .order_by(DiagnosticPhoto.position)
        )
    )
    for i, photo in enumerate(photos, start=1):
        photo.position = 100 + i
    db.flush()
    for i, photo in enumerate(photos, start=1):
        photo.position = i
    db.flush()


def delete_photo(db: Session, report_id: int, photo_id: int) -> None:
    photo = db.get(DiagnosticPhoto, photo_id)
    if photo is None or photo.report_id != report_id:
        raise DiagnosticValidationError("Photo not found")
    path = Path(photo.file_path)
    db.delete(photo)
    db.flush()
    _renumber_photos(db, report_id)
    db.commit()
    if path.is_file():
        path.unlink()


def update_photo_caption(
    db: Session, report_id: int, photo_id: int, caption: str | None
) -> DiagnosticPhoto:
    photo = db.get(DiagnosticPhoto, photo_id)
    if photo is None or photo.report_id != report_id:
        raise DiagnosticValidationError("Photo not found")
    photo.caption = caption.strip() if caption else None
    db.commit()
    db.refresh(photo)
    return photo


def reorder_photos(db: Session, report_id: int, photo_ids: list[int]) -> list[DiagnosticPhoto]:
    photos = list(
        db.scalars(
            select(DiagnosticPhoto)
            .where(DiagnosticPhoto.report_id == report_id)
            .order_by(DiagnosticPhoto.position)
        )
    )
    current_ids = [p.id for p in photos]
    if sorted(current_ids) != sorted(photo_ids) or len(current_ids) != len(photo_ids):
        raise DiagnosticValidationError("La lista de fotos no es válida")
    by_id = {p.id: p for p in photos}
    for i, pid in enumerate(photo_ids, start=1):
        by_id[pid].position = 100 + i
    db.flush()
    for i, pid in enumerate(photo_ids, start=1):
        by_id[pid].position = i
    db.commit()
    return [by_id[pid] for pid in photo_ids]


def move_photo(db: Session, report_id: int, photo_id: int, direction: str) -> None:
    photos = list(
        db.scalars(
            select(DiagnosticPhoto)
            .where(DiagnosticPhoto.report_id == report_id)
            .order_by(DiagnosticPhoto.position)
        )
    )
    ids = [p.id for p in photos]
    if photo_id not in ids:
        raise DiagnosticValidationError("Photo not found")
    idx = ids.index(photo_id)
    if direction == "up" and idx > 0:
        ids[idx - 1], ids[idx] = ids[idx], ids[idx - 1]
    elif direction == "down" and idx < len(ids) - 1:
        ids[idx + 1], ids[idx] = ids[idx], ids[idx + 1]
    reorder_photos(db, report_id, ids)


async def generate_report_pdf(db: Session, report_id: int) -> DiagnosticReport:
    report = get_report(db, report_id)
    if report is None:
        raise DiagnosticValidationError("Report not found")
    settings = get_settings()
    settings.ensure_data_dirs()
    output_path = Path(settings.pdf_dir) / "diagnostics" / f"diagnostico-{report.id}.pdf"
    await generate_diagnosis_pdf(report, output_path)
    report.pdf_path = str(output_path)
    db.commit()
    db.refresh(report)
    return report
