from __future__ import annotations

from pathlib import Path

import pytest

from app.models.quote import QuoteStatus
from app.schemas.client import ClientCreate
from app.schemas.invoice import InvoiceCreate, InvoiceLineIn, InvoiceUpdate
from app.schemas.quote import QuoteCreate, QuoteLineIn
from app.schemas.vehicle import VehicleCreate
from app.services import client_service, invoice_service, quote_service, vehicle_service


def _seed(db_session):
    client = client_service.create_client(
        db_session, ClientCreate(full_name="Ana", phone="600111222")
    )
    vehicle = vehicle_service.create_vehicle(
        db_session,
        VehicleCreate(client_id=client.id, plate="1234 ABC", make_model="Seat Ibiza"),
    )
    return client, vehicle


def _invoice_data(client_id: int, vehicle_id: int, **kw):
    base = dict(
        client_id=client_id,
        vehicle_id=vehicle_id,
        with_vat=True,
        vat_rate=21,
        vat_exempt_reason="",
        notes="",
        lines=[InvoiceLineIn(concept="Mano de obra", quantity=2, unit_price_cents=5000)],
    )
    base.update(kw)
    return InvoiceCreate(**base)


def test_invoice_totals_and_numbering(db_session, monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("RPMGARAGE_DATA_DIR", str(tmp_path / "data"))
    client, vehicle = _seed(db_session)

    inv = invoice_service.create_invoice(db_session, _invoice_data(client.id, vehicle.id))
    assert inv.status == "draft"
    assert inv.number is None
    assert inv.subtotal_cents == 10000
    assert inv.vat_cents == 2100
    assert inv.total_cents == 12100

    # issue assigns number and generates PDF
    import asyncio

    issued = asyncio.run(invoice_service.issue_invoice(db_session, inv.id))
    assert issued.status == "issued"
    assert issued.number is not None
    assert issued.number.endswith("-001")
    assert issued.issue_date is not None
    assert issued.pdf_path is not None
    assert Path(issued.pdf_path).is_file()

    # second invoice gets next number same year
    inv2 = invoice_service.create_invoice(db_session, _invoice_data(client.id, vehicle.id))
    issued2 = asyncio.run(invoice_service.issue_invoice(db_session, inv2.id))
    assert issued2.number.endswith("-002")


def test_invoice_no_vat_requires_reason(db_session) -> None:
    client, vehicle = _seed(db_session)
    with pytest.raises(invoice_service.InvoiceValidationError, match="reason"):
        invoice_service.create_invoice(
            db_session,
            _invoice_data(client.id, vehicle.id, with_vat=False, vat_exempt_reason=""),
        )

    inv = invoice_service.create_invoice(
        db_session,
        _invoice_data(
            client.id, vehicle.id, with_vat=False, vat_exempt_reason="Operación exenta"
        ),
    )
    assert inv.vat_cents == 0
    assert inv.total_cents == 10000
    assert inv.vat_exempt_reason == "Operación exenta"


def test_issued_invoice_cannot_be_edited(db_session, monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("RPMGARAGE_DATA_DIR", str(tmp_path / "data"))
    client, vehicle = _seed(db_session)
    inv = invoice_service.create_invoice(db_session, _invoice_data(client.id, vehicle.id))

    import asyncio

    asyncio.run(invoice_service.issue_invoice(db_session, inv.id))

    with pytest.raises(invoice_service.InvoiceValidationError, match="cannot be edited"):
        invoice_service.update_invoice(
            db_session,
            inv.id,
            InvoiceUpdate(
                client_id=client.id,
                vehicle_id=vehicle.id,
                with_vat=True,
                vat_rate=21,
                vat_exempt_reason="",
                notes="changed",
                lines=[InvoiceLineIn(concept="X", quantity=1, unit_price_cents=100)],
            ),
        )


def test_quote_to_invoice_conversion(db_session, monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("RPMGARAGE_DATA_DIR", str(tmp_path / "data"))
    client, vehicle = _seed(db_session)
    quote = quote_service.create_quote(
        db_session,
        QuoteCreate(
            client_id=client.id,
            vehicle_id=vehicle.id,
            with_vat=True,
            vat_rate=21,
            lines=[QuoteLineIn(concept="Cambio aceite", quantity=1, unit_price_cents=4500)],
        ),
    )
    quote_service.issue_quote(db_session, quote.id)
    quote_service.set_quote_status(db_session, quote.id, QuoteStatus.ACCEPTED)

    inv = invoice_service.create_invoice_from_quote(db_session, quote.id)
    assert inv.quote_id == quote.id
    assert inv.status == "draft"
    assert inv.total_cents == quote.total_cents
    assert len(inv.lines) == 1
    assert inv.lines[0].concept == "Cambio aceite"

    # idempotent: same quote returns same draft
    inv2 = invoice_service.create_invoice_from_quote(db_session, quote.id)
    assert inv2.id == inv.id

    # issuing invoice marks quote invoiced
    import asyncio

    asyncio.run(invoice_service.issue_invoice(db_session, inv.id))
    refreshed = quote_service.get_quote(db_session, quote.id)
    assert refreshed is not None
    assert refreshed.status == QuoteStatus.INVOICED.value
    assert refreshed.invoice_id == inv.id


def test_rectifying_invoice(db_session, monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("RPMGARAGE_DATA_DIR", str(tmp_path / "data"))
    client, vehicle = _seed(db_session)
    inv = invoice_service.create_invoice(db_session, _invoice_data(client.id, vehicle.id))
    import asyncio

    issued = asyncio.run(invoice_service.issue_invoice(db_session, inv.id))
    rect = invoice_service.create_rectifying_invoice(db_session, issued.id)
    assert rect.status == "draft"
    assert rect.rectifies_invoice_id == issued.id
    assert rect.total_cents == issued.total_cents
    assert len(rect.lines) == 1
    assert "Rectifica" in rect.notes

    # rectificativa can be issued and gets next number
    issued_rect = asyncio.run(invoice_service.issue_invoice(db_session, rect.id))
    assert issued_rect.number.endswith("-002")
    assert issued_rect.rectifies_invoice_id == issued.id
