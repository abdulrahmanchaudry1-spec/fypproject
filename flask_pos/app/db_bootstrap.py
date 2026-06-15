"""
Ensure the POS SQLAlchemy schema exists and default rows are seeded.

The POS package (`models` in POSRESTURANT/src) builds its engine from
`os.environ['DATABASE_URL']`. Flask must set that from `SQLALCHEMY_DATABASE_URI`
before `models` is imported, or tables may be created on the wrong database.
"""
import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)


def sync_database_url_from_flask_config(app) -> Optional[str]:
    """Copy Flask DB URI into DATABASE_URL so POS models use the same database."""
    uri = app.config.get("SQLALCHEMY_DATABASE_URI") or app.config.get("DATABASE_URL")
    if uri:
        os.environ["DATABASE_URL"] = uri
    return uri


def ensure_mysql_database_exists(app, uri: Optional[str]) -> None:
    """Create the MySQL schema if missing (tables are created separately)."""
    if not uri or "mysql" not in uri.lower():
        return
    try:
        from sqlalchemy import create_engine, text
        from sqlalchemy.engine.url import URL, make_url

        u = make_url(uri)
        db_name = (u.database or "").strip()
        if not db_name:
            return

        server = URL.create(
            u.drivername,
            u.username,
            u.password,
            u.host,
            u.port,
            database=None,
            query=u.query,
        )
        eng = create_engine(server, isolation_level="AUTOCOMMIT", pool_pre_ping=True)
        with eng.connect() as conn:
            conn.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
        eng.dispose()
        logger.info("MySQL database %s is available.", db_name)
    except Exception as e:
        logger.warning(
            "Could not auto-create MySQL database (create it manually if needed): %s",
            e,
        )


def _ensure_sales_table_matches_pos_models(engine) -> None:
    """
    Delegate to POS models.ensure_sales_table_columns (delivery_fee, fast_food_order_number, …).
    Runs after initialize_database as a safety net if seed failed partway.
    """
    try:
        from models import ensure_sales_table_columns

        ensure_sales_table_columns(engine)
    except Exception as e:
        logger.warning("Could not patch sales table columns: %s", e)


def _ensure_purchase_orders_table_matches_pos_models(engine) -> None:
    """Delegate to POS models.ensure_purchase_orders_table_columns (purchase_type, …)."""
    try:
        from models import ensure_purchase_orders_table_columns

        ensure_purchase_orders_table_columns(engine)
    except Exception as e:
        logger.warning("Could not patch purchase_orders table columns: %s", e)


def _ensure_fast_food_menu_items_table_matches_pos_models(engine) -> None:
    """Delegate to POS models.ensure_fast_food_menu_items_table_columns (not_discounted, …)."""
    try:
        from models import ensure_fast_food_menu_items_table_columns

        ensure_fast_food_menu_items_table_columns(engine)
    except Exception as e:
        logger.warning("Could not patch fast_food_menu_items table columns: %s", e)


def init_pos_database(app) -> None:
    """
    Create all ORM tables that do not exist and run initialize_database() seed/migrations.
    Safe to call on every app start (idempotent).
    """
    try:
        # Import after DATABASE_URL is set so engine points at Flask's database.
        from models import Base, engine, initialize_database

        Base.metadata.create_all(engine)
        initialize_database()
        app.logger.info("Database tables and seed data are ready.")
    except Exception as e:
        app.logger.exception("Database initialization failed: %s", e)
    # Run even if seed partially failed — fixes SELECT/INSERT on `sales` vs ORM mismatch
    try:
        from models import engine as _engine

        _ensure_sales_table_matches_pos_models(_engine)
        _ensure_purchase_orders_table_matches_pos_models(_engine)
        _ensure_fast_food_menu_items_table_matches_pos_models(_engine)
    except Exception as e:
        logger.warning("Sales / purchase_orders / fast_food_menu_items table column patch skipped: %s", e)
