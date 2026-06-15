"""
Migration: add `cost_amount` column to `sales` table (MySQL).

Reports (register close / profits) read Sale.cost_amount for fast food sales cost.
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

    if "sales" not in existing_tables:
        logger.warning("Table `sales` not found. Skipping.")
        return

    with engine.connect() as conn:
        cols = [c["name"] for c in inspector.get_columns("sales")]
        if "cost_amount" not in cols:
            logger.info("Adding `cost_amount` column to `sales`...")
            conn.execute(text("ALTER TABLE sales ADD COLUMN cost_amount FLOAT NOT NULL DEFAULT 0.0"))
            conn.commit()
            logger.info("✅ Added `sales.cost_amount`.")
        else:
            logger.info("✅ `sales.cost_amount` already exists. Nothing to do.")


if __name__ == "__main__":
    run_migration()


