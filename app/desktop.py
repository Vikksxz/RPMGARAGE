from __future__ import annotations

import socket
import threading

import uvicorn
import webview

from app.config import get_settings
from app.main import create_app


def _free_port(host: str) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def main() -> None:
    settings = get_settings()
    port = _free_port(settings.host)
    config = uvicorn.Config(create_app(), host=settings.host, port=port, log_level="info")
    server = uvicorn.Server(config)

    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    webview.create_window(settings.app_name, f"http://{settings.host}:{port}")
    webview.start()
    server.should_exit = True
    thread.join(timeout=5)


if __name__ == "__main__":
    main()
