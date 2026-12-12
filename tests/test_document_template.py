from __future__ import annotations

from app.documents.template_engine import load_layout, render_document_html


def test_layout_has_required_blocks() -> None:
    layout = load_layout()
    types = {b["type"] for b in layout["blocks"]}
    for required in {"issuer", "doc_meta", "client", "lines", "totals"}:
        assert required in types


def test_render_document_html_contains_key_data() -> None:
    html = render_document_html(
        {
            "doc_title": "Factura",
            "number": "2026-001",
            "date": "12/12/2026",
            "valid_until": None,
            "rectifies": "2026-000",
            "client_name": "Cliente Prueba",
            "client_phone": "600111222",
            "vehicle_plate": "1234 ABC",
            "vehicle_model": "Seat Ibiza",
            "lines": [
                {"concept": "Aceite", "quantity": 1, "unit_price": "45,00 €", "total": "45,00 €"}
            ],
            "subtotal": "45,00 €",
            "vat": "9,45 €",
            "total": "54,45 €",
            "vat_label": "Sí (21%)",
            "vat_reason": "",
            "notes": "Nota",
        }
    )
    assert "Factura" in html
    assert "2026-001" in html
    assert "Cliente Prueba" in html
    assert "1234 ABC" in html
    assert "54,45" in html
    assert "Rectifica" in html
