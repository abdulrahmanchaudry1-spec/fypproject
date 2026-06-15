# Migration script to add restaurant tables management and waiter support
# Adds: restaurant_tables table, table_id and waiter_name columns to fast_food_orders

import os
import sys
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database configuration
DATABASE_URL = os.getenv('DATABASE_URL', 'mysql+pymysql://root:Usman5666!!@localhost/pos_ss')


def run_migration():
    """Run migration to add restaurant tables and waiter support"""
    try:
        engine = create_engine(DATABASE_URL)
        inspector = inspect(engine)
        existing_tables = inspector.get_table_names()
        
        with engine.connect() as conn:
            # ──────────────────────────────────────────────────────────────
            # 1. Create restaurant_tables table
            # ──────────────────────────────────────────────────────────────
            if 'restaurant_tables' not in existing_tables:
                logger.info("Creating restaurant_tables table...")
                conn.execute(text("""
                    CREATE TABLE restaurant_tables (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        table_number VARCHAR(20) UNIQUE NOT NULL,
                        table_name VARCHAR(100),
                        capacity INT NOT NULL DEFAULT 4,
                        section VARCHAR(50),
                        status VARCHAR(20) NOT NULL DEFAULT 'available',
                        current_order_id INT,
                        occupied_since DATETIME,
                        position_x INT DEFAULT 0,
                        position_y INT DEFAULT 0,
                        is_active BOOLEAN DEFAULT TRUE,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                    )
                """))
                conn.commit()
                logger.info("✅ restaurant_tables table created.")
                
                # Insert default tables
                logger.info("Inserting default tables...")
                default_tables = [
                    ('T1', 'Table 1', 2, 'Main Hall'),
                    ('T2', 'Table 2', 4, 'Main Hall'),
                    ('T3', 'Table 3', 4, 'Main Hall'),
                    ('T4', 'Table 4', 6, 'Main Hall'),
                    ('T5', 'Table 5', 6, 'Main Hall'),
                    ('T6', 'Family Table 1', 8, 'Family Section'),
                    ('T7', 'Family Table 2', 8, 'Family Section'),
                    ('T8', 'VIP Room 1', 4, 'VIP'),
                    ('T9', 'VIP Room 2', 6, 'VIP'),
                    ('T10', 'Outdoor 1', 4, 'Outdoor'),
                ]
                
                for tnum, tname, cap, sec in default_tables:
                    conn.execute(text(
                        "INSERT INTO restaurant_tables (table_number, table_name, capacity, section, status) "
                        "VALUES (:tnum, :tname, :cap, :sec, 'available')"
                    ), {'tnum': tnum, 'tname': tname, 'cap': cap, 'sec': sec})
                
                conn.commit()
                logger.info(f"✅ Inserted {len(default_tables)} default tables.")
            else:
                logger.info("restaurant_tables already exists - checking structure...")
                
                # Check if new columns exist and add if missing
                columns = [col['name'] for col in inspector.get_columns('restaurant_tables')]
                
                if 'table_name' not in columns:
                    conn.execute(text("ALTER TABLE restaurant_tables ADD COLUMN table_name VARCHAR(100)"))
                    conn.commit()
                    logger.info("✅ Added table_name column.")
                
                if 'section' not in columns:
                    conn.execute(text("ALTER TABLE restaurant_tables ADD COLUMN section VARCHAR(50)"))
                    conn.commit()
                    logger.info("✅ Added section column.")
                
                if 'current_order_id' not in columns:
                    conn.execute(text("ALTER TABLE restaurant_tables ADD COLUMN current_order_id INT"))
                    conn.commit()
                    logger.info("✅ Added current_order_id column.")
                
                if 'occupied_since' not in columns:
                    conn.execute(text("ALTER TABLE restaurant_tables ADD COLUMN occupied_since DATETIME"))
                    conn.commit()
                    logger.info("✅ Added occupied_since column.")
                
                if 'position_x' not in columns:
                    conn.execute(text("ALTER TABLE restaurant_tables ADD COLUMN position_x INT DEFAULT 0"))
                    conn.commit()
                    logger.info("✅ Added position_x column.")
                
                if 'position_y' not in columns:
                    conn.execute(text("ALTER TABLE restaurant_tables ADD COLUMN position_y INT DEFAULT 0"))
                    conn.commit()
                    logger.info("✅ Added position_y column.")
            
            # ──────────────────────────────────────────────────────────────
            # 2. Add table_id and waiter_name columns to fast_food_orders
            # ──────────────────────────────────────────────────────────────
            if 'fast_food_orders' in existing_tables:
                order_columns = [col['name'] for col in inspector.get_columns('fast_food_orders')]
                
                if 'table_id' not in order_columns:
                    logger.info("Adding table_id to fast_food_orders...")
                    conn.execute(text(
                        "ALTER TABLE fast_food_orders ADD COLUMN table_id INT, "
                        "ADD CONSTRAINT fk_order_table FOREIGN KEY (table_id) REFERENCES restaurant_tables(id)"
                    ))
                    conn.commit()
                    logger.info("✅ Added table_id column with FK.")
                
                if 'waiter_name' not in order_columns:
                    logger.info("Adding waiter_name to fast_food_orders...")
                    conn.execute(text(
                        "ALTER TABLE fast_food_orders ADD COLUMN waiter_name VARCHAR(100)"
                    ))
                    conn.commit()
                    logger.info("✅ Added waiter_name column.")
                
                if 'delivery_address' not in order_columns:
                    conn.execute(text(
                        "ALTER TABLE fast_food_orders ADD COLUMN delivery_address TEXT"
                    ))
                    conn.commit()
                    logger.info("✅ Added delivery_address column.")
                
                if 'delivery_phone' not in order_columns:
                    conn.execute(text(
                        "ALTER TABLE fast_food_orders ADD COLUMN delivery_phone VARCHAR(20)"
                    ))
                    conn.commit()
                    logger.info("✅ Added delivery_phone column.")
                
                if 'discount_percentage' not in order_columns:
                    conn.execute(text(
                        "ALTER TABLE fast_food_orders ADD COLUMN discount_percentage FLOAT DEFAULT 0.0"
                    ))
                    conn.commit()
                    logger.info("✅ Added discount_percentage column.")
                
                if 'additional_charges' not in order_columns:
                    conn.execute(text(
                        "ALTER TABLE fast_food_orders ADD COLUMN additional_charges FLOAT DEFAULT 0.0"
                    ))
                    conn.commit()
                    logger.info("✅ Added additional_charges column.")
            
            logger.info("═" * 50)
            logger.info("✅ Migration completed successfully!")
            logger.info("═" * 50)
            
    except Exception as e:
        logger.error(f"❌ Migration failed: {e}")
        raise


if __name__ == "__main__":
    run_migration()

