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
        {"active_nav": "diagnostico", "report": None, "vehicles": vehicles, "error": None},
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
    return RedirectResponse(url=f"/diagnosticos/{report.id}", status_code=303)


@router.get("/diagnosticos/{report_id}", response_class=HTMLResponse)
def diagnostico_edit(request: Request, report_id: int, db: Session = Depends(get_db)):
    report = diagnostic_service.get_report(db, report_id)
    if report is None:
        return RedirectResponse(url="/diagnosticos", status_code=303)
    vehicles = vehicle_service.list_vehicles(db)
    return templates.TemplateResponse(
        request,
        "diagnosticos/form.html",
        {"active_nav": "diagnostico", "report": report, "vehicles": vehicles, "error": None},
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
    db: Session = Depends(get_db),
):
    diagnostic_service.update_report(
        db,
        report_id,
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
    return RedirectResponse(url=f"/diagnosticos/{report_id}", status_code=303)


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
    except (diagnostic_service.DiagnosticValidationError, ImageValidationError):
        pass
    return RedirectResponse(url=f"/diagnosticos/{report_id}", status_code=303)


@router.get("/diagnosticos/fotos/{photo_id}")
def diagnostico_photo(photo_id: int, db: Session = Depends(get_db)):
    photo = db.get(DiagnosticPhoto, photo_id)
    if photo is None:
        return RedirectResponse(url="/diagnosticos", status_code=303)
    path = Path(photo.file_path)
    if not path.is_file():
        return RedirectResponse(url="/diagnosticos", status_code=303)
    return FileResponse(path)
