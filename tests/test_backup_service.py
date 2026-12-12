from __future__ import annotations

from pathlib import Path

from app.config import get_settings
from app.services import backup_service, settings_service


def test_create_backup_and_prune(tmp_path: Path, monkeypatch) -> None:
    data_dir = tmp_path / "data"
    backup_dir = tmp_path / "backups"
    monkeypatch.setenv("RPMGARAGE_DATA_DIR", str(data_dir))

    settings = get_settings()
    settings.ensure_data_dirs()
    # create a db file
    import sqlite3
    conn = sqlite3.connect(str(settings.db_path))
    conn.execute("create table t(x int)")
    conn.execute("insert into t values (1)")
    conn.commit()
    conn.close()
    # some data files
    (settings.photos_dir / "a.txt").write_text("photo", encoding="utf-8")
    (settings.pdf_dir / "b.txt").write_text("pdf", encoding="utf-8")

    settings_service.save_backup_settings(str(backup_dir), keep=2)

    backup_service.create_backup()
    backup_service.create_backup()
    b3 = backup_service.create_backup()

    backups = backup_service.list_backups()
    assert len(backups) == 2
    # newest exists
    assert Path(backups[0]["path"]).exists()
    # db was copied
    copied_db = Path(b3["path"]) / settings.db_name
    assert copied_db.exists()
    conn = sqlite3.connect(str(copied_db))
    row = conn.execute("select x from t").fetchone()
    conn.close()
    assert row == (1,)
    # photos copied
    assert (Path(b3["path"]) / "photos" / "a.txt").exists()
