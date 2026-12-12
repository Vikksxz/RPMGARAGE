from __future__ import annotations

from pathlib import Path

from app.documents.renderer import render_pdf_to_file
from app.documents.template_engine import render_document_html
from app.models.quote import Quote
from app.utils.money import cents_to_euros
from app.utils.plates import format_plate


def _quote_doc(quote: Quote) -> dict:
    vehicle = quote.vehicle
    client = quote.client
    return {
        "doc_title": "Presupuesto",
        "number": quote.number or f"Borrador #{quote.id}",
        "date": quote.issue_date.strftime("%d/%m/%Y") if quote.issue_date else "—",
        "valid_until": quote.valid_until.strftime("%d/%m/%Y") if quote.valid_until else None,
        "client_name": client.full_name if client else "",
        "client_phone": client.phone if client else "",
        "vehicle_plate": format_plate(vehicle.plate) if vehicle else "",
        "vehicle_model": vehicle.make_model if vehicle else "",
        "lines": [
            {
                "concept": line.concept,
                "quantity": line.quantity,
                "unit_price": cents_to_euros(line.unit_price_cents),
                "total": cents_to_euros(line.line_total_cents),
            }
            for line in sorted(quote.lines, key=lambda item: item.position)
        ],
        "subtotal": cents_to_euros(quote.subtotal_cents),
        "vat": cents_to_euros(quote.vat_cents),
        "total": cents_to_euros(quote.total_cents),
        "vat_label": f"Sí ({quote.vat_rate}%)" if quote.with_vat else "No",
        "vat_reason": "",
        "notes": quote.notes or "",
    }


def build_quote_html(quote: Quote) -> str:
    return render_document_html(_quote_doc(quote))


async def generate_quote_pdf(quote: Quote, output_path: Path) -> Path:
    return await render_pdf_to_file(build_quote_html(quote), output_path)
