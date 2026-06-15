"""
Waiter Tab App - Restaurant Order Management System
Runs on local network, accessible from tablets and mobile devices.

Usage:
    python run.py

Access from tablets on the same network:
    http://<your-computer-ip>:5050

Find your IP address:
    Windows: ipconfig
    Mac/Linux: ifconfig
"""
from app import create_app
import socket
import os

app = create_app()

def get_local_ip():
    """Get the local IP address for network access"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

if __name__ == '__main__':
    local_ip = get_local_ip()
    port = 5050

    # Optional HTTPS for PWA installability on phones/tablets over LAN.
    # Most mobile browsers require a secure context (HTTPS) for service worker + install prompt.
    use_https = os.getenv("WAITERAPP_USE_HTTPS", "").strip() in ("1", "true", "True", "yes", "YES")
    cert_file = os.getenv("SSL_CERT_FILE", "").strip()
    key_file = os.getenv("SSL_KEY_FILE", "").strip()
    ssl_context = None
    ssl_mode = "OFF"

    if use_https:
        if cert_file and key_file and os.path.exists(cert_file) and os.path.exists(key_file):
            ssl_context = (cert_file, key_file)
            ssl_mode = "ON (cert/key)"
        else:
            # Quick dev-only certificate. Not trusted on other devices unless you install/trust the cert.
            # Still useful for local testing.
            ssl_context = "adhoc"
            ssl_mode = "ON (adhoc dev cert)"
    
    print("=" * 60)
    print("  RMS(OT) WAITER TAB - Restaurant Order System")
    print("=" * 60)
    scheme = "https" if ssl_context else "http"
    print(f"\n  Local:    {scheme}://localhost:{port}")
    print(f"  Network:  {scheme}://{local_ip}:{port}")
    print(f"\n  HTTPS:    {ssl_mode}")
    print(f"\n  Share this URL with tablets on the same WiFi network")
    print(f"  Connected to POS Database (MySQL)")
    print("=" * 60)
    
    # IMPORTANT:
    # - debug reloader can restart the server mid-request, which looks like net::ERR_CONNECTION_RESET on tablets.
    # - default to stable (no reloader). Enable debug only via env var.
    debug_mode = os.getenv("WAITERAPP_DEBUG", "").strip().lower() in ("1", "true", "yes", "on")

    app.run(
        host='0.0.0.0',  # Accessible from all network interfaces
        port=port,
        debug=debug_mode,
        use_reloader=debug_mode,
        threaded=True,
        ssl_context=ssl_context
    )

