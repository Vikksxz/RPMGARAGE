from app.utils.plates import format_plate, normalize_plate


def test_normalize_plate() -> None:
    assert normalize_plate(" 1234-abc ") == "1234ABC"
    assert normalize_plate("ab 12 34 cd") == "AB1234CD"


def test_format_plate() -> None:
    assert format_plate("1234abc") == "1234 ABC"
    assert format_plate("AB1234CD") == "AB1234CD"
