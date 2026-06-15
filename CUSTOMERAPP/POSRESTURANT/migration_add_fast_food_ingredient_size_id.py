"""
Migration: add `fast_food_size_id` column to `fast_food_ingredients` table (MySQL).

Fixes error:
  'fast_food_size_id' is an invalid keyword argument for FastFoodIngredient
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

    if "fast_food_ingredients" not in existing_tables:
        logger.warning("Table `fast_food_ingredients` not found. Skipping.")
        return

    with engine.connect() as conn:
        cols = [c["name"] for c in inspector.get_columns("fast_food_ingredients")]
        if "fast_food_size_id" not in cols:
            logger.info("Adding `fast_food_size_id` column to `fast_food_ingredients`...")
            conn.execute(text("ALTER TABLE fast_food_ingredients ADD COLUMN fast_food_size_id INT NULL"))
            conn.commit()
            logger.info("✅ Added `fast_food_ingredients.fast_food_size_id`.")
        else:
            logger.info("✅ `fast_food_ingredients.fast_food_size_id` already exists. Nothing to do.")

        # Optional: add FK if possible (safe best-effort)
        try:
            # Check existing constraints quickly via INFORMATION_SCHEMA
            fk_exists = conn.execute(text("""
                SELECT COUNT(*) FROM information_schema.KEY_COLUMN_USAGE
                WHERE TABLE_SCHEMA = DATABASE()
                  AND TABLE_NAME = 'fast_food_ingredients'
                  AND COLUMN_NAME = 'fast_food_size_id'
                  AND REFERENCED_TABLE_NAME IS NOT NULL
            """)).scalar()
            if not fk_exists and "fast_food_sizes" in existing_tables:
                logger.info("Adding FK constraint for fast_food_size_id -> fast_food_sizes.id (best-effort)...")
                conn.execute(text(
                    "ALTER TABLE fast_food_ingredients "
                    "ADD CONSTRAINT fk_fast_food_ingredients_size "
                    "FOREIGN KEY (fast_food_size_id) REFERENCES fast_food_sizes(id)"
                ))
                conn.commit()
                logger.info("✅ FK constraint added.")
        except Exception as e:
            logger.warning(f"Could not add FK constraint (continuing): {e}")


if __name__ == "__main__":
    run_migration()


