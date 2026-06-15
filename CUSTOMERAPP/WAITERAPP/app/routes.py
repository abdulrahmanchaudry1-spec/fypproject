"""
Waiter App Routes - Serves the tablet-optimized web UI
"""
from flask import Blueprint, render_template, session, redirect, url_for, send_from_directory, make_response, send_file
import os

waiter_bp = Blueprint('waiter', __name__)


@waiter_bp.route('/')
def index():
    """Landing / Login page for waiter"""
    if session.get('user_id') and session.get('role') == 'salesperson':
        return redirect(url_for('waiter.dashboard'))
    return render_template('login.html')


@waiter_bp.route('/logout')
def logout():
    """Clear waiter session"""
    session.clear()
    return redirect(url_for('waiter.index'))


@waiter_bp.route('/dashboard')
def dashboard():
    """Main dashboard - shows tables overview"""
    waiter_name = session.get('waiter_name')
    if not session.get('user_id') or session.get('role') != 'salesperson':
        return redirect(url_for('waiter.index'))
    return render_template('dashboard.html', waiter_name=waiter_name)


@waiter_bp.route('/tables')
def tables():
    """Table management view"""
    waiter_name = session.get('waiter_name')
    if not session.get('user_id') or session.get('role') != 'salesperson':
        return redirect(url_for('waiter.index'))
    return render_template('tables.html', waiter_name=waiter_name)


@waiter_bp.route('/new-order')
@waiter_bp.route('/new-order/<int:table_id>')
def new_order(table_id=None):
    """New order view with menu"""
    waiter_name = session.get('waiter_name')
    if not session.get('user_id') or session.get('role') != 'salesperson':
        return redirect(url_for('waiter.index'))
    return render_template('new_order.html', waiter_name=waiter_name, table_id=table_id)


@waiter_bp.route('/orders')
def orders():
    """Active orders view"""
    waiter_name = session.get('waiter_name')
    if not session.get('user_id') or session.get('role') != 'salesperson':
        return redirect(url_for('waiter.index'))
    return render_template('orders.html', waiter_name=waiter_name)


@waiter_bp.route('/order/<int:order_id>')
def order_detail(order_id):
    """Order detail / bill view"""
    waiter_name = session.get('waiter_name')
    if not session.get('user_id') or session.get('role') != 'salesperson':
        return redirect(url_for('waiter.index'))
    return render_template('order_detail.html', waiter_name=waiter_name, order_id=order_id)


# ─── PWA SUPPORT (manifest + service worker) ───────────────────
@waiter_bp.route('/manifest.webmanifest')
def manifest():
    """PWA manifest (keep at root for clean URLs)."""
    static_dir = os.path.join(os.path.dirname(__file__), "static")
    resp = make_response(send_from_directory(static_dir, "manifest.webmanifest"))
    resp.headers["Content-Type"] = "application/manifest+json; charset=utf-8"
    resp.headers["Cache-Control"] = "no-cache"
    return resp


@waiter_bp.route('/sw.js')
def service_worker():
    """
    Service worker must be served from the site root to control the whole app.
    """
    static_dir = os.path.join(os.path.dirname(__file__), "static")
    resp = make_response(send_from_directory(static_dir, "sw.js"))
    resp.headers["Content-Type"] = "application/javascript; charset=utf-8"
    # Avoid aggressive caching of SW file itself; updates should be picked up fast.
    resp.headers["Cache-Control"] = "no-cache"
    return resp


# ─── BRANDING (shared RMS(OT) logo + favicon) ───────────────────────────────
def _shared_pic_path(name: str) -> str:
    # WAITERAPP/app/routes.py -> WAITERAPP/app -> WAITERAPP -> D:/abdul rehman
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    return os.path.join(root, 'POSRESTURANT', 'src', 'views', 'pics', name)


def _brand_master_path() -> str:
    """Single source of truth for ALL branding assets (logo/logo.jpg or logo.jpeg)."""
    d = os.path.dirname(os.path.abspath(__file__))
    for _ in range(8):
        logo_dir = os.path.join(d, 'logo')
        if os.path.isdir(logo_dir):
            for name in ('logo.jpg', 'logo.jpeg', 'logo.JPG', 'logo.JPEG'):
                p = os.path.join(logo_dir, name)
                if os.path.isfile(p):
                    return p
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    return os.path.join(root, 'logo', 'logo.jpeg')


def _brand_image_mimetype(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    return 'image/jpeg' if ext in ('.jpg', '.jpeg') else 'image/png'


@waiter_bp.route('/favicon.ico')
def favicon():
    p = _brand_master_path()
    try:
        from PIL import Image
        import io

        im = Image.open(p).convert('RGBA')
        buf = io.BytesIO()
        im.save(buf, format='ICO', sizes=[(16, 16), (32, 32), (48, 48)])
        buf.seek(0)
        return send_file(buf, mimetype='image/x-icon', max_age=86400)
    except Exception:
        return send_file(p, mimetype=_brand_image_mimetype(p), max_age=86400)


@waiter_bp.route('/brand-logo.png')
def brand_logo():
    p = _brand_master_path()
    return send_file(p, mimetype=_brand_image_mimetype(p), max_age=86400)


@waiter_bp.route('/icons/<path:name>')
def waiter_icons(name):
    """
    Serve PWA icons without bundling files in /static.
    We intentionally map all icon requests to the same RMS logo for now.
    """
    low = (name or '').lower()
    if low.endswith('.ico'):
        return favicon()
    size = None
    if '192' in low:
        size = 192
    elif '512' in low:
        size = 512
    p = _brand_master_path()
    if not size:
        return send_file(p, mimetype=_brand_image_mimetype(p), max_age=86400)
    try:
        from PIL import Image
        import io
        im = Image.open(p).convert('RGBA').resize((size, size), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format='PNG', optimize=True)
        buf.seek(0)
        return send_file(buf, mimetype='image/png', max_age=86400)
    except Exception:
        return send_file(p, mimetype=_brand_image_mimetype(p), max_age=86400)

