#!/usr/bin/env python3
"""
Migration script to add delivery_fee column to sales table
"""

import os
import sys
from sqlalchemy import create_engine, text, inspect

# Add the src directory to the Python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

def add_delivery_fee_to_sales():
    """Add delivery_fee column to sales table"""
    
    # Database connection - using the same URL as the application
    database_url = "mysql+pymysql://root:Usman5666!!@localhost/pos_ss"
    engine = create_engine(database_url)
    
    with engine.connect() as connection:
        try:
            # Check if sales table exists
            inspector = inspect(engine)
            existing_tables = inspector.get_table_names()
            
            if 'sales' in existing_tables:
                print("✓ sales table exists")
                
                # Check if delivery_fee column exists
                columns = [col['name'] for col in inspector.get_columns('sales')]
                
                if 'delivery_fee' not in columns:
                    connection.execute(text("""
                        ALTER TABLE sales 
                        ADD COLUMN delivery_fee FLOAT NOT NULL DEFAULT 0.0 AFTER discount
                    """))
                    print("✓ Added delivery_fee column to sales table")
                else:
                    print("✓ delivery_fee column already exists")
                
            else:
                print("✗ sales table does not exist")
                
            connection.commit()
            print("✓ Migration completed successfully!")
            
        except Exception as e:
            print(f"✗ Error during migration: {e}")
            connection.rollback()
            raise

if __name__ == "__main__":
    print("Starting migration: Add delivery_fee to sales table...")
    add_delivery_fee_to_sales()
    print("Migration completed!")


