"""
Database Migration Script
=========================
Compares SQLAlchemy models defined in src/models/__init__.py
with the actual MySQL database (pos_ss) and:
  1. Creates any MISSING tables
  2. Adds any MISSING columns to existing tables

Run:  python migrate_database.py
"""

import os
import sys

# ── Connection config (same as models/__init__.py) ──────────────────────────
DATABASE_URL = os.getenv(
    'DATABASE_URL',
    'mysql+pymysql://root:Usman5666!!@localhost:3306/pos_ss'
)

from sqlalchemy import create_engine, inspect, text, MetaData
from sqlalchemy.orm import sessionmaker

engine = create_engine(DATABASE_URL, echo=False)
connection = engine.connect()
inspector = inspect(engine)

# ── Existing tables in MySQL ────────────────────────────────────────────────
existing_tables = set(inspector.get_table_names())

print("=" * 70)
print("  DATABASE MIGRATION SCRIPT")
print("=" * 70)
print(f"\nDatabase URL : {DATABASE_URL}")
print(f"Existing tables in DB ({len(existing_tables)}): {sorted(existing_tables)}\n")

# ── Import all models so Base.metadata is fully populated ───────────────────
# We must NOT let models/__init__.py create_all or initialize – we just need
# the metadata.  The import itself registers all tables on Base.metadata.
# But since models/__init__.py calls create_all at module level, we rely on
# that being safe (it only creates what's missing).  Instead we'll build our
# own metadata from scratch by reflecting + comparing.

# Actually, we can just import Base and inspect its metadata.
# The models __init__.py already does create_all on import, which is fine –
# it will create missing tables automatically.  But if there are missing
# COLUMNS on existing tables, create_all won't add them.
# So we need to compare column-by-column.

# To avoid side-effects of importing models (like create_all), we parse the
# model metadata ourselves.  But that's complex.  Instead, let's just define
# every table + column right here and do the comparison manually.
# This is the safest approach – a self-contained migration.

# ── FULL TABLE DEFINITIONS from models/__init__.py ──────────────────────────
# Format: { 'table_name': [ (col_name, col_type_sql, extra), ... ] }
# col_type_sql = MySQL column type
# extra = additional SQL like "NOT NULL DEFAULT 0.0", "NULL", etc.

TABLES = {
    # ── Association Tables ──────────────────────────────────────────────
    'product_supplier': [
        ('product_id', 'INT', "NOT NULL"),
        ('supplier_id', 'INT', "NOT NULL"),
    ],
    'role_view_permission': [
        ('role', "ENUM('admin','salesperson','accountant')", "NOT NULL"),
        ('view_name', 'VARCHAR(100)', "NOT NULL"),
    ],

    # ── card_vendors ────────────────────────────────────────────────────
    'card_vendors': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('contact', 'VARCHAR(100)', 'NULL'),
        ('phone', 'VARCHAR(50)', 'NULL'),
        ('email', 'VARCHAR(100)', 'NULL'),
        ('address', 'VARCHAR(200)', 'NULL'),
        ('notes', 'VARCHAR(255)', 'NULL'),
    ],

    # ── card_orders ─────────────────────────────────────────────────────
    'card_orders': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('customer_id', 'INT', 'NOT NULL'),
        ('vendor_id', 'INT', 'NULL'),
        ('order_date', 'DATE', 'NOT NULL'),
        ('design_status', 'VARCHAR(20)', "NULL DEFAULT 'pending'"),
        ('design_by', 'VARCHAR(100)', 'NULL'),
        ('design_file', 'VARCHAR(255)', 'NULL'),
        ('client_advance', 'FLOAT', 'NULL DEFAULT 0'),
        ('client_final', 'FLOAT', 'NULL DEFAULT 0'),
        ('vendor_advance', 'FLOAT', 'NULL DEFAULT 0'),
        ('vendor_final', 'FLOAT', 'NULL DEFAULT 0'),
        ('printing_cost', 'FLOAT', 'NULL DEFAULT 0'),
        ('delivery_status', 'VARCHAR(20)', "NULL DEFAULT 'pending'"),
        ('delivery_date', 'DATE', 'NULL'),
        ('profit', 'FLOAT', 'NULL DEFAULT 0'),
        ('notes', 'VARCHAR(255)', 'NULL'),
    ],

    # ── courses ─────────────────────────────────────────────────────────
    'courses': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('duration_months', 'INT', 'NOT NULL'),
        ('fee', 'FLOAT', 'NOT NULL'),
    ],

    # ── student_course_registrations ────────────────────────────────────
    'student_course_registrations': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('student_id', 'INT', 'NOT NULL'),
        ('course_id', 'INT', 'NOT NULL'),
        ('start_date', 'DATE', 'NOT NULL'),
        ('advance_fee', 'FLOAT', 'NULL DEFAULT 0'),
        ('remaining_fee', 'FLOAT', 'NULL DEFAULT 0'),
        ('leave_days', 'INT', 'NULL DEFAULT 0'),
        ('days_remaining', 'INT', 'NULL DEFAULT 0'),
        ('category', 'VARCHAR(20)', "NULL DEFAULT 'morning'"),
    ],

    # ── students ────────────────────────────────────────────────────────
    'students': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('contact', 'VARCHAR(50)', 'NULL'),
        ('address', 'VARCHAR(200)', 'NULL'),
        ('date_of_birth', 'DATE', 'NULL'),
        ('registration_date', 'DATE', 'NULL'),
        ('photo_path', 'VARCHAR(255)', 'NULL'),
        ('academic_details', 'TEXT', 'NULL'),
        ('father_name', 'VARCHAR(100)', 'NULL'),
        ('cnic', 'VARCHAR(50)', 'NULL'),
        ('gender', 'VARCHAR(20)', 'NULL'),
        ('religion', 'VARCHAR(50)', 'NULL'),
        ('whatsapp', 'VARCHAR(50)', 'NULL'),
        ('email', 'VARCHAR(100)', 'NULL'),
        ('guardian_name', 'VARCHAR(100)', 'NULL'),
        ('session_morning', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('session_evening', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('session_afternoon', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('certificate_received', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('certificate_type', 'VARCHAR(100)', 'NULL'),
        ('certificate_issuer', 'VARCHAR(100)', 'NULL'),
    ],

    # ── view_permissions ────────────────────────────────────────────────
    'view_permissions': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('user_id', 'INT', 'NOT NULL'),
        ('view_name', 'VARCHAR(100)', 'NOT NULL'),
    ],

    # ── users ───────────────────────────────────────────────────────────
    'users': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('username', 'VARCHAR(50)', 'NOT NULL'),
        ('password', 'VARCHAR(255)', 'NOT NULL'),
        ('email', 'VARCHAR(100)', 'NULL'),
        ('first_name', 'VARCHAR(50)', 'NOT NULL'),
        ('last_name', 'VARCHAR(50)', 'NULL'),
        ('role', "ENUM('admin','salesperson','accountant')", 'NOT NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── categories ──────────────────────────────────────────────────────
    'categories': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('description', 'TEXT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── formulations ────────────────────────────────────────────────────
    'formulations': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(200)', 'NOT NULL'),
        ('description', 'TEXT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── shelves ─────────────────────────────────────────────────────────
    'shelves': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('location_code', 'VARCHAR(50)', 'NOT NULL'),
        ('description', 'VARCHAR(255)', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── suppliers ───────────────────────────────────────────────────────
    'suppliers': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('contact_person', 'VARCHAR(100)', 'NULL'),
        ('phone', 'VARCHAR(20)', 'NULL'),
        ('email', 'VARCHAR(100)', 'NULL'),
        ('address', 'TEXT', 'NULL'),
        ('credit_limit', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('current_credit', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('notes', 'TEXT', 'NULL'),
        ('vendor_id', 'INT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── supplier_credit_transactions ────────────────────────────────────
    'supplier_credit_transactions': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('supplier_id', 'INT', 'NOT NULL'),
        ('transaction_date', 'DATETIME', 'NULL'),
        ('amount', 'FLOAT', 'NOT NULL'),
        ('description', 'TEXT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── transaction_history ─────────────────────────────────────────────
    'transaction_history': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('transaction_type', 'VARCHAR(50)', 'NOT NULL'),
        ('amount', 'FLOAT', 'NOT NULL'),
        ('description', 'TEXT', 'NULL'),
        ('current_balance', 'FLOAT', 'NOT NULL'),
        ('new_balance', 'FLOAT', 'NOT NULL'),
        ('user_id', 'INT', 'NOT NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── transaction_historysss ──────────────────────────────────────────
    'transaction_historysss': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('purchase_amount', 'FLOAT', 'NOT NULL'),
        ('sale_amount', 'FLOAT', 'NOT NULL'),
        ('profit', 'FLOAT', 'NOT NULL'),
        ('description', 'VARCHAR(100)', 'NULL'),
        ('transaction_date', 'DATETIME', 'NULL'),
    ],

    # ── dealer_directory ────────────────────────────────────────────────
    'dealer_directory': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('phone_number', 'VARCHAR(20)', 'NOT NULL'),
        ('address', 'TEXT', 'NULL'),
        ('dealer_type', 'VARCHAR(50)', 'NOT NULL'),
        ('location', 'VARCHAR(100)', 'NULL'),
        ('contact_person', 'VARCHAR(100)', 'NULL'),
        ('contact_info', 'VARCHAR(20)', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── vehicle_directory ───────────────────────────────────────────────
    'vehicle_directory': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('phone_number', 'VARCHAR(20)', 'NOT NULL'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('address', 'TEXT', 'NULL'),
        ('place_type', 'VARCHAR(50)', 'NOT NULL'),
        ('location', 'VARCHAR(100)', 'NULL'),
        ('driver_name', 'VARCHAR(100)', 'NULL'),
        ('driver_contact', 'VARCHAR(20)', 'NULL'),
        ('license_number', 'VARCHAR(50)', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── tax_rates ───────────────────────────────────────────────────────
    'tax_rates': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('rate', 'FLOAT', 'NOT NULL'),
        ('location', 'VARCHAR(100)', 'NOT NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── product_taxes ───────────────────────────────────────────────────
    'product_taxes': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('product_id', 'INT', 'NOT NULL'),
        ('tax_rate_id', 'INT', 'NOT NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── warehouses ──────────────────────────────────────────────────────
    'warehouses': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('location', 'VARCHAR(100)', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── warehouse_products ──────────────────────────────────────────────
    'warehouse_products': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('warehouse_id', 'INT', 'NOT NULL'),
        ('product_id', 'INT', 'NOT NULL'),
        ('stock', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('stock_single', 'FLOAT', 'NULL DEFAULT 0.0'),
    ],

    # ── products ────────────────────────────────────────────────────────
    'products': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('code', 'VARCHAR(100)', 'NULL'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('translated_name', 'VARCHAR(150)', 'NULL'),
        ('category_id', 'INT', 'NULL'),
        ('formulation_id', 'INT', 'NULL'),
        ('shelf_id', 'INT', 'NULL'),
        ('pack_size', 'INT', 'NOT NULL DEFAULT 1'),
        ('stock_pack', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('stock_single', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('purchase_price_pack', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('sale_price_pack', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('purchase_price_single', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('sale_price_single', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('wholesale_price_pack', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('wholesale_price_single', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('profit', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('min_stock_level', 'FLOAT', 'NOT NULL DEFAULT 1.0'),
        ('expiry_date', 'DATETIME', 'NULL'),
        ('previous_pack_size', 'INT', 'NULL DEFAULT 0'),
        ('previous_stock_pack', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('previous_stock_single', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('previous_purchase_price', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('previous_sale_price', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('previous_sale_single', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('previous_purchase_single', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── banks ───────────────────────────────────────────────────────────
    'banks': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('contact_person', 'VARCHAR(100)', 'NULL'),
        ('phone', 'VARCHAR(20)', 'NULL'),
        ('email', 'VARCHAR(100)', 'NULL'),
        ('address', 'TEXT', 'NULL'),
        ('opening_balance', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('notes', 'TEXT', 'NULL'),
        ('current_balance', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── bank_transactions ───────────────────────────────────────────────
    'bank_transactions': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('bank_id', 'INT', 'NOT NULL'),
        ('register_id', 'INT', 'NULL'),
        ('via', 'VARCHAR(10)', 'NULL'),
        ('transaction_date', 'DATETIME', 'NULL'),
        ('amount', 'FLOAT', 'NOT NULL'),
        ('description', 'TEXT', 'NULL'),
        ('current_balance', 'FLOAT', 'NOT NULL'),
        ('remaining_balance', 'FLOAT', 'NOT NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── stock ───────────────────────────────────────────────────────────
    'stock': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('product_id', 'INT', 'NOT NULL'),
        ('initial_stock', 'INT', 'NOT NULL DEFAULT 0'),
        ('current_stock', 'INT', 'NOT NULL DEFAULT 0'),
        ('last_updated', 'DATETIME', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── customers ───────────────────────────────────────────────────────
    'customers': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('contact_person', 'VARCHAR(100)', 'NULL'),
        ('phone', 'VARCHAR(20)', 'NULL'),
        ('whatsapp_number', 'VARCHAR(20)', 'NULL'),
        ('email', 'VARCHAR(100)', 'NULL'),
        ('address', 'TEXT', 'NULL'),
        ('credit_limit', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('current_credit', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('opening_balance', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('notes', 'TEXT', 'NULL'),
        ('category', 'VARCHAR(50)', "NOT NULL DEFAULT ''"),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── credit_transactions ─────────────────────────────────────────────
    'credit_transactions': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('customer_id', 'INT', 'NOT NULL'),
        ('register_id', 'INT', 'NULL'),
        ('sale_id', 'INT', 'NULL DEFAULT 0'),
        ('transaction_date', 'DATETIME', 'NULL'),
        ('amount', 'FLOAT', 'NOT NULL'),
        ('via', 'VARCHAR(10)', 'NULL'),
        ('description', 'TEXT', 'NULL'),
        ('current_credit', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('remaining_credit', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('bank_id', 'INT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── sales_orders ────────────────────────────────────────────────────
    'sales_orders': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('customer_id', 'INT', 'NOT NULL'),
        ('order_date', 'DATETIME', 'NULL'),
        ('bank_id', 'INT', 'NULL'),
        ('status', 'VARCHAR(50)', "NULL DEFAULT 'Pending'"),
        ('total_amount', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── sales_order_items ───────────────────────────────────────────────
    'sales_order_items': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('order_id', 'INT', 'NOT NULL'),
        ('product_id', 'INT', 'NOT NULL'),
        ('quantity', 'FLOAT', 'NOT NULL DEFAULT 1.0'),
        ('unit_price', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('total_price', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('discount', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('unit_type', "ENUM('pack','single')", "NOT NULL DEFAULT 'pack'"),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── employees ───────────────────────────────────────────────────────
    'employees': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('first_name', 'VARCHAR(100)', 'NOT NULL'),
        ('last_name', 'VARCHAR(100)', 'NULL'),
        ('email', 'VARCHAR(100)', 'NULL'),
        ('phone', 'VARCHAR(20)', 'NOT NULL'),
        ('address', 'TEXT', 'NULL'),
        ('role', "ENUM('admin','salesperson','accountant')", "NOT NULL DEFAULT 'accountant'"),
        ('salary', 'FLOAT', 'NOT NULL'),
        ('hire_date', 'DATETIME', 'NULL'),
        ('notes', 'TEXT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── salary_payments ─────────────────────────────────────────────────
    'salary_payments': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('employee_id', 'INT', 'NOT NULL'),
        ('payment_date', 'DATETIME', 'NULL'),
        ('amount', 'FLOAT', 'NOT NULL'),
        ('register_id', 'INT', 'NULL'),
        ('payment_method', 'VARCHAR(50)', 'NOT NULL'),
        ('bank_id', 'INT', 'NULL'),
        ('description', 'TEXT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── purchase_orders ─────────────────────────────────────────────────
    'purchase_orders': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('customer_id', 'INT', 'NOT NULL'),
        ('order_date', 'DATETIME', 'NULL'),
        ('register_id', 'INT', 'NULL'),
        ('via', 'VARCHAR(10)', 'NULL'),
        ('expected_delivery_date', 'DATETIME', 'NULL'),
        ('status', "ENUM('Pending','Received','Cancelled','Returned')", "NOT NULL DEFAULT 'Pending'"),
        ('total_cost', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('received', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('terms_and_conditions', 'TEXT', 'NULL'),
        ('payment_method', 'VARCHAR(50)', "NOT NULL DEFAULT ''"),
        ('purchase_type', 'VARCHAR(50)', "NOT NULL DEFAULT 'inventory'"),
        ('bank_id', 'INT', 'NULL'),
        ('cash_paid', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('warehouse_id', 'INT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── purchase_order_items ────────────────────────────────────────────
    'purchase_order_items': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('purchase_order_id', 'INT', 'NOT NULL'),
        ('product_id', 'INT', 'NULL'),
        ('ingredient_id', 'INT', 'NULL'),
        ('quantity', 'INT', 'NOT NULL DEFAULT 0'),
        ('unit_size', 'INT', 'NOT NULL DEFAULT 1'),
        ('purchase_price_per_unit', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('expiry_date', 'DATETIME', 'NULL'),
        ('sale_price_per_unit', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('total_price', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('discount', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('translated_name', 'VARCHAR(255)', 'NULL'),
        ('shelf_id', 'INT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── sales ───────────────────────────────────────────────────────────
    'sales': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('bank_id', 'INT', 'NULL'),
        ('bank_ids', 'INT', 'NULL'),
        ('customer_id', 'INT', 'NULL'),
        ('phone_number', 'VARCHAR(100)', 'NULL'),
        ('sale_date', 'DATETIME', 'NULL'),
        ('total_amount', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('discount', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('delivery_fee', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('additional_charges', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('price_type', 'INT', 'NOT NULL DEFAULT 1'),
        ('tax_amount', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('cost_amount', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('fast_food_order_number', 'VARCHAR(50)', 'NULL'),
        ('payment_method', 'VARCHAR(50)', 'NOT NULL'),
        ('cashier_id', 'INT', 'NOT NULL'),
        ('received_amount', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('register_id', 'INT', 'NULL DEFAULT 0'),
        ('change', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('has_pending_payments', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('is_return', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('register_session_id', 'INT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── sale_items ──────────────────────────────────────────────────────
    'sale_items': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('register_id', 'INT', 'NULL DEFAULT 0'),
        ('sale_id', 'INT', 'NOT NULL'),
        ('product_id', 'INT', 'NOT NULL'),
        ('quantity', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('unit_price', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('discount', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('total_price', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('tax', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('is_return', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('unit_type', "ENUM('pack','single')", "NOT NULL DEFAULT 'pack'"),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── company_details ─────────────────────────────────────────────────
    'company_details': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('address', 'TEXT', 'NOT NULL'),
        ('phone', 'VARCHAR(100)', 'NOT NULL'),
        ('email', 'VARCHAR(100)', 'NOT NULL'),
        ('logo_path', 'VARCHAR(255)', 'NULL'),
        ('website', 'TEXT', 'NULL'),
        ('pn', 'VARCHAR(500)', 'NULL'),
        ('allow_negative_stock', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('allow_email', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── backup_settings ─────────────────────────────────────────────────
    'backup_settings': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('auto_backup_enabled', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('daily_backup_time', 'VARCHAR(5)', 'NULL'),
        ('instant_backup_enabled', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('backup_on_close', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('last_backup_date', 'DATETIME', 'NULL'),
        ('backup_directory', 'VARCHAR(255)', "NOT NULL DEFAULT ''"),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── gift_cards ──────────────────────────────────────────────────────
    'gift_cards': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('code', 'VARCHAR(50)', 'NOT NULL'),
        ('balance', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('issue_date', 'DATETIME', 'NULL'),
        ('expiry_date', 'DATETIME', 'NULL'),
        ('issued_to', 'VARCHAR(100)', 'NULL'),
        ('issued_by', 'INT', 'NOT NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── gift_card_transactions ──────────────────────────────────────────
    'gift_card_transactions': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('gift_card_id', 'INT', 'NOT NULL'),
        ('transaction_date', 'DATETIME', 'NULL'),
        ('transaction_type', "ENUM('issuance','redemption','refund')", 'NOT NULL'),
        ('amount', 'FLOAT', 'NOT NULL'),
        ('description', 'TEXT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── audit_logs ──────────────────────────────────────────────────────
    'audit_logs': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('user_id', 'INT', 'NOT NULL'),
        ('action', 'VARCHAR(255)', 'NOT NULL'),
        ('timestamp', 'DATETIME', 'NULL'),
        ('ip_address', 'VARCHAR(45)', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── pending_payments ────────────────────────────────────────────────
    'pending_payments': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('customer_id', 'INT', 'NOT NULL'),
        ('due_date', 'DATETIME', 'NOT NULL'),
        ('bank_id', 'INT', 'NULL'),
        ('amount', 'FLOAT', 'NOT NULL'),
        ('status', "ENUM('pending','Accepted','Cancelled')", "NULL DEFAULT 'pending'"),
        ('remarks', 'TEXT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── pending_payment_products ────────────────────────────────────────
    'pending_payment_products': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('pending_payment_id', 'INT', 'NOT NULL'),
        ('product_id', 'INT', 'NOT NULL'),
        ('quantity', 'FLOAT', 'NOT NULL'),
        ('sale_price', 'FLOAT', 'NOT NULL'),
        ('discount_percentage', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('total_price', 'FLOAT', 'NOT NULL'),
        ('product_name', 'VARCHAR(100)', 'NOT NULL'),
        ('product_code', 'VARCHAR(100)', 'NOT NULL'),
        ('unit_type', "ENUM('pack','single')", "NOT NULL DEFAULT 'pack'"),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── register_sessions ───────────────────────────────────────────────
    'register_sessions': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('status', "ENUM('open','closed')", "NULL DEFAULT 'open'"),
        ('opening_time', 'DATETIME', 'NULL'),
        ('closing_time', 'DATETIME', 'NULL'),
        ('opening_cash', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('closing_cash', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('total_sales', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('return_amount', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('total_expenses', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('total_cash_sales', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('total_credit_sales', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('net_balance', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('hard_cash_received_from_customer', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('salary_paid_bank', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('manually_add_bank', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('manually_add_bnked', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('hard_cash_paid_to_vendors', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('cash_purchase', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('credit_purchase', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('bank_transfer_purchase', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('total_purchases', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('return_purchases', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('salary_paid', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('bank_paid_for_purchases', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('amount_paid_to_vendors', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('received_credit_from_customer', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('credid_from_bank', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('credit_via_manually', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('bank_transfer_sales', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('user_id', 'INT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── expenses ────────────────────────────────────────────────────────
    'expenses': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('amount', 'FLOAT', 'NOT NULL'),
        ('remarks', 'VARCHAR(255)', 'NULL'),
        ('date', 'DATETIME', 'NULL'),
        ('expense_type', "ENUM('Fixed','Variable','One-Time')", 'NOT NULL'),
        ('user_id', 'INT', 'NULL'),
        ('register_id', 'INT', 'NOT NULL DEFAULT 0'),
        ('register_session_id', 'INT', 'NOT NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── print_settings ──────────────────────────────────────────────────
    'print_settings': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('receipt_page_size', "ENUM('A4','75mm','57mm')", "NOT NULL DEFAULT 'A4'"),
        ('receipt_font', 'VARCHAR(100)', "NOT NULL DEFAULT 'Arial'"),
        ('receipt_font_size', 'INT', 'NOT NULL DEFAULT 12'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── vendors ─────────────────────────────────────────────────────────
    'vendors': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('contact_person', 'VARCHAR(100)', 'NULL'),
        ('phone', 'VARCHAR(20)', 'NULL'),
        ('email', 'VARCHAR(100)', 'NULL'),
        ('address', 'TEXT', 'NULL'),
        ('credit_limit', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('current_credit', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('notes', 'TEXT', 'NULL'),
        ('opening_balance', 'FLOAT', 'NULL DEFAULT 0.0'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── vendor_credit_transactions ──────────────────────────────────────
    'vendor_credit_transactions': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('vendor_id', 'INT', 'NOT NULL'),
        ('transaction_date', 'DATETIME', 'NULL'),
        ('amount', 'FLOAT', 'NOT NULL'),
        ('description', 'TEXT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── expiry_settings ─────────────────────────────────────────────────
    'expiry_settings': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('expiry_date', 'DATETIME', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── cars ────────────────────────────────────────────────────────────
    'cars': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(255)', 'NULL'),
        ('registration_number', 'VARCHAR(100)', 'NULL'),
        ('company', 'VARCHAR(100)', 'NULL'),
    ],

    # ── car_rentals ─────────────────────────────────────────────────────
    'car_rentals': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('car_id', 'INT', 'NOT NULL'),
        ('customer_name', 'VARCHAR(255)', 'NOT NULL'),
        ('location_from', 'VARCHAR(255)', 'NOT NULL'),
        ('location_to', 'VARCHAR(255)', 'NOT NULL'),
        ('customer_id_card_number', 'VARCHAR(50)', 'NULL'),
        ('rental_start_date', 'DATETIME', 'NOT NULL'),
        ('rental_end_date', 'DATETIME', 'NULL'),
        ('profit_earned', 'FLOAT', 'NULL'),
    ],

    # ── student_attendance ──────────────────────────────────────────────
    'student_attendance': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('registration_id', 'INT', 'NOT NULL'),
        ('date', 'DATE', 'NOT NULL'),
        ('status', 'VARCHAR(10)', 'NOT NULL'),
    ],

    # ── employee_attendance ─────────────────────────────────────────────
    'employee_attendance': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('employee_id', 'INT', 'NOT NULL'),
        ('date', 'DATE', 'NOT NULL'),
        ('status', 'VARCHAR(10)', 'NOT NULL'),
    ],

    # ── employee_daily_earnings ─────────────────────────────────────────
    'employee_daily_earnings': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('employee_id', 'INT', 'NOT NULL'),
        ('date', 'DATE', 'NOT NULL'),
        ('amount', 'FLOAT', 'NOT NULL'),
        ('description', 'VARCHAR(255)', 'NULL'),
    ],

    # ── fast_food_categories ────────────────────────────────────────────
    'fast_food_categories': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('description', 'TEXT', 'NULL'),
        ('display_order', 'INT', 'NULL DEFAULT 0'),
        ('is_active', 'TINYINT(1)', 'NULL DEFAULT 1'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── ingredient_categories ───────────────────────────────────────────
    'ingredient_categories': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('description', 'TEXT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── ingredients ─────────────────────────────────────────────────────
    'ingredients': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('code', 'VARCHAR(50)', 'NULL'),
        ('category_id', 'INT', 'NOT NULL'),
        ('description', 'TEXT', 'NULL'),
        ('current_stock', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('min_stock_level', 'FLOAT', 'NOT NULL DEFAULT 1.0'),
        ('unit', 'VARCHAR(20)', "NOT NULL DEFAULT 'kg'"),
        ('purchase_price_per_unit', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('supplier_id', 'INT', 'NULL'),
        ('is_vegetarian', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('is_gluten_free', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('allergens', 'TEXT', 'NULL'),
        ('expiry_date', 'DATETIME', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── fast_food_menu_items ────────────────────────────────────────────
    'fast_food_menu_items': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('code', 'VARCHAR(50)', 'NULL'),
        ('category_id', 'INT', 'NOT NULL'),
        ('description', 'TEXT', 'NULL'),
        ('is_vegetarian', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('is_gluten_free', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('spice_level', 'VARCHAR(20)', "NULL DEFAULT 'Mild'"),
        ('preparation_time', 'INT', 'NULL DEFAULT 15'),
        ('kitchen_type', 'VARCHAR(20)', "NOT NULL DEFAULT 'cafe'"),
        ('image_path', 'VARCHAR(255)', 'NULL'),
        ('thumbnail_path', 'VARCHAR(255)', 'NULL'),
        ('base_price', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('is_available', 'TINYINT(1)', 'NULL DEFAULT 1'),
        ('is_featured', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── fast_food_ingredients ───────────────────────────────────────────
    'fast_food_ingredients': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('fast_food_menu_item_id', 'INT', 'NOT NULL'),
        ('ingredient_id', 'INT', 'NOT NULL'),
        ('fast_food_size_id', 'INT', 'NULL'),
        ('quantity', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('cost_per_item', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── fast_food_sizes ─────────────────────────────────────────────────
    'fast_food_sizes': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('fast_food_menu_item_id', 'INT', 'NOT NULL'),
        ('size_name', 'VARCHAR(20)', 'NOT NULL'),
        ('size_description', 'VARCHAR(100)', 'NULL'),
        ('base_price', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('is_available', 'TINYINT(1)', 'NULL DEFAULT 1'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── fast_food_deals ─────────────────────────────────────────────────
    'fast_food_deals': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('description', 'TEXT', 'NULL'),
        ('image_path', 'VARCHAR(255)', 'NULL'),
        ('thumbnail_path', 'VARCHAR(255)', 'NULL'),
        ('original_price', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('deal_price', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('discount_percentage', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('is_active', 'TINYINT(1)', 'NULL DEFAULT 1'),
        ('valid_from', 'DATETIME', 'NULL'),
        ('valid_until', 'DATETIME', 'NULL'),
        ('max_uses', 'INT', 'NULL'),
        ('current_uses', 'INT', 'NULL DEFAULT 0'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── fast_food_deal_items ────────────────────────────────────────────
    'fast_food_deal_items': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('deal_id', 'INT', 'NOT NULL'),
        ('fast_food_menu_item_id', 'INT', 'NULL'),
        ('ingredient_id', 'INT', 'NULL'),
        ('item_type', 'VARCHAR(20)', 'NOT NULL'),
        ('quantity', 'INT', 'NOT NULL DEFAULT 1'),
        ('size', 'VARCHAR(20)', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── restaurant_tables ───────────────────────────────────────────────
    'restaurant_tables': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('table_number', 'VARCHAR(20)', 'NOT NULL'),
        ('table_name', 'VARCHAR(100)', 'NULL'),
        ('capacity', 'INT', 'NOT NULL DEFAULT 4'),
        ('section', 'VARCHAR(50)', 'NULL'),
        ('status', 'VARCHAR(20)', "NOT NULL DEFAULT 'available'"),
        ('current_order_id', 'INT', 'NULL'),
        ('occupied_since', 'DATETIME', 'NULL'),
        ('position_x', 'INT', 'NULL DEFAULT 0'),
        ('position_y', 'INT', 'NULL DEFAULT 0'),
        ('is_active', 'TINYINT(1)', 'NULL DEFAULT 1'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── fast_food_orders ────────────────────────────────────────────────
    'fast_food_orders': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('order_number', 'VARCHAR(50)', 'NOT NULL'),
        ('customer_id', 'INT', 'NULL'),
        ('customer_name', 'VARCHAR(100)', 'NULL'),
        ('customer_phone', 'VARCHAR(20)', 'NULL'),
        ('customer_address', 'TEXT', 'NULL'),
        ('table_id', 'INT', 'NULL'),
        ('order_type', 'VARCHAR(20)', "NOT NULL DEFAULT 'dine_in'"),
        ('order_status', 'VARCHAR(20)', "NOT NULL DEFAULT 'pending'"),
        ('waiter_name', 'VARCHAR(100)', 'NULL'),
        ('waiter_user_id', 'INT', 'NULL'),
        ('delivery_address', 'TEXT', 'NULL'),
        ('delivery_phone', 'VARCHAR(20)', 'NULL'),
        ('delivery_instructions', 'TEXT', 'NULL'),
        ('estimated_delivery_time', 'DATETIME', 'NULL'),
        ('subtotal', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('tax_amount', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('discount_percentage', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('discount_amount', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('delivery_fee', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('additional_charges', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('cost_amount', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('total_amount', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('payment_method', 'VARCHAR(20)', "NOT NULL DEFAULT 'cash'"),
        ('payment_status', 'VARCHAR(20)', "NOT NULL DEFAULT 'pending'"),
        ('stock_deducted', 'TINYINT(1)', 'NOT NULL DEFAULT 0'),
        ('assigned_kitchen_staff', 'INT', 'NULL'),
        ('preparation_start_time', 'DATETIME', 'NULL'),
        ('preparation_end_time', 'DATETIME', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── fast_food_order_items ───────────────────────────────────────────
    'fast_food_order_items': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('order_id', 'INT', 'NOT NULL'),
        ('fast_food_menu_item_id', 'INT', 'NULL'),
        ('size', 'VARCHAR(20)', 'NOT NULL'),
        ('quantity', 'INT', 'NOT NULL DEFAULT 1'),
        ('unit_price', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('total_price', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('custom_instructions', 'TEXT', 'NULL'),
        ('extra_ingredients', 'TEXT', 'NULL'),
        ('removed_ingredients', 'TEXT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── kitchen_display ─────────────────────────────────────────────────
    'kitchen_display': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('order_id', 'INT', 'NOT NULL'),
        ('display_order', 'INT', 'NOT NULL DEFAULT 0'),
        ('priority_level', 'VARCHAR(20)', "NOT NULL DEFAULT 'normal'"),
        ('estimated_completion_time', 'DATETIME', 'NULL'),
        ('is_acknowledged', 'TINYINT(1)', 'NULL DEFAULT 0'),
        ('acknowledged_by', 'INT', 'NULL'),
        ('acknowledged_at', 'DATETIME', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],

    # ── delivery_zones ──────────────────────────────────────────────────
    'delivery_zones': [
        ('id', 'INT', 'NOT NULL AUTO_INCREMENT PRIMARY KEY'),
        ('name', 'VARCHAR(100)', 'NOT NULL'),
        ('description', 'TEXT', 'NULL'),
        ('delivery_fee', 'FLOAT', 'NOT NULL DEFAULT 0.0'),
        ('estimated_delivery_time', 'INT', 'NOT NULL DEFAULT 30'),
        ('is_active', 'TINYINT(1)', 'NULL DEFAULT 1'),
        ('area_description', 'TEXT', 'NULL'),
        ('created_at', 'DATETIME', 'NULL'),
        ('updated_at', 'DATETIME', 'NULL'),
    ],
}

# ── Foreign key definitions (table -> [(col, ref_table, ref_col), ...]) ─────
FOREIGN_KEYS = {
    'product_supplier': [
        ('product_id', 'products', 'id'),
        ('supplier_id', 'suppliers', 'id'),
    ],
    'card_orders': [
        ('customer_id', 'customers', 'id'),
        ('vendor_id', 'card_vendors', 'id'),
    ],
    'student_course_registrations': [
        ('student_id', 'students', 'id'),
        ('course_id', 'courses', 'id'),
    ],
    'view_permissions': [
        ('user_id', 'users', 'id'),
    ],
    'suppliers': [
        ('vendor_id', 'vendors', 'id'),
    ],
    'supplier_credit_transactions': [
        ('supplier_id', 'suppliers', 'id'),
    ],
    'transaction_history': [
        ('user_id', 'users', 'id'),
    ],
    'product_taxes': [
        ('product_id', 'products', 'id'),
        ('tax_rate_id', 'tax_rates', 'id'),
    ],
    'warehouse_products': [
        ('warehouse_id', 'warehouses', 'id'),
        ('product_id', 'products', 'id'),
    ],
    'products': [
        ('category_id', 'categories', 'id'),
        ('formulation_id', 'formulations', 'id'),
        ('shelf_id', 'shelves', 'id'),
    ],
    'bank_transactions': [
        ('bank_id', 'banks', 'id'),
    ],
    'stock': [
        ('product_id', 'products', 'id'),
    ],
    'credit_transactions': [
        ('customer_id', 'customers', 'id'),
        ('bank_id', 'banks', 'id'),
    ],
    'sales_orders': [
        ('customer_id', 'customers', 'id'),
        ('bank_id', 'banks', 'id'),
    ],
    'sales_order_items': [
        ('order_id', 'sales_orders', 'id'),
        ('product_id', 'products', 'id'),
    ],
    'salary_payments': [
        ('employee_id', 'employees', 'id'),
        ('bank_id', 'banks', 'id'),
    ],
    'purchase_orders': [
        ('customer_id', 'customers', 'id'),
        ('bank_id', 'banks', 'id'),
        ('warehouse_id', 'warehouses', 'id'),
    ],
    'purchase_order_items': [
        ('purchase_order_id', 'purchase_orders', 'id'),
        ('product_id', 'products', 'id'),
        ('ingredient_id', 'ingredients', 'id'),
        ('shelf_id', 'shelves', 'id'),
    ],
    'sales': [
        ('bank_id', 'banks', 'id'),
        ('customer_id', 'customers', 'id'),
        ('cashier_id', 'users', 'id'),
        ('register_session_id', 'register_sessions', 'id'),
    ],
    'sale_items': [
        ('sale_id', 'sales', 'id'),
        ('product_id', 'products', 'id'),
    ],
    'gift_cards': [
        ('issued_by', 'users', 'id'),
    ],
    'gift_card_transactions': [
        ('gift_card_id', 'gift_cards', 'id'),
    ],
    'audit_logs': [
        ('user_id', 'users', 'id'),
    ],
    'pending_payments': [
        ('customer_id', 'customers', 'id'),
        ('bank_id', 'banks', 'id'),
    ],
    'pending_payment_products': [
        ('pending_payment_id', 'pending_payments', 'id'),
        ('product_id', 'products', 'id'),
    ],
    'register_sessions': [
        ('user_id', 'users', 'id'),
    ],
    'expenses': [
        ('user_id', 'users', 'id'),
        ('register_session_id', 'register_sessions', 'id'),
    ],
    'vendor_credit_transactions': [
        ('vendor_id', 'vendors', 'id'),
    ],
    'student_attendance': [
        ('registration_id', 'student_course_registrations', 'id'),
    ],
    'employee_attendance': [
        ('employee_id', 'employees', 'id'),
    ],
    'employee_daily_earnings': [
        ('employee_id', 'employees', 'id'),
    ],
    'fast_food_categories': [],
    'ingredient_categories': [],
    'ingredients': [
        ('category_id', 'ingredient_categories', 'id'),
        ('supplier_id', 'suppliers', 'id'),
    ],
    'fast_food_menu_items': [
        ('category_id', 'fast_food_categories', 'id'),
    ],
    'fast_food_ingredients': [
        ('fast_food_menu_item_id', 'fast_food_menu_items', 'id'),
        ('ingredient_id', 'ingredients', 'id'),
        ('fast_food_size_id', 'fast_food_sizes', 'id'),
    ],
    'fast_food_sizes': [
        ('fast_food_menu_item_id', 'fast_food_menu_items', 'id'),
    ],
    'fast_food_deals': [],
    'fast_food_deal_items': [
        ('deal_id', 'fast_food_deals', 'id'),
        ('fast_food_menu_item_id', 'fast_food_menu_items', 'id'),
        ('ingredient_id', 'ingredients', 'id'),
    ],
    'restaurant_tables': [],
    'fast_food_orders': [
        ('customer_id', 'customers', 'id'),
        ('table_id', 'restaurant_tables', 'id'),
        ('assigned_kitchen_staff', 'employees', 'id'),
    ],
    'fast_food_order_items': [
        ('order_id', 'fast_food_orders', 'id'),
        ('fast_food_menu_item_id', 'fast_food_menu_items', 'id'),
    ],
    'kitchen_display': [
        ('order_id', 'fast_food_orders', 'id'),
        ('acknowledged_by', 'employees', 'id'),
    ],
    'delivery_zones': [],
}

# ── Primary keys for association tables (composite PKs) ─────────────────────
COMPOSITE_PKS = {
    'product_supplier': ['product_id', 'supplier_id'],
    'role_view_permission': ['role', 'view_name'],
}

# ── Migration Logic ─────────────────────────────────────────────────────────
statements = []  # Collect all ALTER / CREATE statements

# ─── 1. CREATE missing tables ──────────────────────────────────────────────
missing_tables = []
for table_name, columns in TABLES.items():
    if table_name not in existing_tables:
        missing_tables.append(table_name)

if missing_tables:
    print(f"\n{'─'*70}")
    print(f"MISSING TABLES ({len(missing_tables)}):")
    for t in sorted(missing_tables):
        print(f"  ✗  {t}")
    print(f"{'─'*70}")
else:
    print("\n✓ All tables already exist in the database.")

for table_name in missing_tables:
    columns = TABLES[table_name]
    col_defs = []
    for col_name, col_type, col_extra in columns:
        col_defs.append(f"  `{col_name}` {col_type} {col_extra}")

    # Add foreign keys
    fks = FOREIGN_KEYS.get(table_name, [])
    for fk_col, fk_ref_table, fk_ref_col in fks:
        fk_name = f"fk_{table_name}_{fk_col}"
        col_defs.append(
            f"  CONSTRAINT `{fk_name}` FOREIGN KEY (`{fk_col}`) REFERENCES `{fk_ref_table}`(`{fk_ref_col}`)"
        )

    # Composite primary keys for association tables
    if table_name in COMPOSITE_PKS:
        pk_cols = ', '.join(f'`{c}`' for c in COMPOSITE_PKS[table_name])
        col_defs.append(f"  PRIMARY KEY ({pk_cols})")

    cols_sql = ',\n'.join(col_defs)
    create_sql = f"CREATE TABLE IF NOT EXISTS `{table_name}` (\n{cols_sql}\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;"
    statements.append(('CREATE TABLE', table_name, create_sql))

# ─── 2. ADD missing columns to existing tables ─────────────────────────────
print(f"\n{'─'*70}")
print("CHECKING EXISTING TABLES FOR MISSING COLUMNS...")
print(f"{'─'*70}")

columns_added = 0
for table_name, expected_columns in TABLES.items():
    if table_name not in existing_tables:
        continue  # Will be created above

    # Get existing columns from MySQL
    try:
        db_columns = inspector.get_columns(table_name)
    except Exception as e:
        print(f"  ⚠ Could not inspect table '{table_name}': {e}")
        continue

    existing_col_names = {col['name'].lower() for col in db_columns}

    for col_name, col_type, col_extra in expected_columns:
        if col_name.lower() in existing_col_names:
            continue  # Column already exists

        # Skip AUTO_INCREMENT PRIMARY KEY for ALTER (already has id)
        clean_extra = col_extra.replace('AUTO_INCREMENT PRIMARY KEY', '').replace('AUTO_INCREMENT', '').replace('PRIMARY KEY', '').strip()
        if not clean_extra:
            clean_extra = 'NULL'

        alter_sql = f"ALTER TABLE `{table_name}` ADD COLUMN `{col_name}` {col_type} {clean_extra};"
        statements.append(('ADD COLUMN', f"{table_name}.{col_name}", alter_sql))
        columns_added += 1
        print(f"  ✗  {table_name}.{col_name}  ({col_type} {clean_extra})")

if columns_added == 0:
    print("  ✓ All columns are present in existing tables.")

# ─── 3. Execute all statements ──────────────────────────────────────────────
print(f"\n{'='*70}")
print(f"  MIGRATION SUMMARY")
print(f"{'='*70}")
print(f"  Tables to create : {len(missing_tables)}")
print(f"  Columns to add   : {columns_added}")
print(f"  Total statements : {len(statements)}")
print(f"{'='*70}")

if not statements:
    print("\n✅ Database is fully in sync with models. Nothing to do!")
    connection.close()
    engine.dispose()
    sys.exit(0)

print("\nExecuting migration statements...\n")

success_count = 0
error_count = 0
errors = []

for stmt_type, stmt_target, sql in statements:
    try:
        connection.execute(text(sql))
        connection.commit()
        print(f"  ✓ {stmt_type}: {stmt_target}")
        success_count += 1
    except Exception as e:
        error_str = str(e)
        # Ignore "already exists" errors gracefully
        if 'already exists' in error_str.lower() or 'duplicate column' in error_str.lower():
            print(f"  ⊘ {stmt_type}: {stmt_target} (already exists, skipped)")
            success_count += 1
        else:
            print(f"  ✗ {stmt_type}: {stmt_target}")
            print(f"    ERROR: {error_str[:200]}")
            errors.append((stmt_target, error_str[:200]))
            error_count += 1

# ── Final Report ────────────────────────────────────────────────────────────
print(f"\n{'='*70}")
print(f"  MIGRATION COMPLETE")
print(f"{'='*70}")
print(f"  Successful : {success_count}")
print(f"  Errors     : {error_count}")

if errors:
    print(f"\n  ERRORS DETAIL:")
    for target, err in errors:
        print(f"    - {target}: {err}")

print(f"{'='*70}")

# ── Verify final state ─────────────────────────────────────────────────────
# Re-inspect
inspector2 = inspect(engine)
final_tables = set(inspector2.get_table_names())
print(f"\nFinal table count in DB: {len(final_tables)}")
print(f"Tables defined in models: {len(TABLES)}")

still_missing = set(TABLES.keys()) - final_tables
if still_missing:
    print(f"\n⚠ Still missing tables: {sorted(still_missing)}")
else:
    print("✅ All model tables now exist in the database!")

connection.close()
engine.dispose()
print("\nDone. Migration script finished.\n")

