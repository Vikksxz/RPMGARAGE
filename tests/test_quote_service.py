from datetime import date

import pytest

from app.models.quote import QuoteStatus
from app.schemas.client import ClientCreate
from app.schemas.quote import QuoteCreate, QuoteLineIn, QuoteUpdate
from app.schemas.vehicle import VehicleCreate
from app.services import client_service, quote_service, vehicle_service


def _seed(db):
    client = client_service.create_client(
        db, ClientCreate(full_name="Ana Pérez", phone="612345678")
    )
    vehicle = vehicle_service.create_vehicle(
        db, VehicleCreate(client_id=client.id, plate="1234 abc", make_model="Seat Ibiza")
    )
    return client, vehicle


def _line(concept="Aceite", qty=1, cents=5000):
    return QuoteLineIn(concept=concept, quantity=qty, unit_price_cents=cents)


def test_create_quote_calculates_totals(db_session, monkeypatch) -> None:
    monkeypatch.setattr(quote_service, "_today_madrid", lambda: date(2026, 5, 10))
    client, vehicle = _seed(db_session)
    quote = quote_service.create_quote(
        db_session,
        QuoteCreate(
            client_id=client.id,
            vehicle_id=vehicle.id,
            lines=[_line(qty=1, cents=5000), _line(concept="Filtro", qty=1, cents=6000)],
        ),
    )
    assert quote.status == QuoteStatus.DRAFT.value
    assert quote.number is None
    assert quote.subtotal_cents == 11000
    assert quote.vat_cents == 2310
    assert quote.total_cents == 13310
    assert quote.valid_until == date(2026, 5, 25)


def test_issue_assigns_correlative_number(db_session, monkeypatch) -> None:
    monkeypatch.setattr(quote_service, "_today_madrid", lambda: date(2026, 3, 1))
    client, vehicle = _seed(db_session)
    q1 = quote_service.create_quote(
        db_session, QuoteCreate(client_id=client.id, vehicle_id=vehicle.id, lines=[_line()])
    )
    q2 = quote_service.create_quote(
        db_session, QuoteCreate(client_id=client.id, vehicle_id=vehicle.id, lines=[_line()])
    )
    q1 = quote_service.issue_quote(db_session, q1.id)
    q2 = quote_service.issue_quote(db_session, q2.id)
    assert q1.number == "PRE-2026-001"
    assert q2.number == "PRE-2026-002"
    assert q1.status == QuoteStatus.ISSUED.value


def test_issue_requires_draft_and_lines(db_session, monkeypatch) -> None:
    monkeypatch.setattr(quote_service, "_today_madrid", lambda: date(2026, 1, 1))
    client, vehicle = _seed(db_session)
    empty = quote_service.create_quote(
        db_session, QuoteCreate(client_id=client.id, vehicle_id=vehicle.id, lines=[])
    )
    with pytest.raises(quote_service.QuoteValidationError):
        quote_service.issue_quote(db_session, empty.id)

    quote = quote_service.create_quote(
        db_session, QuoteCreate(client_id=client.id, vehicle_id=vehicle.id, lines=[_line()])
    )
    quote_service.issue_quote(db_session, quote.id)
    with pytest.raises(quote_service.QuoteValidationError):
        quote_service.issue_quote(db_session, quote.id)


def test_issued_quote_can_be_edited_but_accepted_cannot(db_session, monkeypatch) -> None:
    monkeypatch.setattr(quote_service, "_today_madrid", lambda: date(2026, 1, 1))
    client, vehicle = _seed(db_session)
    quote = quote_service.create_quote(
        db_session,
        QuoteCreate(client_id=client.id, vehicle_id=vehicle.id, lines=[_line(cents=1000)]),
    )
    quote = quote_service.issue_quote(db_session, quote.id)
    updated = quote_service.update_quote(
        db_session,
        quote.id,
        QuoteUpdate(
            client_id=client.id,
            vehicle_id=vehicle.id,
            with_vat=False,
            lines=[_line(cents=2000)],
        ),
    )
    assert updated.total_cents == 2000
    assert updated.vat_cents == 0

    quote_service.set_quote_status(db_session, quote.id, QuoteStatus.ACCEPTED)
    with pytest.raises(quote_service.QuoteValidationError):
        quote_service.update_quote(
            db_session,
            quote.id,
            QuoteUpdate(client_id=client.id, vehicle_id=vehicle.id, lines=[_line(cents=3000)]),
        )


def test_status_transitions_and_invoice_mark(db_session, monkeypatch) -> None:
    monkeypatch.setattr(quote_service, "_today_madrid", lambda: date(2026, 1, 1))
    client, vehicle = _seed(db_session)
    quote = quote_service.create_quote(
        db_session, QuoteCreate(client_id=client.id, vehicle_id=vehicle.id, lines=[_line()])
    )
    quote_service.issue_quote(db_session, quote.id)
    quote = quote_service.set_quote_status(db_session, quote.id, QuoteStatus.ACCEPTED)
    assert quote.status == QuoteStatus.ACCEPTED.value

    invoiced = quote_service.mark_quote_invoiced(db_session, quote.id, invoice_id=99)
    assert invoiced.status == QuoteStatus.INVOICED.value
    assert invoiced.invoice_id == 99

    with pytest.raises(quote_service.QuoteValidationError):
        quote_service.mark_quote_invoiced(db_session, quote.id, invoice_id=100)


def test_vehicle_must_belong_to_client(db_session, monkeypatch) -> None:
    monkeypatch.setattr(quote_service, "_today_madrid", lambda: date(2026, 1, 1))
    client, _ = _seed(db_session)
    other = client_service.create_client(
        db_session, ClientCreate(full_name="Luis", phone="600000000")
    )
    other_vehicle = vehicle_service.create_vehicle(
        db_session, VehicleCreate(client_id=other.id, plate="5678 def", make_model="Ford Focus")
    )
    with pytest.raises(quote_service.QuoteValidationError):
        quote_service.create_quote(
            db_session,
            QuoteCreate(client_id=client.id, vehicle_id=other_vehicle.id, lines=[_line()]),
        )


def test_quote_is_expired(db_session, monkeypatch) -> None:
    monkeypatch.setattr(quote_service, "_today_madrid", lambda: date(2026, 1, 1))
    client, vehicle = _seed(db_session)
    quote = quote_service.create_quote(
        db_session,
        QuoteCreate(
            client_id=client.id,
            vehicle_id=vehicle.id,
            valid_until=date(2026, 1, 2),
            lines=[_line()],
        ),
    )
    quote = quote_service.issue_quote(db_session, quote.id)
    monkeypatch.setattr(quote_service, "_today_madrid", lambda: date(2026, 1, 3))
    assert quote_service.quote_is_expired(quote) is True


def test_build_invoice_draft_data(db_session, monkeypatch) -> None:
    monkeypatch.setattr(quote_service, "_today_madrid", lambda: date(2026, 1, 1))
    client, vehicle = _seed(db_session)
    quote = quote_service.create_quote(
        db_session,
        QuoteCreate(
            client_id=client.id,
            vehicle_id=vehicle.id,
            with_vat=True,
            lines=[_line("Aceite", 2, 1500)],
            notes="Obs",
        ),
    )
    quote_service.issue_quote(db_session, quote.id)
    with pytest.raises(quote_service.QuoteValidationError):
        quote_service.build_invoice_draft_data(quote)
    quote_service.set_quote_status(db_session, quote.id, QuoteStatus.ACCEPTED)
    data = quote_service.build_invoice_draft_data(quote)
    assert data["quote_id"] == quote.id
    assert data["with_vat"] is True
    assert data["lines"][0]["concept"] == "Aceite"
    assert data["lines"][0]["quantity"] == 2


def test_generate_quote_pdf_file(db_session, monkeypatch, tmp_path) -> None:
    import asyncio
    from pathlib import Path

    monkeypatch.setenv("RPMGARAGE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(quote_service, "_today_madrid", lambda: date(2026, 1, 1))
    client, vehicle = _seed(db_session)
    quote = quote_service.create_quote(
        db_session,
        QuoteCreate(
            client_id=client.id,
            vehicle_id=vehicle.id,
            lines=[_line("Aceite", 1, 5000)],
        ),
    )
    result = asyncio.run(quote_service.generate_quote_pdf_file(db_session, quote.id))
    assert result.pdf_path is not None
    assert Path(result.pdf_path).is_file()
    assert Path(result.pdf_path).name == f"presupuesto-borrador-{quote.id}.pdf"
