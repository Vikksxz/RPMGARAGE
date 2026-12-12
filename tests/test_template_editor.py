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


def test_render_paginates_lines_and_keeps_totals_last() -> None:
    layout = load_layout()
    lines = [
        {"concept": f"Línea {i}", "quantity": 1, "unit_price": "1,00 €", "total": "1,00 €"}
        for i in range(40)
    ]
    doc = {
        "doc_title": "Factura",
        "number": "2026-001",
        "date": "01/01/2026",
        "client_name": "A",
        "client_phone": "",
        "vehicle_plate": "1234 ABC",
        "vehicle_model": "Seat",
        "lines": lines,
        "subtotal": "40,00 €",
        "vat": "8,40 €",
        "total": "48,40 €",
        "vat_label": "Sí (21%)",
        "notes": "ok",
    }
    html = render_document_html(doc, layout)
    assert html.count('<div class="page">') >= 2
    assert html.count('class="totals"') == 1
    assert "Línea 1" in html
    assert "Línea 39" in html


def test_logo_upload_adds_block_and_preview(client: TestClient) -> None:
    import io

    from PIL import Image

    img = Image.new("RGB", (100, 50), (255, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    res = client.post(
        "/ajustes/plantilla/logo",
        files={"file": ("logo.png", buf.getvalue(), "image/png")},
    )
    assert res.status_code == 200
    assert res.json()["ok"] is True

    layout = load_layout()
    assert any(b["type"] == "logo" for b in layout["blocks"])

    preview = client.get("/ajustes/plantilla/preview?kind=invoice")
    assert preview.status_code == 200
    assert "data:image/" in preview.text


def test_lines_block_column_widths_render() -> None:
    layout = load_layout()
    for b in layout["blocks"]:
        if b["type"] == "lines":
            b["col_qty"] = 22
            b["col_price"] = 30
            b["col_total"] = 30
            b["row_pad"] = 3
    doc = {
        "doc_title": "Factura",
        "number": "2026-001",
        "date": "01/01/2026",
        "lines": [{"concept": "Test", "quantity": 1, "unit_price": "1,00 €", "total": "1,00 €"}],
        "subtotal": "1,00 €",
        "vat": "0,21 €",
        "total": "1,21 €",
        "vat_label": "Sí (21%)",
    }
    html = render_document_html(doc, layout)
    assert "colgroup" in html
    assert "--row-pad:3" in html


def test_logo_svg_upload_is_sanitized(client: TestClient) -> None:
    svg = b'''<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">
    <script>alert(1)</script>
    <a href="javascript:alert(1)"><text x="0" y="10" onclick="alert(1)">X</text></a>
    </svg>'''
    res = client.post(
        "/ajustes/plantilla/logo",
        files={"file": ("logo.svg", svg, "image/svg+xml")},
    )
    assert res.status_code == 200
    layout = load_layout()
    logo = next(b for b in layout["blocks"] if b["type"] == "logo")
    # stored file is sanitized
    from app.config import get_settings
    data = (get_settings().data_dir / "templates" / logo["image"]).read_bytes().decode("utf-8")
    assert "<script" not in data.lower()
    assert "onclick" not in data.lower()
    assert "javascript:" not in data.lower()
