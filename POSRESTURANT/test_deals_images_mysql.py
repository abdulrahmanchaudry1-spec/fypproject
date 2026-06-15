#!/usr/bin/env python3
"""
Test script to verify deals image functionality (MySQL version)
"""

import os
import sys
from sqlalchemy import create_engine, text, inspect

# Add the src directory to the Python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

def test_deals_table_mysql():
    """Test if the deals table has image columns in MySQL"""
    
    # Database connection - using the same URL as the application
    database_url = "mysql+pymysql://root:Usman5666!!@localhost/pos_ss"
    engine = create_engine(database_url)
    
    with engine.connect() as connection:
        try:
            # Check if fast_food_deals table exists
            inspector = inspect(engine)
            existing_tables = inspector.get_table_names()
            
            if 'fast_food_deals' in existing_tables:
                print("✓ fast_food_deals table exists")
                
                # Check columns
                columns = [col['name'] for col in inspector.get_columns('fast_food_deals')]
                print(f"Columns in fast_food_deals table: {columns}")
                
                if 'image_path' in columns:
                    print("✓ image_path column exists")
                else:
                    print("✗ image_path column missing")
                
                if 'thumbnail_path' in columns:
                    print("✓ thumbnail_path column exists")
                else:
                    print("✗ thumbnail_path column missing")
                
                # Check if deals images directory exists
                deals_images_dir = os.path.join(os.path.dirname(__file__), 'images', 'deals')
                if os.path.exists(deals_images_dir):
                    print(f"✓ Deals images directory exists: {deals_images_dir}")
                else:
                    print(f"✗ Deals images directory missing: {deals_images_dir}")
                
            else:
                print("✗ fast_food_deals table does not exist")
                
        except Exception as e:
            print(f"✗ Error testing deals table: {e}")

if __name__ == "__main__":
    print("Testing deals image functionality (MySQL)...")
    test_deals_table_mysql()
    print("Test completed!")
