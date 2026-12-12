from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.schemas.invoice import InvoiceCreate, InvoiceRead, InvoiceUpdate
from app.services import invoice_service

router = APIRouter()


def _to_http(exc: invoice_service.InvoiceValidationError) -> HTTPException:
    msg = str(exc)
    status = 404 if "not found" in msg.lower() else 400
    return HTTPException(status_code=status, detail=msg)


@router.post("/invoices", response_model=InvoiceRead)
def create_invoice(data: InvoiceCreate, db: Session = Depends(get_db)):
    try:
        return invoice_service.create_invoice(db, data)
    except invoice_service.InvoiceValidationError as exc:
        raise _to_http(exc) from exc


@router.get("/invoices", response_model=list[InvoiceRead])
def list_invoices(
    vehicle_id: int | None = None, client_id: int | None = None, db: Session = Depends(get_db)
):
    return invoice_service.list_invoices(db, vehicle_id=vehicle_id, client_id=client_id)


@router.get("/invoices/{invoice_id}", response_model=InvoiceRead)
def get_invoice(invoice_id: int, db: Session = Depends(get_db)):
    invoice = invoice_service.get_invoice(db, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice


@router.put("/invoices/{invoice_id}", response_model=InvoiceRead)
def update_invoice(invoice_id: int, data: InvoiceUpdate, db: Session = Depends(get_db)):
    try:
        return invoice_service.update_invoice(db, invoice_id, data)
    except invoice_service.InvoiceValidationError as exc:
        raise _to_http(exc) from exc


@router.post("/invoices/{invoice_id}/issue", response_model=InvoiceRead)
async def issue_invoice(invoice_id: int, db: Session = Depends(get_db)):
    try:
        return await invoice_service.issue_invoice(db, invoice_id)
    except invoice_service.InvoiceValidationError as exc:
        raise _to_http(exc) from exc


@router.post("/invoices/from-quote/{quote_id}", response_model=InvoiceRead)
def create_invoice_from_quote(quote_id: int, db: Session = Depends(get_db)):
    try:
        return invoice_service.create_invoice_from_quote(db, quote_id)
    except invoice_service.InvoiceValidationError as exc:
        raise _to_http(exc) from exc


@router.post("/invoices/{invoice_id}/rectify", response_model=InvoiceRead)
def create_rectifying_invoice(invoice_id: int, db: Session = Depends(get_db)):
    try:
        return invoice_service.create_rectifying_invoice(db, invoice_id)
    except invoice_service.InvoiceValidationError as exc:
        raise _to_http(exc) from exc


@router.post("/invoices/{invoice_id}/pdf", response_model=InvoiceRead)
async def generate_invoice_pdf(invoice_id: int, db: Session = Depends(get_db)):
    try:
        return await invoice_service.generate_invoice_pdf_file(db, invoice_id)
    except invoice_service.InvoiceValidationError as exc:
        raise _to_http(exc) from exc


@router.get("/invoices/{invoice_id}/pdf")
def download_invoice_pdf(invoice_id: int, db: Session = Depends(get_db)):
    invoice = invoice_service.get_invoice(db, invoice_id)
    if invoice is None or not invoice.pdf_path:
        raise HTTPException(status_code=404, detail="PDF not found")
    path = Path(invoice.pdf_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="PDF not found")
    return FileResponse(path, media_type="application/pdf", filename=path.name)
