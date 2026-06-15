import enum
import os
import bcrypt
import pytz
from datetime import datetime
from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Float,
    ForeignKey,
    DateTime,
    Text,
    Boolean,
    Enum,
    Table,
    inspect,
    event,
    text,
    Date
)
from sqlalchemy.orm import relationship, sessionmaker, declarative_base
from sqlalchemy.sql import func

# ---------------------------------------
# Configuration and Utility Functions
# ---------------------------------------

# Define the local timezone
LOCAL_TIMEZONE = pytz.timezone('Asia/Karachi')  # Change to your timezone as needed

def get_local_time():
    """Returns the current local time with timezone information."""
    return datetime.now(LOCAL_TIMEZONE)

# ---------------------------------------
# Base Classes and Mixins
# ---------------------------------------

Base = declarative_base()

class TimestampMixin:
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)

# ---------------------------------------
# Enums
# ---------------------------------------

class UserRoleEnum(enum.Enum):
    admin = "admin"
    salesperson = "salesperson"
    accountant = "accountant"

class PurchaseOrderStatusEnum(enum.Enum):
    pending = "Pending"
    received = "Received"
    cancelled = "Cancelled"
    returned = "Returned"

class GiftCardTransactionTypeEnum(enum.Enum):
    issuance = "issuance"
    redemption = "redemption"
    refund = "refund"

class RegisterSessionStatus(enum.Enum):
    open = "open"
    closed = "closed"

class PaymentStatusEnum(enum.Enum):
    pending = "pending"
    accepted = "Accepted"
    cancelled = "Cancelled"

class ReceiptPageSizeEnum(enum.Enum):
    A4 = "A4"
    MM75 = "75mm"
    MM57 = "57mm"

class ExpenseTypeEnum(enum.Enum):
    FIXED = "Fixed"
    VARIABLE = "Variable"
    ONE_TIME = "One-Time"

class UnitTypeEnum(enum.Enum):
    pack = "pack"
    single = "single"

# Association table for Many-to-Many relationship between Product and Supplier
product_supplier_association = Table(
    'product_supplier',
    Base.metadata,
    Column('product_id', Integer, ForeignKey('products.id'), primary_key=True),
    Column('supplier_id', Integer, ForeignKey('suppliers.id'), primary_key=True)
)
# Add the necessary imports
from sqlalchemy import Table, UniqueConstraint

# New table for associating roles with views
role_view_permission = Table(
    'role_view_permission',
    Base.metadata,
    Column('role', Enum(UserRoleEnum), primary_key=True),
    Column('view_name', String(100), primary_key=True),
)
class CardVendor(Base):
    __tablename__ = 'card_vendors'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    contact = Column(String(100))
    phone = Column(String(50))
    email = Column(String(100))  # <-- Added email column
    address = Column(String(200))
    notes = Column(String(255))

class CardOrder(Base):
    __tablename__ = 'card_orders'
    id = Column(Integer, primary_key=True)
    customer_id = Column(Integer, ForeignKey('customers.id'), nullable=False)
    vendor_id = Column(Integer, ForeignKey('card_vendors.id'), nullable=True)
    order_date = Column(Date, nullable=False)
    design_status = Column(String(20), default='pending')  # pending, self, outsourced, complete
    design_by = Column(String(100))
    design_file = Column(String(255))
    client_advance = Column(Float, default=0)
    client_final = Column(Float, default=0)
    vendor_advance = Column(Float, default=0)
    vendor_final = Column(Float, default=0)
    printing_cost = Column(Float, default=0)
    delivery_status = Column(String(20), default='pending')  # pending, delivered
    delivery_date = Column(Date)
    profit = Column(Float, default=0)
    notes = Column(String(255))

    customer = relationship('Customer')
    vendor = relationship('CardVendor')
class Course(Base):
    __tablename__ = 'courses'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    duration_months = Column(Integer, nullable=False)
    fee = Column(Float, nullable=False) 
class StudentCourseRegistration(Base):
    __tablename__ = 'student_course_registrations'
    id = Column(Integer, primary_key=True)
    student_id = Column(Integer, ForeignKey('students.id'), nullable=False)
    course_id = Column(Integer, ForeignKey('courses.id'), nullable=False)
    start_date = Column(Date, nullable=False)
    advance_fee = Column(Float, default=0)
    remaining_fee = Column(Float, default=0)
    leave_days = Column(Integer, default=0)
    days_remaining = Column(Integer, default=0)
    category = Column(String(20), default='morning')  # 'morning', 'evening', 'night'

    student = relationship('Student', backref='registrations')
    course = relationship('Course', backref='registrations') 
class Student(Base):
    __tablename__ = 'students'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    contact = Column(String(50))
    address = Column(String(200))
    date_of_birth = Column(Date)
    registration_date = Column(Date)
    # New fields for photo and academic details
    photo_path = Column(String(255))
    academic_details = Column(Text)  # Store as JSON
    father_name = Column(String(100))
    cnic = Column(String(50))
    gender = Column(String(20))
    religion = Column(String(50))
    whatsapp = Column(String(50))
    email = Column(String(100))
    guardian_name = Column(String(100))
    session_morning = Column(Boolean, default=False)
    session_evening = Column(Boolean, default=False)
    session_afternoon = Column(Boolean, default=False)
    # Certificate fields
    certificate_received = Column(Boolean, default=False)
    certificate_type = Column(String(100), nullable=True)  # e.g., 'us', 'higher_academy'
    certificate_issuer = Column(String(100), nullable=True)  # e.g., name of academy

    def __repr__(self):
        return f"<Student(name='{self.name}')>"

# ---------------------------------------
# Models
# ---------------------------------------
class ViewPermission(Base):
    __tablename__ = 'view_permissions'
    __table_args__ = (UniqueConstraint('user_id', 'view_name', name='unique_user_view'),)

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    view_name = Column(String(100), nullable=False)

    # Relationships
    user = relationship('User', back_populates='view_permissions')

    def __repr__(self):
        return f"<ViewPermission(user='{self.user.username}', view='{self.view_name}')>"

class User(Base, TimestampMixin):
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password = Column(String(255), nullable=False)
    email = Column(String(100), unique=True, nullable=True)
    first_name = Column(String(50), nullable=False)
    last_name = Column(String(50), nullable=True)
    role = Column(Enum(UserRoleEnum), nullable=False)

    # Relationships
    sales = relationship('Sale', back_populates='cashier')
    audit_logs = relationship('AuditLog', back_populates='user')
    gift_cards_issued = relationship('GiftCard', back_populates='issued_by_user')
    register_sessions = relationship('RegisterSession', back_populates='user')
    expenses = relationship('Expense', back_populates='user')
    view_permissions = relationship('ViewPermission', back_populates='user', cascade="all, delete-orphan")
    def has_access_to_view(self, view_name):
        # Check user-specific permissions
        if any(permission.view_name == view_name for permission in self.view_permissions):
            return True
        # Check role-based permissions
        return view_name in [permission.view_name for permission in self.get_role_permissions()]
    def get_role_permissions(self):
        session = SessionLocal()
        try:
            permissions = session.query(role_view_permission).filter_by(role=self.role).all()
            return [perm.view_name for perm in permissions]
        finally:
            session.close()

    def set_password(self, raw_password):
        hashed = bcrypt.hashpw(raw_password.encode('utf-8'), bcrypt.gensalt())
        self.password = hashed.decode('utf-8')

    def check_password(self, raw_password):
        return bcrypt.checkpw(raw_password.encode('utf-8'), self.password.encode('utf-8'))

    def __repr__(self):
        return f"<User(username='{self.username}', role='{self.role.value}')>"
    



class Category(Base, TimestampMixin):
    __tablename__ = 'categories'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)  # Specified length
    description = Column(Text, nullable=True)

    products = relationship('Product', back_populates='category')

    def __repr__(self):
        return f"<Category(name='{self.name}')>"


class Formulation(Base, TimestampMixin):
    __tablename__ = 'formulations'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), unique=True, nullable=False)  # Specified length
    description = Column(Text, nullable=True)

    products = relationship('Product', back_populates='formulation')

    def __repr__(self):
        return f"<Formulation(name='{self.name}')>"


class Shelf(Base, TimestampMixin):
    __tablename__ = 'shelves'
    
    id = Column(Integer, primary_key=True, index=True)
    location_code = Column(String(50), unique=True, nullable=False)  # Specified length
    description = Column(String(255), nullable=True)  # Specified length

    products = relationship('Product', back_populates='shelf')

    def __repr__(self):
        return f"<Shelf(location_code='{self.location_code}')>"


class Supplier(Base, TimestampMixin):
    __tablename__ = 'suppliers'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)  # Specified length
    contact_person = Column(String(100))  # Specified length
    phone = Column(String(20))  # Specified length
    email = Column(String(100))  # Specified length
    address = Column(Text)
    credit_limit = Column(Float, nullable=False, default=0.0)
    current_credit = Column(Float, nullable=False, default=0.0)
    notes = Column(Text)
    vendor_id = Column(Integer, ForeignKey('vendors.id'), nullable=True)  # Ensure this column exists
    vendor = relationship('Vendor', back_populates='suppliers')
    products = relationship('Product', secondary=product_supplier_association, back_populates='suppliers')
   
    credit_transactions = relationship('SupplierCreditTransaction', back_populates='supplier')

    def __repr__(self):
        return f"<Supplier(name='{self.name}')>"


class SupplierCreditTransaction(Base, TimestampMixin):
    __tablename__ = 'supplier_credit_transactions'
    
    id = Column(Integer, primary_key=True, index=True)
    supplier_id = Column(Integer, ForeignKey('suppliers.id'), nullable=False)
    transaction_date = Column(DateTime(timezone=True), default=get_local_time)
    amount = Column(Float, nullable=False)
    description = Column(Text)

    supplier = relationship('Supplier', back_populates='credit_transactions')

    def __repr__(self):
        return f"<SupplierCreditTransaction(supplier='{self.supplier.name}', amount={self.amount})>"

class TransactionHistory(Base, TimestampMixin):
    __tablename__ = 'transaction_history'

    id = Column(Integer, primary_key=True, index=True)
    transaction_type = Column(String(50), nullable=False)  # "Add" or "Withdraw"
    amount = Column(Float, nullable=False)
    description = Column(Text, nullable=True)
    current_balance = Column(Float, nullable=False)  # Current balance before the transaction
    new_balance = Column(Float, nullable=False)  # New balance after the transaction
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)  # Reference to user who did the transaction

    # Define a relationship to the User table, assuming a 'User' model exists
class TransactionHistorysss(Base):
    __tablename__ = 'transaction_historysss'

    id = Column(Integer, primary_key=True, autoincrement=True)
    purchase_amount = Column(Float, nullable=False)  # The amount of purchase from outside
    sale_amount = Column(Float, nullable=False)  # The amount of sale from outside
    profit = Column(Float, nullable=False)  # Profit calculated from sale_amount - purchase_amount
    description = Column(String(100), nullable=True)  # Description of the transaction
    transaction_date = Column(DateTime, default=datetime.utcnow)  # Date of transaction

    def __init__(self, purchase_amount, sale_amount, profit, description, transaction_date=None):
        self.purchase_amount = purchase_amount
        self.sale_amount = sale_amount
        self.profit = profit
        self.description = description
        if transaction_date:
            self.transaction_date = transaction_date

    

    def __repr__(self):
        return f"<TransactionHistory(transaction_type='{self.transaction_type}', amount={self.amount}, current_balance={self.current_balance}, new_balance={self.new_balance})>"
class DealerDirectory(Base, TimestampMixin):
    __tablename__ = 'dealer_directory'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)  # Dealer name
    phone_number = Column(String(20), nullable=False)  # Phone number
    address = Column(Text, nullable=True)  # Address of the dealer
    dealer_type = Column(String(50), nullable=False)  # Type of products the dealer deals in
    location = Column(String(100), nullable=True)  # Location of the dealer
    contact_person = Column(String(100), nullable=True)  # Contact person name
    contact_info = Column(String(20), nullable=True)  # Contact person's info (phone/email)

    def __repr__(self):
        return f"<DealerDirectory(name='{self.name}', phone_number='{self.phone_number}', dealer_type='{self.dealer_type}')>"
class VehicleDirectory(Base, TimestampMixin):
    __tablename__ = 'vehicle_directory'
    
    id = Column(Integer, primary_key=True, index=True)
    phone_number = Column(String(20), nullable=False)  # Specified length
    name = Column(String(100), nullable=False)  # Specified length
    address = Column(Text, nullable=True)
    place_type = Column(String(50), nullable=False)  # e.g., Truck, Dumper, etc.
    location = Column(String(100), nullable=True)  # Area or place of operation
    driver_name = Column(String(100), nullable=True)  # Driver's name
    driver_contact = Column(String(20), nullable=True)  # Driver's contact number
    license_number = Column(String(50), nullable=True)  # Driver's license number

    def __repr__(self):
        return f"<VehicleDirectory(name='{self.name}', phone_number='{self.phone_number}', place_type='{self.place_type}')>"

class TaxRate(Base, TimestampMixin):
    __tablename__ = 'tax_rates'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)  # Specified length
    rate = Column(Float, nullable=False)
    location = Column(String(100), nullable=False)  # Specified length

    product_taxes = relationship('ProductTax', back_populates='tax_rate')

    def __repr__(self):
        return f"<TaxRate(name='{self.name}', rate={self.rate}%, location='{self.location}')>"


class ProductTax(Base, TimestampMixin):
    __tablename__ = 'product_taxes'
    
    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    tax_rate_id = Column(Integer, ForeignKey('tax_rates.id'), nullable=False)

    product = relationship('Product', back_populates='taxes')
    tax_rate = relationship('TaxRate', back_populates='product_taxes')

    def __repr__(self):
        return f"<ProductTax(product='{self.product.name}', tax_rate='{self.tax_rate.name}')>"

class Warehouse(Base, TimestampMixin):
    __tablename__ = 'warehouses'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    location = Column(String(100), nullable=True)
    
    products = relationship("WarehouseProduct", back_populates="warehouse")
    
    def __repr__(self):
        return f"<Warehouse(name='{self.name}', location='{self.location}')>"
class WarehouseProduct(Base):
    __tablename__ = 'warehouse_products'
    
    id = Column(Integer, primary_key=True, index=True)
    warehouse_id = Column(Integer, ForeignKey('warehouses.id'), nullable=False)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    stock = Column(Float, nullable=False, default=0.0)
    stock_single = Column(Float, nullable=True, default=0.0)

    warehouse = relationship('Warehouse', back_populates='products')
    product = relationship('Product', back_populates='warehouse_products')


class Product(Base, TimestampMixin):
    __tablename__ = 'products'

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(100), unique=True, nullable=True, index=True)  # Specified length
    name = Column(String(100), nullable=False)  # Specified length
    translated_name = Column(String(150), nullable=True)

    category_id = Column(Integer, ForeignKey('categories.id'), nullable=True)
    category = relationship('Category', back_populates='products')

    formulation_id = Column(Integer, ForeignKey('formulations.id'), nullable=True)
    formulation = relationship('Formulation', back_populates='products')

    shelf_id = Column(Integer, ForeignKey('shelves.id'), nullable=True)
    shelf = relationship('Shelf', back_populates='products')

    # pack_size: number of single units per pack.
    pack_size = Column(Integer, nullable=False, default=1)
    stock_pack = Column(Float, nullable=False, default=0.0)
    stock_single = Column(Float, nullable=False, default=0.0)

    purchase_price_pack = Column(Float, nullable=False, default=0.0)
    sale_price_pack = Column(Float, nullable=False, default=0.0)
    purchase_price_single = Column(Float, nullable=False, default=0.0)
    sale_price_single = Column(Float, nullable=False, default=0.0)
    wholesale_price_pack = Column(Float, nullable=False, default=0.0)
    wholesale_price_single = Column(Float, nullable=False, default=0.0)
    profit = Column(Float, nullable=False, default=0.0)
    min_stock_level = Column(Float, nullable=False, default=1.0)
    expiry_date = Column(DateTime(timezone=True), nullable=True)

    previous_pack_size = Column(Integer, nullable=True,default=0.0)           # Stores older pack size
    previous_stock_pack = Column(Float, nullable=True, default=0.0)  # Stores older pack stock
    previous_stock_single = Column(Float, nullable=True, default=0.0)  # Stores older single-unit stock
    previous_purchase_price = Column(Float, nullable=True,default=0.0)        # Stores older purchase price
    previous_sale_price = Column(Float, nullable=True,default=0.0)
    previous_sale_single = Column(Float, nullable=True,default=0.0) 
    previous_purchase_single=Column(Float, nullable=True,default=0.0)  
    # Many-to-Many with suppliers
    suppliers = relationship(
        'Supplier',
        secondary=product_supplier_association,
        back_populates='products'
    )

    # Relationships
    warehouse_products = relationship('WarehouseProduct', back_populates='product')
    purchase_order_items = relationship('PurchaseOrderItem', back_populates='product')
    sale_items = relationship('SaleItem', back_populates='product')
    taxes = relationship('ProductTax', back_populates='product', cascade="all, delete-orphan")
    sales_order_items = relationship(
        "SalesOrderItem",
        back_populates="product",
        cascade="all, delete-orphan"
    )

    stock = relationship("Stock", uselist=False, back_populates="product", cascade="all, delete-orphan")

    pending_payment_products = relationship('PendingPaymentProduct', back_populates='product')

    def calculate_profit(self):
        """Calculate profit per single unit."""
        # Handle None values for price calculations
        sale_price = self.sale_price_single if self.sale_price_single is not None else 0.0
        purchase_price = self.purchase_price_single if self.purchase_price_single is not None else 0.0
        self.profit = sale_price - purchase_price

    def update_prices(self):
        """Update single-unit prices and profit based on pack_size."""
        if self.pack_size > 0:
            # Handle None values for purchase_price_pack
            if self.purchase_price_pack is not None:
                self.purchase_price_single = self.purchase_price_pack / self.pack_size
            else:
                self.purchase_price_single = 0.0
                
            # Handle None values for wholesale_price_pack
            if self.wholesale_price_pack is not None:
                self.wholesale_price_single = self.wholesale_price_pack / self.pack_size
            else:
                self.wholesale_price_single = 0.0
        else:
            self.purchase_price_single = 0.0
            self.wholesale_price_single = 0.0
            
        self.calculate_profit()

    def __repr__(self):
        return f"<Product(name='{self.name}', code='{self.code}', profit={self.profit})>"


@event.listens_for(Product, "before_insert")
def product_before_insert(mapper, connection, target):
    target.update_prices()

@event.listens_for(Product, "before_update")
def product_before_update(mapper, connection, target):
    target.update_prices()

class Bank(Base, TimestampMixin): 
    __tablename__ = 'banks'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)  # Bank name
    contact_person = Column(String(100)) 
   # Contact person at the bank
    phone = Column(String(20))  # Bank phone number
    email = Column(String(100))  # Bank email address
    address = Column(Text)  # Bank's physical address
    opening_balance = Column(Float, nullable=False, default=0.0)  # Opening balance
    notes = Column(Text)  # Any additional notes about the bank
    current_balance = Column(Float, nullable=False)
    credit_transactions = relationship(
        'CreditTransaction', back_populates='bank', cascade="all, delete-orphan"
    )
    transactions = relationship('BankTransaction', back_populates='bank')
    sales = relationship('Sale', back_populates='bank')
    sales_orders = relationship('SalesOrder', back_populates='bank')
    pending_payments = relationship('PendingPayment', back_populates='bank')

    def __repr__(self):
        return f"<Bank(name='{self.name}')>"
class BankTransaction(Base, TimestampMixin):
    __tablename__ = 'bank_transactions'
    
    id = Column(Integer, primary_key=True, index=True)
    bank_id = Column(Integer, ForeignKey('banks.id'), nullable=False)
    register_id=Column(Integer,nullable=True)
    via = Column(String(10))# Bank ID
    transaction_date = Column(DateTime(timezone=True), default=get_local_time)  # Transaction date
    amount = Column(Float, nullable=False)  # Transaction amount
    description = Column(Text)  # Description of the transaction
    current_balance = Column(Float, nullable=False)  # Current balance after transaction
    remaining_balance = Column(Float, nullable=False)  # Remaining balance after transaction
    
    bank = relationship('Bank', back_populates='transactions')

    def __repr__(self):
        return f"<BankTransaction(bank='{self.bank.name}', amount='{self.amount}')>"

class Stock(Base, TimestampMixin):
    __tablename__ = 'stock'
    
    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False, unique=True)
    initial_stock = Column(Integer, nullable=False, default=0)
    current_stock = Column(Integer, nullable=False, default=0)
    last_updated = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now(), nullable=False)

    product = relationship("Product", back_populates="stock")

    def __repr__(self):
        return f"<Stock(product='{self.product.name}', current_stock={self.current_stock})>"

class Customer(Base, TimestampMixin):
    __tablename__ = 'customers'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)  # Specified length
    contact_person = Column(String(100))  # Specified length
    phone = Column(String(20))  # Specified length
    whatsapp_number = Column(String(20))  # New field for WhatsApp number
    email = Column(String(100))  # Specified length
    address = Column(Text)
    credit_limit = Column(Float, nullable=False, default=0.0)
    current_credit = Column(Float, nullable=False, default=0.0)
    opening_balance = Column(Float, nullable=False, default=0.0)  # New field for opening balance
    notes = Column(Text)
    category = Column(String(50), nullable=False) 
    credit_transactions = relationship('CreditTransaction', back_populates='customer')
    sales = relationship('Sale', back_populates='customer')
    sales_orders = relationship('SalesOrder', back_populates='customer')
    pending_payments = relationship('PendingPayment', back_populates='customer')
    purchase_orders = relationship('PurchaseOrder', back_populates='customer')  # Ad
    def __repr__(self):
        return f"<Customer(name='{self.name}')>"


class CreditTransaction(Base, TimestampMixin):
    __tablename__ = 'credit_transactions'
    
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey('customers.id'), nullable=False)
    register_id=Column(Integer, nullable=True)
    sale_id = Column(Integer, default=0)
    transaction_date = Column(DateTime(timezone=True), default=get_local_time)
    amount = Column(Float, nullable=False)
    via=Column(String(10),nullable=True)
    description = Column(Text)
    current_credit=Column(Float, nullable=False)
    remaining_credit=Column(Float, nullable=False)
    bank_id = Column(Integer, ForeignKey('banks.id'), nullable=True)  # Bank involved in the transaction, if any

    # Relationships
    bank = relationship('Bank', back_populates='credit_transactions')
    customer = relationship('Customer', back_populates='credit_transactions')

    def __repr__(self):
        return f"<CreditTransaction(customer='{self.customer.name}', amount='{self.amount}')>"


class SalesOrder(Base, TimestampMixin):
    __tablename__ = 'sales_orders'
    
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey('customers.id'), nullable=False)
    order_date = Column(DateTime(timezone=True), default=get_local_time)
    bank_id = Column(Integer, ForeignKey('banks.id'), nullable=True)
    status = Column(String(50), default='Pending')  # Specified length
    total_amount = Column(Float, default=0.0)
    bank = relationship('Bank', back_populates='sales_orders')
    customer = relationship("Customer", back_populates="sales_orders")
    sales_order_items = relationship("SalesOrderItem", back_populates="order", cascade="all, delete-orphan")
    bank = relationship('Bank', back_populates='sales_orders')
    
    def __repr__(self):
        return f"<SalesOrder(id={self.id}, customer='{self.customer.name}', status='{self.status}')>"


class SalesOrderItem(Base, TimestampMixin):
    __tablename__ = 'sales_order_items'
    
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey('sales_orders.id'), nullable=False)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    quantity = Column(Float, nullable=False, default=1.0)
    unit_price = Column(Float, nullable=False, default=0.0)
    total_price = Column(Float, nullable=False, default=0.0)
    discount = Column(Float, default=0.0)
    unit_type = Column(Enum(UnitTypeEnum), nullable=False, default=UnitTypeEnum.pack)

    order = relationship("SalesOrder", back_populates="sales_order_items")
    product = relationship(
        "Product",
        back_populates="sales_order_items"
    )
    def __repr__(self):
        return f"<SalesOrderItem(product='{self.product.name}', quantity={self.quantity}, unit_type='{self.unit_type.value}')>"
class Employee(Base, TimestampMixin):
    __tablename__ = 'employees'
    
    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=True)
    email = Column(String(100), unique=True, nullable=True)
    phone = Column(String(20), nullable=False)
    address = Column(Text, nullable=True)
    role = Column(Enum(UserRoleEnum), nullable=False, default=UserRoleEnum.accountant)  # Role (from UserRoleEnum)
    salary = Column(Float, nullable=False)  # Monthly salary
    hire_date = Column(DateTime(timezone=True), default=get_local_time)
    notes = Column(Text, nullable=True)
    
    # Relationships
    salary_payments = relationship('SalaryPayment', back_populates='employee')
    daily_earnings = relationship('EmployeeDailyEarning', back_populates='employee', cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Employee(first_name='{self.first_name}', last_name='{self.last_name}', role='{self.role.value}')>"
class SalaryPayment(Base, TimestampMixin):
    __tablename__ = 'salary_payments'
    
    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey('employees.id'), nullable=False)
    payment_date = Column(DateTime(timezone=True), default=get_local_time)
    amount = Column(Float, nullable=False)
    register_id=Column(Integer,nullable=True)
    payment_method = Column(String(50), nullable=False)  # E.g., Cash, Bank Transfer
    bank_id = Column(Integer, ForeignKey('banks.id'), nullable=True)  # Optional: Bank used for payment
    description = Column(Text, nullable=True)
    
    employee = relationship('Employee', back_populates='salary_payments')
    bank = relationship('Bank')

    def __repr__(self):
        return f"<SalaryPayment(employee='{self.employee.first_name} {self.employee.last_name}', amount={self.amount})>"


class PurchaseOrder(Base, TimestampMixin):
    __tablename__ = 'purchase_orders'
    
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey('customers.id'), nullable=False)  
    order_date = Column(DateTime(timezone=True), default=get_local_time)
    register_id=Column(Integer,nullable=True)
    via = Column(String(10))
    expected_delivery_date = Column(DateTime, nullable=True)
    status = Column(Enum(PurchaseOrderStatusEnum), nullable=False, default=PurchaseOrderStatusEnum.pending)
    total_cost = Column(Float, nullable=False, default=0.0)
    received = Column(Boolean, default=False)
    terms_and_conditions = Column(Text, nullable=True)
    payment_method = Column(String(50), nullable=False)
    purchase_type = Column(String(50), nullable=False, default='inventory')  # 'inventory' or 'restaurant_supplies' 

    bank_id = Column(Integer, ForeignKey('banks.id'), nullable=True) # Specified length
    cash_paid = Column(Float, default=0.0)
    warehouse_id = Column(Integer, ForeignKey('warehouses.id'), nullable=True)
    warehouse = relationship('Warehouse')
    customer = relationship('Customer', back_populates='purchase_orders') 
    # Ensure the relationship exists
     # ForeignKey linking to Vendor
    bank = relationship('Bank')  # Relationship to Bank


    
    items = relationship('PurchaseOrderItem', back_populates='purchase_order', cascade="all, delete-orphan")
    def __repr__(self):
        return f"<PurchaseOrder(id={self.id}, customer='{self.customer.name}', status='{self.status}')>"
class PurchaseOrderItem(Base, TimestampMixin):
    __tablename__ = 'purchase_order_items'

    id = Column(Integer, primary_key=True, index=True)
    purchase_order_id = Column(Integer, ForeignKey('purchase_orders.id'), nullable=False)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=True)  # Nullable for ingredients
    ingredient_id = Column(Integer, ForeignKey('ingredients.id'), nullable=True)  # Nullable for products
    quantity = Column(Integer, nullable=False, default=0)  # Total quantity
    unit_size = Column(Integer, nullable=False, default=1)  # Size per unit (e.g., 1 KG, 1 bag)
    purchase_price_per_unit = Column(Float, nullable=False, default=0.0)
    expiry_date = Column(DateTime(timezone=True), nullable=True)
    sale_price_per_unit = Column(Float, nullable=False, default=0.0)  # Sale price per unit (if applicable)
    total_price = Column(Float, nullable=False, default=0.0)
    discount = Column(Float, default=0.0)
    translated_name = Column(String(255), nullable=True)
    shelf_id = Column(Integer, ForeignKey('shelves.id'), nullable=True)
    shelf = relationship('Shelf')
    # Relationships
    purchase_order = relationship('PurchaseOrder', back_populates='items')
    product = relationship('Product', back_populates='purchase_order_items')
    ingredient = relationship('Ingredient')    

    def __repr__(self):
        item_name = self.product.name if self.product else (self.ingredient.name if self.ingredient else 'Unknown')
        return (
            f"<PurchaseOrderItem(item='{item_name}', quantity={self.quantity}, "
            f"unit_size={self.unit_size}, purchase_price_per_unit={self.purchase_price_per_unit}, "
            f"sale_price_per_unit={self.sale_price_per_unit})>"
        )


class Sale(Base, TimestampMixin):
    __tablename__ = 'sales'
   
    id = Column(Integer, primary_key=True, autoincrement=True)
    bank_id = Column(Integer, ForeignKey('banks.id'), nullable=True)
    bank_ids=Column(Integer,nullable=True) 
    customer_id = Column(Integer, ForeignKey('customers.id'))
    phone_number = Column(String(100), nullable=True)
    sale_date = Column(DateTime(timezone=True), default=get_local_time)
    total_amount = Column(Float, nullable=False, default=0.0)
    discount = Column(Float, nullable=False, default=0.0)
    delivery_fee = Column(Float, nullable=False, default=0.0)  # Delivery fee for orders
    additional_charges = Column(Float, nullable=False, default=0.0)  # Additional charges/surcharges
    price_type = Column(Integer, nullable=False, default=1)
    tax_amount = Column(Float, nullable=False, default=0.0)
    cost_amount = Column(Float, nullable=False, default=0.0)  # COGS for fast food / custom reporting
    fast_food_order_number = Column(String(50), nullable=True)  # Link Sale ↔ FastFoodOrder (e.g., "FF2026...")
    payment_method = Column(String(50), nullable=False)  # Specified length
    cashier_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    received_amount = Column(Float, nullable=False, default=0.0)
    register_id = Column(Integer, default=0, nullable=True)
    bank = relationship('Bank', back_populates='sales')
    change = Column(Float, nullable=False, default=0.0)
    has_pending_payments = Column(Boolean, default=False)
    is_return = Column(Boolean, default=False)

    cashier = relationship('User', back_populates='sales')
    customer = relationship('Customer', back_populates='sales')
    sale_items = relationship('SaleItem', back_populates='sale', cascade="all, delete-orphan")

    register_session_id = Column(Integer, ForeignKey('register_sessions.id'), nullable=True)
    register_session = relationship('RegisterSession', back_populates='sales', uselist=False)

    @property
    def customer_name(self):
        return self.customer.name if self.customer else "Walk-in Customer"

    def __repr__(self):
        customer_name = self.customer.name if self.customer else 'N/A'
        return f"<Sale(id={self.id}, customer='{customer_name}', total_amount={self.total_amount})>"


class SaleItem(Base, TimestampMixin):
    __tablename__ = 'sale_items'
    
    id = Column(Integer, primary_key=True, index=True)
    register_id = Column(Integer, default=0, nullable=True)
    sale_id = Column(Integer, ForeignKey('sales.id'), nullable=False)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    
    quantity = Column(Float, nullable=False, default=0.0)
    unit_price = Column(Float, nullable=False, default=0.0)
    discount = Column(Float, nullable=False, default=0.0)
    total_price = Column(Float, nullable=False, default=0.0)
    tax = Column(Float, default=0.0)
    is_return = Column(Boolean, default=False)
    unit_type = Column(Enum(UnitTypeEnum), nullable=False, default=UnitTypeEnum.pack)
    

    sale = relationship('Sale', back_populates='sale_items')
    product = relationship('Product', back_populates='sale_items')

    def __repr__(self):
        return f"<SaleItem(product='{self.product.name}', quantity={self.quantity}, unit_type='{self.unit_type.value}')>"


class CompanyDetails(Base, TimestampMixin):
    __tablename__ = 'company_details'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)  # Specified length
    address = Column(Text, nullable=False)
    phone = Column(String(100), nullable=False)  # Specified length
    email = Column(String(100), nullable=False)  # Specified length
    logo_path = Column(String(255),nullable=True )  # Specified length
    website = Column(Text)  # Specified length
    pn =Column(String(500))
    allow_negative_stock = Column(Boolean, default=False)
    allow_email = Column(Boolean, default=False)  # New Field

    def __repr__(self):
        return f"<CompanyDetails(name='{self.name}')>"


class BackupSetting(Base, TimestampMixin):
    __tablename__ = 'backup_settings'
    
    id = Column(Integer, primary_key=True, index=True)
    auto_backup_enabled = Column(Boolean, default=False)
    daily_backup_time = Column(String(5), nullable=True)  # Specified length
    instant_backup_enabled = Column(Boolean, default=False)
    backup_on_close = Column(Boolean, default=False)
    last_backup_date = Column(DateTime(timezone=True), default=None)
    backup_directory = Column(String(255), nullable=False, default=lambda: os.path.join(os.getcwd(), 'backups'))  # Specified length

    def __repr__(self):
        return (f"<BackupSetting(auto_backup={self.auto_backup_enabled}, "
                f"daily_time={self.daily_backup_time}, instant_backup={self.instant_backup_enabled}, "
                f"backup_on_close={self.backup_on_close})>")


class GiftCard(Base, TimestampMixin):
    __tablename__ = 'gift_cards'
    
    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(50), unique=True, nullable=False)  # Specified length
    balance = Column(Float, nullable=False, default=0.0)
    issue_date = Column(DateTime(timezone=True), default=get_local_time)
    expiry_date = Column(DateTime, nullable=True)
    issued_to = Column(String(100), nullable=True)  # Specified length
    issued_by = Column(Integer, ForeignKey('users.id'), nullable=False)

    issued_by_user = relationship('User', back_populates='gift_cards_issued')
    transactions = relationship('GiftCardTransaction', back_populates='gift_card')

    def __repr__(self):
        return f"<GiftCard(code='{self.code}', balance={self.balance})>"


class GiftCardTransaction(Base, TimestampMixin):
    __tablename__ = 'gift_card_transactions'
    
    id = Column(Integer, primary_key=True, index=True)
    gift_card_id = Column(Integer, ForeignKey('gift_cards.id'), nullable=False)
    transaction_date = Column(DateTime(timezone=True), default=get_local_time)
    transaction_type = Column(Enum(GiftCardTransactionTypeEnum), nullable=False)
    amount = Column(Float, nullable=False)
    description = Column(Text, nullable=True)

    gift_card = relationship('GiftCard', back_populates='transactions')

    def __repr__(self):
        return f"<GiftCardTransaction(gift_card='{self.gift_card.code}', type='{self.transaction_type.value}', amount={self.amount})>"


class AuditLog(Base, TimestampMixin):
    __tablename__ = 'audit_logs'
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    action = Column(String(255), nullable=False)  # Specified length
    timestamp = Column(DateTime(timezone=True), default=get_local_time)
    ip_address = Column(String(45), nullable=True)  # Specified length (IPv6 max length)

    user = relationship('User', back_populates='audit_logs')

    def __repr__(self):
        return f"<AuditLog(user='{self.user.username}', action='{self.action}', timestamp='{self.timestamp}')>"


class PendingPayment(Base, TimestampMixin):
    __tablename__ = 'pending_payments'

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey('customers.id'), nullable=False)
    due_date = Column(DateTime, nullable=False)
    bank_id = Column(Integer, ForeignKey('banks.id'), nullable=True)
    amount = Column(Float, nullable=False)
    status = Column(Enum(PaymentStatusEnum), default=PaymentStatusEnum.pending)
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    bank = relationship('Bank', back_populates='pending_payments')
    customer = relationship("Customer", back_populates="pending_payments")
    pending_payment_products = relationship('PendingPaymentProduct', back_populates='pending_payment')

    def __repr__(self):
        return f"<PendingPayment(customer='{self.customer.name}', due_date='{self.due_date}', amount={self.amount})>"


class PendingPaymentProduct(Base, TimestampMixin):
    __tablename__ = 'pending_payment_products'

    id = Column(Integer, primary_key=True, index=True)
    pending_payment_id = Column(Integer, ForeignKey('pending_payments.id'), nullable=False)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    quantity = Column(Float, nullable=False)
    sale_price = Column(Float, nullable=False)
    discount_percentage = Column(Float, default=0.0)
    total_price = Column(Float, nullable=False)
    product_name = Column(String(100), nullable=False)  # Specified length
    product_code = Column(String(100), nullable=False)  # Specified length
    unit_type = Column(Enum(UnitTypeEnum), nullable=False, default=UnitTypeEnum.pack)

    pending_payment = relationship("PendingPayment", back_populates="pending_payment_products")
    product = relationship("Product", back_populates="pending_payment_products")

    def calculate_total_price(self):
        """Calculate total price after discount based on quantity and sale_price."""
        self.total_price = (self.quantity * self.sale_price) * (1 - self.discount_percentage / 100)
        return self.total_price

    def __repr__(self):
        return (
            f"<PendingPaymentProduct(id={self.id}, "
            f"product_name={self.product_name}, "
            f"product_code={self.product_code}, "
            f"quantity={self.quantity:.2f}, "
            f"unit_type={self.unit_type.value}, "
            f"sale_price={self.sale_price:.2f}, "
            f"discount_percentage={self.discount_percentage:.2f}, "
            f"total_price={self.total_price:.2f})>"
        )

class RegisterSession(Base, TimestampMixin):
    __tablename__ = 'register_sessions'
    
    id = Column(Integer, primary_key=True, index=True)
    status = Column(Enum(RegisterSessionStatus), default=RegisterSessionStatus.open)
    opening_time = Column(DateTime(timezone=True), default=get_local_time)
    closing_time = Column(DateTime(timezone=True), default=get_local_time)
    opening_cash = Column(Float, nullable=False, default=0.0)
    closing_cash = Column(Float, nullable=True, default=0.0)
    total_sales = Column(Float, nullable=True, default=0.0)
    return_amount = Column(Float, nullable=True, default=0.0)
    total_expenses = Column(Float, nullable=True, default=0.0)
    total_cash_sales = Column(Float, nullable=True, default=0.0)
    total_credit_sales = Column(Float, nullable=True, default=0.0)
    net_balance = Column(Float, nullable=True, default=0.0)
    hard_cash_received_from_customer=Column(Float, nullable=True, default=0.0)
    salary_paid_bank=Column(Float, nullable=True, default=0.0)
    manually_add_bank=Column(Float, nullable=True, default=0.0)
    manually_add_bnked=Column(Float, nullable=True, default=0.0)


    # New fields to match the UI components
    hard_cash_paid_to_vendors=Column(Float, nullable=True, default=0.0)
    cash_purchase = Column(Float, nullable=True, default=0.0)
    credit_purchase = Column(Float, nullable=True, default=0.0)
    bank_transfer_purchase = Column(Float, nullable=True, default=0.0)
    total_purchases = Column(Float, nullable=True, default=0.0)
    return_purchases = Column(Float, nullable=True, default=0.0)
    salary_paid = Column(Float, nullable=True, default=0.0)
    bank_paid_for_purchases = Column(Float, nullable=True, default=0.0)
    amount_paid_to_vendors = Column(Float, nullable=True, default=0.0)
    received_credit_from_customer = Column(Float, nullable=True, default=0.0)
    credid_from_bank=Column(Float, nullable=True, default=0.0)
    credit_via_manually=Column(Float, nullable=True, default=0.0)
    bank_transfer_sales=Column(Float, nullable=True, default=0.0)
    user_id = Column(Integer, ForeignKey('users.id'))
    user = relationship('User', back_populates='register_sessions')

    sales = relationship('Sale', back_populates='register_session')
    expenses = relationship('Expense', back_populates='register_session')

    def __repr__(self):
        return f"<RegisterSession(id={self.id}, status={self.status.value}, opening_cash={self.opening_cash}, closing_cash={self.closing_cash})>"

class Expense(Base, TimestampMixin):
    __tablename__ = 'expenses'

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)  # Specified length
    amount = Column(Float, nullable=False)
    remarks = Column(String(255), nullable=True)  # Specified length
    date = Column(DateTime(timezone=True), default=get_local_time)
    expense_type = Column(Enum(ExpenseTypeEnum), nullable=False)
    user_id = Column(Integer, ForeignKey('users.id'))
    register_id = Column(Integer, default=0, nullable=False)
    user = relationship('User', back_populates='expenses')
    register_session_id = Column(Integer, ForeignKey('register_sessions.id'), nullable=False)
    register_session = relationship('RegisterSession', back_populates='expenses')

    def __repr__(self):
        return f"<Expense(id={self.id}, name='{self.name}', amount={self.amount}, date='{self.date}', type='{self.expense_type.value}')>"


class PrintSetting(Base, TimestampMixin):
    __tablename__ = 'print_settings'
    
    id = Column(Integer, primary_key=True, index=True)
    receipt_page_size = Column(Enum(ReceiptPageSizeEnum), nullable=False, default=ReceiptPageSizeEnum.A4)
    receipt_font = Column(String(100), nullable=False, default='Arial')  # Specified length
    receipt_font_size = Column(Integer, nullable=False, default=12)

    def __repr__(self):
        return f"<PrintSetting(page_size='{self.receipt_page_size.value}', font='{self.receipt_font}', font_size={self.receipt_font_size})>"

class Vendor(Base, TimestampMixin):
    __tablename__ = 'vendors'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    contact_person = Column(String(100), nullable=True)
    phone = Column(String(20), nullable=True)
    email = Column(String(100), nullable=True)
    address = Column(Text, nullable=True)
    credit_limit = Column(Float, nullable=False, default=0.0)
    current_credit = Column(Float, nullable=False, default=0.0)
    notes = Column(Text, nullable=True)
    opening_balance = Column(Float, default=0.0)
    suppliers = relationship('Supplier', back_populates='vendor')
   
    credit_transactions = relationship('VendorCreditTransaction', back_populates='vendor')

    def __repr__(self):
        return f"<Vendor(name='{self.name}')>"
    
class VendorCreditTransaction(Base, TimestampMixin):
    __tablename__ = 'vendor_credit_transactions'
    
    id = Column(Integer, primary_key=True, index=True)
    vendor_id = Column(Integer, ForeignKey('vendors.id'), nullable=False)
    transaction_date = Column(DateTime(timezone=True), default=get_local_time)
    amount = Column(Float, nullable=False)
    description = Column(Text)

    vendor = relationship('Vendor', back_populates='credit_transactions')

    def __repr__(self):
        return f"<VendorCreditTransaction(vendor='{self.vendor.name}', amount={self.amount})>"

class ExpirySetting(Base, TimestampMixin):
    __tablename__ = 'expiry_settings'

    id = Column(Integer, primary_key=True, index=True)
    expiry_date = Column(DateTime(timezone=True), nullable=True)  # Allow NULL for lifetime license

    def __repr__(self):
        return f"<ExpirySetting(expiry_date={self.expiry_date})>"

# Car Model
class Car(Base):
    __tablename__ = 'cars'
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255))
    registration_number = Column(String(100), unique=True)
    company = Column(String(100))
   

    # Relationship with CarRental
    car_rentals = relationship('CarRental', back_populates='car')

    def __repr__(self):
        return f"<Car(name='{self.name}', registration_number='{self.registration_number}')>"

# CarRental Model
class CarRental(Base):
    __tablename__ = 'car_rentals'
    id = Column(Integer, primary_key=True, index=True)
    car_id = Column(Integer, ForeignKey('cars.id'), nullable=False)
    customer_name = Column(String(255), nullable=False)  # Length specified
    location_from = Column(String(255), nullable=False)  # Length specified
    location_to = Column(String(255), nullable=False)    # Length specified
    customer_id_card_number = Column(String(50), nullable=True)  # Length specified
    rental_start_date = Column(DateTime, nullable=False)
    rental_end_date = Column(DateTime, nullable=True)
    # Length specified
    profit_earned = Column(Float, nullable=True)

    # Relationship to Car
    car = relationship('Car', back_populates='car_rentals')

    def __repr__(self):
        return (
            f"<CarRental(customer_name='{self.customer_name}', "
            f"location_from='{self.location_from}', location_to='{self.location_to}')>"
        )


class StudentAttendance(Base):
    __tablename__ = 'student_attendance'
    id = Column(Integer, primary_key=True)
    registration_id = Column(Integer, ForeignKey('student_course_registrations.id'), nullable=False)
    date = Column(Date, nullable=False)
    status = Column(String(10), nullable=False)  # 'present' or 'absent'

    registration = relationship('StudentCourseRegistration', backref='attendance_records')


class EmployeeAttendance(Base):
    __tablename__ = 'employee_attendance'
    id = Column(Integer, primary_key=True)
    employee_id = Column(Integer, ForeignKey('employees.id'), nullable=False)
    date = Column(Date, nullable=False)
    status = Column(String(10), nullable=False)  # 'present' or 'absent'

    employee = relationship('Employee', backref='attendance_records')


class EmployeeDailyEarning(Base):
    __tablename__ = 'employee_daily_earnings'
    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey('employees.id'), nullable=False)
    date = Column(Date, nullable=False)
    amount = Column(Float, nullable=False)
    description = Column(String(255), nullable=True)

    employee = relationship('Employee', back_populates='daily_earnings')

    def __repr__(self):
        return f"<EmployeeDailyEarning(employee='{self.employee.first_name} {self.employee.last_name}', date={self.date}, amount={self.amount})>"

# ---------------------------------------
# Pizza House Specific Models
# ---------------------------------------

class FastFoodCategory(Base, TimestampMixin):
    """Categories specifically for fast food menu items"""
    __tablename__ = 'fast_food_categories'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)  # e.g., "Burgers", "Pizzas", "Sandwiches", "Drinks"
    description = Column(Text, nullable=True)
    display_order = Column(Integer, default=0)  # For ordering in menu
    is_active = Column(Boolean, default=True)
    
    # Relationships
    fast_food_menu_items = relationship('FastFoodMenuItem', back_populates='category')
    
    def __repr__(self):
        return f"<FastFoodCategory(name='{self.name}')>"


class IngredientCategory(Base, TimestampMixin):
    """Categories for ingredients used in pizza making"""
    __tablename__ = 'ingredient_categories'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)  # e.g., "Cheese", "Meat", "Vegetables", "Sauces"
    description = Column(Text, nullable=True)
    
    # Relationships
    ingredients = relationship('Ingredient', back_populates='category')
    
    def __repr__(self):
        return f"<IngredientCategory(name='{self.name}')>"


class Ingredient(Base, TimestampMixin):
    """Ingredients used in pizza making - these are PURCHASE items"""
    __tablename__ = 'ingredients'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)  # e.g., "Mozzarella Cheese", "Pepperoni"
    code = Column(String(50), unique=True, nullable=True)
    category_id = Column(Integer, ForeignKey('ingredient_categories.id'), nullable=False)
    
    # Notes / description
    description = Column(Text, nullable=True)  # Quality notes, usage notes, etc.
    
    # Stock management (purchase items)
    current_stock = Column(Float, nullable=False, default=0.0)
    min_stock_level = Column(Float, nullable=False, default=1.0)
    unit = Column(String(20), nullable=False, default="kg")  # kg, grams, pieces, etc.
    
    # Purchase information (purchase items)
    purchase_price_per_unit = Column(Float, nullable=False, default=0.0)
    supplier_id = Column(Integer, ForeignKey('suppliers.id'), nullable=True)
    
    # Ingredient properties
    is_vegetarian = Column(Boolean, default=False)
    is_gluten_free = Column(Boolean, default=False)
    allergens = Column(Text, nullable=True)  # JSON string of allergens
    expiry_date = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    category = relationship('IngredientCategory', back_populates='ingredients')
    supplier = relationship('Supplier')
    fast_food_ingredients = relationship('FastFoodIngredient', back_populates='ingredient')
    
    def __repr__(self):
        return f"<Ingredient(name='{self.name}', stock={self.current_stock} {self.unit})>"


class FastFoodMenuItem(Base, TimestampMixin):
    """Fast food menu items - these are SALES items"""
    __tablename__ = 'fast_food_menu_items'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)  # e.g., "Chicken Burger", "Margherita Pizza", "Club Sandwich"
    code = Column(String(50), unique=True, nullable=True)
    category_id = Column(Integer, ForeignKey('fast_food_categories.id'), nullable=False)
    
    # Fast food properties
    description = Column(Text, nullable=True)
    is_vegetarian = Column(Boolean, default=False)
    is_gluten_free = Column(Boolean, default=False)
    spice_level = Column(String(20), default="Mild")  # Mild, Medium, Hot, Extra Hot
    preparation_time = Column(Integer, default=15)  # minutes

    # Kitchen routing / printer group
    # Used to decide which kitchen printer should receive the KOT for this item.
    # Expected values: "cafe" or "barbeque"
    kitchen_type = Column(String(20), nullable=False, default="cafe")
    
    # Image management
    image_path = Column(String(255), nullable=True)
    thumbnail_path = Column(String(255), nullable=True)
    
    # Pricing (will be managed through FastFoodSize relationship)
    base_price = Column(Float, nullable=False, default=0.0)  # Default/base price
    
    # Availability
    is_available = Column(Boolean, default=True)
    is_featured = Column(Boolean, default=False)  # For special promotions
    
    # Discount: when True, discount (%, fixed) is NOT applied to this item in orders
    not_discounted = Column(Boolean, default=False)
    
    # Relationships
    category = relationship('FastFoodCategory', back_populates='fast_food_menu_items')
    fast_food_ingredients = relationship('FastFoodIngredient', back_populates='fast_food_menu_item')
    fast_food_sizes = relationship('FastFoodSize', back_populates='fast_food_menu_item')
    
    def __repr__(self):
        return f"<PizzaMenuItem(name='{self.name}', category='{self.category.name if self.category else None}')>"


class FastFoodIngredient(Base, TimestampMixin):
    """Association table linking fast food menu items with ingredients and their quantities"""
    __tablename__ = 'fast_food_ingredients'
    
    id = Column(Integer, primary_key=True, index=True)
    fast_food_menu_item_id = Column(Integer, ForeignKey('fast_food_menu_items.id'), nullable=False)
    ingredient_id = Column(Integer, ForeignKey('ingredients.id'), nullable=False)
    fast_food_size_id = Column(Integer, ForeignKey('fast_food_sizes.id'), nullable=True)  # Optional per-size recipe
    
    # Quantity per item (base quantity)
    quantity = Column(Float, nullable=False, default=0.0)
    
    # Cost calculation (base cost)
    cost_per_item = Column(Float, nullable=False, default=0.0)
    
    # Relationships
    fast_food_menu_item = relationship('FastFoodMenuItem', back_populates='fast_food_ingredients')
    ingredient = relationship('Ingredient', back_populates='fast_food_ingredients')
    fast_food_size = relationship('FastFoodSize')
    
    def __repr__(self):
        return f"<FastFoodIngredient(item='{self.fast_food_menu_item.name}', ingredient='{self.ingredient.name}')>"


class FastFoodSize(Base, TimestampMixin):
    """Available fast food sizes with their pricing"""
    __tablename__ = 'fast_food_sizes'
    
    id = Column(Integer, primary_key=True, index=True)
    fast_food_menu_item_id = Column(Integer, ForeignKey('fast_food_menu_items.id'), nullable=False)
    size_name = Column(String(20), nullable=False)  # Small, Medium, Large, XL
    size_description = Column(String(100), nullable=True)  # e.g., "Regular", "Large", "Family Size"
    base_price = Column(Float, nullable=False, default=0.0)
    is_available = Column(Boolean, default=True)
    
    # Relationships
    fast_food_menu_item = relationship('FastFoodMenuItem', back_populates='fast_food_sizes')
    
    def __repr__(self):
        return f"<FastFoodSize(item='{self.fast_food_menu_item.name}', size='{self.size_name}', price={self.base_price})>"


class FastFoodDeal(Base, TimestampMixin):
    """Combo deals and special offers for fast food"""
    __tablename__ = 'fast_food_deals'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)  # e.g., "Family Pack", "Lunch Special", "Student Meal"
    description = Column(Text, nullable=True)
    
    # Image management
    image_path = Column(String(255), nullable=True)
    thumbnail_path = Column(String(255), nullable=True)
    
    # Deal pricing
    original_price = Column(Float, nullable=False, default=0.0)
    deal_price = Column(Float, nullable=False, default=0.0)
    discount_percentage = Column(Float, nullable=False, default=0.0)
    
    # Deal properties
    is_active = Column(Boolean, default=True)
    valid_from = Column(DateTime(timezone=True), nullable=True)
    valid_until = Column(DateTime(timezone=True), nullable=True)
    max_uses = Column(Integer, nullable=True)  # NULL for unlimited
    current_uses = Column(Integer, default=0)
    
    # Deal items
    deal_items = relationship('FastFoodDealItem', back_populates='deal')
    
    def __repr__(self):
        return f"<FastFoodDeal(name='{self.name}', discount={self.discount_percentage}%)>"


class FastFoodDealItem(Base, TimestampMixin):
    """Items included in a fast food deal"""
    __tablename__ = 'fast_food_deal_items'
    
    id = Column(Integer, primary_key=True, index=True)
    deal_id = Column(Integer, ForeignKey('fast_food_deals.id'), nullable=False)
    fast_food_menu_item_id = Column(Integer, ForeignKey('fast_food_menu_items.id'), nullable=True)
    ingredient_id = Column(Integer, ForeignKey('ingredients.id'), nullable=True)
    
    # Item properties
    item_type = Column(String(20), nullable=False)  # "burger", "pizza", "sandwich", "beverage", "side", "dessert"
    quantity = Column(Integer, nullable=False, default=1)
    size = Column(String(20), nullable=True)  # For items: Small, Medium, Large, XL
    
    # Relationships
    deal = relationship('FastFoodDeal', back_populates='deal_items')
    fast_food_menu_item = relationship('FastFoodMenuItem')
    ingredient = relationship('Ingredient')
    
    def __repr__(self):
        return f"<FastFoodDealItem(deal='{self.deal.name}', type='{self.item_type}', quantity={self.quantity})>"


class RestaurantTable(Base, TimestampMixin):
    """Restaurant table management"""
    __tablename__ = 'restaurant_tables'
    
    id = Column(Integer, primary_key=True, index=True)
    table_number = Column(String(20), unique=True, nullable=False)  # e.g., "T1", "T2", "A1"
    table_name = Column(String(100), nullable=True)  # e.g., "Window Seat", "VIP Room 1"
    capacity = Column(Integer, nullable=False, default=4)  # Number of seats
    section = Column(String(50), nullable=True)  # e.g., "Main Hall", "Outdoor", "VIP"
    
    # Status: available, occupied, reserved, cleaning, inactive
    status = Column(String(20), nullable=False, default="available")
    
    # Current order tracking
    current_order_id = Column(Integer, nullable=True)  # Active order on this table
    occupied_since = Column(DateTime(timezone=True), nullable=True)
    
    # Display
    position_x = Column(Integer, default=0)  # For visual floor plan
    position_y = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    
    # Relationships
    orders = relationship('FastFoodOrder', back_populates='table', foreign_keys='FastFoodOrder.table_id')
    
    def __repr__(self):
        return f"<RestaurantTable(number='{self.table_number}', status='{self.status}', capacity={self.capacity})>"


class FastFoodOrder(Base, TimestampMixin):
    """Fast food order management"""
    __tablename__ = 'fast_food_orders'
    
    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(50), unique=True, nullable=False)
    customer_id = Column(Integer, ForeignKey('customers.id'), nullable=True)
    # Optional: allow storing typed customer info on the order (even if customer_id is NULL)
    customer_name = Column(String(100), nullable=True)
    customer_phone = Column(String(20), nullable=True)
    customer_address = Column(Text, nullable=True)
    table_id = Column(Integer, ForeignKey('restaurant_tables.id'), nullable=True)  # Table assignment
    
    # Order details
    order_type = Column(String(20), nullable=False, default="dine_in")  # dine_in, takeaway, delivery
    order_status = Column(String(20), nullable=False, default="pending")  # pending, preparing, ready, delivered, cancelled
    
    # Waiter tracking
    waiter_name = Column(String(100), nullable=True)
    # Waiter POS user id (used by waiter app integration)
    waiter_user_id = Column(Integer, nullable=True, index=True)
    
    # Delivery information
    delivery_address = Column(Text, nullable=True)
    delivery_phone = Column(String(20), nullable=True)
    delivery_boy_phone = Column(String(20), nullable=True)
    delivery_instructions = Column(Text, nullable=True)
    estimated_delivery_time = Column(DateTime(timezone=True), nullable=True)
    
    # Pricing
    subtotal = Column(Float, nullable=False, default=0.0)
    tax_amount = Column(Float, nullable=False, default=0.0)
    discount_percentage = Column(Float, nullable=False, default=0.0)  # Discount percentage
    discount_amount = Column(Float, nullable=False, default=0.0)  # Calculated discount amount
    delivery_fee = Column(Float, nullable=False, default=0.0)
    additional_charges = Column(Float, nullable=False, default=0.0)  # Additional charges/surcharges
    cost_amount = Column(Float, nullable=False, default=0.0)  # Ingredient cost / COGS
    total_amount = Column(Float, nullable=False, default=0.0)
    total_cost = Column(Float, nullable=False, default=0.0)  # Total cost of ingredients
    profit_amount = Column(Float, nullable=False, default=0.0)  # Profit on this order
    inventory_applied = Column(Boolean, nullable=True, default=False)  # Whether inventory was applied
    
    # Payment
    payment_method = Column(String(20), nullable=False, default="cash")
    payment_status = Column(String(20), nullable=False, default="pending")
    
    # Inventory tracking
    stock_deducted = Column(Boolean, nullable=False, default=False)  # whether ingredients were deducted for this order
    
    # Kitchen management
    assigned_kitchen_staff = Column(Integer, ForeignKey('employees.id'), nullable=True)
    preparation_start_time = Column(DateTime(timezone=True), nullable=True)
    preparation_end_time = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    customer = relationship('Customer')
    table = relationship('RestaurantTable', back_populates='orders', foreign_keys=[table_id])
    kitchen_staff = relationship('Employee')
    order_items = relationship('FastFoodOrderItem', back_populates='order')
    
    def __repr__(self):
        return f"<FastFoodOrder(order_number='{self.order_number}', status='{self.order_status}')>"


class FastFoodOrderItem(Base, TimestampMixin):
    """Individual items in a fast food order"""
    __tablename__ = 'fast_food_order_items'
    
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey('fast_food_orders.id'), nullable=False)
    fast_food_menu_item_id = Column(Integer, ForeignKey('fast_food_menu_items.id'), nullable=True)
    
    # Item details
    size = Column(String(20), nullable=False)  # Small, Medium, Large, XL
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Float, nullable=False, default=0.0)
    total_price = Column(Float, nullable=False, default=0.0)
    
    # Customization
    custom_instructions = Column(Text, nullable=True)
    extra_ingredients = Column(Text, nullable=True)  # JSON string of additional ingredients
    removed_ingredients = Column(Text, nullable=True)  # JSON string of removed ingredients
    
    # Relationships
    order = relationship('FastFoodOrder', back_populates='order_items')
    fast_food_menu_item = relationship('FastFoodMenuItem')
    
    def __repr__(self):
        return f"<FastFoodOrderItem(item='{self.fast_food_menu_item.name if self.fast_food_menu_item else None}', size='{self.size}', quantity={self.quantity})>"


class KitchenDisplay(Base, TimestampMixin):
    """Kitchen display system for fast food order management"""
    __tablename__ = 'kitchen_display'
    
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey('fast_food_orders.id'), nullable=False)
    
    # Display information
    display_order = Column(Integer, nullable=False, default=0)
    priority_level = Column(String(20), nullable=False, default="normal")  # low, normal, high, urgent
    estimated_completion_time = Column(DateTime(timezone=True), nullable=True)
    
    # Status tracking
    is_acknowledged = Column(Boolean, default=False)
    acknowledged_by = Column(Integer, ForeignKey('employees.id'), nullable=True)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    
    # Relationships
    order = relationship('FastFoodOrder')
    acknowledged_by_employee = relationship('Employee')
    
    def __repr__(self):
        return f"<KitchenDisplay(order='{self.order.order_number}', priority='{self.priority_level}')>"


class DeliveryZone(Base, TimestampMixin):
    """Delivery zones for fast food delivery"""
    __tablename__ = 'delivery_zones'
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)  # e.g., "Downtown", "North Area", "University Area"
    description = Column(Text, nullable=True)
    
    # Delivery settings
    delivery_fee = Column(Float, nullable=False, default=0.0)
    estimated_delivery_time = Column(Integer, nullable=False, default=30)  # minutes
    is_active = Column(Boolean, default=True)
    
    # Zone boundaries (simplified - could be enhanced with coordinates)
    area_description = Column(Text, nullable=True)
    
    def __repr__(self):
        return f"<DeliveryZone(name='{self.name}', delivery_fee={self.delivery_fee})>"


# ---------------------------------------
# Modify Existing Product Model for Fast Food Restaurant
# ---------------------------------------

# Update the existing Product model to include fast food-specific fields
# The existing Product model already has some fast food fields, but we'll enhance it

# ---------------------------------------
# Database Setup
# ---------------------------------------

def ensure_sales_table_columns(engine):
    """
    Run immediately after create_all(): align `sales` with the Sale ORM.

    - Fresh DB: create_all already creates columns from the model.
    - Existing DB: create_all does not add new columns — ALTER here so
      float columns and fast_food_order_number exist before any SELECT on Sale
      (avoids 1054 Unknown column).
    """
    try:
        insp = inspect(engine)
        if "sales" not in insp.get_table_names():
            return
        column_names = {c["name"] for c in insp.get_columns("sales")}
        with engine.begin() as conn:
            if "delivery_fee" not in column_names:
                conn.execute(
                    text(
                        "ALTER TABLE sales ADD COLUMN delivery_fee FLOAT NOT NULL DEFAULT 0.0 "
                        "COMMENT 'Delivery fee for orders'"
                    )
                )
                print("Added delivery_fee to sales (ensure_sales_table_columns)")
            if "additional_charges" not in column_names:
                conn.execute(
                    text(
                        "ALTER TABLE sales ADD COLUMN additional_charges FLOAT NOT NULL DEFAULT 0.0 "
                        "COMMENT 'Additional charges/surcharges'"
                    )
                )
                print("Added additional_charges to sales (ensure_sales_table_columns)")
            if "tax_amount" not in column_names:
                conn.execute(
                    text("ALTER TABLE sales ADD COLUMN tax_amount FLOAT NOT NULL DEFAULT 0.0")
                )
                print("Added tax_amount to sales (ensure_sales_table_columns)")
            if "cost_amount" not in column_names:
                conn.execute(
                    text("ALTER TABLE sales ADD COLUMN cost_amount FLOAT NOT NULL DEFAULT 0.0")
                )
                print("Added cost_amount to sales (ensure_sales_table_columns)")
            if "fast_food_order_number" not in column_names:
                conn.execute(
                    text(
                        "ALTER TABLE sales ADD COLUMN fast_food_order_number VARCHAR(50) NULL "
                        "COMMENT 'Link Sale to fast_food_orders.order_number'"
                    )
                )
                print("Added fast_food_order_number to sales (ensure_sales_table_columns)")
    except Exception as e:
        print(f"ensure_sales_table_columns: {e}")


def ensure_purchase_orders_table_columns(engine):
    """
    Align `purchase_orders` with the PurchaseOrder ORM (purchase_type, …).

    Existing DBs created before purchase_type was added need ALTER TABLE — create_all
    does not add new columns.
    """
    try:
        insp = inspect(engine)
        if "purchase_orders" not in insp.get_table_names():
            return
        column_names = {c["name"] for c in insp.get_columns("purchase_orders")}
        with engine.begin() as conn:
            if "purchase_type" not in column_names:
                conn.execute(
                    text(
                        "ALTER TABLE purchase_orders ADD COLUMN purchase_type VARCHAR(50) NOT NULL DEFAULT 'inventory' "
                        "COMMENT 'inventory or restaurant_supplies'"
                    )
                )
                print("Added purchase_type to purchase_orders (ensure_purchase_orders_table_columns)")
    except Exception as e:
        print(f"ensure_purchase_orders_table_columns: {e}")


def ensure_fast_food_menu_items_table_columns(engine):
    """
    Align `fast_food_menu_items` with the FastFoodMenuItem ORM (not_discounted, …).

    Existing DBs created before not_discounted was added need ALTER TABLE — create_all
    does not add new columns.
    """
    try:
        insp = inspect(engine)
        if "fast_food_menu_items" not in insp.get_table_names():
            return
        column_names = {c["name"] for c in insp.get_columns("fast_food_menu_items")}
        with engine.begin() as conn:
            if "not_discounted" not in column_names:
                conn.execute(
                    text(
                        "ALTER TABLE fast_food_menu_items ADD COLUMN not_discounted TINYINT(1) NOT NULL DEFAULT 0 "
                        "COMMENT 'When true, order-level discounts do not apply to this item'"
                    )
                )
                print("Added not_discounted to fast_food_menu_items (ensure_fast_food_menu_items_table_columns)")
    except Exception as e:
        print(f"ensure_fast_food_menu_items_table_columns: {e}")


DATABASE_URL = os.getenv('DATABASE_URL', 'mysql+pymysql://root:Usman5666!!@localhost/pos_ss')

engine = create_engine(
    DATABASE_URL,
    echo=False,
    future=True,
    pool_size=10,
    max_overflow=20,
    pool_timeout=5,
    pool_recycle=1800,
)

Base.metadata.create_all(engine)
ensure_sales_table_columns(engine)
ensure_purchase_orders_table_columns(engine)
ensure_fast_food_menu_items_table_columns(engine)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

def get_session():
    """Provide a transactional scope around a series of operations."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()

# ---------------------------------------
# Initialization (Optional)
# ---------------------------------------

def initialize_database():
    # Idempotent: sales columns also applied after create_all on import; repeat if DB was empty then.
    ensure_sales_table_columns(engine)
    ensure_purchase_orders_table_columns(engine)
    session = SessionLocal()
    try:
        # Default administrator (first seed only): username admin, password admin123
        existing_admin = session.query(User).filter(User.username == 'admin').first()
        if not existing_admin:
            admin_user = User(
                username='admin',
                email='admin@rms.local',
                first_name='RMS',
                last_name='(OT)',
                role=UserRoleEnum.admin,
            )
            admin_user.set_password('admin123')
            session.add(admin_user)

        # Add default company details if not exists
        company = session.query(CompanyDetails).first()
        if not company:
            company = CompanyDetails(
                name='RMS(OT)',
                address='1234 Street, City, Country',
                phone='123-456-7890',
                email='info@rms.local',
                website='Receipt footer note',
                logo_path='path/to/logo.png'
            )
            session.add(company)

        # Add default backup settings if not exists
        backup_setting = session.query(BackupSetting).first()
        if not backup_setting:
            backup_setting = BackupSetting(
                auto_backup_enabled=False,
                daily_backup_time='02:00',
                instant_backup_enabled=False,
                backup_on_close=True,
                last_backup_date=None
            )
            session.add(backup_setting)

        # Add default tax rates if not exists
        tax_rates_data = [
            {'name': 'VAT', 'rate': 15.0, 'location': 'Default'},
            {'name': 'GST', 'rate': 10.0, 'location': 'Default'},
        ]
        for tax_info in tax_rates_data:
            tax = session.query(TaxRate).filter_by(name=tax_info['name'], location=tax_info['location']).first()
            if not tax:
                tax = TaxRate(
                    name=tax_info['name'],
                    rate=tax_info['rate'],
                    location=tax_info['location']
                )
                session.add(tax)

        # Add default print settings if not exists
        print_setting = session.query(PrintSetting).first()
        if not print_setting:
            print_setting = PrintSetting(
                receipt_page_size=ReceiptPageSizeEnum.MM75,
                receipt_font='Arial',
                receipt_font_size=12
            )
            session.add(print_setting)

        # Ensure employee_daily_earnings table exists
        from models import engine as global_engine
        if global_engine is not None:
            with global_engine.connect() as conn:
                inspector = inspect(global_engine)
                if 'employee_daily_earnings' not in inspector.get_table_names():
                    conn.execute(text('''
                        CREATE TABLE employee_daily_earnings (
                            id INT AUTO_INCREMENT PRIMARY KEY,
                            employee_id INT NOT NULL,
                            date DATE NOT NULL,
                            amount FLOAT NOT NULL,
                            description VARCHAR(255),
                            FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
                        )
                    '''))

        # sales.* columns: ensured at engine init (ensure_sales_table_columns after create_all)

        # Ensure additional_charges column exists in fast_food_orders table
        if global_engine is not None:
            with global_engine.connect() as conn:
                inspector = inspect(global_engine)
                if 'fast_food_orders' in inspector.get_table_names():
                    columns = inspector.get_columns('fast_food_orders')
                    column_names = [col['name'] for col in columns]
                    if 'additional_charges' not in column_names:
                        conn.execute(text('''
                            ALTER TABLE fast_food_orders 
                            ADD COLUMN additional_charges FLOAT NOT NULL DEFAULT 0.0 
                            COMMENT 'Additional charges/surcharges'
                        '''))
                        print("Added additional_charges column to fast_food_orders table")

        # Ensure customer_name / customer_phone columns exist in fast_food_orders table
        if global_engine is not None:
            with global_engine.connect() as conn:
                inspector = inspect(global_engine)
                if 'fast_food_orders' in inspector.get_table_names():
                    columns = inspector.get_columns('fast_food_orders')
                    column_names = [col['name'] for col in columns]
                    if 'customer_name' not in column_names:
                        conn.execute(text('''
                            ALTER TABLE fast_food_orders
                            ADD COLUMN customer_name VARCHAR(100) NULL
                            COMMENT 'Typed customer name (optional)'
                        '''))
                        print("Added customer_name column to fast_food_orders table")
                    if 'customer_phone' not in column_names:
                        conn.execute(text('''
                            ALTER TABLE fast_food_orders
                            ADD COLUMN customer_phone VARCHAR(20) NULL
                            COMMENT 'Typed customer phone (optional)'
                        '''))
                        print("Added customer_phone column to fast_food_orders table")
                    if 'customer_address' not in column_names:
                        conn.execute(text('''
                            ALTER TABLE fast_food_orders
                            ADD COLUMN customer_address TEXT NULL
                            COMMENT 'Typed customer address (optional)'
                        '''))
                        print("Added customer_address column to fast_food_orders table")
                    if 'delivery_boy_phone' not in column_names:
                        conn.execute(text('''
                            ALTER TABLE fast_food_orders
                            ADD COLUMN delivery_boy_phone VARCHAR(20) NULL
                            COMMENT 'Delivery boy phone for delivery orders'
                        '''))
                        print("Added delivery_boy_phone column to fast_food_orders table")

        # Normalize defaults for NOT NULL numeric columns to prevent insert failures like:
        #   "Field 'cost_amount' doesn't have a default value"
        if global_engine is not None:
            with global_engine.connect() as conn:
                inspector = inspect(global_engine)
                if 'fast_food_orders' in inspector.get_table_names():
                    # Ensure cost_amount exists (used by waiter integration + POS reports)
                    cols = inspector.get_columns('fast_food_orders')
                    col_names = [c['name'] for c in cols]
                    if 'cost_amount' not in col_names:
                        conn.execute(text("""
                            ALTER TABLE fast_food_orders
                            ADD COLUMN cost_amount FLOAT NOT NULL DEFAULT 0.0
                            COMMENT 'Ingredient cost / COGS'
                        """))
                        print("Added cost_amount column to fast_food_orders table")

                    # Ensure stock_deducted exists with a safe default (older DBs may have it without DEFAULT)
                    if 'stock_deducted' not in col_names:
                        conn.execute(text("""
                            ALTER TABLE fast_food_orders
                            ADD COLUMN stock_deducted TINYINT(1) NOT NULL DEFAULT 0
                            COMMENT 'whether ingredients were deducted for this order'
                        """))
                        print("Added stock_deducted column to fast_food_orders table")

                    # For existing columns: if NOT NULL but DEFAULT is NULL, normalize DEFAULT to 0.0
                    numeric_cols = [
                        'subtotal', 'tax_amount', 'discount_percentage', 'discount_amount',
                        'delivery_fee', 'additional_charges', 'cost_amount', 'total_amount'
                    ]
                    for col in numeric_cols:
                        info = conn.execute(text("""
                            SELECT COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT
                            FROM INFORMATION_SCHEMA.COLUMNS
                            WHERE TABLE_SCHEMA = DATABASE()
                              AND TABLE_NAME = 'fast_food_orders'
                              AND COLUMN_NAME = :col
                        """), {"col": col}).fetchone()
                        if not info:
                            continue
                        column_type, is_nullable, col_default = info[0], info[1], info[2]
                        if str(is_nullable).upper() == "NO" and col_default is None:
                            conn.execute(text(f"""
                                ALTER TABLE fast_food_orders
                                MODIFY COLUMN {col} {column_type} NOT NULL DEFAULT 0.0
                            """))
                            print(f"Normalized default for fast_food_orders.{col}")

                    # Normalize boolean defaults too
                    bool_cols = ['stock_deducted']
                    for col in bool_cols:
                        info = conn.execute(text("""
                            SELECT COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT
                            FROM INFORMATION_SCHEMA.COLUMNS
                            WHERE TABLE_SCHEMA = DATABASE()
                              AND TABLE_NAME = 'fast_food_orders'
                              AND COLUMN_NAME = :col
                        """), {"col": col}).fetchone()
                        if not info:
                            continue
                        column_type, is_nullable, col_default = info[0], info[1], info[2]
                        if str(is_nullable).upper() == "NO" and col_default is None:
                            conn.execute(text(f"""
                                ALTER TABLE fast_food_orders
                                MODIFY COLUMN {col} {column_type} NOT NULL DEFAULT 0
                            """))
                            print(f"Normalized default for fast_food_orders.{col}")

                if 'sales' in inspector.get_table_names():
                    numeric_sales_cols = ['delivery_fee', 'additional_charges', 'tax_amount', 'cost_amount']
                    for col in numeric_sales_cols:
                        info = conn.execute(text("""
                            SELECT COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT
                            FROM INFORMATION_SCHEMA.COLUMNS
                            WHERE TABLE_SCHEMA = DATABASE()
                              AND TABLE_NAME = 'sales'
                              AND COLUMN_NAME = :col
                        """), {"col": col}).fetchone()
                        if not info:
                            continue
                        column_type, is_nullable, col_default = info[0], info[1], info[2]
                        if str(is_nullable).upper() == "NO" and col_default is None:
                            conn.execute(text(f"""
                                ALTER TABLE sales
                                MODIFY COLUMN {col} {column_type} NOT NULL DEFAULT 0.0
                            """))
                            print(f"Normalized default for sales.{col}")

        session.commit()
        print("Database initialized successfully.")
    except Exception as e:
        session.rollback()
        print(f"Error initializing the database: {e}")
    finally:
        session.close()

def initialize_role_permissions(session):
    default_permissions = {
        UserRoleEnum.admin: [
            # Core Dashboard & Navigation
            'Dashboard', 'Sales Panel', 'Sales History', 'User Management',
            
            # Fast Food Restaurant Management
            'Fast Food Orders', 'Menu Management', 'Ingredients_Stock', 'Categories', 'Shelves', 'Ware House',
            
            # Traditional Business Operations
            'Inventory & Stock', 'Backup Settings', 'Expense', 'Reports', 'Purchase Orders', 'Banks',
            'Payments', 'Dilay Profits', 'CashBook', 'Accounts', 'Customer Management', 'Vendor Management',
            'Stock Management', 'Product Management', 'Sales Reports', 'Purchase Reports', 'Expense Reports',
            'Inventory Reports', 'Backup & Restore', 'Printer Settings', 'Company Settings'
        ],
        UserRoleEnum.salesperson: [
            'Dashboard', 'Sales Panel', 'Sales History', 'Fast Food Orders', 'Menu Management',
            'Categories', 'Customer Management', 'Sales Reports'
        ],
        UserRoleEnum.accountant: [
            'Dashboard', 'Reports', 'Expense', 'Expense Reports', 'Sales Reports', 'Purchase Reports',
            'Inventory Reports', 'Payments', 'Dilay Profits', 'CashBook', 'Accounts'
        ]
    }
    for role, views in default_permissions.items():
        for view in views:
            if not session.query(role_view_permission).filter_by(role=role, view_name=view).first():
                session.execute(role_view_permission.insert().values(role=role, view_name=view))
    session.commit()


session = SessionLocal()
initialize_role_permissions(session)
session.close()

if __name__ == "__main__":
    initialize_database()


