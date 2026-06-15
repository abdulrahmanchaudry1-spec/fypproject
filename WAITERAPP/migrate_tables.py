"""
Migration Script - Creates restaurant_tables and adds table_id to fast_food_orders
Run this ONCE to set up the table management system.

Usage:
    python migrate_tables.py
"""
import os
import sys
from sqlalchemy import create_engine, text, inspect
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv('DATABASE_URL', 'mysql+pymysql://root:Usman5666!!@localhost:3306/pos_ss')


DEFAULT_TABLES_SQL = """
INSERT IGNORE INTO restaurant_tables (table_number, table_name, capacity, section, status, is_active) VALUES
('T1', 'Table 1', 2, 'Main Hall', 'available', TRUE),
('T2', 'Table 2', 2, 'Main Hall', 'available', TRUE),
('T3', 'Table 3', 4, 'Main Hall', 'available', TRUE),
('T4', 'Table 4', 4, 'Main Hall', 'available', TRUE),
('T5', 'Table 5', 4, 'Main Hall', 'available', TRUE),
('T6', 'Table 6', 6, 'Main Hall', 'available', TRUE),
('T7', 'Table 7', 6, 'Main Hall', 'available', TRUE),
('T8', 'Table 8', 8, 'Family Section', 'available', TRUE),
('T9', 'Table 9', 8, 'Family Section', 'available', TRUE),
('T10', 'Table 10', 10, 'Family Section', 'available', TRUE),
('V1', 'VIP Room 1', 6, 'VIP', 'available', TRUE),
('V2', 'VIP Room 2', 8, 'VIP', 'available', TRUE),
('O1', 'Outdoor 1', 4, 'Outdoor', 'available', TRUE),
('O2', 'Outdoor 2', 4, 'Outdoor', 'available', TRUE),
('O3', 'Outdoor 3', 6, 'Outdoor', 'available', TRUE)
"""


def run_migration():
    """Create restaurant_tables and update fast_food_orders"""
    engine = create_engine(DATABASE_URL)
    
    with engine.connect() as conn:
        inspector = inspect(engine)
        existing_tables = inspector.get_table_names()
        
        # 1. Create restaurant_tables if not exists
        if 'restaurant_tables' not in existing_tables:
            logger.info("Creating restaurant_tables...")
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

            # Insert default tables
            conn.execute(text(DEFAULT_TABLES_SQL))
            logger.info("restaurant_tables created with 15 default tables!")
        else:
            logger.info("restaurant_tables already exists - skipping")

        # Seed defaults if our standard table numbers are missing (safe: INSERT IGNORE)
        try:
            has_standard = conn.execute(text(
                "SELECT COUNT(*) FROM restaurant_tables "
                "WHERE table_number IN ('T1','T2','T3','T4','T5')"
            )).scalar() or 0
            if int(has_standard) == 0:
                logger.info("Standard tables not found - seeding defaults...")
                conn.execute(text(DEFAULT_TABLES_SQL))
        except Exception as e:
            logger.warning(f"Unable to check/seed standard restaurant_tables: {e}")

        # Fix bad/blank statuses (some DBs had '' stored)
        try:
            conn.execute(text("UPDATE restaurant_tables SET status='available' WHERE status IS NULL OR status=''"))
            conn.execute(text("UPDATE restaurant_tables SET is_active=TRUE WHERE is_active IS NULL"))
        except Exception as e:
            logger.warning(f"Unable to normalize restaurant_tables status/is_active: {e}")
        
        # 2. Add table_id to fast_food_orders if not exists
        if 'fast_food_orders' in existing_tables:
            columns = [col['name'] for col in inspector.get_columns('fast_food_orders')]
            
            if 'table_id' not in columns:
                logger.info("Adding table_id to fast_food_orders...")
                conn.execute(text("""
                    ALTER TABLE fast_food_orders 
                    ADD COLUMN table_id INT NULL,
                    ADD FOREIGN KEY (table_id) REFERENCES restaurant_tables(id)
                """))
                logger.info("table_id added!")
            else:
                logger.info("table_id already exists in fast_food_orders - skipping")
            
            if 'waiter_name' not in columns:
                logger.info("Adding waiter_name to fast_food_orders...")
                conn.execute(text("""
                    ALTER TABLE fast_food_orders 
                    ADD COLUMN waiter_name VARCHAR(100) NULL
                """))
                logger.info("waiter_name added!")
            else:
                logger.info("waiter_name already exists in fast_food_orders - skipping")
        
        conn.commit()
        logger.info("Migration completed successfully!")


if __name__ == '__main__':
    try:
        logger.info("=" * 50)
        logger.info("Running Table Management Migration...")
        logger.info("=" * 50)
        run_migration()
        logger.info("All done! You can now run the Waiter App.")
    except Exception as e:
        logger.error(f"Migration failed: {e}")
        sys.exit(1)

