"""
Migration: add `stock_deducted` column to `fast_food_orders` table (MySQL).
Used to ensure ingredient stock is deducted once and can be restored on cancel.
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

    if "fast_food_orders" not in existing_tables:
        logger.warning("Table `fast_food_orders` not found. Skipping.")
        return

    with engine.connect() as conn:
        cols = [c["name"] for c in inspector.get_columns("fast_food_orders")]
        if "stock_deducted" not in cols:
            logger.info("Adding `stock_deducted` column to `fast_food_orders`...")
            conn.execute(text("ALTER TABLE fast_food_orders ADD COLUMN stock_deducted BOOLEAN NOT NULL DEFAULT FALSE"))
            conn.commit()
            logger.info("✅ Added `fast_food_orders.stock_deducted`.")
        else:
            logger.info("✅ `fast_food_orders.stock_deducted` already exists. Nothing to do.")


if __name__ == "__main__":
    run_migration()


