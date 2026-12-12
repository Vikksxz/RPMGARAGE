from __future__ import annotations

from fastapi.testclient import TestClient


def test_appointment_api_flow(client: TestClient) -> None:
    c = client.post("/api/v1/clients", json={"full_name": "Ana", "phone": "600111222"})
    assert c.status_code == 200
    client_id = c.json()["id"]

    v = client.post(
        "/api/v1/vehicles",
        json={"client_id": client_id, "plate": "1234 ABC", "make_model": "Seat Ibiza"},
    )
    assert v.status_code == 200
    vehicle_id = v.json()["id"]

    a = client.post(
        "/api/v1/appointments",
        json={
            "client_id": client_id,
            "vehicle_id": vehicle_id,
            "starts_at": "2026-05-10T10:00:00",
            "description": "Cambio de aceite",
            "status": "pending",
        },
    )
    assert a.status_code == 200
    appt_id = a.json()["id"]

    listed = client.get("/api/v1/appointments?day=2026-05-10")
    assert listed.status_code == 200
    assert [x["id"] for x in listed.json()] == [appt_id]

    status = client.patch(f"/api/v1/appointments/{appt_id}/status?status=completed")
    assert status.status_code == 200
    assert status.json()["status"] == "completed"


def test_citas_page_renders(client: TestClient) -> None:
    res = client.get("/?day=2026-05-10")
    assert res.status_code == 200
    assert "Agenda" in res.text
