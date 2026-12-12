from __future__ import annotations

from pathlib import Path

from app.documents.renderer import render_pdf_to_file
from app.documents.template_engine import render_document_html
from app.models.invoice import Invoice
from app.utils.money import cents_to_euros
from app.utils.plates import format_plate


def _invoice_doc(invoice: Invoice) -> dict:
    vehicle = invoice.vehicle
    client = invoice.client
    rectifies = None
    if invoice.rectifies_invoice_id:
        rectifies = f"#{invoice.rectifies_invoice_id}"
        original = getattr(invoice, "rectifies_invoice", None)
        if original and original.number:
            rectifies = original.number
    return {
        "doc_title": "Factura rectificativa" if invoice.rectifies_invoice_id else "Factura",
        "number": invoice.number or f"Borrador #{invoice.id}",
        "date": invoice.issue_date.strftime("%d/%m/%Y") if invoice.issue_date else "—",
        "valid_until": None,
        "rectifies": rectifies,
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
            for line in sorted(invoice.lines, key=lambda item: item.position)
        ],
        "subtotal": cents_to_euros(invoice.subtotal_cents),
        "vat": cents_to_euros(invoice.vat_cents),
        "total": cents_to_euros(invoice.total_cents),
        "vat_label": f"Sí ({invoice.vat_rate}%)" if invoice.with_vat else "No",
        "vat_reason": ("" if invoice.with_vat else (invoice.vat_exempt_reason or "")),
        "notes": invoice.notes or "",
    }


def build_invoice_html(invoice: Invoice) -> str:
    return render_document_html(_invoice_doc(invoice))


async def generate_invoice_pdf(invoice: Invoice, output_path: Path) -> Path:
    return await render_pdf_to_file(build_invoice_html(invoice), output_path)
