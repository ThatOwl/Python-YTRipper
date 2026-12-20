"""Start the local Web UI from the repository's virtual environment."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import webbrowser
from http.client import HTTPConnection, HTTPException
from pathlib import Path

REQUIREMENTS = Path(__file__).resolve().parents[2] / "requirements.txt"


def enabled(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def update_dependencies() -> None:
    print(f"Checking for Python package updates in {sys.prefix}...", flush=True)
    result = subprocess.run([
        sys.executable, "-m", "pip", "install", "--upgrade", "--require-virtualenv",
        "--quiet", "--disable-pip-version-check", "--no-input", "--retries", "1",
        "--timeout", "5", "-r", str(REQUIREMENTS),
    ])
    if result.returncode:
        print("Package update failed. Trying the installed packages.", file=sys.stderr)


def open_when_ready(host: str, port: int, url: str) -> None:
    # Probe the UI directly, independent of proxy settings and download health.
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        connection = HTTPConnection(host, port, timeout=1)
        try:
            connection.request("GET", "/")
            response = connection.getresponse()
            if response.status == 200 and b"Python-YTRipper Web UI" in response.read(4096):
                break
        except (OSError, HTTPException):
            pass  # Uvicorn may still be binding its socket.
        finally:
            connection.close()
        time.sleep(0.25)
    else:
        print(f"Still waiting for the Web UI. Once ready, open {url}", flush=True)
        return

    try:
        if webbrowser.open(url):
            return
    except (OSError, webbrowser.Error):
        pass
    print(f"Could not open a browser automatically. Open {url}", flush=True)


def main() -> None:
    host = os.getenv("YTRIPPER_WEB_HOST", "").strip() or "127.0.0.1"
    try:
        port = int(os.getenv("YTRIPPER_WEB_PORT", "").strip() or "8000")
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        sys.exit("YTRIPPER_WEB_PORT must be a number from 1 to 65535.")

    if enabled("YTRIPPER_WEB_UPDATE", True):
        update_dependencies()

    # Import only after pip has installed or updated the web dependencies.
    try:
        import uvicorn
    except ImportError as exc:
        sys.exit(f"Cannot load Uvicorn ({exc}). Check your connection and restart with updates enabled.")

    browser_host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(host, host)
    address = f"[{browser_host}]" if ":" in browser_host else browser_host
    url = f"http://{address}:{port}/"
    print(f"Starting Web UI at {url}  |  Press Ctrl+C here to stop.", flush=True)
    if enabled("YTRIPPER_WEB_OPEN_BROWSER", True):
        threading.Thread(target=open_when_ready, args=(browser_host, port, url), daemon=True).start()

    uvicorn.run("web.main:app", host=host, port=port, reload=enabled("YTRIPPER_WEB_RELOAD", False))


if __name__ == "__main__":
    main()
