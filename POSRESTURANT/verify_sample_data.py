#!/usr/bin/env python3
"""
Verification script to show the sample data that was added
"""

import os
import sys
from sqlalchemy import create_engine, text
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Database configuration
DATABASE_URL = os.getenv('DATABASE_URL', 'mysql+pymysql://root:Usman5666!!@localhost/pos_ss')

def verify_sample_data():
    """Verify and display the sample data that was added"""
    try:
        engine = create_engine(DATABASE_URL)
        
        with engine.connect() as connection:
            logger.info("🔍 Verifying sample data...")
            
            # Check categories
            result = connection.execute(text("SELECT COUNT(*) FROM fast_food_categories"))
            category_count = result.scalar()
            logger.info(f"📂 Fast Food Categories: {category_count}")
            
            # Show categories
            result = connection.execute(text("SELECT name, description FROM fast_food_categories ORDER BY display_order"))
            logger.info("   Categories:")
            for row in result:
                logger.info(f"   - {row[0]}: {row[1]}")
            
            # Check menu items
            result = connection.execute(text("SELECT COUNT(*) FROM fast_food_menu_items"))
            menu_count = result.scalar()
            logger.info(f"\n🍔 Fast Food Menu Items: {menu_count}")
            
            # Show menu items by category
            result = connection.execute(text("""
                SELECT c.name as category, COUNT(m.id) as item_count
                FROM fast_food_categories c
                LEFT JOIN fast_food_menu_items m ON c.id = m.category_id
                GROUP BY c.id, c.name
                ORDER BY c.display_order
            """))
            logger.info("   Items by Category:")
            for row in result:
                logger.info(f"   - {row[0]}: {row[1]} items")
            
            # Show some sample menu items
            result = connection.execute(text("""
                SELECT m.name, c.name as category, m.base_price, m.description
                FROM fast_food_menu_items m
                JOIN fast_food_categories c ON m.category_id = c.id
                ORDER BY c.display_order, m.name
                LIMIT 20
            """))
            logger.info("\n🍽️ Sample Menu Items:")
            for row in result:
                logger.info(f"   - {row[0]} ({row[1]}) - ${row[2]:.2f}")
                logger.info(f"     {row[3][:80]}...")
            
            # Check ingredients
            result = connection.execute(text("SELECT COUNT(*) FROM ingredients"))
            ingredient_count = result.scalar()
            logger.info(f"\n🧄 Ingredients: {ingredient_count}")
            
            # Check deals
            result = connection.execute(text("SELECT COUNT(*) FROM fast_food_deals"))
            deal_count = result.scalar()
            logger.info(f"🎯 Deals: {deal_count}")
            
            # Show deals
            result = connection.execute(text("SELECT name, description, deal_price FROM fast_food_deals"))
            logger.info("   Available Deals:")
            for row in result:
                logger.info(f"   - {row[0]}: ${row[2]:.2f} - {row[1]}")
            
            logger.info("\n✅ Sample data verification complete!")
            
    except Exception as e:
        logger.error(f"❌ Error verifying data: {e}")

if __name__ == "__main__":
    verify_sample_data()
