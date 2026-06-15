import requests
import json
import logging
import threading
import base64
import os
from sqlalchemy import create_engine, text
from models import engine

# Configure logging
logger = logging.getLogger(__name__)

# CONFIGURATION
# Customer app serves POST /api/sync-menu (see CUSTOMERAPP). Default port 5500.
# Override: set env CUSTOMER_APP_SYNC_URL to full URL, or edit sync_config.json next to this file.
CONFIG_FILE = os.path.join(os.path.dirname(__file__), 'sync_config.json')
DEFAULT_API_URL = 'http://127.0.0.1:5500/api/sync-menu'

def get_api_url():
    env_url = (os.environ.get('CUSTOMER_APP_SYNC_URL') or os.environ.get('CUSTOMER_APP_API_URL') or '').strip()
    if env_url:
        return env_url
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r') as f:
                config = json.load(f)
                return (config.get('api_url') or DEFAULT_API_URL).strip()
    except Exception as e:
        logger.error(f"Error loading sync config: {e}")
    return DEFAULT_API_URL

def get_api_key():
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r') as f:
                config = json.load(f)
                return config.get('api_key', '')
    except Exception as e:
        logger.error(f"Error loading sync config: {e}")
    return ''

CUSTOMER_APP_API_URL = get_api_url()

def fetch_data_from_pos():
    """Fetch all menu data from the current database"""
    try:
        # Use raw_connection to bypass SQLAlchemy text() wrapper which was causing column issues
        connection = engine.raw_connection()
        cursor = connection.cursor()
        
        # 1. Fetch Categories
        # logger.info("Fetching categories for sync...")
        cursor.execute("SELECT id, name FROM fast_food_categories WHERE is_active = 1")
        cat_result = cursor.fetchall()
        categories = [{"id": row[0], "name": row[1]} for row in cat_result]
        
        # 2. Fetch Menu Items
        # logger.info("Fetching menu items for sync...")
        try:
             # Attempt with image
             query = "SELECT id, name, category_id, description, base_price, image_path FROM fast_food_menu_items WHERE is_available = 1"
             cursor.execute(query)
             item_result = cursor.fetchall()
             items = []
             for row in item_result:
                 image_path = row[5]
                 image_data = None
                 image_name = None
                 
                 if image_path and os.path.exists(image_path):
                     try:
                         with open(image_path, "rb") as image_file:
                             image_data = base64.b64encode(image_file.read()).decode('utf-8')
                             image_name = os.path.basename(image_path)
                     except Exception as e:
                         logger.error(f"Error encoding image {image_path}: {e}")

                 items.append({
                     "id": row[0],
                     "name": row[1],
                     "category_id": row[2],
                     "description": row[3],
                     "price": float(row[4]),
                     "image": None, # App will construct image URL
                     "image_data": image_data,
                     "image_name": image_name
                 })
        except Exception as e:
             logger.error(f"Image query failed: {e}")
             # Fallback if image_path doesn't exist
             query = "SELECT id, name, category_id, description, base_price FROM fast_food_menu_items WHERE is_available = 1"
             cursor.execute(query)
             item_result = cursor.fetchall()
             items = []
             for row in item_result:
                 items.append({
                     "id": row[0],
                     "name": row[1],
                     "category_id": row[2],
                     "description": row[3],
                     "price": float(row[4]),
                     "image_data": image_data,
                     "image_name": image_name
                 })
                 
        # 3. Fetch Sizes
        cursor.execute("SELECT id, fast_food_menu_item_id, size_name, base_price FROM fast_food_sizes")
        size_result = cursor.fetchall()
        sizes = []
        for row in size_result:
            sizes.append({
                "id": row[0],
                "menu_item_id": row[1],
                "name": row[2],
                "price": float(row[3])
            })
        
        print(f"[DEBUG] Fetched {len(sizes)} sizes from DB: {sizes}") # Debug print

        cursor.close()
        connection.close()
        return {"categories": categories, "items": items, "sizes": sizes}
        
    except Exception as e:
        logger.error(f"Sync Database Error: {e}")
        return None

def _run_sync():
    """Internal function to run sync logic"""
    try:
        url = get_api_url()
        api_key = get_api_key()
        print(f"[SYNC] Starting sync to: {url}") # Console feedback
        
        data = fetch_data_from_pos()
        if data:
            print(f"[SYNC] Uploading {len(data['items'])} items, {len(data['categories'])} categories, and {len(data['sizes'])} sizes...")
            headers = {}
            if api_key:
                headers['Authorization'] = f'Bearer {api_key}'
            response = requests.post(url, json=data, headers=headers, timeout=30)
            
            if response.status_code == 200:
                msg = "Automatic Menu Sync Successful!"
                logger.info(msg)
                print(f"[SYNC] {msg}")
            else:
                msg = f"Menu Sync Failed. Status: {response.status_code}, Response: {response.text}"
                logger.error(msg)
                print(f"[SYNC] {msg}")
    except Exception as e:
        msg = f"Sync Connection Error: {e}"
        logger.error(msg)
        print(f"[SYNC] {msg}")

def trigger_menu_sync():
    """Trigger the menu sync in a separate thread"""
    print("[SYNC] Triggering sync thread...")
    thread = threading.Thread(target=_run_sync)
    thread.daemon = True
    thread.start()


