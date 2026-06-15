"""
Push fast-food menu from the shared POS MySQL DB to the mobile CUSTOMERAPP (POST /api/sync-menu).
Matches payload shape used by POSRESTURANT/src/utils/sync_utils.py.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import sys
import threading
from typing import Any, Dict, Optional, Tuple

import requests

logger = logging.getLogger(__name__)

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
_FLASK_ROOT = os.path.abspath(os.path.join(_APP_DIR, ".."))
_REPO_ROOT = os.path.abspath(os.path.join(_FLASK_ROOT, ".."))
_POS_SRC = os.path.join(_REPO_ROOT, "POSRESTURANT", "src")
_SYNC_CONFIG = os.path.join(_POS_SRC, "utils", "sync_config.json")

if _POS_SRC not in sys.path:
    sys.path.insert(0, _POS_SRC)

DEFAULT_SYNC_URL = "http://127.0.0.1:5500/api/sync-menu"


def get_sync_url() -> str:
    env = (os.environ.get("CUSTOMER_APP_SYNC_URL") or os.environ.get("CUSTOMER_APP_API_URL") or "").strip()
    if env:
        return env
    try:
        if os.path.isfile(_SYNC_CONFIG):
            with open(_SYNC_CONFIG, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            u = (cfg.get("api_url") or "").strip()
            if u:
                return u
    except Exception as e:
        logger.warning("Could not read sync_config.json: %s", e)
    return DEFAULT_SYNC_URL


def get_sync_api_key() -> str:
    try:
        if os.path.isfile(_SYNC_CONFIG):
            with open(_SYNC_CONFIG, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            return (cfg.get("api_key") or "").strip()
    except Exception:
        pass
    env = (os.environ.get("CUSTOMER_APP_SYNC_API_KEY") or "").strip()
    return env


def _resolve_menu_image_path(image_path: str) -> str:
    """Resolve legacy and current image paths stored in the DB."""
    ip = image_path.strip()
    if not ip:
        return ''
    if os.path.isabs(ip):
        return ip

    normalized = ip.replace('\\', '/').lstrip('/')
    if normalized.startswith('http://') or normalized.startswith('https://'):
        return ''

    candidates = []
    # Standard current paths under flask_pos/app/static
    candidates.append(os.path.join(_FLASK_ROOT, 'app', 'static', *normalized.split('/')))
    candidates.append(os.path.join(_FLASK_ROOT, 'app', *normalized.split('/')))
    candidates.append(os.path.join(_FLASK_ROOT, *normalized.split('/')))

    # Legacy style paths under the flask_pos root folder
    candidates.append(os.path.join(_FLASK_ROOT, 'static', *normalized.split('/')))
    candidates.append(os.path.join(_FLASK_ROOT, 'static', 'uploads', *normalized.split('/')))
    candidates.append(os.path.join(_FLASK_ROOT, 'app', 'static', 'uploads', *normalized.split('/')))

    if normalized.startswith('uploads/'):
        candidates.append(os.path.join(_FLASK_ROOT, 'app', 'static', *normalized.split('/')))
        candidates.append(os.path.join(_FLASK_ROOT, 'app', 'static', 'uploads', *normalized.split('/')))
    if normalized.startswith('static/'):
        candidates.append(os.path.join(_FLASK_ROOT, 'app', *normalized.split('/')))
    if normalized.startswith('app/static/'):
        candidates.append(os.path.join(_FLASK_ROOT, 'app', *normalized.split('/')[1:]))
    if normalized.startswith('flask_pos/app/static/'):
        candidates.append(os.path.join(_FLASK_ROOT, *normalized.split('/')[3:]))

    # Repo-wide fallback locations
    candidates.append(os.path.join(_REPO_ROOT, *normalized.split('/')))
    candidates.append(os.path.join(_REPO_ROOT, 'flask_pos', *normalized.split('/')))
    candidates.append(os.path.join(_REPO_ROOT, 'POSRESTURANT', *normalized.split('/')))
    candidates.append(os.path.join(_POS_SRC, *normalized.split('/')))

    basename = os.path.basename(normalized)
    if basename:
        candidates.extend([
            os.path.join(_FLASK_ROOT, 'app', 'static', 'uploads', 'menu', basename),
            os.path.join(_FLASK_ROOT, 'app', 'static', 'uploads', basename),
            os.path.join(_FLASK_ROOT, 'app', 'static', 'menu_images', basename),
            os.path.join(_FLASK_ROOT, 'static', 'uploads', 'menu', basename),
            os.path.join(_FLASK_ROOT, 'static', 'uploads', basename),
            os.path.join(_FLASK_ROOT, 'static', 'menu_images', basename),
            os.path.join(_REPO_ROOT, 'POSRESTURANT', 'src', 'views', 'pics', basename),
            os.path.join(_REPO_ROOT, 'POSRESTURANT', basename),
        ])

    for candidate in candidates:
        if os.path.isfile(candidate):
            return os.path.normpath(candidate)

    return os.path.normpath(os.path.join(_FLASK_ROOT, 'app', 'static', *normalized.split('/')))


def build_customer_sync_payload() -> Optional[Dict[str, Any]]:
    """Categories (active), items (available), sizes — same JSON as PyQt sync_utils."""
    from models import FastFoodCategory, FastFoodMenuItem, FastFoodSize, SessionLocal

    session = SessionLocal()
    try:
        cats = session.query(FastFoodCategory).filter_by(is_active=True).all()
        categories = [{"id": c.id, "name": c.name} for c in cats]

        items_rows = session.query(FastFoodMenuItem).filter_by(is_available=True).all()
        item_ids = {m.id for m in items_rows}
        items = []
        for m in items_rows:
            image_data = None
            image_name = None
            ip = (getattr(m, "image_path", None) or getattr(m, "thumbnail_path", None) or "").strip() or None
            if ip:
                full_path = _resolve_menu_image_path(ip)
                if os.path.isfile(full_path):
                    try:
                        with open(full_path, "rb") as fh:
                            image_data = base64.b64encode(fh.read()).decode("utf-8")
                        image_name = os.path.basename(full_path)
                    except OSError as e:
                        logger.warning("Could not read menu image %s: %s", full_path, e)
                else:
                    logger.warning("Menu image file not found for sync: %s", full_path)

            desc = getattr(m, "description", None) or ""
            items.append(
                {
                    "id": m.id,
                    "name": m.name,
                    "category_id": m.category_id,
                    "description": desc,
                    "price": float(m.base_price or 0),
                    "image": None,
                    "image_data": image_data,
                    "image_name": image_name,
                }
            )

        sizes = []
        for s in session.query(FastFoodSize).all():
            if s.fast_food_menu_item_id not in item_ids:
                continue
            sizes.append(
                {
                    "id": s.id,
                    "menu_item_id": s.fast_food_menu_item_id,
                    "name": s.size_name,
                    "price": float(s.base_price or 0),
                }
            )

        return {"categories": categories, "items": items, "sizes": sizes}
    except Exception as e:
        logger.exception("build_customer_sync_payload: %s", e)
        return None
    finally:
        session.close()


def run_customer_menu_sync() -> Tuple[bool, str]:
    """Build payload and POST to customer app. Returns (ok, message)."""
    url = get_sync_url()
    data = build_customer_sync_payload()
    if data is None:
        return False, "Could not read menu from database."
    if not data.get("items") and not data.get("categories"):
        return False, "No menu data to sync (empty categories/items)."

    headers = {"Content-Type": "application/json"}
    key = get_sync_api_key()
    if key:
        headers["Authorization"] = f"Bearer {key}"

    try:
        r = requests.post(url, json=data, headers=headers, timeout=120)
    except requests.RequestException as e:
        msg = f"Connection error: {e}"
        logger.error(msg)
        return False, msg

    if r.status_code == 200:
        return True, "Menu synced to customer app."
    try:
        body = r.text[:500]
    except Exception:
        body = ""
    msg = f"HTTP {r.status_code}: {body}"
    logger.error("Customer app sync failed: %s", msg)
    return False, msg


def trigger_customer_sync_async() -> None:
    """Fire-and-forget sync after menu edits (does not block the HTTP response)."""

    def _run():
        ok, message = run_customer_menu_sync()
        if ok:
            logger.info("[CUSTOMER SYNC] %s", message)
        else:
            logger.warning("[CUSTOMER SYNC] %s", message)

    t = threading.Thread(target=_run, daemon=True)
    t.start()


def receive_customer_order(order_data: Dict[str, Any]) -> Tuple[bool, str]:
    """Receive and process order from customer app. Creates customer if not exists, stores order permanently."""
    from models import Customer, FastFoodOrder, FastFoodOrderItem, FastFoodMenuItem, FastFoodSize, SessionLocal
    from datetime import datetime

    session = SessionLocal()
    try:
        # Extract customer data
        customer_phone = order_data.get('customer_phone', '').strip()
        customer_name = order_data.get('customer_name', '').strip() or 'Customer'
        customer_address = order_data.get('customer_address', '').strip()
        order_type = order_data.get('order_type', 'delivery')
        payment_method = order_data.get('payment_method', 'cash')
        items = order_data.get('items', [])

        if not customer_phone:
            return False, "Customer phone is required for login and order."

        if not items:
            return False, "No items in order."

        # Find or create customer permanently in DB
        customer = session.query(Customer).filter_by(phone=customer_phone).first()
        if not customer:
            # Create new customer using phone for login
            customer = Customer(
                name=customer_name,
                phone=customer_phone,
                address=customer_address,
                category='customer'  # Ensure it's stored as customer
            )
            session.add(customer)
            session.flush()  # Get ID
            logger.info("Created new customer: %s (%s)", customer_name, customer_phone)
        else:
            # Update name/address if provided
            if customer_name and customer.name != customer_name:
                customer.name = customer_name
            if customer_address and customer.address != customer_address:
                customer.address = customer_address

        # Generate order number
        order_number = f"ORD-{datetime.now().strftime('%Y%m%d')}-{customer.id:04d}"

        # Calculate totals
        subtotal = 0.0
        order_items = []

        for item in items:
            menu_item_id = item.get('menu_item_id')
            size_name = item.get('size', '').strip()
            quantity = item.get('quantity', 1)
            custom_instructions = item.get('custom_instructions', '').strip()

            menu_item = session.query(FastFoodMenuItem).get(menu_item_id)
            if not menu_item:
                continue

            if size_name:
                size = session.query(FastFoodSize).filter_by(
                    fast_food_menu_item_id=menu_item_id,
                    size_name=size_name
                ).first()
                if size:
                    unit_price = float(size.base_price or 0)
                else:
                    unit_price = float(menu_item.base_price or 0)
            else:
                unit_price = float(menu_item.base_price or 0)

            total_price = unit_price * quantity
            subtotal += total_price

            order_items.append({
                'menu_item_id': menu_item_id,
                'size': size_name,
                'quantity': quantity,
                'unit_price': unit_price,
                'total_price': total_price,
                'custom_instructions': custom_instructions
            })

        # Assume some defaults for now
        discount_amount = 0.0
        tax_amount = subtotal * 0.15  # 15% tax
        delivery_fee = 100.0 if order_type == 'delivery' else 0.0
        additional_charges = 0.0
        total_amount = subtotal + tax_amount + delivery_fee + additional_charges - discount_amount

        # Create order
        order = FastFoodOrder(
            order_number=order_number,
            customer_id=customer.id,
            customer_name=customer.name,
            customer_phone=customer.phone,
            customer_address=customer.address,
            order_type=order_type,
            payment_method=payment_method,
            subtotal=subtotal,
            discount_amount=discount_amount,
            tax_amount=tax_amount,
            delivery_fee=delivery_fee,
            additional_charges=additional_charges,
            total_amount=total_amount,
            order_status='pending',
            payment_status='pending'
        )
        session.add(order)
        session.flush()

        # Create order items
        for item_data in order_items:
            order_item = FastFoodOrderItem(
                order_id=order.id,
                fast_food_menu_item_id=item_data['menu_item_id'],
                size=item_data['size'],
                quantity=item_data['quantity'],
                unit_price=item_data['unit_price'],
                total_price=item_data['total_price'],
                custom_instructions=item_data['custom_instructions']
            )
            session.add(order_item)

        session.commit()
        logger.info("Received order %s from customer %s", order_number, customer_phone)
        return True, f"Order {order_number} received successfully."

    except Exception as e:
        session.rollback()
        logger.exception("Error receiving customer order: %s", e)
        return False, f"Error processing order: {str(e)}"
    finally:
        session.close()
