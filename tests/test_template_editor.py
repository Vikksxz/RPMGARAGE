from __future__ import annotations

from fastapi.testclient import TestClient

from app.documents.template_engine import load_layout, render_document_html


def test_layout_save_rejects_missing_mandatory_blocks(client: TestClient) -> None:
    res = client.post(
        "/ajustes/plantilla/layout",
        json={
            "version": 1,
            "blocks": [{"id": "notes", "type": "notes", "x": 1, "y": 1, "w": 10, "h": 10}],
        },
    )
    assert res.status_code == 400
    assert "obligatorios" in res.json()["error"]


def test_layout_save_and_preview(client: TestClient) -> None:
    layout = load_layout()
    for b in layout["blocks"]:
        if b["type"] == "issuer":
            b["x"] = 20
    res = client.post("/ajustes/plantilla/layout", json=layout)
    assert res.status_code == 200
    assert res.json()["ok"] is True

    preview = client.get("/ajustes/plantilla/preview?kind=invoice")
    assert preview.status_code == 200
    assert "María López García" in preview.text
    assert "1234 ABC" in preview.text


def test_render_hides_invisible_block() -> None:
    layout = load_layout()
    for b in layout["blocks"]:
        if b["type"] == "notes":
            b["visible"] = False
    doc = {
        "doc_title": "Factura",
        "number": "2026-001",
        "date": "01/01/2026",
        "lines": [],
        "subtotal": "0,00 €",
        "vat": "0,00 €",
        "total": "0,00 €",
        "vat_label": "Sí (21%)",
    }
    html = render_document_html(doc, layout)
    assert "Notas" not in html
