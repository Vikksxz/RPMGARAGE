from app.utils.money import calc_totals, calc_vat, cents_to_euros, euros_to_cents


def test_cents_to_euros() -> None:
    assert cents_to_euros(123456) == "1.234,56 €"
    assert cents_to_euros(0) == "0,00 €"
    assert cents_to_euros(-1050) == "-10,50 €"


def test_calc_vat_round_half_up() -> None:
    assert calc_vat(11000, 21) == 2310


def test_calc_totals() -> None:
    totals = calc_totals([5000, 6000], with_vat=True, vat_rate=21)
    assert totals == {"subtotal_cents": 11000, "vat_cents": 2310, "total_cents": 13310}

    no_vat = calc_totals([5000, 6000], with_vat=False, vat_rate=21)
    assert no_vat == {"subtotal_cents": 11000, "vat_cents": 0, "total_cents": 11000}


def test_euros_to_cents() -> None:
    assert euros_to_cents("1.234,56") == 123456
    assert euros_to_cents("1234,56") == 123456
    assert euros_to_cents("10") == 1000
    assert euros_to_cents("0,00") == 0
