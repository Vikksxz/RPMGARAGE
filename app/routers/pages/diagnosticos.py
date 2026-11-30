from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models.diagnostic_photo import DiagnosticPhoto
from app.schemas.diagnostic import DiagnosticReportCreate
from app.services import diagnostic_service, vehicle_service
from app.utils.images import ImageValidationError

templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))
router = APIRouter()


@router.get("/diagnosticos", response_class=HTMLResponse)
def diagnosticos_list(
    request: Request, vehicle_id: int | None = None, db: Session = Depends(get_db)
):
    vehicles = vehicle_service.list_vehicles(db)
    reports = diagnostic_service.list_reports_for_vehicle(db, vehicle_id) if vehicle_id else []
    if not vehicle_id:
        # show recent reports across vehicles by flattening - simple approach
        for v in vehicles:
            reports.extend(diagnostic_service.list_reports_for_vehicle(db, v.id))
        reports = sorted(reports, key=lambda r: r.created_at, reverse=True)[:30]
    return templates.TemplateResponse(
        request,
        "diagnosticos/index.html",
        {
            "active_nav": "diagnostico",
            "reports": reports,
            "vehicles": vehicles,
            "selected_vehicle_id": vehicle_id,
        },
    )


@router.get("/diagnosticos/nuevo", response_class=HTMLResponse)
def diagnostico_new(request: Request, db: Session = Depends(get_db)):
    vehicles = vehicle_service.list_vehicles(db)
    return templates.TemplateResponse(
        request,
        "diagnosticos/form.html",
        {
            "active_nav": "diagnostico",
            "report": None,
            "vehicles": vehicles,
            "error": None,
            "step": 1,
        },
    )


@router.post("/diagnosticos")
def diagnostico_create(
    vehicle_id: int = Form(...),
    km: str = Form(""),
    entry_reason: str = Form(""),
    findings: str = Form(""),
    recommended_work: str = Form(""),
    customer_notes: str = Form(""),
    status: str = Form("draft"),
    db: Session = Depends(get_db),
):
    report = diagnostic_service.create_report(
        db,
        DiagnosticReportCreate(
            vehicle_id=vehicle_id,
            km=int(km) if km.strip() else None,
            entry_reason=entry_reason,
            findings=findings,
            recommended_work=recommended_work,
            customer_notes=customer_notes,
            status=status,
        ),
    )
    return RedirectResponse(url=f"/diagnosticos/{report.id}?step=2", status_code=303)


@router.get("/diagnosticos/{report_id}", response_class=HTMLResponse)
def diagnostico_edit(
    request: Request,
    report_id: int,
    step: int = 1,
    error: str | None = None,
    db: Session = Depends(get_db),
):
    report = diagnostic_service.get_report(db, report_id)
    if report is None:
        return RedirectResponse(url="/diagnosticos", status_code=303)
    vehicles = vehicle_service.list_vehicles(db)
    step = min(max(step, 1), 4)
    return templates.TemplateResponse(
        request,
        "diagnosticos/form.html",
        {
            "active_nav": "diagnostico",
            "report": report,
            "vehicles": vehicles,
            "error": error,
            "step": step,
        },
    )


@router.post("/diagnosticos/{report_id}")
def diagnostico_update(
    report_id: int,
    vehicle_id: int = Form(...),
    km: str = Form(""),
    entry_reason: str = Form(""),
    findings: str = Form(""),
    recommended_work: str = Form(""),
    customer_notes: str = Form(""),
    status: str = Form("draft"),
    next_step: int = Form(1),
    db: Session = Depends(get_db),
):
    try:
        km_val = int(km) if km.strip() else None
    except ValueError:
        return RedirectResponse(
            url=f"/diagnosticos/{report_id}?step=1&error=Km+no+válido", status_code=303
        )
    diagnostic_service.update_report(
        db,
        report_id,
        DiagnosticReportCreate(
            vehicle_id=vehicle_id,
            km=km_val,
            entry_reason=entry_reason,
            findings=findings,
            recommended_work=recommended_work,
            customer_notes=customer_notes,
            status=status,
        ),
    )
    next_step = min(max(next_step, 1), 4)
    return RedirectResponse(url=f"/diagnosticos/{report_id}?step={next_step}", status_code=303)


@router.post("/diagnosticos/{report_id}/fotos")
async def diagnostico_add_photo(
    report_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    settings.ensure_data_dirs()
    content = await file.read()
    try:
        diagnostic_service.add_photo(
            db, report_id, content, file.content_type or "", Path(settings.photos_dir)
        )
    except (diagnostic_service.DiagnosticValidationError, ImageValidationError) as exc:
        return RedirectResponse(
            url=f"/diagnosticos/{report_id}?step=3&error={str(exc)}", status_code=303
        )
    return RedirectResponse(url=f"/diagnosticos/{report_id}?step=3", status_code=303)


@router.get("/diagnosticos/fotos/{photo_id}")
def diagnostico_photo(photo_id: int, db: Session = Depends(get_db)):
    photo = db.get(DiagnosticPhoto, photo_id)
    if photo is None:
        return RedirectResponse(url="/diagnosticos", status_code=303)
    path = Path(photo.file_path)
    if not path.is_file():
        return RedirectResponse(url="/diagnosticos", status_code=303)
    return FileResponse(path)


@router.post("/diagnosticos/{report_id}/fotos/{photo_id}/eliminar")
def diagnostico_delete_photo(report_id: int, photo_id: int, db: Session = Depends(get_db)):
    try:
        diagnostic_service.delete_photo(db, report_id, photo_id)
    except diagnostic_service.DiagnosticValidationError as exc:
        return RedirectResponse(
            url=f"/diagnosticos/{report_id}?step=3&error={exc}", status_code=303
        )
    return RedirectResponse(url=f"/diagnosticos/{report_id}?step=3", status_code=303)


@router.post("/diagnosticos/{report_id}/fotos/{photo_id}/caption")
def diagnostico_caption_photo(
    report_id: int, photo_id: int, caption: str = Form(""), db: Session = Depends(get_db)
):
    try:
        diagnostic_service.update_photo_caption(db, report_id, photo_id, caption)
    except diagnostic_service.DiagnosticValidationError as exc:
        return RedirectResponse(
            url=f"/diagnosticos/{report_id}?step=3&error={exc}", status_code=303
        )
    return RedirectResponse(url=f"/diagnosticos/{report_id}?step=3", status_code=303)


@router.post("/diagnosticos/{report_id}/fotos/{photo_id}/mover")
def diagnostico_move_photo(
    report_id: int, photo_id: int, direction: str = Form(...), db: Session = Depends(get_db)
):
    try:
        diagnostic_service.move_photo(db, report_id, photo_id, direction)
    except diagnostic_service.DiagnosticValidationError as exc:
        return RedirectResponse(
            url=f"/diagnosticos/{report_id}?step=3&error={exc}", status_code=303
        )
    return RedirectResponse(url=f"/diagnosticos/{report_id}?step=3", status_code=303)


@router.post("/diagnosticos/{report_id}/pdf")
async def diagnostico_generate_pdf(report_id: int, db: Session = Depends(get_db)):
    try:
        await diagnostic_service.generate_report_pdf(db, report_id)
    except diagnostic_service.DiagnosticValidationError:
        pass
    return RedirectResponse(url=f"/diagnosticos/{report_id}?step=4", status_code=303)


@router.get("/diagnosticos/{report_id}/pdf")
def diagnostico_download_pdf(report_id: int, db: Session = Depends(get_db)):
    report = diagnostic_service.get_report(db, report_id)
    if report is None or not report.pdf_path:
        return RedirectResponse(url=f"/diagnosticos/{report_id}?step=4", status_code=303)
    path = Path(report.pdf_path)
    if not path.is_file():
        return RedirectResponse(url=f"/diagnosticos/{report_id}?step=4", status_code=303)
    return FileResponse(
        path,
        filename=path.name,
        media_type="application/pdf",
        content_disposition_type="attachment",
    )


@router.post("/diagnosticos/{report_id}/pdf/abrir")
def diagnostico_open_pdf(report_id: int, db: Session = Depends(get_db)):
    import os

    report = diagnostic_service.get_report(db, report_id)
    if report and report.pdf_path and Path(report.pdf_path).is_file():
        os.startfile(report.pdf_path)  # type: ignore[attr-defined]
    return RedirectResponse(url=f"/diagnosticos/{report_id}?step=4", status_code=303)
