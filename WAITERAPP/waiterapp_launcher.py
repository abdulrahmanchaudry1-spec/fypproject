"""
Waiter App (Flask) launcher for a packaged Windows .exe.

- Starts the web server on port 5050 (same as run.py)
- Opens the app automatically in the default browser

Build (one-file exe) is provided in build_onefile.bat
"""

from __future__ import annotations

import os
import socket
import threading
import time
import webbrowser

from app import create_app


def get_local_ip() -> str:
    """Get the local IP address for network access (best effort)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def open_browser_when_ready(url: str, delay_s: float = 1.2) -> None:
    """
    Give the server a moment to start, then open the URL.
    (We keep it simple; this avoids 'nothing happens' when users double-click the exe.)
    """

    def _open():
        time.sleep(delay_s)
        try:
            webbrowser.open(url, new=1)
        except Exception:
            pass

    threading.Thread(target=_open, daemon=True).start()


def main() -> None:
    app = create_app()

    port = int(os.getenv("WAITERAPP_PORT", "5050"))
    host = os.getenv("WAITERAPP_HOST", "0.0.0.0").strip() or "0.0.0.0"

    # Optional HTTPS (same env vars as run.py)
    use_https = os.getenv("WAITERAPP_USE_HTTPS", "").strip() in ("1", "true", "True", "yes", "YES")
    cert_file = os.getenv("SSL_CERT_FILE", "").strip()
    key_file = os.getenv("SSL_KEY_FILE", "").strip()
    ssl_context = None
    if use_https:
        if cert_file and key_file and os.path.exists(cert_file) and os.path.exists(key_file):
            ssl_context = (cert_file, key_file)
        else:
            ssl_context = "adhoc"

    scheme = "https" if ssl_context else "http"
    local_ip = get_local_ip()

    # Open browser to localhost for the machine running the exe
    open_browser_when_ready(f"{scheme}://localhost:{port}")

    print("=" * 60)
    print("  WAITER TAB APP - Restaurant Order System")
    print("=" * 60)
    print(f"\n  Local:    {scheme}://localhost:{port}")
    print(f"  Network:  {scheme}://{local_ip}:{port}")
    print("\n  Tip: if this is a one-file .exe, it will keep running while the app is open.")
    print("=" * 60)

    # Prefer a production WSGI server if installed; fall back to Flask dev server.
    try:
        from waitress import serve  # type: ignore

        serve(app, host=host, port=port)
    except Exception:
        app.run(host=host, port=port, debug=False, ssl_context=ssl_context)


if __name__ == "__main__":
    main()


