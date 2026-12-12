from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient


def test_quote_pdf_api_flow(client: TestClient) -> None:
    c = client.post("/api/v1/clients", json={"full_name": "Ana Pérez", "phone": "600111222"})
    assert c.status_code == 200
    client_id = c.json()["id"]

    v = client.post(
        "/api/v1/vehicles",
        json={"client_id": client_id, "plate": "1234 ABC", "make_model": "Seat Ibiza"},
    )
    assert v.status_code == 200
    vehicle_id = v.json()["id"]

    q = client.post(
        "/api/v1/quotes",
        json={
            "client_id": client_id,
            "vehicle_id": vehicle_id,
            "lines": [{"concept": "Aceite", "quantity": 1, "unit_price_cents": 5000}],
        },
    )
    assert q.status_code == 200
    quote_id = q.json()["id"]
    assert q.json()["number"] is None

    gen = client.post(f"/api/v1/quotes/{quote_id}/pdf")
    assert gen.status_code == 200
    body = gen.json()
    assert body["pdf_path"]
    assert Path(body["pdf_path"]).is_file()

    dl = client.get(f"/api/v1/quotes/{quote_id}/pdf")
    assert dl.status_code == 200
    assert dl.headers["content-type"].startswith("application/pdf")
