from pathlib import Path
from pathlib import Path as FilePath

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.schemas.diagnostic import (
    DiagnosticReportCreate,
    DiagnosticReportRead,
    PhotoReorderRequest,
)
from app.services import diagnostic_service
from app.utils.images import ImageValidationError

router = APIRouter()


@router.post("/diagnostics", response_model=DiagnosticReportRead)
def create_diagnostic(data: DiagnosticReportCreate, db: Session = Depends(get_db)):
    return diagnostic_service.create_report(db, data)


@router.get("/diagnostics/{report_id}", response_model=DiagnosticReportRead)
def get_diagnostic(report_id: int, db: Session = Depends(get_db)):
    report = diagnostic_service.get_report(db, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return report


@router.put("/diagnostics/{report_id}", response_model=DiagnosticReportRead)
def update_diagnostic(report_id: int, data: DiagnosticReportCreate, db: Session = Depends(get_db)):
    try:
        return diagnostic_service.update_report(db, report_id, data)
    except diagnostic_service.DiagnosticValidationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/diagnostics/{report_id}/photos")
def add_diagnostic_photo(
    report_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    settings.ensure_data_dirs()
    content = file.file.read()
    content_type = file.content_type or "application/octet-stream"
    try:
        photo = diagnostic_service.add_photo(
            db, report_id, content, content_type, Path(settings.photos_dir)
        )
    except (diagnostic_service.DiagnosticValidationError, ImageValidationError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"id": photo.id, "position": photo.position, "file_path": photo.file_path}


@router.get("/vehicles/{vehicle_id}/diagnostics", response_model=list[DiagnosticReportRead])
def list_vehicle_diagnostics(vehicle_id: int, db: Session = Depends(get_db)):
    return diagnostic_service.list_reports_for_vehicle(db, vehicle_id)


@router.delete("/diagnostics/{report_id}/photos/{photo_id}")
def delete_diagnostic_photo(report_id: int, photo_id: int, db: Session = Depends(get_db)):
    try:
        diagnostic_service.delete_photo(db, report_id, photo_id)
    except diagnostic_service.DiagnosticValidationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "ok"}


@router.patch("/diagnostics/{report_id}/photos/{photo_id}")
def update_diagnostic_photo_caption(
    report_id: int, photo_id: int, caption: str | None = None, db: Session = Depends(get_db)
):
    try:
        photo = diagnostic_service.update_photo_caption(db, report_id, photo_id, caption)
    except diagnostic_service.DiagnosticValidationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"id": photo.id, "caption": photo.caption}


@router.put("/diagnostics/{report_id}/photos/reorder")
def reorder_diagnostic_photos(
    report_id: int, data: PhotoReorderRequest, db: Session = Depends(get_db)
):
    try:
        photos = diagnostic_service.reorder_photos(db, report_id, data.photo_ids)
    except diagnostic_service.DiagnosticValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"photo_ids": [p.id for p in photos]}


@router.post("/diagnostics/{report_id}/pdf", response_model=DiagnosticReportRead)
async def generate_diagnostic_pdf(report_id: int, db: Session = Depends(get_db)):
    try:
        return await diagnostic_service.generate_report_pdf(db, report_id)
    except diagnostic_service.DiagnosticValidationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/diagnostics/{report_id}/pdf")
def download_diagnostic_pdf(report_id: int, db: Session = Depends(get_db)):
    report = diagnostic_service.get_report(db, report_id)
    if report is None or not report.pdf_path:
        raise HTTPException(status_code=404, detail="PDF not found")
    path = FilePath(report.pdf_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="PDF not found")
    return FileResponse(
        path,
        filename=path.name,
        media_type="application/pdf",
        content_disposition_type="attachment",
    )
