from __future__ import annotations

from io import BytesIO

import pytest
from PIL import Image

from app.schemas.client import ClientCreate
from app.schemas.diagnostic import DiagnosticReportCreate
from app.schemas.vehicle import VehicleCreate
from app.services import client_service, diagnostic_service, vehicle_service
from app.utils.images import ImageValidationError, process_diagnostic_photo


def _img_bytes(size=(100, 100), fmt="PNG") -> bytes:
    buf = BytesIO()
    Image.new("RGB", size, color="red").save(buf, format=fmt)
    return buf.getvalue()


def _seed(db):
    c = client_service.create_client(db, ClientCreate(full_name="Ana", phone="600"))
    v = vehicle_service.create_vehicle(
        db, VehicleCreate(client_id=c.id, plate="1234abc", make_model="Seat")
    )
    r = diagnostic_service.create_report(
        db, DiagnosticReportCreate(vehicle_id=v.id, entry_reason="Ruido")
    )
    return r


def test_add_photo_and_limit(db_session, tmp_path) -> None:
    report = _seed(db_session)
    for i in range(20):
        photo = diagnostic_service.add_photo(
            db_session, report.id, _img_bytes(), "image/png", tmp_path
        )
        assert photo.position == i + 1
        assert photo.file_path.endswith(".jpg")

    with pytest.raises(diagnostic_service.DiagnosticValidationError):
        diagnostic_service.add_photo(db_session, report.id, _img_bytes(), "image/png", tmp_path)


def test_process_diagnostic_photo_resizes_and_rejects_invalid_type() -> None:
    processed = process_diagnostic_photo(_img_bytes(size=(3000, 2000), fmt="JPEG"), "image/jpeg")
    with Image.open(BytesIO(processed)) as img:
        assert max(img.size) == 1600

    with pytest.raises(ImageValidationError):
        process_diagnostic_photo(_img_bytes(), "image/gif")
