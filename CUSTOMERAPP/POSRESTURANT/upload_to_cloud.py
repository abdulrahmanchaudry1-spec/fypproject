import requests
import json
import logging
import threading
import base64
import os
import pymysql
from urllib.parse import quote_plus

# Same endpoint as POS `src/utils/sync_utils.py` — customer app on port 5500 by default

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# CONFIGURATION
DB_CONFIG = {
    'host': '127.0.0.1',
    'port': 3309,
    'user': 'root',
    'password': 'Usman5666!!',
    'database': 'pos_ss',
    'cursorclass': pymysql.cursors.DictCursor
}
CUSTOMER_APP_API_URL = (
    (os.environ.get('CUSTOMER_APP_SYNC_URL') or '').strip()
    or (os.environ.get('CUSTOMER_APP_API_URL') or '').strip()
    or 'http://127.0.0.1:5500/api/sync-menu'
)

def fetch_data_from_pos():
    """Fetch all menu data from the current database"""
    connection = None
    try:
        connection = pymysql.connect(**DB_CONFIG)
        
        with connection.cursor() as cursor:
            # 1. Fetch Categories
            logger.info("Fetching categories...")
            cursor.execute("SELECT id, name FROM fast_food_categories WHERE is_active = 1")
            cat_result = cursor.fetchall()
            categories = [{"id": row['id'], "name": row['name']} for row in cat_result]
            
            # 2. Fetch Menu Items
            logger.info("Fetching menu items...")
            
            # Use specific image_path selection
            query = "SELECT id, name, category_id, description, base_price, image_path FROM fast_food_menu_items WHERE is_available = 1"
            cursor.execute(query)
            item_result = cursor.fetchall()
            
            items = []
            for row in item_result:
                image_path = row['image_path']
                image_data = None
                image_name = None
                
                if image_path and os.path.exists(image_path):
                    try:
                        with open(image_path, "rb") as image_file:
                            image_data = base64.b64encode(image_file.read()).decode('utf-8')
                            image_name = os.path.basename(image_path)
                            logger.info(f"Encoded image for {row['name']}: {len(image_data)} bytes")
                    except Exception as e:
                        logger.error(f"Error encoding image {image_path}: {e}")

                items.append({
                    "id": row['id'],
                    "name": row['name'],
                    "category_id": row['category_id'],
                    "description": row['description'],
                    "price": float(row['base_price']),
                    "image": None,
                    "image_data": image_data,
                    "image_name": image_name
                })

        logger.info(f"Found {len(categories)} categories and {len(items)} items.")
        return {"categories": categories, "items": items}
        
    except Exception as e:
        logger.error(f"Sync Database Error: {e}")
        import traceback
        traceback.print_exc()
        return None
    finally:
        if connection:
            connection.close()

def upload_to_app(data):
    """Upload data to the customer app"""
    try:
        logger.info(f"Uploading to {CUSTOMER_APP_API_URL}...")
        response = requests.post(CUSTOMER_APP_API_URL, json=data, timeout=30) # Increased timeout for images
        
        if response.status_code == 200:
            logger.info("✅ Sync Successful!")
            logger.info(f"Response: {response.json()}")
        else:
            logger.error(f"❌ Sync Failed. Status: {response.status_code}")
            logger.error(f"Response: {response.text}")
    except Exception as e:
        logger.error(f"Sync Connection Error: {e}")

if __name__ == "__main__":
    data = fetch_data_from_pos()
    if data:
        upload_to_app(data)
