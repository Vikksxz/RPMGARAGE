from __future__ import annotations

import re


def normalize_plate(value: str) -> str:
    return re.sub(r"[\s-]+", "", value).upper()


def format_plate(value: str) -> str:
    normalized = normalize_plate(value)
    if len(normalized) == 7 and normalized[:4].isdigit() and normalized[4:].isalpha():
        return f"{normalized[:4]} {normalized[4:]}"
    return normalized
