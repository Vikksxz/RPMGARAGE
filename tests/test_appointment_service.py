from datetime import UTC, datetime

import pytest

from app.models.appointment import AppointmentStatus
from app.schemas.appointment import AppointmentCreate, AppointmentUpdate
from app.schemas.client import ClientCreate
from app.schemas.vehicle import VehicleCreate
from app.services import appointment_service, client_service, vehicle_service


def _seed(db):
    client = client_service.create_client(
        db, ClientCreate(full_name="Ana Pérez", phone="612345678")
    )
    vehicle = vehicle_service.create_vehicle(
        db,
        VehicleCreate(client_id=client.id, plate="1234 abc", make_model="Seat Ibiza"),
    )
    return client, vehicle


def test_create_and_list_today(db_session) -> None:
    client, vehicle = _seed(db_session)
    appt = appointment_service.create_appointment(
        db_session,
        AppointmentCreate(
            client_id=client.id,
            vehicle_id=vehicle.id,
            starts_at=datetime(2026, 5, 10, 8, 0, tzinfo=UTC),
            description="Cambio de aceite",
        ),
    )
    assert appt.status == AppointmentStatus.PENDING.value
    assert appt.vehicle.plate == "1234ABC"

    today = appointment_service.list_appointments(
        db_session, day=datetime(2026, 5, 10, 12, 0, tzinfo=UTC)
    )
    assert [a.id for a in today] == [appt.id]


def test_vehicle_must_belong_to_client(db_session) -> None:
    client, _ = _seed(db_session)
    other = client_service.create_client(
        db_session, ClientCreate(full_name="Luis", phone="600000000")
    )
    other_vehicle = vehicle_service.create_vehicle(
        db_session,
        VehicleCreate(client_id=other.id, plate="5678 def", make_model="Ford Focus"),
    )

    with pytest.raises(appointment_service.AppointmentValidationError):
        appointment_service.create_appointment(
            db_session,
            AppointmentCreate(
                client_id=client.id,
                vehicle_id=other_vehicle.id,
                starts_at=datetime(2026, 5, 10, 9, 0, tzinfo=UTC),
                description="Revisión",
            ),
        )


def test_update_and_status(db_session) -> None:
    client, vehicle = _seed(db_session)
    appt = appointment_service.create_appointment(
        db_session,
        AppointmentCreate(
            client_id=client.id,
            vehicle_id=vehicle.id,
            starts_at=datetime(2026, 5, 10, 10, 0, tzinfo=UTC),
            description="Frenos",
        ),
    )

    updated = appointment_service.update_appointment(
        db_session,
        appt.id,
        AppointmentUpdate(
            client_id=client.id,
            vehicle_id=vehicle.id,
            starts_at=datetime(2026, 5, 10, 11, 0, tzinfo=UTC),
            description="Frenos y neumáticos",
            status=AppointmentStatus.CONFIRMED,
        ),
    )
    assert updated.description == "Frenos y neumáticos"
    assert updated.status == AppointmentStatus.CONFIRMED.value

    done = appointment_service.set_appointment_status(
        db_session, appt.id, AppointmentStatus.COMPLETED
    )
    assert done.status == AppointmentStatus.COMPLETED.value


def test_appointment_days_in_month(db_session) -> None:
    client, vehicle = _seed(db_session)
    appointment_service.create_appointment(
        db_session,
        AppointmentCreate(
            client_id=client.id,
            vehicle_id=vehicle.id,
            starts_at=datetime(2026, 5, 10, 8, 0, tzinfo=UTC),
            description="A",
        ),
    )
    appointment_service.create_appointment(
        db_session,
        AppointmentCreate(
            client_id=client.id,
            vehicle_id=vehicle.id,
            starts_at=datetime(2026, 5, 22, 8, 0, tzinfo=UTC),
            description="B",
        ),
    )
    days = appointment_service.appointment_days_in_month(db_session, 2026, 5)
    assert days == {10, 22}
