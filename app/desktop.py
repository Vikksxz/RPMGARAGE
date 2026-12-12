from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

import uvicorn
import webview

from app.config import get_settings
from app.main import create_app

WEBVIEW2_BOOTSTRAPPER_URL = "https://go.microsoft.com/fwlink/p/?LinkId=2124703"


def _free_port(host: str) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def _webview2_installed() -> bool:
    if sys.platform != "win32":
        return True
    # WebView2 runtime client GUIDs (x64/x86)
    keys = [
        r"HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
        r"HKCU\Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
    ]
    for key in keys:
        try:
            r = subprocess.run(
                ["reg", "query", key, "/v", "pv"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if r.returncode == 0 and "pv" in r.stdout.lower():
                return True
        except Exception:
            pass
    # fallback: common install path
    for env in ("ProgramFiles(x86)", "ProgramFiles"):
        base = os.environ.get(env)
        if base:
            p = Path(base) / "Microsoft" / "EdgeWebView" / "Application"
            if p.exists():
                return True
    return False


def _ensure_webview2() -> None:
    if _webview2_installed():
        return
    # download and install bootstrapper (needs internet once)
    tmp = Path(os.environ.get("TEMP", ".")) / "MicrosoftEdgeWebview2Setup.exe"
    try:
        urllib.request.urlretrieve(WEBVIEW2_BOOTSTRAPPER_URL, tmp)
        subprocess.run([str(tmp), "/silent", "/install"], check=False, timeout=300)
    except Exception:
        # continue; webview.start() will show its own error if still missing
        pass
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass


def main() -> None:
    if sys.platform == "win32":
        _ensure_webview2()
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
