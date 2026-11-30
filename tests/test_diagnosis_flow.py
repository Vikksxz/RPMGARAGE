from __future__ import annotations

from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from app.schemas.client import ClientCreate
from app.schemas.vehicle import VehicleCreate
from app.services import client_service, vehicle_service


def _img_bytes(fmt="PNG", size=(100, 100)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", size, color="blue").save(buf, format=fmt)
    return buf.getvalue()


def _seed(db_session):
    c = client_service.create_client(db_session, ClientCreate(full_name="Ana", phone="600"))
    v = vehicle_service.create_vehicle(
        db_session, VehicleCreate(client_id=c.id, plate="1234abc", make_model="Seat")
    )
    return c, v


def test_diagnosis_full_api_flow(client: TestClient, db_session) -> None:
    _, v = _seed(db_session)
    create = client.post(
        "/api/v1/diagnostics",
        json={
            "vehicle_id": v.id,
            "km": 12000,
            "entry_reason": "Ruido",
            "findings": "Pastillas gastadas",
            "recommended_work": "Cambiar pastillas",
            "customer_notes": "Avisar antes",
            "status": "draft",
        },
    )
    assert create.status_code == 200
    report = create.json()
    rid = report["id"]
    assert report["status"] == "draft"

    up = client.put(
        f"/api/v1/diagnostics/{rid}",
        json={**report, "findings": "Pastillas y discos", "status": "draft"},
    )
    assert up.status_code == 200
    assert up.json()["findings"] == "Pastillas y discos"

    files = {"file": ("foto.png", _img_bytes(), "image/png")}
    photo = client.post(f"/api/v1/diagnostics/{rid}/photos", files=files)
    assert photo.status_code == 200
    assert photo.json()["position"] == 1

    got = client.get(f"/api/v1/diagnostics/{rid}")
    assert got.status_code == 200
    assert len(got.json()["photos"]) == 1

    listed = client.get(f"/api/v1/vehicles/{v.id}/diagnostics")
    assert listed.status_code == 200
    assert [r["id"] for r in listed.json()] == [rid]


def test_diagnosis_page_flow(client: TestClient, db_session) -> None:
    _, v = _seed(db_session)
    new_page = client.get("/diagnosticos/nuevo")
    assert new_page.status_code == 200

    create = client.post(
        "/diagnosticos",
        data={
            "vehicle_id": str(v.id),
            "km": "1000",
            "entry_reason": "Vibración",
            "findings": "",
            "recommended_work": "",
            "customer_notes": "",
            "status": "draft",
        },
        follow_redirects=False,
    )
    assert create.status_code == 303
    loc = create.headers["location"]
    assert "/diagnosticos/" in loc

    page = client.get(loc)
    assert page.status_code == 200
    assert "Vibración" in page.text


def _heic_bytes() -> bytes:
    import pillow_heif

    pillow_heif.register_heif_opener()
    buf = BytesIO()
    Image.new("RGB", (120, 80), color="green").save(buf, format="HEIF")
    return buf.getvalue()


def test_diagnosis_heic_upload_supported(client: TestClient, db_session) -> None:
    _, v = _seed(db_session)
    rid = client.post(
        "/api/v1/diagnostics",
        json={"vehicle_id": v.id, "entry_reason": "HEIC"},
    ).json()["id"]
    files = {"file": ("foto.heic", _heic_bytes(), "image/heic")}
    res = client.post(f"/api/v1/diagnostics/{rid}/photos", files=files)
    assert res.status_code == 200
    assert res.json()["position"] == 1


def test_diagnosis_photo_delete_and_caption(client: TestClient, db_session) -> None:
    _, v = _seed(db_session)
    rid = client.post("/api/v1/diagnostics", json={"vehicle_id": v.id, "entry_reason": "X"}).json()[
        "id"
    ]
    photo = client.post(
        f"/api/v1/diagnostics/{rid}/photos",
        files={"file": ("foto.png", _img_bytes(), "image/png")},
    ).json()
    pid = photo["id"]

    cap = client.patch(f"/api/v1/diagnostics/{rid}/photos/{pid}?caption=Frontal")
    assert cap.status_code == 200
    assert cap.json()["caption"] == "Frontal"

    deleted = client.delete(f"/api/v1/diagnostics/{rid}/photos/{pid}")
    assert deleted.status_code == 200
    got = client.get(f"/api/v1/diagnostics/{rid}")
    assert len(got.json()["photos"]) == 0


def test_diagnosis_photo_reorder(client: TestClient, db_session) -> None:
    _, v = _seed(db_session)
    rid = client.post("/api/v1/diagnostics", json={"vehicle_id": v.id, "entry_reason": "X"}).json()[
        "id"
    ]
    ids = []
    for _ in range(3):
        p = client.post(
            f"/api/v1/diagnostics/{rid}/photos",
            files={"file": ("foto.png", _img_bytes(), "image/png")},
        ).json()
        ids.append(p["id"])

    new_order = list(reversed(ids))
    res = client.put(f"/api/v1/diagnostics/{rid}/photos/reorder", json={"photo_ids": new_order})
    assert res.status_code == 200
    assert res.json()["photo_ids"] == new_order

    got = client.get(f"/api/v1/diagnostics/{rid}").json()
    assert [p["id"] for p in got["photos"]] == new_order
    assert [p["position"] for p in got["photos"]] == [1, 2, 3]


def test_diagnosis_pdf_generation(client: TestClient, db_session) -> None:
    from pathlib import Path

    _, v = _seed(db_session)
    rid = client.post(
        "/api/v1/diagnostics",
        json={"vehicle_id": v.id, "entry_reason": "Ruido", "findings": "Frenos"},
    ).json()["id"]
    res = client.post(f"/api/v1/diagnostics/{rid}/pdf")
    assert res.status_code == 200
    body = res.json()
    assert body["pdf_path"]
    assert Path(body["pdf_path"]).is_file()

    dl = client.get(f"/api/v1/diagnostics/{rid}/pdf")
    assert dl.status_code == 200
    assert dl.headers["content-type"].startswith("application/pdf")
