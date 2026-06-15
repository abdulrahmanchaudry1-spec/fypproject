"""
Migration: add `kitchen_type` column to `fast_food_menu_items` table (MySQL).

This stores the kitchen routing group for each menu item, e.g.:
  - "cafe"
  - "barbeque"
"""

import os
import logging
from sqlalchemy import create_engine, text, inspect

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "mysql+pymysql://root:Usman5666!!@localhost/pos_ss")


def run_migration():
    engine = create_engine(DATABASE_URL)
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())

    if "fast_food_menu_items" not in existing_tables:
        logger.warning("Table `fast_food_menu_items` not found. Skipping.")
        return

    with engine.connect() as conn:
        cols = [c["name"] for c in inspector.get_columns("fast_food_menu_items")]
        if "kitchen_type" not in cols:
            logger.info("Adding `kitchen_type` column to `fast_food_menu_items`...")
            conn.execute(
                text("ALTER TABLE fast_food_menu_items ADD COLUMN kitchen_type VARCHAR(20) NOT NULL DEFAULT 'cafe'")
            )
            conn.commit()
            logger.info("✅ Added `fast_food_menu_items.kitchen_type`.")
        else:
            logger.info("✅ `fast_food_menu_items.kitchen_type` already exists. Nothing to do.")


if __name__ == "__main__":
    run_migration()


