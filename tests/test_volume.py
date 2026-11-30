from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta

from app.schemas.appointment import AppointmentCreate
from app.schemas.client import ClientCreate
from app.schemas.vehicle import VehicleCreate
from app.services import appointment_service, client_service, vehicle_service


def _seed_volume(db, clients: int = 200) -> None:
    base = datetime(2026, 6, 1, 8, 0, tzinfo=UTC)
    for i in range(clients):
        client = client_service.create_client(
            db,
            ClientCreate(full_name=f"Cliente {i:03d}", phone=f"6{i:08d}"),
        )
        vehicle = vehicle_service.create_vehicle(
            db,
            VehicleCreate(
                client_id=client.id,
                plate=f"{i:04d}ABC",
                make_model=f"Modelo {i % 20}",
            ),
        )
        for j in range(2):
            appointment_service.create_appointment(
                db,
                AppointmentCreate(
                    client_id=client.id,
                    vehicle_id=vehicle.id,
                    starts_at=base + timedelta(days=i % 28, hours=j),
                    description=f"Trabajo {i}-{j}",
                ),
            )


def test_volume_200_clients_month(db_session) -> None:
    start = time.perf_counter()
    _seed_volume(db_session, clients=200)
    seed_elapsed = time.perf_counter() - start

    t0 = time.perf_counter()
    clients = client_service.list_clients(db_session)
    clients_elapsed = time.perf_counter() - t0

    t0 = time.perf_counter()
    day_appts = appointment_service.list_appointments(
        db_session, day=datetime(2026, 6, 10, tzinfo=UTC)
    )
    day_elapsed = time.perf_counter() - t0

    t0 = time.perf_counter()
    days = appointment_service.appointment_days_in_month(db_session, 2026, 6)
    month_elapsed = time.perf_counter() - t0

    assert len(clients) == 200
    assert len(day_appts) > 0
    assert days
    assert seed_elapsed < 30
    assert clients_elapsed < 1
    assert day_elapsed < 1
    assert month_elapsed < 1
