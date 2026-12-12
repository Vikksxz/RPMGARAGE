from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.quote import QuoteStatus
from app.schemas.quote import QuoteCreate, QuoteRead, QuoteUpdate
from app.services import quote_service

router = APIRouter()


@router.post("/quotes", response_model=QuoteRead)
def create_quote(data: QuoteCreate, db: Session = Depends(get_db)):
    try:
        return quote_service.create_quote(db, data)
    except quote_service.QuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/quotes", response_model=list[QuoteRead])
def list_quotes(
    vehicle_id: int | None = None, client_id: int | None = None, db: Session = Depends(get_db)
):
    return quote_service.list_quotes(db, vehicle_id=vehicle_id, client_id=client_id)


@router.get("/quotes/{quote_id}", response_model=QuoteRead)
def get_quote(quote_id: int, db: Session = Depends(get_db)):
    quote = quote_service.get_quote(db, quote_id)
    if quote is None:
        raise HTTPException(status_code=404, detail="Quote not found")
    return quote


@router.put("/quotes/{quote_id}", response_model=QuoteRead)
def update_quote(quote_id: int, data: QuoteUpdate, db: Session = Depends(get_db)):
    try:
        return quote_service.update_quote(db, quote_id, data)
    except quote_service.QuoteValidationError as exc:
        detail = str(exc)
        status = 404 if detail == "Quote not found" else 400
        raise HTTPException(status_code=status, detail=detail) from exc


@router.post("/quotes/{quote_id}/issue", response_model=QuoteRead)
def issue_quote(quote_id: int, db: Session = Depends(get_db)):
    try:
        return quote_service.issue_quote(db, quote_id)
    except quote_service.QuoteValidationError as exc:
        detail = str(exc)
        status = 404 if detail == "Quote not found" else 400
        raise HTTPException(status_code=status, detail=detail) from exc


@router.post("/quotes/{quote_id}/status/{status}", response_model=QuoteRead)
def set_quote_status(quote_id: int, status: QuoteStatus, db: Session = Depends(get_db)):
    try:
        return quote_service.set_quote_status(db, quote_id, status)
    except quote_service.QuoteValidationError as exc:
        detail = str(exc)
        status_code = 404 if detail == "Quote not found" else 400
        raise HTTPException(status_code=status_code, detail=detail) from exc


@router.post("/quotes/{quote_id}/convert-to-invoice-draft")
def convert_to_invoice_draft(quote_id: int, db: Session = Depends(get_db)):
    quote = quote_service.get_quote(db, quote_id)
    if quote is None:
        raise HTTPException(status_code=404, detail="Quote not found")
    try:
        return quote_service.build_invoice_draft_data(quote)
    except quote_service.QuoteValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/quotes/{quote_id}/pdf", response_model=QuoteRead)
async def generate_quote_pdf(quote_id: int, db: Session = Depends(get_db)):
    try:
        return await quote_service.generate_quote_pdf_file(db, quote_id)
    except quote_service.QuoteValidationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/quotes/{quote_id}/pdf")
def download_quote_pdf(quote_id: int, db: Session = Depends(get_db)):
    quote = quote_service.get_quote(db, quote_id)
    if quote is None or not quote.pdf_path:
        raise HTTPException(status_code=404, detail="PDF not found")
    path = Path(quote.pdf_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="PDF not found")
    return FileResponse(
        path,
        filename=path.name,
        media_type="application/pdf",
        content_disposition_type="attachment",
    )
