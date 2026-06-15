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
            ip = (getattr(m, "image_path", None) or "").strip() or None
            if ip and os.path.isfile(ip):
                try:
                    with open(ip, "rb") as fh:
                        image_data = base64.b64encode(fh.read()).decode("utf-8")
                    image_name = os.path.basename(ip)
                except OSError as e:
                    logger.warning("Could not read menu image %s: %s", ip, e)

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
