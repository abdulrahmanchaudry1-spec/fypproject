"""
Migration: add `fast_food_order_number` column to `sales` table (MySQL).

Used to link Sale rows created from FastFood orders, so cancellations can update reports correctly.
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
    if "sales" not in set(inspector.get_table_names()):
        logger.warning("Table `sales` not found. Skipping.")
        return

    cols = [c["name"] for c in inspector.get_columns("sales")]
    with engine.connect() as conn:
        if "fast_food_order_number" not in cols:
            logger.info("Adding `fast_food_order_number` to `sales`...")
            conn.execute(text("ALTER TABLE sales ADD COLUMN fast_food_order_number VARCHAR(50) NULL"))
            try:
                conn.execute(text("CREATE INDEX idx_sales_fast_food_order_number ON sales (fast_food_order_number)"))
            except Exception:
                # Index may already exist depending on DB state
                pass
            conn.commit()
            logger.info("✅ Added `sales.fast_food_order_number`.")
        else:
            logger.info("✅ `sales.fast_food_order_number` already exists. Nothing to do.")


if __name__ == "__main__":
    run_migration()


