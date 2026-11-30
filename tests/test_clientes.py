from fastapi.testclient import TestClient

from app.schemas.client import ClientCreate
from app.schemas.vehicle import VehicleCreate
from app.services import client_service, vehicle_service


def test_search_clients_by_plate(db_session) -> None:
    c = client_service.create_client(db_session, ClientCreate(full_name="Ana", phone="600"))
    vehicle_service.create_vehicle(
        db_session, VehicleCreate(client_id=c.id, plate="1234abc", make_model="Seat")
    )
    results = client_service.list_clients(db_session, q="1234")
    assert [x.id for x in results] == [c.id]


def test_clientes_page(client: TestClient) -> None:
    response = client.get("/clientes")
    assert response.status_code == 200
    assert "Clientes" in response.text
