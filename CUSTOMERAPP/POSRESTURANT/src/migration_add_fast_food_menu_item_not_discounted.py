"""
Migration: add `not_discounted` column to `fast_food_menu_items` table.

When not_discounted is True, percentage/fixed discounts are NOT applied to this
menu item when it appears in fast food orders.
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
        if "not_discounted" not in cols:
            logger.info("Adding `not_discounted` column to `fast_food_menu_items`...")
            conn.execute(
                text("ALTER TABLE fast_food_menu_items ADD COLUMN not_discounted TINYINT(1) NOT NULL DEFAULT 0")
            )
            conn.commit()
            logger.info("Added fast_food_menu_items.not_discounted.")
        else:
            logger.info("fast_food_menu_items.not_discounted already exists.")


if __name__ == "__main__":
    run_migration()
