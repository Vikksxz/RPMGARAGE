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
DEFAULT_BACKUP = {
    "directory": "",
    "keep": 14,
    "last_auto_backup": "",
}


def _settings_path() -> Path:
    s = get_settings()
    s.ensure_data_dirs()
    return Path(s.data_dir) / "settings.json"


def load_settings() -> dict[str, Any]:
    path = _settings_path()
    if not path.is_file():
        return {"issuer": DEFAULT_ISSUER.copy(), "backup": DEFAULT_BACKUP.copy()}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"issuer": DEFAULT_ISSUER.copy(), "backup": DEFAULT_BACKUP.copy()}
    if not isinstance(data, dict):
        data = {}
    issuer = {**DEFAULT_ISSUER, **(data.get("issuer") or {})}
    backup = {**DEFAULT_BACKUP, **(data.get("backup") or {})}
    try:
        backup["keep"] = max(1, min(365, int(backup.get("keep") or 14)))
    except (TypeError, ValueError):
        backup["keep"] = 14
    backup["directory"] = str(backup.get("directory") or "").strip()
    backup["last_auto_backup"] = str(backup.get("last_auto_backup") or "").strip()
    return {"issuer": issuer, "backup": backup}


def save_settings(data: dict[str, Any]) -> dict[str, Any]:
    path = _settings_path()
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def save_issuer(data: dict[str, str]) -> dict[str, Any]:
    current = load_settings()
    issuer = {**DEFAULT_ISSUER}
    for key in DEFAULT_ISSUER:
        issuer[key] = str(data.get(key) or "").strip()
    if not issuer["name"]:
        issuer["name"] = DEFAULT_ISSUER["name"]
    current["issuer"] = issuer
    return save_settings(current)


def get_issuer() -> dict[str, str]:
    return load_settings()["issuer"]


def get_backup_settings() -> dict[str, Any]:
    return load_settings()["backup"]


def save_backup_settings(directory: str, keep: int | str = 14) -> dict[str, Any]:
    current = load_settings()
    backup = {**DEFAULT_BACKUP, **(current.get("backup") or {})}
    backup["directory"] = str(directory or "").strip()
    try:
        backup["keep"] = max(1, min(365, int(keep or 14)))
    except (TypeError, ValueError):
        backup["keep"] = 14
    current["backup"] = backup
    return save_settings(current)
