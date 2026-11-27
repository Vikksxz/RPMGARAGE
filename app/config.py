from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _default_data_dir() -> Path:
    local_app_data = os.getenv("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "RPMGARAGE"
    return Path.home() / ".local" / "share" / "RPMGARAGE"


@dataclass(frozen=True)
class Settings:
    app_name: str = "RPMGARAGE"
    host: str = "127.0.0.1"
    port: int = 0
    data_dir: Path = _default_data_dir()
    db_name: str = "rpmgarage.db"

    @property
    def db_path(self) -> Path:
        return self.data_dir / self.db_name

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.db_path.as_posix()}"

    @property
    def photos_dir(self) -> Path:
        return self.data_dir / "photos"

    @property
    def pdf_dir(self) -> Path:
        return self.data_dir / "pdf"

    @property
    def templates_dir(self) -> Path:
        return self.data_dir / "templates"

    def ensure_data_dirs(self) -> None:
        for path in (self.data_dir, self.photos_dir, self.pdf_dir, self.templates_dir):
            path.mkdir(parents=True, exist_ok=True)


def get_settings() -> Settings:
    data_dir = os.getenv("RPMGARAGE_DATA_DIR")
    if data_dir:
        return Settings(data_dir=Path(data_dir))
    return Settings()
