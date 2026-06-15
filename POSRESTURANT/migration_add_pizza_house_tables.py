# Migration script to add fast food restaurant management tables
# This script transforms the existing POS system into a fast food restaurant management system

import os
import sys
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import logging
from sqlalchemy import inspect

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database configuration
DATABASE_URL = os.getenv('DATABASE_URL', 'mysql+pymysql://root:Usman5666!!@localhost/pos_ss')

def create_fast_food_tables():
    """Create all fast food restaurant management tables"""
    try:
        engine = create_engine(DATABASE_URL)
        
        with engine.connect() as connection:
            # 1. Create Fast Food Categories table
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS fast_food_categories (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) UNIQUE NOT NULL,
                    description TEXT,
                    display_order INT DEFAULT 0,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
            """))
            
            # 2. Create Ingredient Categories table
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS ingredient_categories (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) UNIQUE NOT NULL,
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
            """))
            
            # 3. Create Ingredients table
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS ingredients (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) UNIQUE NOT NULL,
                    code VARCHAR(50) UNIQUE,
                    description TEXT,
                    category_id INT NOT NULL,
                    current_stock FLOAT NOT NULL DEFAULT 0.0,
                    min_stock_level FLOAT NOT NULL DEFAULT 1.0,
                    unit VARCHAR(20) NOT NULL DEFAULT 'kg',
                    purchase_price_per_unit FLOAT NOT NULL DEFAULT 0.0,
                    supplier_id INT,
                    is_vegetarian BOOLEAN DEFAULT FALSE,
                    is_gluten_free BOOLEAN DEFAULT FALSE,
                    allergens TEXT,
                    expiry_date TIMESTAMP NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (category_id) REFERENCES ingredient_categories(id),
                    FOREIGN KEY (supplier_id) REFERENCES suppliers(id)
                )
            """))
            
            # 4. Create Fast Food Menu Items table
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS fast_food_menu_items (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    code VARCHAR(50) UNIQUE,
                    category_id INT NOT NULL,
                    description TEXT,
                    is_vegetarian BOOLEAN DEFAULT FALSE,
                    is_gluten_free BOOLEAN DEFAULT FALSE,
                    spice_level VARCHAR(20) DEFAULT 'Mild',
                    preparation_time INT DEFAULT 15,
                    image_path VARCHAR(255),
                    thumbnail_path VARCHAR(255),
                    base_price FLOAT NOT NULL DEFAULT 0.0,
                    is_available BOOLEAN DEFAULT TRUE,
                    is_featured BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (category_id) REFERENCES fast_food_categories(id)
                )
            """))
            
            # 5. Create Fast Food Ingredients association table
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS fast_food_ingredients (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    fast_food_menu_item_id INT NOT NULL,
                    ingredient_id INT NOT NULL,
                    fast_food_size_id INT NULL,
                    quantity FLOAT NOT NULL DEFAULT 0.0,
                    cost_per_item FLOAT NOT NULL DEFAULT 0.0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (fast_food_menu_item_id) REFERENCES fast_food_menu_items(id),
                    FOREIGN KEY (ingredient_id) REFERENCES ingredients(id)
                )
            """))
            
            # 6. Create Fast Food Sizes table
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS fast_food_sizes (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    fast_food_menu_item_id INT NOT NULL,
                    size_name VARCHAR(20) NOT NULL,
                    size_description VARCHAR(100),
                    base_price FLOAT NOT NULL DEFAULT 0.0,
                    is_available BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (fast_food_menu_item_id) REFERENCES fast_food_menu_items(id)
                )
            """))
            
            # 7. Create Fast Food Deals table
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS fast_food_deals (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    description TEXT,
                    original_price FLOAT NOT NULL DEFAULT 0.0,
                    deal_price FLOAT NOT NULL DEFAULT 0.0,
                    discount_percentage FLOAT NOT NULL DEFAULT 0.0,
                    is_active BOOLEAN DEFAULT TRUE,
                    valid_from TIMESTAMP NULL,
                    valid_until TIMESTAMP NULL,
                    max_uses INT,
                    current_uses INT DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
            """))
            
            # 8. Create Fast Food Deal Items table
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS fast_food_deal_items (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    deal_id INT NOT NULL,
                    fast_food_menu_item_id INT,
                    ingredient_id INT,
                    item_type VARCHAR(20) NOT NULL,
                    quantity INT NOT NULL DEFAULT 1,
                    size VARCHAR(20),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (deal_id) REFERENCES fast_food_deals(id),
                    FOREIGN KEY (fast_food_menu_item_id) REFERENCES fast_food_menu_items(id),
                    FOREIGN KEY (ingredient_id) REFERENCES ingredients(id)
                )
            """))
            
            # 9. Create Fast Food Orders table
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS fast_food_orders (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    order_number VARCHAR(50) UNIQUE NOT NULL,
                    customer_id INT,
                    order_type VARCHAR(20) NOT NULL DEFAULT 'dine_in',
                    order_status VARCHAR(20) NOT NULL DEFAULT 'pending',
                    delivery_address TEXT,
                    delivery_phone VARCHAR(20),
                    delivery_instructions TEXT,
                    estimated_delivery_time TIMESTAMP NULL,
                    subtotal FLOAT NOT NULL DEFAULT 0.0,
                    tax_amount FLOAT NOT NULL DEFAULT 0.0,
                    discount_amount FLOAT NOT NULL DEFAULT 0.0,
                    delivery_fee FLOAT NOT NULL DEFAULT 0.0,
                total_cost FLOAT NOT NULL DEFAULT 0.0,
                profit_amount FLOAT NOT NULL DEFAULT 0.0,
                inventory_applied BOOLEAN DEFAULT FALSE,
                    total_amount FLOAT NOT NULL DEFAULT 0.0,
                    payment_method VARCHAR(20) NOT NULL DEFAULT 'cash',
                    payment_status VARCHAR(20) NOT NULL DEFAULT 'pending',
                    assigned_kitchen_staff INT,
                    preparation_start_time TIMESTAMP NULL,
                    preparation_end_time TIMESTAMP NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (customer_id) REFERENCES customers(id),
                    FOREIGN KEY (assigned_kitchen_staff) REFERENCES employees(id)
                )
            """))
            
            # 10. Create Fast Food Order Items table
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS fast_food_order_items (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    order_id INT NOT NULL,
                    fast_food_menu_item_id INT,
                    size VARCHAR(20) NOT NULL,
                    quantity INT NOT NULL DEFAULT 1,
                    unit_price FLOAT NOT NULL DEFAULT 0.0,
                    total_price FLOAT NOT NULL DEFAULT 0.0,
                    cost_per_unit FLOAT NOT NULL DEFAULT 0.0,
                    total_cost FLOAT NOT NULL DEFAULT 0.0,
                    custom_instructions TEXT,
                    extra_ingredients TEXT,
                    removed_ingredients TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (order_id) REFERENCES fast_food_orders(id),
                    FOREIGN KEY (fast_food_menu_item_id) REFERENCES fast_food_menu_items(id)
                )
            """))
            
            # 11. Create Kitchen Display table
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS kitchen_display (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    order_id INT NOT NULL,
                    display_order INT NOT NULL DEFAULT 0,
                    priority_level VARCHAR(20) NOT NULL DEFAULT 'normal',
                    estimated_completion_time TIMESTAMP NULL,
                    is_acknowledged BOOLEAN DEFAULT FALSE,
                    acknowledged_by INT,
                    acknowledged_at TIMESTAMP NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    FOREIGN KEY (order_id) REFERENCES fast_food_orders(id),
                    FOREIGN KEY (acknowledged_by) REFERENCES employees(id)
                )
            """))
            
            # 12. Create Delivery Zones table
            connection.execute(text("""
                CREATE TABLE IF NOT EXISTS delivery_zones (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    description TEXT,
                    delivery_fee FLOAT NOT NULL DEFAULT 0.0,
                    estimated_delivery_time INT NOT NULL DEFAULT 30,
                    is_active BOOLEAN DEFAULT TRUE,
                    area_description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
            """))
            
            # Insert sample data
            insert_sample_data(connection)
            
            connection.commit()
            logger.info("✅ All fast food restaurant tables created successfully!")
            
    except Exception as e:
        logger.error(f"❌ Error creating fast food tables: {e}")
        raise

def insert_sample_data(connection):
    """Insert sample data for fast food restaurant"""
    try:
        # Insert sample fast food categories
        connection.execute(text("""
            INSERT IGNORE INTO fast_food_categories (name, description, display_order) VALUES
            ('Burgers', 'Delicious beef, chicken, and vegetarian burgers', 1),
            ('Pizzas', 'Fresh baked pizzas with various toppings', 2),
            ('Sandwiches', 'Fresh sandwiches and wraps', 3),
            ('Sides', 'French fries, onion rings, and other sides', 4),
            ('Beverages', 'Soft drinks, juices, and shakes', 5),
            ('Desserts', 'Sweet treats and ice cream', 6)
        """))
        
        # Insert sample ingredient categories
        connection.execute(text("""
            INSERT IGNORE INTO ingredient_categories (name, description) VALUES
            ('Meat', 'Beef, chicken, and other meats'),
            ('Cheese', 'Various types of cheese'),
            ('Vegetables', 'Fresh vegetables and greens'),
            ('Sauces', 'Ketchup, mayo, and other sauces'),
            ('Bread', 'Buns, bread, and wraps'),
            ('Dairy', 'Milk, cream, and dairy products')
        """))
        
        # Insert sample ingredients
        connection.execute(text("""
            INSERT IGNORE INTO ingredients (name, code, category_id, current_stock, unit, purchase_price_per_unit) VALUES
            ('Beef Patty', 'BEEF001', 1, 50.0, 'pieces', 2.50),
            ('Chicken Breast', 'CHICK001', 1, 30.0, 'pieces', 3.00),
            ('Cheddar Cheese', 'CHEESE001', 2, 10.0, 'kg', 8.00),
            ('Lettuce', 'VEG001', 3, 5.0, 'kg', 2.00),
            ('Tomato', 'VEG002', 3, 3.0, 'kg', 1.50),
            ('Burger Bun', 'BREAD001', 5, 100.0, 'pieces', 0.30),
            ('Ketchup', 'SAUCE001', 4, 5.0, 'liters', 3.00)
        """))
        
        # Insert sample fast food menu items
        connection.execute(text("""
            INSERT IGNORE INTO fast_food_menu_items (name, code, category_id, description, base_price) VALUES
            ('Classic Beef Burger', 'BURGER001', 1, 'Juicy beef patty with fresh vegetables', 7.99),
            ('Chicken Burger', 'BURGER002', 1, 'Grilled chicken breast with lettuce and mayo', 8.99),
            ('Margherita Pizza', 'PIZZA001', 2, 'Classic tomato and mozzarella pizza', 12.99),
            ('Pepperoni Pizza', 'PIZZA002', 2, 'Spicy pepperoni with melted cheese', 13.99),
            ('Club Sandwich', 'SAND001', 3, 'Triple-decker sandwich with turkey and bacon', 9.99),
            ('French Fries', 'SIDE001', 4, 'Crispy golden fries', 3.99)
        """))
        
        # Insert sample deals
        connection.execute(text("""
            INSERT IGNORE INTO fast_food_deals (name, description, original_price, deal_price, discount_percentage) VALUES
            ('Family Pack', 'Perfect for family meals', 25.00, 19.99, 20.0),
            ('Lunch Special', 'Great value lunch combo', 15.00, 12.99, 13.4),
            ('Student Meal', 'Special pricing for students', 12.00, 9.99, 16.8)
        """))
        
        # Insert sample delivery zones
        connection.execute(text("""
            INSERT IGNORE INTO delivery_zones (name, description, delivery_fee, estimated_delivery_time) VALUES
            ('Downtown', 'City center area', 2.00, 25),
            ('North Area', 'Northern residential area', 3.00, 35),
            ('University Area', 'Near university campus', 1.50, 20)
        """))
        
        logger.info("✅ Sample data inserted successfully!")
        
    except Exception as e:
        logger.error(f"❌ Error inserting sample data: {e}")
        raise

def update_existing_product_table():
    """Update existing products table with fast food specific fields"""
    try:
        engine = create_engine(DATABASE_URL)
        
        with engine.connect() as connection:
            # Check if columns exist before adding them
            inspector = inspect(engine)
            existing_columns = [col['name'] for col in inspector.get_columns('products')]
            
            # Add fast food specific columns if they don't exist
            if 'is_fast_food' not in existing_columns:
                connection.execute(text("ALTER TABLE products ADD COLUMN is_fast_food BOOLEAN DEFAULT FALSE"))
                logger.info("✅ Added is_fast_food column")
            
            if 'fast_food_size' not in existing_columns:
                connection.execute(text("ALTER TABLE products ADD COLUMN fast_food_size VARCHAR(20)"))
                logger.info("✅ Added fast_food_size column")
            
            if 'fast_food_category' not in existing_columns:
                connection.execute(text("ALTER TABLE products ADD COLUMN fast_food_category VARCHAR(100)"))
                logger.info("✅ Added fast_food_category column")
            
            if 'fast_food_ingredients' not in existing_columns:
                connection.execute(text("ALTER TABLE products ADD COLUMN fast_food_ingredients TEXT"))
                logger.info("✅ Added fast_food_ingredients column")
            
            if 'fast_food_sauce' not in existing_columns:
                connection.execute(text("ALTER TABLE products ADD COLUMN fast_food_sauce VARCHAR(100)"))
                logger.info("✅ Added fast_food_sauce column")
            
            if 'fast_food_image_path' not in existing_columns:
                connection.execute(text("ALTER TABLE products ADD COLUMN fast_food_image_path VARCHAR(255)"))
                logger.info("✅ Added fast_food_image_path column")
            
            if 'is_available' not in existing_columns:
                connection.execute(text("ALTER TABLE products ADD COLUMN is_available BOOLEAN DEFAULT TRUE"))
                logger.info("✅ Added is_available column")
            
            connection.commit()
            logger.info("✅ Products table updated successfully!")
            
    except Exception as e:
        logger.error(f"❌ Error updating products table: {e}")
        raise

if __name__ == "__main__":
    try:
        logger.info("🚀 Starting fast food restaurant system migration...")
        
        # Create all fast food tables
        create_fast_food_tables()
        
        # Update existing products table
        update_existing_product_table()
        
        logger.info("🎉 Fast food restaurant system migration completed successfully!")
        logger.info("🍔 Your POS system is now a full-fledged fast food restaurant management system!")
        
    except Exception as e:
        logger.error(f"💥 Migration failed: {e}")
        sys.exit(1)


