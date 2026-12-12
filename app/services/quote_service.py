from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.documents.quote import generate_quote_pdf
from app.models.client import Client
from app.models.quote import Quote, QuoteStatus
from app.models.quote_line import QuoteLine
from app.models.vehicle import Vehicle
from app.schemas.quote import QuoteCreate, QuoteUpdate
from app.utils.money import calc_totals

MADRID = ZoneInfo("Europe/Madrid")
QUOTE_PREFIX = "PRE"
DEFAULT_VALID_DAYS = 15


class QuoteValidationError(ValueError):
    pass


def _today_madrid() -> date:
    return datetime.now(UTC).astimezone(MADRID).date()


def _default_valid_until() -> date:
    return _today_madrid() + timedelta(days=DEFAULT_VALID_DAYS)


def _validate_refs(db: Session, *, client_id: int, vehicle_id: int) -> None:
    client = db.get(Client, client_id)
    if client is None:
        raise QuoteValidationError("Client not found")
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise QuoteValidationError("Vehicle not found")
    if vehicle.client_id != client_id:
        raise QuoteValidationError("Vehicle does not belong to client")


def _apply_lines(quote: Quote, lines_data: list) -> None:
    quote.lines.clear()
    for idx, line in enumerate(lines_data, start=1):
        concept = line.concept.strip()
        if not concept:
            raise QuoteValidationError("Line concept is required")
        line_total = line.quantity * line.unit_price_cents
        quote.lines.append(
            QuoteLine(
                position=idx,
                concept=concept,
                quantity=line.quantity,
                unit_price_cents=line.unit_price_cents,
                line_total_cents=line_total,
                catalog_id=line.catalog_id,
            )
        )


def _recalc(quote: Quote) -> None:
    totals = calc_totals(
        [line.line_total_cents for line in quote.lines], quote.with_vat, quote.vat_rate
    )
    quote.subtotal_cents = totals["subtotal_cents"]
    quote.vat_cents = totals["vat_cents"]
    quote.total_cents = totals["total_cents"]


def get_quote(db: Session, quote_id: int) -> Quote | None:
    stmt = (
        select(Quote)
        .options(selectinload(Quote.lines), selectinload(Quote.client), selectinload(Quote.vehicle))
        .where(Quote.id == quote_id)
    )
    return db.scalar(stmt)


def list_quotes(
    db: Session, *, vehicle_id: int | None = None, client_id: int | None = None
) -> list[Quote]:
    stmt = select(Quote).options(
        selectinload(Quote.lines), selectinload(Quote.client), selectinload(Quote.vehicle)
    )
    if vehicle_id is not None:
        stmt = stmt.where(Quote.vehicle_id == vehicle_id)
    if client_id is not None:
        stmt = stmt.where(Quote.client_id == client_id)
    stmt = stmt.order_by(Quote.created_at.desc(), Quote.id.desc())
    return list(db.scalars(stmt))


def create_quote(db: Session, data: QuoteCreate) -> Quote:
    _validate_refs(db, client_id=data.client_id, vehicle_id=data.vehicle_id)
    quote = Quote(
        client_id=data.client_id,
        vehicle_id=data.vehicle_id,
        appointment_id=data.appointment_id,
        diagnostic_report_id=data.diagnostic_report_id,
        with_vat=data.with_vat,
        vat_rate=data.vat_rate,
        notes=data.notes.strip(),
        valid_until=data.valid_until or _default_valid_until(),
        status=QuoteStatus.DRAFT.value,
    )
    _apply_lines(quote, data.lines)
    _recalc(quote)
    db.add(quote)
    db.commit()
    return get_quote(db, quote.id)  # type: ignore[return-value]


def _editable(quote: Quote) -> bool:
    return quote.status in {QuoteStatus.DRAFT.value, QuoteStatus.ISSUED.value}


def update_quote(db: Session, quote_id: int, data: QuoteUpdate) -> Quote:
    quote = db.get(Quote, quote_id)
    if quote is None:
        raise QuoteValidationError("Quote not found")
    if not _editable(quote):
        raise QuoteValidationError("Quote cannot be edited")
    _validate_refs(db, client_id=data.client_id, vehicle_id=data.vehicle_id)
    quote.client_id = data.client_id
    quote.vehicle_id = data.vehicle_id
    quote.appointment_id = data.appointment_id
    quote.diagnostic_report_id = data.diagnostic_report_id
    quote.with_vat = data.with_vat
    quote.vat_rate = data.vat_rate
    quote.notes = data.notes.strip()
    quote.valid_until = data.valid_until or quote.valid_until
    quote.pdf_path = None
    _apply_lines(quote, data.lines)
    _recalc(quote)
    db.commit()
    return get_quote(db, quote_id)  # type: ignore[return-value]


def _next_quote_number(db: Session, year: int) -> str:
    prefix = f"{QUOTE_PREFIX}-{year}-"
    stmt = (
        select(Quote.number)
        .where(Quote.number.like(f"{prefix}%"))
        .order_by(Quote.number.desc())
        .limit(1)
    )
    last = db.scalar(stmt)
    seq = int(last.rsplit("-", 1)[1]) + 1 if last else 1
    return f"{prefix}{seq:03d}"


def issue_quote(db: Session, quote_id: int) -> Quote:
    quote = db.get(Quote, quote_id)
    if quote is None:
        raise QuoteValidationError("Quote not found")
    if quote.status != QuoteStatus.DRAFT.value:
        raise QuoteValidationError("Only draft quotes can be issued")
    if not quote.lines:
        raise QuoteValidationError("Quote must have at least one line")
    issue_date = _today_madrid()
    quote.issue_date = issue_date
    if quote.valid_until is None:
        quote.valid_until = issue_date + timedelta(days=DEFAULT_VALID_DAYS)
    quote.number = _next_quote_number(db, issue_date.year)
    quote.status = QuoteStatus.ISSUED.value
    db.commit()
    return get_quote(db, quote_id)  # type: ignore[return-value]


def set_quote_status(db: Session, quote_id: int, status: QuoteStatus) -> Quote:
    quote = db.get(Quote, quote_id)
    if quote is None:
        raise QuoteValidationError("Quote not found")
    allowed = {
        QuoteStatus.ISSUED.value: {QuoteStatus.ACCEPTED.value, QuoteStatus.REJECTED.value},
        QuoteStatus.ACCEPTED.value: set(),
        QuoteStatus.REJECTED.value: set(),
        QuoteStatus.DRAFT.value: set(),
        QuoteStatus.INVOICED.value: set(),
    }
    if status.value not in allowed.get(quote.status, set()):
        raise QuoteValidationError("Invalid status transition")
    quote.status = status.value
    db.commit()
    return get_quote(db, quote_id)  # type: ignore[return-value]


def mark_quote_invoiced(db: Session, quote_id: int, invoice_id: int | None = None) -> Quote:
    quote = db.get(Quote, quote_id)
    if quote is None:
        raise QuoteValidationError("Quote not found")
    if quote.status != QuoteStatus.ACCEPTED.value:
        raise QuoteValidationError("Only accepted quotes can be invoiced")
    quote.status = QuoteStatus.INVOICED.value
    quote.invoice_id = invoice_id
    db.commit()
    return get_quote(db, quote_id)  # type: ignore[return-value]


def quote_is_expired(quote: Quote) -> bool:
    return (
        quote.status == QuoteStatus.ISSUED.value
        and quote.valid_until is not None
        and quote.valid_until < _today_madrid()
    )


def build_invoice_draft_data(quote: Quote) -> dict:
    if quote.status != QuoteStatus.ACCEPTED.value:
        raise QuoteValidationError("Only accepted quotes can be converted")
    return {
        "client_id": quote.client_id,
        "vehicle_id": quote.vehicle_id,
        "appointment_id": quote.appointment_id,
        "quote_id": quote.id,
        "with_vat": quote.with_vat,
        "vat_rate": quote.vat_rate,
        "notes": quote.notes,
        "lines": [
            {
                "concept": line.concept,
                "quantity": line.quantity,
                "unit_price_cents": line.unit_price_cents,
                "catalog_id": line.catalog_id,
            }
            for line in sorted(quote.lines, key=lambda item: item.position)
        ],
    }


async def generate_quote_pdf_file(db: Session, quote_id: int) -> Quote:
    quote = get_quote(db, quote_id)
    if quote is None:
        raise QuoteValidationError("Quote not found")
    settings = get_settings()
    settings.ensure_data_dirs()
    name = quote.number or f"borrador-{quote.id}"
    output_path = Path(settings.pdf_dir) / "quotes" / f"presupuesto-{name}.pdf"
    await generate_quote_pdf(quote, output_path)
    quote.pdf_path = str(output_path)
    db.commit()
    db.refresh(quote)
    return quote
