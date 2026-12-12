from __future__ import annotations

from fastapi.testclient import TestClient


def test_client_vehicle_api_flow(client: TestClient) -> None:
    c = client.post("/api/v1/clients", json={"full_name": "Ana", "phone": "600111222"})
    assert c.status_code == 200
    cid = c.json()["id"]

    upd = client.put(
        f"/api/v1/clients/{cid}",
        json={"full_name": "Ana Pérez", "phone": "611", "email": None, "notes": ""},
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Ana Pérez"

    v = client.post(
        "/api/v1/vehicles",
        json={"client_id": cid, "plate": "1234 abc", "make_model": "Seat"},
    )
    assert v.status_code == 200
    vid = v.json()["id"]
    assert v.json()["plate"] == "1234ABC"

    v2 = client.put(
        f"/api/v1/vehicles/{vid}",
        json={
            "plate": "1234 abc",
            "make_model": "Seat Ibiza",
            "year": 2010,
            "color": None,
            "last_km": 1000,
        },
    )
    assert v2.status_code == 200
    assert v2.json()["make_model"] == "Seat Ibiza"

    archived = client.post(f"/api/v1/vehicles/{vid}/archive")
    assert archived.status_code == 200
    assert archived.json()["archived"] is True
