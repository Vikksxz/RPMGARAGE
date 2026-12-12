from __future__ import annotations

from fastapi.testclient import TestClient

from app.schemas.service_catalog import ServiceCatalogCreate, ServiceCatalogUpdate
from app.services import service_catalog_service


def test_service_catalog_crud(db_session) -> None:
    item = service_catalog_service.create_service(
        db_session, ServiceCatalogCreate(name="Cambio de aceite", default_price_cents=4500)
    )
    assert item.id is not None
    assert item.active is True

    items = service_catalog_service.list_services(db_session, active_only=True)
    assert [s.name for s in items] == ["Cambio de aceite"]

    updated = service_catalog_service.update_service(
        db_session,
        item.id,
        ServiceCatalogUpdate(name="Cambio de aceite", default_price_cents=5000, active=False),
    )
    assert updated.default_price_cents == 5000
    assert updated.active is False
    assert service_catalog_service.list_services(db_session, active_only=True) == []


def test_service_catalog_api(client: TestClient) -> None:
    res = client.post(
        "/api/v1/catalog/services",
        json={"name": "Alineación", "default_price_cents": 3000, "active": True},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["name"] == "Alineación"

    listed = client.get("/api/v1/catalog/services?active_only=true")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    upd = client.put(
        f"/api/v1/catalog/services/{body['id']}",
        json={"name": "Alineación", "default_price_cents": 3500, "active": True},
    )
    assert upd.status_code == 200
    assert upd.json()["default_price_cents"] == 3500
