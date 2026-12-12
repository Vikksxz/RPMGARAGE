from __future__ import annotations

from app.schemas.client import ClientCreate, ClientUpdate
from app.schemas.vehicle import VehicleCreate, VehicleUpdate
from app.services import client_service, vehicle_service


def test_client_update_and_archive(db_session) -> None:
    client = client_service.create_client(
        db_session, ClientCreate(full_name="Ana", phone="600")
    )
    updated = client_service.update_client(
        db_session,
        client.id,
        ClientUpdate(full_name="Ana Pérez", phone="611", email=None, notes=""),
    )
    assert updated.full_name == "Ana Pérez"
    assert updated.phone == "611"

    client_service.set_client_archived(db_session, client.id, True)
    assert client_service.list_clients(db_session) == []
    assert len(client_service.list_clients(db_session, include_archived=True)) == 1


def test_vehicle_update_and_archive(db_session) -> None:
    client = client_service.create_client(
        db_session, ClientCreate(full_name="Ana", phone="600")
    )
    v = vehicle_service.create_vehicle(
        db_session, VehicleCreate(client_id=client.id, plate="1234abc", make_model="Seat")
    )
    updated = vehicle_service.update_vehicle(
        db_session,
        v.id,
        VehicleUpdate(
            plate="1234 abc", make_model="Seat Ibiza", year=2010, color=None, last_km=1000
        ),
    )
    assert updated.plate == "1234ABC"
    assert updated.make_model == "Seat Ibiza"

    vehicle_service.set_vehicle_archived(db_session, v.id, True)
    assert vehicle_service.list_vehicles(db_session) == []
    assert len(vehicle_service.list_vehicles(db_session, include_archived=True)) == 1
