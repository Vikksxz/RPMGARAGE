from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation


def cents_to_euros(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    whole = cents // 100
    frac = cents % 100
    whole_str = f"{whole:,}".replace(",", ".")
    return f"{sign}{whole_str},{frac:02d} €"


def calc_vat(subtotal_cents: int, vat_rate: int = 21) -> int:
    vat = (Decimal(subtotal_cents) * Decimal(vat_rate) / Decimal(100)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    return int(vat)


def calc_totals(line_totals_cents: list[int], with_vat: bool, vat_rate: int = 21) -> dict[str, int]:
    subtotal = sum(line_totals_cents)
    vat = calc_vat(subtotal, vat_rate) if with_vat else 0
    return {"subtotal_cents": subtotal, "vat_cents": vat, "total_cents": subtotal + vat}


def euros_to_cents(value: str | int | float) -> int:
    if isinstance(value, int):
        return value * 100
    if isinstance(value, float):
        return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    raw = value.strip().replace("€", "").replace(" ", "")
    if not raw:
        raise ValueError("Importe vacío")
    # Accept es-ES (1.234,56) and plain (1234.56 / 1234,56)
    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif "," in raw:
        raw = raw.replace(",", ".")
    if not re.fullmatch(r"-?\d+(\.\d{1,2})?", raw):
        raise ValueError("Formato de importe no válido")
    try:
        amount = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError("Formato de importe no válido") from exc
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
