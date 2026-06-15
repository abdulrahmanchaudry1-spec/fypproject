#!/usr/bin/env python3
"""
Migration script to add image support to fast food deals (MySQL version)
"""

import os
import sys
from sqlalchemy import create_engine, text, inspect

# Add the src directory to the Python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

def add_deal_image_columns_mysql():
    """Add image columns to fast_food_deals table in MySQL"""
    
    # Database connection - using the same URL as the application
    database_url = "mysql+pymysql://root:Usman5666!!@localhost/pos_ss"
    engine = create_engine(database_url)
    
    with engine.connect() as connection:
        try:
            # Check if fast_food_deals table exists
            inspector = inspect(engine)
            existing_tables = inspector.get_table_names()
            
            if 'fast_food_deals' not in existing_tables:
                print("Creating fast_food_deals table...")
                connection.execute(text("""
                    CREATE TABLE fast_food_deals (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        name VARCHAR(100) NOT NULL,
                        description TEXT,
                        image_path VARCHAR(255),
                        thumbnail_path VARCHAR(255),
                        original_price FLOAT NOT NULL DEFAULT 0.0,
                        deal_price FLOAT NOT NULL DEFAULT 0.0,
                        discount_percentage FLOAT NOT NULL DEFAULT 0.0,
                        is_active BOOLEAN DEFAULT TRUE,
                        valid_from TIMESTAMP NULL,
                        valid_until TIMESTAMP NULL,
                        max_uses INT NULL,
                        current_uses INT DEFAULT 0,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                    )
                """))
                print("✓ Created fast_food_deals table")
            else:
                print("✓ fast_food_deals table already exists")
            
            # Check if image_path column exists
            columns = [col['name'] for col in inspector.get_columns('fast_food_deals')]
            
            if 'image_path' not in columns:
                connection.execute(text("""
                    ALTER TABLE fast_food_deals 
                    ADD COLUMN image_path VARCHAR(255) NULL
                """))
                print("✓ Added image_path column to fast_food_deals table")
            else:
                print("✓ image_path column already exists")
            
            if 'thumbnail_path' not in columns:
                connection.execute(text("""
                    ALTER TABLE fast_food_deals 
                    ADD COLUMN thumbnail_path VARCHAR(255) NULL
                """))
                print("✓ Added thumbnail_path column to fast_food_deals table")
            else:
                print("✓ thumbnail_path column already exists")
            
            # Create deals images directory if it doesn't exist
            deals_images_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'images', 'deals')
            if not os.path.exists(deals_images_dir):
                os.makedirs(deals_images_dir)
                print(f"✓ Created deals images directory: {deals_images_dir}")
            
            # Create README for deals images
            readme_path = os.path.join(deals_images_dir, 'README.md')
            if not os.path.exists(readme_path):
                with open(readme_path, 'w', encoding='utf-8') as f:
                    f.write("""# Deal Images

This directory stores images for fast food deals and combos.

## Image Requirements:
- **Supported Formats**: PNG, JPG, JPEG, BMP, GIF
- **Maximum File Size**: 5MB
- **Recommended Dimensions**: 400x300 pixels or larger
- **Aspect Ratio**: Any (will be scaled to fit)

## How to Add Images:
1. Go to Fast Food Orders -> Manage Deals
2. Click Add New Deal or Edit an existing deal
3. In the dialog, click Upload Image
4. Select your image file
5. Click Save

## Image Storage:
- Images are automatically copied to this directory
- Filename format: deal_{deal_id}_{timestamp}.{extension}
- Images are linked to deals in the database
- Thumbnails are automatically generated for display

## Tips:
- Use high-quality images for better presentation
- Keep file sizes reasonable for faster loading
- Use consistent aspect ratios for uniform appearance
- Remove old images if deals are deleted
""")
                print(f"✓ Created README file: {readme_path}")
            
            connection.commit()
            print("✓ Migration completed successfully!")
            
        except Exception as e:
            print(f"✗ Error during migration: {e}")
            connection.rollback()
            raise

if __name__ == "__main__":
    print("Starting MySQL migration: Add image support to fast food deals...")
    add_deal_image_columns_mysql()
    print("Migration completed!")


