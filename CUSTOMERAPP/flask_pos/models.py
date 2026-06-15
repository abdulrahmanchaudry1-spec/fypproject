from sqlalchemy import create_engine, Column, Integer, String, DateTime, Float, Boolean, Text, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import enum
import bcrypt
import os

DATABASE_URL = os.environ.get('DATABASE_URL') or 'mysql+pymysql://admin:admin123@localhost:3306/pos_ss'

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

class UserRoleEnum(str, enum.Enum):
    admin = "admin"
    salesperson = "salesperson"
    accountant = "accountant"

class User(Base):
    __tablename__ = 'users'

    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    email = Column(String(100), nullable=True)
    first_name = Column(String(50), nullable=False)
    last_name = Column(String(50), nullable=True)
    role = Column(String(20), nullable=False)

    def check_password(self, raw_password: str) -> bool:
        if not raw_password:
            return False
        try:
            return bcrypt.checkpw(raw_password.encode("utf-8"), (self.password or "").encode("utf-8"))
        except Exception:
            return False

class RegisterSession(Base):
    __tablename__ = 'register_sessions'

    id = Column(Integer, primary_key=True)
    status = Column(String(20), nullable=False)

class Customer(Base):
    __tablename__ = 'customers'

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    phone = Column(String(20), nullable=True)
    category = Column(String(50), nullable=False, default='customer')
    credit_limit = Column(Float, nullable=False, default=0.0)
    current_credit = Column(Float, nullable=False, default=0.0)
    opening_balance = Column(Float, nullable=False, default=0.0)
    address = Column(Text, nullable=True)
    email = Column(String(100), nullable=True)

class FastFoodCategory(Base):
    __tablename__ = 'fast_food_categories'

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    display_order = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    items = relationship('FastFoodMenuItem', back_populates='category')

class FastFoodMenuItem(Base):
    __tablename__ = 'fast_food_menu_items'

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    code = Column(String(50), unique=True, nullable=True)
    category_id = Column(Integer, ForeignKey('fast_food_categories.id'), nullable=False)
    description = Column(Text, nullable=True)
    image_path = Column(String(255), nullable=True)
    thumbnail_path = Column(String(255), nullable=True)
    base_price = Column(Float, nullable=False, default=0.0)
    is_available = Column(Boolean, default=True)
    is_featured = Column(Boolean, default=False)
    preparation_time = Column(Integer, default=15)
    category = relationship('FastFoodCategory', back_populates='items')
    sizes = relationship('FastFoodSize', back_populates='menu_item')
    ingredients = relationship('FastFoodIngredient', back_populates='menu_item')

class FastFoodSize(Base):
    __tablename__ = 'fast_food_sizes'

    id = Column(Integer, primary_key=True)
    fast_food_menu_item_id = Column(Integer, ForeignKey('fast_food_menu_items.id'), nullable=False)
    size_name = Column(String(50), nullable=False)
    size_description = Column(Text, nullable=True)
    base_price = Column(Float, nullable=False, default=0.0)
    is_available = Column(Boolean, default=True)
    menu_item = relationship('FastFoodMenuItem', back_populates='sizes')

class FastFoodOrder(Base):
    __tablename__ = 'fast_food_orders'

    id = Column(Integer, primary_key=True)
    order_number = Column(String(50), unique=True, nullable=False)
    customer_id = Column(Integer, ForeignKey('customers.id'), nullable=True)
    customer_name = Column(String(100), nullable=True)
    customer_phone = Column(String(20), nullable=True)
    customer_address = Column(Text, nullable=True)
    order_type = Column(String(20), default='dine_in')
    table_id = Column(Integer, ForeignKey('restaurant_tables.id'), nullable=True)
    waiter_name = Column(String(100), nullable=True)
    delivery_boy_phone = Column(String(20), nullable=True)
    payment_method = Column(String(20), default='cash')
    subtotal = Column(Float, nullable=False, default=0.0)
    discount_amount = Column(Float, nullable=False, default=0.0)
    discount_percentage = Column(Float, nullable=False, default=0.0)
    tax_amount = Column(Float, nullable=False, default=0.0)
    delivery_fee = Column(Float, nullable=False, default=0.0)
    additional_charges = Column(Float, nullable=False, default=0.0)
    total_amount = Column(Float, nullable=False, default=0.0)
    order_status = Column(String(20), default='pending')
    payment_status = Column(String(20), default='pending')
    created_at = Column(DateTime, default=datetime.now)
    items = relationship('FastFoodOrderItem', back_populates='order')

class FastFoodOrderItem(Base):
    __tablename__ = 'fast_food_order_items'

    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey('fast_food_orders.id'), nullable=False)
    fast_food_menu_item_id = Column(Integer, ForeignKey('fast_food_menu_items.id'), nullable=True)
    size = Column(String(50), nullable=True)
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Float, nullable=False, default=0.0)
    total_price = Column(Float, nullable=False, default=0.0)
    custom_instructions = Column(Text, nullable=True)
    order = relationship('FastFoodOrder', back_populates='items')

class FastFoodDeal(Base):
    __tablename__ = 'fast_food_deals'

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    original_price = Column(Float, nullable=False, default=0.0)
    deal_price = Column(Float, nullable=False, default=0.0)
    discount_percentage = Column(Float, nullable=False, default=0.0)
    is_active = Column(Boolean, default=True)
    items = relationship('FastFoodDealItem', back_populates='deal')

class FastFoodDealItem(Base):
    __tablename__ = 'fast_food_deal_items'

    id = Column(Integer, primary_key=True)
    deal_id = Column(Integer, ForeignKey('fast_food_deals.id'), nullable=False)
    fast_food_menu_item_id = Column(Integer, ForeignKey('fast_food_menu_items.id'), nullable=False)
    quantity = Column(Integer, default=1)
    deal = relationship('FastFoodDeal', back_populates='items')
    fast_food_menu_item = relationship('FastFoodMenuItem')

class RestaurantTable(Base):
    __tablename__ = 'restaurant_tables'

    id = Column(Integer, primary_key=True)
    table_number = Column(String(20), unique=True, nullable=False)
    table_name = Column(String(100), nullable=True)
    capacity = Column(Integer, nullable=False, default=4)
    section = Column(String(50), nullable=True)
    status = Column(String(20), nullable=False, default='available')
    current_order_id = Column(Integer, nullable=True)
    occupied_since = Column(DateTime, nullable=True)
    position_x = Column(Integer, default=0)
    position_y = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, onupdate=datetime.now)

class IngredientCategory(Base):
    __tablename__ = 'ingredient_categories'

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    ingredients = relationship('Ingredient', back_populates='category')

class Ingredient(Base):
    __tablename__ = 'ingredients'

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    code = Column(String(50), unique=True, nullable=True)
    category_id = Column(Integer, ForeignKey('ingredient_categories.id'), nullable=False)
    description = Column(Text, nullable=True)
    current_stock = Column(Float, nullable=False, default=0.0)
    min_stock_level = Column(Float, nullable=False, default=1.0)
    unit = Column(String(20), default='kg')
    purchase_price_per_unit = Column(Float, nullable=False, default=0.0)
    category = relationship('IngredientCategory', back_populates='ingredients')

class FastFoodIngredient(Base):
    __tablename__ = 'fast_food_ingredients'

    id = Column(Integer, primary_key=True)
    fast_food_menu_item_id = Column(Integer, ForeignKey('fast_food_menu_items.id'), nullable=False)
    ingredient_id = Column(Integer, ForeignKey('ingredients.id'), nullable=False)
    fast_food_size_id = Column(Integer, ForeignKey('fast_food_sizes.id'), nullable=True)
    quantity = Column(Float, nullable=False, default=0.0)
    cost_per_item = Column(Float, nullable=False, default=0.0)
    menu_item = relationship('FastFoodMenuItem', back_populates='ingredients')

class Sale(Base):
    __tablename__ = 'sales'

    id = Column(Integer, primary_key=True)
    sale_date = Column(DateTime, default=datetime.now)
    customer_id = Column(Integer, ForeignKey('customers.id'), nullable=True)
    total_amount = Column(Float, nullable=False, default=0.0)
    discount = Column(Float, default=0.0)
    fast_food_order_number = Column(String(50), nullable=True)
    items = relationship('SaleItem', back_populates='sale')
    customer = relationship('Customer')

class SaleItem(Base):
    __tablename__ = 'sale_items'

    id = Column(Integer, primary_key=True)
    sale_id = Column(Integer, ForeignKey('sales.id'), nullable=False)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Float, nullable=False, default=0.0)
    discount = Column(Float, default=0.0)
    sale = relationship('Sale', back_populates='items')

class Product(Base):
    __tablename__ = 'products'

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    code = Column(String(50), unique=True, nullable=True)
    description = Column(Text, nullable=True)
    price = Column(Float, nullable=False, default=0.0)
    cost = Column(Float, default=0.0)
    quantity = Column(Integer, default=0)

class PurchaseOrder(Base):
    __tablename__ = 'purchase_orders'

    id = Column(Integer, primary_key=True)
    order_date = Column(DateTime, default=datetime.now)
    customer_id = Column(Integer, ForeignKey('customers.id'), nullable=True)
    total_cost = Column(Float, nullable=False, default=0.0)
    customer = relationship('Customer')