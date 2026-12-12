from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.documents.invoice import generate_invoice_pdf
from app.models.client import Client
from app.models.invoice import Invoice, InvoiceStatus
from app.models.invoice_line import InvoiceLine
from app.models.quote import QuoteStatus
from app.models.vehicle import Vehicle
from app.schemas.invoice import InvoiceCreate, InvoiceUpdate
from app.services import quote_service
from app.utils.money import calc_totals

MADRID = ZoneInfo("Europe/Madrid")


class InvoiceValidationError(ValueError):
    pass


def _today_madrid() -> date:
    return datetime.now(UTC).astimezone(MADRID).date()


def _validate_refs(db: Session, *, client_id: int, vehicle_id: int) -> None:
    client = db.get(Client, client_id)
    if client is None:
        raise InvoiceValidationError("Client not found")
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise InvoiceValidationError("Vehicle not found")
    if vehicle.client_id != client_id:
        raise InvoiceValidationError("Vehicle does not belong to client")


def _apply_lines(invoice: Invoice, lines_data: list) -> None:
    invoice.lines.clear()
    for idx, line in enumerate(lines_data, start=1):
        concept = line.concept.strip()
        if not concept:
            raise InvoiceValidationError("Line concept is required")
        line_total = line.quantity * line.unit_price_cents
        invoice.lines.append(
            InvoiceLine(
                position=idx,
                concept=concept,
                quantity=line.quantity,
                unit_price_cents=line.unit_price_cents,
                line_total_cents=line_total,
                catalog_id=line.catalog_id,
            )
        )


def _recalc(invoice: Invoice) -> None:
    totals = calc_totals(
        [line.line_total_cents for line in invoice.lines], invoice.with_vat, invoice.vat_rate
    )
    invoice.subtotal_cents = totals["subtotal_cents"]
    invoice.vat_cents = totals["vat_cents"]
    invoice.total_cents = totals["total_cents"]


def _validate_vat(invoice: Invoice) -> None:
    if not invoice.with_vat and not invoice.vat_exempt_reason.strip():
        raise InvoiceValidationError("VAT-exempt reason is required when VAT is not applied")


def get_invoice(db: Session, invoice_id: int) -> Invoice | None:
    stmt = (
        select(Invoice)
        .options(
            selectinload(Invoice.lines),
            selectinload(Invoice.client),
            selectinload(Invoice.vehicle),
            selectinload(Invoice.rectifies_invoice),
        )
        .where(Invoice.id == invoice_id)
    )
    return db.scalar(stmt)


def sum_issued_total_cents(
    db: Session, *, vehicle_id: int | None = None, client_id: int | None = None
) -> int:
    stmt = select(Invoice.total_cents).where(Invoice.status == InvoiceStatus.ISSUED.value)
    if vehicle_id is not None:
        stmt = stmt.where(Invoice.vehicle_id == vehicle_id)
    if client_id is not None:
        stmt = stmt.where(Invoice.client_id == client_id)
    return sum(db.scalars(stmt))


def list_invoices(
    db: Session, *, vehicle_id: int | None = None, client_id: int | None = None
) -> list[Invoice]:
    stmt = select(Invoice).options(
        selectinload(Invoice.lines),
        selectinload(Invoice.client),
        selectinload(Invoice.vehicle),
        selectinload(Invoice.rectifies_invoice),
    )
    if vehicle_id is not None:
        stmt = stmt.where(Invoice.vehicle_id == vehicle_id)
    if client_id is not None:
        stmt = stmt.where(Invoice.client_id == client_id)
    stmt = stmt.order_by(Invoice.created_at.desc(), Invoice.id.desc())
    return list(db.scalars(stmt))


def create_invoice(db: Session, data: InvoiceCreate) -> Invoice:
    _validate_refs(db, client_id=data.client_id, vehicle_id=data.vehicle_id)
    invoice = Invoice(
        client_id=data.client_id,
        vehicle_id=data.vehicle_id,
        quote_id=data.quote_id,
        with_vat=data.with_vat,
        vat_rate=data.vat_rate,
        vat_exempt_reason=data.vat_exempt_reason.strip(),
        notes=data.notes.strip(),
        status=InvoiceStatus.DRAFT.value,
    )
    _apply_lines(invoice, data.lines)
    _recalc(invoice)
    _validate_vat(invoice)
    db.add(invoice)
    db.commit()
    return get_invoice(db, invoice.id)  # type: ignore[return-value]


def update_invoice(db: Session, invoice_id: int, data: InvoiceUpdate) -> Invoice:
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise InvoiceValidationError("Invoice not found")
    if invoice.status != InvoiceStatus.DRAFT.value:
        raise InvoiceValidationError("Issued invoices cannot be edited")
    _validate_refs(db, client_id=data.client_id, vehicle_id=data.vehicle_id)
    invoice.client_id = data.client_id
    invoice.vehicle_id = data.vehicle_id
    invoice.quote_id = data.quote_id
    invoice.with_vat = data.with_vat
    invoice.vat_rate = data.vat_rate
    invoice.vat_exempt_reason = data.vat_exempt_reason.strip()
    invoice.notes = data.notes.strip()
    _apply_lines(invoice, data.lines)
    _recalc(invoice)
    _validate_vat(invoice)
    db.commit()
    return get_invoice(db, invoice_id)  # type: ignore[return-value]


def _next_invoice_number(db: Session, year: int) -> str:
    prefix = f"{year}-"
    stmt = (
        select(Invoice.number)
        .where(Invoice.number.like(f"{prefix}%"))
        .order_by(Invoice.number.desc())
        .limit(1)
        .with_for_update()
    )
    # SQLite ignores FOR UPDATE but serializes writes; the unique index is the real guard.
    last = db.scalar(stmt)
    seq = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{seq:03d}"


async def issue_invoice(db: Session, invoice_id: int) -> Invoice:
    invoice = get_invoice(db, invoice_id)
    if invoice is None:
        raise InvoiceValidationError("Invoice not found")
    if invoice.status != InvoiceStatus.DRAFT.value:
        raise InvoiceValidationError("Only draft invoices can be issued")
    if not invoice.lines:
        raise InvoiceValidationError("Invoice must have at least one line")
    _validate_vat(invoice)
    issue_date = _today_madrid()
    invoice.issue_date = issue_date
    invoice.number = _next_invoice_number(db, issue_date.year)
    invoice.status = InvoiceStatus.ISSUED.value
    settings = get_settings()
    settings.ensure_data_dirs()
    output_path = Path(settings.pdf_dir) / "invoices" / f"factura-{invoice.number}.pdf"
    await generate_invoice_pdf(invoice, output_path)
    invoice.pdf_path = str(output_path)
    db.commit()
    if invoice.quote_id:
        quote = quote_service.get_quote(db, invoice.quote_id)
        if quote and quote.status == QuoteStatus.ACCEPTED.value:
            quote_service.mark_quote_invoiced(db, quote.id, invoice_id=invoice.id)
    return get_invoice(db, invoice_id)  # type: ignore[return-value]


def create_rectifying_invoice(db: Session, original_invoice_id: int) -> Invoice:
    original = get_invoice(db, original_invoice_id)
    if original is None:
        raise InvoiceValidationError("Invoice not found")
    if original.status != InvoiceStatus.ISSUED.value:
        raise InvoiceValidationError("Only issued invoices can be rectified")
    data = InvoiceCreate(
        client_id=original.client_id,
        vehicle_id=original.vehicle_id,
        quote_id=original.quote_id,
        with_vat=original.with_vat,
        vat_rate=original.vat_rate,
        vat_exempt_reason=original.vat_exempt_reason,
        notes=f"Rectifica factura {original.number or original.id}",
        lines=[
            {
                "concept": line.concept,
                "quantity": line.quantity,
                "unit_price_cents": line.unit_price_cents,
                "catalog_id": line.catalog_id,
            }
            for line in sorted(original.lines, key=lambda item: item.position)
        ],
    )
    invoice = create_invoice(db, data)
    invoice.rectifies_invoice_id = original.id
    db.commit()
    return get_invoice(db, invoice.id)  # type: ignore[return-value]


def create_invoice_from_quote(db: Session, quote_id: int) -> Invoice:
    quote = quote_service.get_quote(db, quote_id)
    if quote is None:
        raise InvoiceValidationError("Quote not found")
    if quote.status != QuoteStatus.ACCEPTED.value:
        raise InvoiceValidationError("Only accepted quotes can be converted")
    existing = db.scalar(select(Invoice).where(Invoice.quote_id == quote_id))
    if existing is not None:
        return get_invoice(db, existing.id)  # type: ignore[return-value]
    data = InvoiceCreate(
        client_id=quote.client_id,
        vehicle_id=quote.vehicle_id,
        quote_id=quote.id,
        with_vat=quote.with_vat,
        vat_rate=quote.vat_rate,
        vat_exempt_reason="",
        notes=quote.notes,
        lines=[
            {
                "concept": line.concept,
                "quantity": line.quantity,
                "unit_price_cents": line.unit_price_cents,
                "catalog_id": line.catalog_id,
            }
            for line in sorted(quote.lines, key=lambda item: item.position)
        ],
    )
    return create_invoice(db, data)

async def generate_invoice_pdf_file(db: Session, invoice_id: int) -> Invoice:
    invoice = get_invoice(db, invoice_id)
    if invoice is None:
        raise InvoiceValidationError("Invoice not found")
    if invoice.status == InvoiceStatus.ISSUED.value and invoice.pdf_path:
        path = Path(invoice.pdf_path)
        if path.is_file():
            return invoice
    settings = get_settings()
    settings.ensure_data_dirs()
    name = invoice.number or f"borrador-{invoice.id}"
    output_path = Path(settings.pdf_dir) / "invoices" / f"factura-{name}.pdf"
    await generate_invoice_pdf(invoice, output_path)
    if invoice.status != InvoiceStatus.ISSUED.value:
        invoice.pdf_path = str(output_path)
        db.commit()
        db.refresh(invoice)
    return get_invoice(db, invoice_id)  # type: ignore[return-value]

