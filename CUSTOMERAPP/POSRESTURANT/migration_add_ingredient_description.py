"""
Migration: add `description` column to `ingredients` table (MySQL).

Fixes error:
  'description' is an invalid keyword argument for Ingredient
"""

import os
import logging
from sqlalchemy import create_engine, text, inspect

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Same database as POS / Waiter apps
DATABASE_URL = os.getenv("DATABASE_URL", "mysql+pymysql://root:Usman5666!!@localhost/pos_ss")


def run_migration():
    engine = create_engine(DATABASE_URL)
    inspector = inspect(engine)

    existing_tables = set(inspector.get_table_names())
    if "ingredients" not in existing_tables:
        logger.warning("Table `ingredients` not found. Skipping.")
        return

    with engine.connect() as conn:
        cols = [c["name"] for c in inspector.get_columns("ingredients")]
        if "description" not in cols:
            logger.info("Adding `description` column to `ingredients`...")
            conn.execute(text("ALTER TABLE ingredients ADD COLUMN description TEXT"))
            conn.commit()
            logger.info("✅ Added `ingredients.description`.")
        else:
            logger.info("✅ `ingredients.description` already exists. Nothing to do.")


if __name__ == "__main__":
    run_migration()


