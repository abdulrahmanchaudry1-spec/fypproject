from flask import Blueprint, request, jsonify, current_app
from .models import db, Category, MenuItem, ItemSize
import os
import base64
from werkzeug.utils import secure_filename

api_bp = Blueprint('api', __name__)

@api_bp.route('/sync-menu', methods=['POST'])
def sync_menu():
    """
    Expects JSON payload:
    {
        "categories": [{"id": 1, "name": "Burgers"}, ...],
        "items": [{"id": 1, "name": "Burger", "price": 10.0, "category_id": 1, "description": "...", "image": "..."}, ...]
    }
    """
    data = request.json
    if not data:
        return jsonify({"error": "No data provided"}), 400
    
    with open("api_debug.log", "a") as log:
         log.write(f"Received Sync Request. Items: {len(data.get('items', []))}, Sizes: {len(data.get('sizes', []))}\n")
         if data.get('sizes'):
             log.write(f"Sample Size: {data.get('sizes')[0]}\n")
        
    try:
        # 1. Clear existing data (Full Sync Strategy)
        # Note: In a real app, you might want more complex merge logic.
        MenuItem.query.delete()
        Category.query.delete()
        ItemSize.query.delete()
        
        # 2. Add Categories
        for cat_data in data.get('categories', []):
            cat = Category(
                id=cat_data['id'],
                name=cat_data['name']
            )
            db.session.add(cat)
            
        db.session.commit() # Commit categories first to ensure FK integrity
        
        # 3. Add Items
        for item_data in data.get('items', []):
            image_url = None
            
            # Handle Image Upload (Base64)
            if item_data.get('image_data') and item_data.get('image_name'):
                try:
                    with open("api_debug.log", "a") as log:
                        log.write(f"Received image: {item_data['image_name']} ({len(item_data['image_data'])} bytes)\n")
                    
                    # Create directory if it doesn't exist
                    images_dir = os.path.join(current_app.root_path, 'static', 'menu_images')
                    os.makedirs(images_dir, exist_ok=True)
                    
                    # Secure filename
                    filename = secure_filename(item_data['image_name'])
                    # Avoid duplicates or overwrite? For sync, overwrite is usually expected or unique names.
                    # We'll just save it.
                    file_path = os.path.join(images_dir, filename)
                    
                    # Decode and save
                    with open(file_path, "wb") as fh:
                        fh.write(base64.b64decode(item_data['image_data']))
                        
                    from flask import url_for
                    image_url = url_for('static', filename=f"menu_images/{filename}")
                except Exception as img_err:
                    print(f"Error saving image for {item_data.get('name')}: {img_err}")
                    # Fallback to provided URL or None
                    image_url = item_data.get('image') if item_data.get('image') and item_data.get('image').startswith(('/', 'http')) else ''

            item = MenuItem(
                id=item_data['id'],
                name=item_data['name'],
                description=item_data.get('description', ''),
                price=float(item_data['price']),
                image=image_url if image_url else item_data.get('image', ''),
                category_id=item_data['category_id']
            )
            db.session.add(item)
            
        db.session.commit()

        # 4. Add Sizes
        for size_data in data.get('sizes', []):
            try:
                # Only add if the related menu item exists (it should, because we just added them, but good check)
                if MenuItem.query.get(size_data['menu_item_id']):
                    size_item = ItemSize(
                        id=size_data['id'],
                        menu_item_id=size_data['menu_item_id'],
                        name=size_data['name'],
                        price=float(size_data['price'])
                    )
                    db.session.add(size_item)
            except Exception as e:
                print(f"Error adding size {size_data}: {e}")
        
        db.session.commit()
        
        return jsonify({"status": "success", "message": "Menu synced successfully"}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500
