#!/usr/bin/env python3
"""
Migration script to add discount_percentage column to fast_food_orders table
"""

import os
import sys
from sqlalchemy import create_engine, text, inspect

# Add the src directory to the Python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

def add_discount_percentage_column():
    """Add discount_percentage column to fast_food_orders table"""
    
    # Database connection - using the same URL as the application
    database_url = "mysql+pymysql://root:Usman5666!!@localhost/pos_ss"
    engine = create_engine(database_url)
    
    with engine.connect() as connection:
        try:
            # Check if fast_food_orders table exists
            inspector = inspect(engine)
            existing_tables = inspector.get_table_names()
            
            if 'fast_food_orders' in existing_tables:
                print("✓ fast_food_orders table exists")
                
                # Check if discount_percentage column exists
                columns = [col['name'] for col in inspector.get_columns('fast_food_orders')]
                
                if 'discount_percentage' not in columns:
                    connection.execute(text("""
                        ALTER TABLE fast_food_orders 
                        ADD COLUMN discount_percentage FLOAT NOT NULL DEFAULT 0.0 AFTER tax_amount
                    """))
                    print("✓ Added discount_percentage column to fast_food_orders table")
                else:
                    print("✓ discount_percentage column already exists")
                
            else:
                print("✗ fast_food_orders table does not exist")
                
            connection.commit()
            print("✓ Migration completed successfully!")
            
        except Exception as e:
            print(f"✗ Error during migration: {e}")
            connection.rollback()
            raise

if __name__ == "__main__":
    print("Starting migration: Add discount_percentage to fast_food_orders...")
    add_discount_percentage_column()
    print("Migration completed!")


