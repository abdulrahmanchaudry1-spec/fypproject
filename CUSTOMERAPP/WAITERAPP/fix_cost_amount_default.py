"""
One-time DB fix for Waiter App / POS shared MySQL schema.

Fixes:
  - fast_food_orders.cost_amount exists but is NOT NULL with NO DEFAULT (causes inserts to fail)
  - optionally backfills NULL cost_amount rows to 0

Usage (PowerShell):
  cd "E:/last lasdy/ur resturant/RESTURANT"
  python waiterapp/fix_cost_amount_default.py

You can also set DATABASE_URL to point at your MySQL:
  $env:DATABASE_URL="mysql+pymysql://user:pass@localhost:3306/pos_ss"
"""

import os
from sqlalchemy import create_engine, text, inspect


DATABASE_URL = os.getenv("DATABASE_URL", "mysql+pymysql://root:Usman5666!!@localhost:3306/pos_ss")


def main():
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)

    with engine.begin() as conn:
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        if "fast_food_orders" not in tables:
            raise RuntimeError("Table fast_food_orders not found in this database.")

        # Ensure column exists
        cols = [c["name"] for c in inspector.get_columns("fast_food_orders")]
        if "cost_amount" not in cols:
            conn.execute(text(
                "ALTER TABLE fast_food_orders "
                "ADD COLUMN cost_amount FLOAT NOT NULL DEFAULT 0.0"
            ))
            print("✓ Added fast_food_orders.cost_amount (NOT NULL DEFAULT 0.0)")

        # Normalize default (handles the problematic case: NOT NULL but no default)
        info = conn.execute(text(
            "SELECT IS_NULLABLE, COLUMN_DEFAULT "
            "FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() "
            "AND TABLE_NAME='fast_food_orders' AND COLUMN_NAME='cost_amount'"
        )).fetchone()

        if info:
            is_nullable, col_default = info[0], info[1]
            if str(is_nullable).upper() != "NO" or col_default is None:
                conn.execute(text(
                    "ALTER TABLE fast_food_orders "
                    "MODIFY COLUMN cost_amount FLOAT NOT NULL DEFAULT 0.0"
                ))
                print("✓ Normalized fast_food_orders.cost_amount to NOT NULL DEFAULT 0.0")

        # Backfill any NULLs (should be none if NOT NULL, but safe)
        try:
            conn.execute(text("UPDATE fast_food_orders SET cost_amount=0.0 WHERE cost_amount IS NULL"))
        except Exception:
            pass

    print("Done. Restart the Waiter App and try placing an order again.")


if __name__ == "__main__":
    main()


