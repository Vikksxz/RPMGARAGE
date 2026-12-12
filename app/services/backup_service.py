from __future__ import annotations

import shutil
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.services import settings_service


def _timestamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%d-%H%M%S")


def _backup_root() -> Path | None:
    cfg = settings_service.get_backup_settings()
    directory = str(cfg.get("directory") or "").strip()
    if not directory:
        return None
    return Path(directory)


def _copy_tree_if_exists(src: Path, dst: Path) -> None:
    if src.exists():
        shutil.copytree(src, dst, dirs_exist_ok=True)


def create_backup(*, auto: bool = False) -> dict[str, Any]:
    settings = get_settings()
    settings.ensure_data_dirs()
    root = _backup_root()
    if root is None:
        raise ValueError("No hay carpeta de copias configurada.")

    root.mkdir(parents=True, exist_ok=True)
    base = _timestamp()
    target = root / base
    n = 1
    while target.exists():
        target = root / f"{base}-{n}"
        n += 1
    target.mkdir(parents=True, exist_ok=False)

    # DB backup via SQLite API
    db_target = target / settings.db_name
    src = sqlite3.connect(str(settings.db_path))
    dst = sqlite3.connect(str(db_target))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    # data folders
    _copy_tree_if_exists(settings.photos_dir, target / "photos")
    _copy_tree_if_exists(settings.pdf_dir, target / "pdf")
    _copy_tree_if_exists(settings.templates_dir, target / "templates")

    # keep last N
    cfg = settings_service.get_backup_settings()
    keep = int(cfg.get("keep") or 14)
    _prune_backups(root, keep=keep)

    # mark auto backup time
    if auto:
        current = settings_service.load_settings()
        current.setdefault("backup", {})
        current["backup"]["last_auto_backup"] = datetime.now(UTC).isoformat()
        settings_service.save_settings(current)

    return {"path": str(target), "created_at": datetime.now(UTC).isoformat()}


def _prune_backups(root: Path, *, keep: int) -> None:
    if keep < 1:
        keep = 1
    dirs = sorted([p for p in root.iterdir() if p.is_dir()], key=lambda p: p.name)
    for old in dirs[:-keep]:
        shutil.rmtree(old, ignore_errors=True)


def maybe_run_auto_backup() -> dict[str, Any] | None:
    cfg = settings_service.get_backup_settings()
    if not str(cfg.get("directory") or "").strip():
        return None
    last = str(cfg.get("last_auto_backup") or "").strip()
    if last:
        try:
            last_dt = datetime.fromisoformat(last)
            if last_dt.tzinfo is None:
                last_dt = last_dt.replace(tzinfo=UTC)
            if datetime.now(UTC) - last_dt < timedelta(hours=24):
                return None
        except ValueError:
            pass
    try:
        return create_backup(auto=True)
    except Exception:
        # never block app startup
        return None


def list_backups() -> list[dict[str, Any]]:
    root = _backup_root()
    if root is None or not root.exists():
        return []
    items = []
    for p in sorted(root.iterdir(), key=lambda x: x.name, reverse=True):
        if p.is_dir():
            items.append({"name": p.name, "path": str(p)})
    return items
