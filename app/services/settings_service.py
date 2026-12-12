from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import get_settings

DEFAULT_ISSUER = {
    "name": "RPMGARAGE",
    "tax_id": "",
    "address": "",
    "phone": "",
    "email": "",
}


def _settings_path() -> Path:
    s = get_settings()
    s.ensure_data_dirs()
    return Path(s.data_dir) / "settings.json"


def load_settings() -> dict[str, Any]:
    path = _settings_path()
    if not path.is_file():
        return {"issuer": DEFAULT_ISSUER.copy()}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"issuer": DEFAULT_ISSUER.copy()}
    issuer = {**DEFAULT_ISSUER, **(data.get("issuer") or {})}
    return {"issuer": issuer}


def save_issuer(data: dict[str, str]) -> dict[str, Any]:
    current = load_settings()
    issuer = {**DEFAULT_ISSUER}
    for key in DEFAULT_ISSUER:
        issuer[key] = str(data.get(key) or "").strip()
    if not issuer["name"]:
        issuer["name"] = DEFAULT_ISSUER["name"]
    current["issuer"] = issuer
    path = _settings_path()
    path.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
    return current


def get_issuer() -> dict[str, str]:
    return load_settings()["issuer"]
