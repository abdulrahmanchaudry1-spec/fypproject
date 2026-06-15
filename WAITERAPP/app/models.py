"""
Models for Waiter App - Maps to the SAME MySQL database as POS system.
These are read/write models that mirror the POS database tables.
"""
from . import db
from datetime import datetime
from sqlalchemy import text
from sqlalchemy.orm import foreign
import enum
import bcrypt


class UserRoleEnum(str, enum.Enum):
    admin = "admin"
    salesperson = "salesperson"
    accountant = "accountant"


class User(db.Model):
    """
    Maps to POS `users` table (shared MySQL).
    Waiter app only allows `salesperson` users to login.
    """
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)  # bcrypt hash (string)
    email = db.Column(db.String(100), nullable=True)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=True)
    role = db.Column(db.String(20), nullable=False)

    @property
    def full_name(self) -> str:
        fn = (self.first_name or "").strip()
        ln = (self.last_name or "").strip()
        return (f"{fn} {ln}".strip()) or self.username

    def check_password(self, raw_password: str) -> bool:
        if not raw_password:
            return False
        try:
            return bcrypt.checkpw(raw_password.encode("utf-8"), (self.password or "").encode("utf-8"))
        except Exception:
            return False


class Customer(db.Model):
    """
    Maps to POS `customers` table (shared MySQL).
    We only use a small subset of fields needed for billing/receipt.
    """
    __tablename__ = "customers"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    category = db.Column(db.String(50), nullable=False, default="customer")

    # Keep these defaults to match POS expectations (avoid NOT NULL issues)
    credit_limit = db.Column(db.Float, nullable=False, default=0.0)
    current_credit = db.Column(db.Float, nullable=False, default=0.0)
    opening_balance = db.Column(db.Float, nullable=False, default=0.0)

    address = db.Column(db.Text, nullable=True)
    email = db.Column(db.String(100), nullable=True)
    contact_person = db.Column(db.String(100), nullable=True)
    whatsapp_number = db.Column(db.String(20), nullable=True)
    notes = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "phone": self.phone,
            "category": self.category,
        }


class RestaurantTable(db.Model):
    """Restaurant tables for dine-in orders"""
    __tablename__ = 'restaurant_tables'
    
    id = db.Column(db.Integer, primary_key=True)
    table_number = db.Column(db.String(20), unique=True, nullable=False)
    table_name = db.Column(db.String(100), nullable=True)
    capacity = db.Column(db.Integer, nullable=False, default=4)
    section = db.Column(db.String(50), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="available")
    current_order_id = db.Column(db.Integer, nullable=True)
    occupied_since = db.Column(db.DateTime, nullable=True)
    position_x = db.Column(db.Integer, default=0)
    position_y = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    # Use local time to match POS behavior (POS uses DB/server local time)
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, onupdate=datetime.now)
    
    def to_dict(self):
        return {
            'id': self.id,
            'table_number': self.table_number,
            'table_name': self.table_name or self.table_number,
            'capacity': self.capacity,
            'section': self.section or 'Main',
            'status': self.status,
            'current_order_id': self.current_order_id,
            'occupied_since': self.occupied_since.isoformat() if self.occupied_since else None,
            'is_active': self.is_active,
        }


class FastFoodCategory(db.Model):
    """Fast food menu categories"""
    __tablename__ = 'fast_food_categories'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    display_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    
    items = db.relationship('FastFoodMenuItem', back_populates='category', lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'display_order': self.display_order,
            'is_active': self.is_active,
        }


class FastFoodMenuItem(db.Model):
    """Fast food menu items"""
    __tablename__ = 'fast_food_menu_items'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(50), unique=True, nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey('fast_food_categories.id'), nullable=False)
    description = db.Column(db.Text, nullable=True)
    image_path = db.Column(db.String(255), nullable=True)
    thumbnail_path = db.Column(db.String(255), nullable=True)
    base_price = db.Column(db.Float, nullable=False, default=0.0)
    is_available = db.Column(db.Boolean, default=True)
    is_featured = db.Column(db.Boolean, default=False)
    preparation_time = db.Column(db.Integer, default=15)
    
    category = db.relationship('FastFoodCategory', back_populates='items')
    sizes = db.relationship('FastFoodSize', back_populates='menu_item', lazy='joined')
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'code': self.code,
            'category_id': self.category_id,
            'category_name': self.category.name if self.category else '',
            'description': self.description,
            'image_path': self.image_path,
            'thumbnail_path': self.thumbnail_path,
            'base_price': self.base_price,
            'is_available': self.is_available,
            'preparation_time': self.preparation_time,
            'sizes': [s.to_dict() for s in self.sizes] if self.sizes else [],
        }


class FastFoodSize(db.Model):
    """Available sizes for menu items"""
    __tablename__ = 'fast_food_sizes'
    
    id = db.Column(db.Integer, primary_key=True)
    fast_food_menu_item_id = db.Column(db.Integer, db.ForeignKey('fast_food_menu_items.id'), nullable=False)
    size_name = db.Column(db.String(20), nullable=False)
    size_description = db.Column(db.String(100), nullable=True)
    base_price = db.Column(db.Float, nullable=False, default=0.0)
    is_available = db.Column(db.Boolean, default=True)
    
    menu_item = db.relationship('FastFoodMenuItem', back_populates='sizes')
    
    def to_dict(self):
        return {
            'id': self.id,
            'menu_item_id': self.fast_food_menu_item_id,
            'size_name': self.size_name,
            'size_description': self.size_description,
            'base_price': self.base_price,
            'is_available': self.is_available,
        }


class FastFoodDeal(db.Model):
    """Combo deals"""
    __tablename__ = 'fast_food_deals'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    image_path = db.Column(db.String(255), nullable=True)
    original_price = db.Column(db.Float, nullable=False, default=0.0)
    deal_price = db.Column(db.Float, nullable=False, default=0.0)
    discount_percentage = db.Column(db.Float, nullable=False, default=0.0)
    is_active = db.Column(db.Boolean, default=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'original_price': self.original_price,
            'deal_price': self.deal_price,
            'discount_percentage': self.discount_percentage,
            'is_active': self.is_active,
        }


class FastFoodOrder(db.Model):
    """Orders"""
    __tablename__ = 'fast_food_orders'
    
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(50), unique=True, nullable=False)
    customer_id = db.Column(db.Integer, nullable=True)
    # Optional: allow typing customer info without creating/saving a Customer record
    customer_name = db.Column(db.String(100), nullable=True)
    customer_phone = db.Column(db.String(20), nullable=True)
    customer_address = db.Column(db.Text, nullable=True)
    table_id = db.Column(db.Integer, db.ForeignKey('restaurant_tables.id'), nullable=True)
    order_type = db.Column(db.String(20), nullable=False, default="dine_in")
    order_status = db.Column(db.String(20), nullable=False, default="pending")
    waiter_name = db.Column(db.String(100), nullable=True)
    # POS user id of the waiter/salesperson who created the order
    waiter_user_id = db.Column(db.Integer, nullable=True, index=True)
    
    delivery_address = db.Column(db.Text, nullable=True)
    delivery_phone = db.Column(db.String(20), nullable=True)
    
    subtotal = db.Column(db.Float, nullable=False, default=0.0)
    tax_amount = db.Column(db.Float, nullable=False, default=0.0)
    discount_percentage = db.Column(db.Float, nullable=False, default=0.0)
    discount_amount = db.Column(db.Float, nullable=False, default=0.0)
    delivery_fee = db.Column(db.Float, nullable=False, default=0.0)
    additional_charges = db.Column(db.Float, nullable=False, default=0.0)
    # Ingredient cost / COGS (POS uses this for profit reports)
    cost_amount = db.Column(db.Float, nullable=False, default=0.0)
    total_amount = db.Column(db.Float, nullable=False, default=0.0)
    # Total ingredient cost (POS `fast_food_orders.total_cost` — required by MySQL when column has no default)
    total_cost = db.Column(db.Float, nullable=False, default=0.0)
    # Gross profit on order (POS `profit_amount`; MySQL may require explicit value on insert)
    profit_amount = db.Column(db.Float, nullable=False, default=0.0)
    # Inventory tracking (POS expects this column; ensure it defaults to False for waiter-created orders)
    stock_deducted = db.Column(db.Boolean, nullable=False, default=False)
    # POS `inventory_applied` — must be mapped if DB column is NOT NULL without default
    inventory_applied = db.Column(db.Boolean, nullable=True, default=False)
    
    payment_method = db.Column(db.String(20), nullable=False, default="cash")
    payment_status = db.Column(db.String(20), nullable=False, default="pending")
    
    # Use local time to match POS behavior
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, onupdate=datetime.now)
    
    # Relationships
    table = db.relationship('RestaurantTable', foreign_keys=[table_id])
    # Customer relationship is view-only because some DBs don't have a formal FK constraint.
    customer = db.relationship(
        'Customer',
        primaryjoin=foreign(customer_id) == Customer.id,
        viewonly=True,
        lazy='joined'
    )
    order_items = db.relationship('FastFoodOrderItem', back_populates='order', lazy='joined')
    
    def to_dict(self):
        resolved_customer_name = (self.customer_name or "").strip() or (self.customer.name if self.customer else None)
        resolved_customer_phone = (self.customer_phone or "").strip() or (self.customer.phone if self.customer else None)
        resolved_customer_address = (self.customer_address or "").strip() or (self.customer.address if self.customer else None)
        return {
            'id': self.id,
            'order_number': self.order_number,
            'customer_id': self.customer_id,
            'customer_name': resolved_customer_name,
            'customer_phone': resolved_customer_phone,
            'customer_address': resolved_customer_address,
            'table_id': self.table_id,
            'table_number': self.table.table_number if self.table else None,
            'order_type': self.order_type,
            'order_status': self.order_status,
            'waiter_name': self.waiter_name,
            'waiter_user_id': self.waiter_user_id,
            'subtotal': self.subtotal,
            'tax_amount': self.tax_amount,
            'discount_percentage': self.discount_percentage,
            'discount_amount': self.discount_amount,
            'delivery_fee': self.delivery_fee,
            'additional_charges': self.additional_charges,
            'cost_amount': self.cost_amount,
            'total_amount': self.total_amount,
            'total_cost': float(self.total_cost or 0),
            'profit_amount': float(self.profit_amount or 0),
            'stock_deducted': bool(self.stock_deducted),
            'inventory_applied': bool(self.inventory_applied),
            'payment_method': self.payment_method,
            'payment_status': self.payment_status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'items': [item.to_dict() for item in self.order_items] if self.order_items else [],
        }


class FastFoodOrderItem(db.Model):
    """Order line items"""
    __tablename__ = 'fast_food_order_items'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('fast_food_orders.id'), nullable=False)
    fast_food_menu_item_id = db.Column(db.Integer, db.ForeignKey('fast_food_menu_items.id'), nullable=True)
    size = db.Column(db.String(20), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    unit_price = db.Column(db.Float, nullable=False, default=0.0)
    total_price = db.Column(db.Float, nullable=False, default=0.0)
    custom_instructions = db.Column(db.Text, nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.now)
    
    order = db.relationship('FastFoodOrder', back_populates='order_items')
    menu_item = db.relationship('FastFoodMenuItem')
    
    def to_dict(self):
        return {
            'id': self.id,
            'order_id': self.order_id,
            'menu_item_id': self.fast_food_menu_item_id,
            'item_name': self.menu_item.name if self.menu_item else 'Unknown',
            'size': self.size,
            'quantity': self.quantity,
            'unit_price': self.unit_price,
            'total_price': self.total_price,
            'custom_instructions': self.custom_instructions,
        }


class CompanyDetails(db.Model):
    """Company info for receipts"""
    __tablename__ = 'company_details'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.Text, nullable=False)
    phone = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    logo_path = db.Column(db.String(255), nullable=True)
    website = db.Column(db.Text)


def _schema_table_exists(db_instance, table_name: str) -> bool:
    """True if `table_name` exists in the current database."""
    try:
        r = db_instance.session.execute(
            text(
                "SELECT 1 FROM INFORMATION_SCHEMA.TABLES "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :t LIMIT 1"
            ),
            {"t": table_name},
        ).fetchone()
        return r is not None
    except Exception:
        return False


def _normalize_fast_food_orders_float_columns(db_instance):
    """
    Ensure pricing/cost columns on fast_food_orders are NOT NULL with DEFAULT 0.0.
    Prevents MySQL 1364 when the waiter app inserts rows without every legacy column set.
    """
    if not _schema_table_exists(db_instance, "fast_food_orders"):
        return
    cols = (
        "subtotal",
        "tax_amount",
        "discount_percentage",
        "discount_amount",
        "delivery_fee",
        "additional_charges",
        "cost_amount",
        "total_amount",
        "total_cost",
        "profit_amount",
    )
    for col in cols:
        try:
            info = db_instance.session.execute(
                text(
                    "SELECT IS_NULLABLE, COLUMN_DEFAULT FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME='fast_food_orders' "
                    "AND COLUMN_NAME = :c"
                ),
                {"c": col},
            ).fetchone()
            if not info:
                db_instance.session.execute(
                    text(f"ALTER TABLE fast_food_orders ADD COLUMN {col} FLOAT NOT NULL DEFAULT 0.0")
                )
                db_instance.session.commit()
                print(f"[waiter db] Added fast_food_orders.{col}")
                continue
            is_nullable, col_default = info[0], info[1]
            if str(is_nullable).upper() == "NO" and col_default is None:
                db_instance.session.execute(
                    text(f"ALTER TABLE fast_food_orders MODIFY COLUMN {col} FLOAT NOT NULL DEFAULT 0.0")
                )
                db_instance.session.commit()
                print(f"[waiter db] Set DEFAULT 0.0 on fast_food_orders.{col}")
            try:
                db_instance.session.execute(
                    text(f"UPDATE fast_food_orders SET {col}=0.0 WHERE {col} IS NULL")
                )
                db_instance.session.commit()
            except Exception:
                db_instance.session.rollback()
        except Exception:
            db_instance.session.rollback()


def _ensure_inventory_applied_column(db_instance):
    """POS `inventory_applied` — nullable bool; ensure column exists and has a default if NOT NULL."""
    if not _schema_table_exists(db_instance, "fast_food_orders"):
        return
    try:
        info = db_instance.session.execute(
            text(
                "SELECT IS_NULLABLE, COLUMN_DEFAULT FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME='fast_food_orders' "
                "AND COLUMN_NAME = 'inventory_applied'"
            )
        ).fetchone()
        if not info:
            db_instance.session.execute(
                text(
                    "ALTER TABLE fast_food_orders ADD COLUMN inventory_applied TINYINT(1) NULL DEFAULT 0"
                )
            )
            db_instance.session.commit()
            print("[waiter db] Added fast_food_orders.inventory_applied")
        else:
            is_nullable, col_default = info[0], info[1]
            if str(is_nullable).upper() == "NO" and col_default is None:
                db_instance.session.execute(
                    text(
                        "ALTER TABLE fast_food_orders MODIFY COLUMN inventory_applied TINYINT(1) NOT NULL DEFAULT 0"
                    )
                )
                db_instance.session.commit()
                print("[waiter db] Set DEFAULT on fast_food_orders.inventory_applied")
    except Exception:
        db_instance.session.rollback()


def _ensure_sales_pos_columns(db_instance):
    """
    Align `sales` with POS Sale ORM (numeric columns + fast_food_order_number).
    Missing columns cause 1054; NOT NULL without DEFAULT causes 1364 on INSERT/SELECT.
    """
    if not _schema_table_exists(db_instance, "sales"):
        return
    try:
        info = db_instance.session.execute(
            text(
                "SELECT 1 FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME='sales' "
                "AND COLUMN_NAME='fast_food_order_number'"
            )
        ).fetchone()
        if not info:
            db_instance.session.execute(
                text(
                    "ALTER TABLE sales ADD COLUMN fast_food_order_number VARCHAR(50) NULL "
                    "COMMENT 'Link Sale to fast_food_orders.order_number'"
                )
            )
            db_instance.session.commit()
            print("[waiter db] Added sales.fast_food_order_number")
    except Exception:
        db_instance.session.rollback()
    for col in ("delivery_fee", "additional_charges", "tax_amount", "cost_amount"):
        try:
            info = db_instance.session.execute(
                text(
                    "SELECT IS_NULLABLE, COLUMN_DEFAULT FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME='sales' AND COLUMN_NAME=:c"
                ),
                {"c": col},
            ).fetchone()
            if not info:
                db_instance.session.execute(
                    text(f"ALTER TABLE sales ADD COLUMN {col} FLOAT NOT NULL DEFAULT 0.0")
                )
                db_instance.session.commit()
                print(f"[waiter db] Added sales.{col}")
                continue
            is_nullable, col_default = info[0], info[1]
            if str(is_nullable).upper() == "NO" and col_default is None:
                db_instance.session.execute(
                    text(f"ALTER TABLE sales MODIFY COLUMN {col} FLOAT NOT NULL DEFAULT 0.0")
                )
                db_instance.session.commit()
                print(f"[waiter db] Set DEFAULT on sales.{col}")
            try:
                db_instance.session.execute(text(f"UPDATE sales SET {col}=0.0 WHERE {col} IS NULL"))
                db_instance.session.commit()
            except Exception:
                db_instance.session.rollback()
        except Exception:
            db_instance.session.rollback()


def _ensure_purchase_orders_pos_columns(db_instance):
    """Align POS `purchase_orders` with ORM (purchase_type) — avoids 1054 on SELECT."""
    if not _schema_table_exists(db_instance, "purchase_orders"):
        return
    try:
        info = db_instance.session.execute(
            text(
                "SELECT 1 FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME='purchase_orders' "
                "AND COLUMN_NAME='purchase_type'"
            )
        ).fetchone()
        if not info:
            db_instance.session.execute(
                text(
                    "ALTER TABLE purchase_orders ADD COLUMN purchase_type VARCHAR(50) NOT NULL DEFAULT 'inventory' "
                    "COMMENT 'inventory or restaurant_supplies'"
                )
            )
            db_instance.session.commit()
            print("[waiter db] Added purchase_orders.purchase_type")
    except Exception:
        db_instance.session.rollback()


def _normalize_fast_food_orders_bool_column(db_instance, col_name: str):
    """Ensure a TINYINT(1) flag on fast_food_orders has DEFAULT 0 when NOT NULL."""
    if not _schema_table_exists(db_instance, "fast_food_orders"):
        return
    if col_name not in ("stock_deducted",):
        return
    try:
        info = db_instance.session.execute(
            text(
                "SELECT IS_NULLABLE, COLUMN_DEFAULT FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME='fast_food_orders' "
                "AND COLUMN_NAME = :c"
            ),
            {"c": col_name},
        ).fetchone()
        if not info:
            db_instance.session.execute(
                text(
                    f"ALTER TABLE fast_food_orders ADD COLUMN {col_name} TINYINT(1) NOT NULL DEFAULT 0"
                )
            )
            db_instance.session.commit()
            print(f"[waiter db] Added fast_food_orders.{col_name}")
            return
        is_nullable, col_default = info[0], info[1]
        if str(is_nullable).upper() == "NO" and col_default is None:
            db_instance.session.execute(
                text(
                    f"ALTER TABLE fast_food_orders MODIFY COLUMN {col_name} TINYINT(1) NOT NULL DEFAULT 0"
                )
            )
            db_instance.session.commit()
            print(f"[waiter db] Set DEFAULT 0 on fast_food_orders.{col_name}")
    except Exception:
        db_instance.session.rollback()


def ensure_tables_exist(db_instance):
    """
    Run on waiter app startup (see create_app): create/seed restaurant_tables,
    add missing POS columns on fast_food_orders / sales, and normalize NOT NULL
    columns that lack defaults so inserts from the waiter API do not fail (MySQL 1364).
    """
    try:
        # Check if restaurant_tables exists
        result = db_instance.session.execute(text("SHOW TABLES LIKE 'restaurant_tables'"))
        if not result.fetchone():
            db_instance.session.execute(text("""
                CREATE TABLE IF NOT EXISTS restaurant_tables (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    table_number VARCHAR(20) UNIQUE NOT NULL,
                    table_name VARCHAR(100),
                    capacity INT NOT NULL DEFAULT 4,
                    section VARCHAR(50),
                    status VARCHAR(20) NOT NULL DEFAULT 'available',
                    current_order_id INT,
                    occupied_since DATETIME,
                    position_x INT DEFAULT 0,
                    position_y INT DEFAULT 0,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
            """))
            
            # Insert default tables
            db_instance.session.execute(text("""
                INSERT IGNORE INTO restaurant_tables (table_number, table_name, capacity, section, status, is_active) VALUES
                ('T1', 'Table 1', 2, 'Main Hall', 'available', TRUE),
                ('T2', 'Table 2', 2, 'Main Hall', 'available', TRUE),
                ('T3', 'Table 3', 4, 'Main Hall', 'available', TRUE),
                ('T4', 'Table 4', 4, 'Main Hall', 'available', TRUE),
                ('T5', 'Table 5', 4, 'Main Hall', 'available', TRUE),
                ('T6', 'Table 6', 6, 'Main Hall', 'available', TRUE),
                ('T7', 'Table 7', 6, 'Main Hall', 'available', TRUE),
                ('T8', 'Table 8', 8, 'Family Section', 'available', TRUE),
                ('T9', 'Table 9', 8, 'Family Section', 'available', TRUE),
                ('T10', 'Table 10', 10, 'Family Section', 'available', TRUE),
                ('V1', 'VIP Room 1', 6, 'VIP', 'available', TRUE),
                ('V2', 'VIP Room 2', 8, 'VIP', 'available', TRUE),
                ('O1', 'Outdoor 1', 4, 'Outdoor', 'available', TRUE),
                ('O2', 'Outdoor 2', 4, 'Outdoor', 'available', TRUE),
                ('O3', 'Outdoor 3', 6, 'Outdoor', 'available', TRUE)
            """))
            db_instance.session.commit()
            print("Restaurant tables created with default data!")

        # If our standard tables are missing, seed defaults (safe: INSERT IGNORE)
        try:
            has_standard = db_instance.session.execute(text(
                "SELECT COUNT(*) FROM restaurant_tables "
                "WHERE table_number IN ('T1','T2','T3','T4','T5')"
            )).scalar() or 0
            if int(has_standard) == 0:
                db_instance.session.execute(text("""
                    INSERT IGNORE INTO restaurant_tables (table_number, table_name, capacity, section, status, is_active) VALUES
                    ('T1', 'Table 1', 2, 'Main Hall', 'available', TRUE),
                    ('T2', 'Table 2', 2, 'Main Hall', 'available', TRUE),
                    ('T3', 'Table 3', 4, 'Main Hall', 'available', TRUE),
                    ('T4', 'Table 4', 4, 'Main Hall', 'available', TRUE),
                    ('T5', 'Table 5', 4, 'Main Hall', 'available', TRUE),
                    ('T6', 'Table 6', 6, 'Main Hall', 'available', TRUE),
                    ('T7', 'Table 7', 6, 'Main Hall', 'available', TRUE),
                    ('T8', 'Table 8', 8, 'Family Section', 'available', TRUE),
                    ('T9', 'Table 9', 8, 'Family Section', 'available', TRUE),
                    ('T10', 'Table 10', 10, 'Family Section', 'available', TRUE),
                    ('V1', 'VIP Room 1', 6, 'VIP', 'available', TRUE),
                    ('V2', 'VIP Room 2', 8, 'VIP', 'available', TRUE),
                    ('O1', 'Outdoor 1', 4, 'Outdoor', 'available', TRUE),
                    ('O2', 'Outdoor 2', 4, 'Outdoor', 'available', TRUE),
                    ('O3', 'Outdoor 3', 6, 'Outdoor', 'available', TRUE)
                """))
                db_instance.session.commit()
        except Exception:
            db_instance.session.rollback()

        # Normalize blank/null status/is_active
        try:
            db_instance.session.execute(text(
                "UPDATE restaurant_tables SET status='available' WHERE status IS NULL OR status=''"
            ))
            db_instance.session.execute(text(
                "UPDATE restaurant_tables SET is_active=TRUE WHERE is_active IS NULL"
            ))
            db_instance.session.commit()
        except Exception:
            db_instance.session.rollback()
        
        # Ensure table_id column exists in fast_food_orders
        try:
            result = db_instance.session.execute(text(
                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME='fast_food_orders' AND COLUMN_NAME='table_id'"
            ))
            if not result.fetchone():
                db_instance.session.execute(text(
                    "ALTER TABLE fast_food_orders ADD COLUMN table_id INT NULL, "
                    "ADD FOREIGN KEY (table_id) REFERENCES restaurant_tables(id)"
                ))
                db_instance.session.commit()
                print("Added table_id to fast_food_orders!")
        except Exception:
            db_instance.session.rollback()
        
        # Ensure waiter_name column exists in fast_food_orders
        try:
            result = db_instance.session.execute(text(
                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME='fast_food_orders' AND COLUMN_NAME='waiter_name'"
            ))
            if not result.fetchone():
                db_instance.session.execute(text(
                    "ALTER TABLE fast_food_orders ADD COLUMN waiter_name VARCHAR(100) NULL"
                ))
                db_instance.session.commit()
                print("Added waiter_name to fast_food_orders!")
        except Exception:
            db_instance.session.rollback()

        # Ensure customer_name column exists in fast_food_orders
        try:
            result = db_instance.session.execute(text(
                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME='fast_food_orders' AND COLUMN_NAME='customer_name'"
            ))
            if not result.fetchone():
                db_instance.session.execute(text(
                    "ALTER TABLE fast_food_orders ADD COLUMN customer_name VARCHAR(100) NULL"
                ))
                db_instance.session.commit()
                print("Added customer_name to fast_food_orders!")
        except Exception:
            db_instance.session.rollback()

        # Ensure customer_phone column exists in fast_food_orders
        try:
            result = db_instance.session.execute(text(
                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME='fast_food_orders' AND COLUMN_NAME='customer_phone'"
            ))
            if not result.fetchone():
                db_instance.session.execute(text(
                    "ALTER TABLE fast_food_orders ADD COLUMN customer_phone VARCHAR(20) NULL"
                ))
                db_instance.session.commit()
                print("Added customer_phone to fast_food_orders!")
        except Exception:
            db_instance.session.rollback()

        # Ensure customer_address column exists in fast_food_orders
        try:
            result = db_instance.session.execute(text(
                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() "
                "AND TABLE_NAME='fast_food_orders' AND COLUMN_NAME='customer_address'"
            ))
            if not result.fetchone():
                db_instance.session.execute(text(
                    "ALTER TABLE fast_food_orders ADD COLUMN customer_address TEXT NULL"
                ))
                db_instance.session.commit()
                print("Added customer_address to fast_food_orders!")
        except Exception:
            db_instance.session.rollback()

        # Ensure waiter_user_id column exists in fast_food_orders (link to POS users.id)
        try:
            result = db_instance.session.execute(text(
                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME='fast_food_orders' AND COLUMN_NAME='waiter_user_id'"
            ))
            if not result.fetchone():
                db_instance.session.execute(text(
                    "ALTER TABLE fast_food_orders ADD COLUMN waiter_user_id INT NULL"
                ))
                db_instance.session.commit()
                print("Added waiter_user_id to fast_food_orders!")
        except Exception:
            db_instance.session.rollback()

        # fast_food_orders: all POS float + bool columns that must have DB defaults (MySQL 1364)
        _normalize_fast_food_orders_float_columns(db_instance)
        _ensure_inventory_applied_column(db_instance)
        _normalize_fast_food_orders_bool_column(db_instance, "stock_deducted")

        _ensure_sales_pos_columns(db_instance)
        _ensure_purchase_orders_pos_columns(db_instance)

    except Exception as e:
        print(f"Migration check error (non-fatal): {e}")
        db_instance.session.rollback()

