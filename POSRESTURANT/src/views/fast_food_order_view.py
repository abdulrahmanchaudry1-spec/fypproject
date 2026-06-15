# Fast Food Order View
# Complete order system with receipt printing and kitchen display

from datetime import datetime, timedelta
import logging
import os
import threading
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QStyle,
    QLineEdit, QTableWidget, QTableWidgetItem, QMessageBox, QComboBox,
    QSpinBox, QDoubleSpinBox, QHeaderView, QCompleter, QDialog,
    QDialogButtonBox, QFileDialog, QScrollArea, QFrame, QGroupBox, QGridLayout, QInputDialog,
    QTabWidget, QTextEdit, QCheckBox, QSplitter, QListWidget, QListWidgetItem, QFormLayout,
    QSizePolicy, QAbstractItemView, QApplication, QShortcut
)
from PyQt5.QtPrintSupport import QPrinter, QPrintDialog, QPrinterInfo
from PyQt5.QtCore import Qt, pyqtSignal, QObject, QEvent, QTimer, QSizeF, QSize, QThread, QSignalBlocker
from PyQt5.QtGui import QIcon, QColor, QDoubleValidator, QFont, QPixmap, QTextDocument, QKeySequence
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import sessionmaker, selectinload, joinedload
from sqlalchemy import or_, func

# Import models
from models import (
    CompanyDetails, FastFoodMenuItem, FastFoodCategory, FastFoodSize, FastFoodDeal, FastFoodDealItem,
    Customer, SessionLocal, Base, engine, FastFoodOrder, FastFoodOrderItem,
    Sale, SaleItem, User, CreditTransaction, Ingredient, FastFoodIngredient,
    RestaurantTable, UserRoleEnum
)

# Configure logger
logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(
        filename='fast_food_order_view.log',
        level=logging.DEBUG,
        format='%(asctime)s %(levelname)s:%(name)s:%(message)s'
    )


def resolve_printer_name(session, preferred_name: str = "") -> str:
    """
    Resolve which printer name to use.
    Priority:
      1) preferred_name (if provided)
      2) CompanyDetails.pn (Business Details -> Printer Name)
      3) Windows/system default printer

    Notes:
    - If a configured name is not found in availablePrinters(), we still return it
      so Windows can attempt to route it (helps when casing differs or drivers are quirky).
    """
    try:
        pref = (preferred_name or "").strip()

        # Available printers (best-effort)
        try:
            available = [p.printerName().strip() for p in QPrinterInfo.availablePrinters()]
        except Exception:
            available = []

        def _match_available(name: str) -> str:
            n = (name or "").strip()
            if not n:
                return ""
            for a in available:
                if a.lower() == n.lower():
                    return a
            return ""

        # 1) Preferred name
        if pref:
            return _match_available(pref) or pref

        # 2) Company configured printer
        configured = ""
        try:
            company = session.query(CompanyDetails).first() if session is not None else None
        except Exception:
            company = None
        if company is not None:
            configured = (getattr(company, "pn", None) or "").strip()
        if configured:
            return _match_available(configured) or configured

        # 3) System default
        try:
            default = (QPrinterInfo().defaultPrinterName() or "").strip()
        except Exception:
            default = ""
        if default:
            return _match_available(default) or default
    except Exception:
        pass
    return ""


def resolve_default_printer_only() -> str:
    """Return only the Windows/system default printer (for payment receipts)."""
    try:
        available = [p.printerName().strip() for p in QPrinterInfo.availablePrinters()]
    except Exception:
        available = []
    try:
        default = (QPrinterInfo().defaultPrinterName() or "").strip()
    except Exception:
        default = ""
    if not default:
        return ""
    for a in available:
        if a.lower() == default.lower():
            return a
    return default


def resolve_company_printer_only(session) -> str:
    """
    Return only the printer from Company Details (Business Details -> Printer Name).
    Used for kitchen receipts. Falls back to system default if Company Details printer not set.
    """
    configured = ""
    try:
        company = session.query(CompanyDetails).first() if session else None
    except Exception:
        company = None
    if company:
        configured = (getattr(company, "pn", None) or "").strip()
    try:
        available = [p.printerName().strip() for p in QPrinterInfo.availablePrinters()]
    except Exception:
        available = []
    if configured:
        for a in available:
            if a.lower() == configured.lower():
                return a
        return configured
    try:
        default = (QPrinterInfo().defaultPrinterName() or "").strip()
    except Exception:
        default = ""
    if default:
        for a in available:
            if a.lower() == default.lower():
                return a
        return default
    return ""


def get_order_customer_display(order, include_phone: bool = True) -> str:
    """
    Prefer linked Customer record; otherwise fall back to order.customer_name/customer_phone.
    This supports waiter-created orders where customer info may be typed but not saved.
    """
    name = None
    phone = None

    try:
        if getattr(order, "customer", None):
            name = (getattr(order.customer, "name", None) or "").strip() or None
            phone = (getattr(order.customer, "phone", None) or "").strip() or None
    except Exception:
        pass

    if not name:
        name = (getattr(order, "customer_name", None) or "").strip() or None
    if not phone:
        phone = (getattr(order, "customer_phone", None) or "").strip() or None

    if not name:
        name = "Walk-in Customer"

    if include_phone and phone:
        return f"{name} ({phone})"
    return name


def get_order_customer_address(order) -> str:
    """Prefer linked customer address; otherwise fall back to order.customer_address."""
    try:
        if getattr(order, "customer", None) and getattr(order.customer, "address", None):
            addr = str(order.customer.address).strip()
            if addr:
                return addr
    except Exception:
        pass
    addr = (getattr(order, "customer_address", None) or "").strip()
    return addr or "N/A"


def get_receipt_order_number(order_number) -> str:
    """Return order number for receipt display (without date prefix). E.g. 240214-001 -> 001"""
    if not order_number:
        return ""
    s = str(order_number).strip()
    if "-" in s:
        return s.split("-")[-1]
    return s


def get_order_type_label(order) -> str:
    """
    Friendly order type label (English + Urdu).
    DB values vary: 'dine_in', 'delivery', 'Take away', etc.
    """
    raw = (getattr(order, "order_type", "") or "").strip()
    ot = raw.lower().replace("-", "_").replace(" ", "_")
    if ot in ("dine_in", "dinein"):
        return "Dine In (ڈائن اِن)"
    if ot in ("delivery",):
        return "Delivery (ڈیلیوری)"
    return "Take Away (ٹیک اوے)"

class MenuLoaderThread(QThread):
    """Background thread for loading menu items to prevent UI blocking with pagination support"""
    
    products_loaded = pyqtSignal(list, int)  # products_data, total_count
    loading_progress = pyqtSignal(int, int)  # current, total (for progress indication)
    
    def __init__(self, session, search_text="", category_id=None, offset=0, limit=50):
        super().__init__()
        self.search_text = search_text
        self.category_id = category_id
        self.offset = offset
        self.limit = limit
        # Don't store the session directly - create a new one in the thread
    
    def run(self):
        """Load products in background thread with pagination"""
        # Create a new session for this thread
        session = SessionLocal()
        try:
            # Build base query for counting total
            count_query = session.query(FastFoodMenuItem).filter_by(is_available=True)
            
            # Build base query for fetching
            query = session.query(FastFoodMenuItem).filter_by(is_available=True)
            
            # Apply category filter
            if self.category_id:
                count_query = count_query.filter(FastFoodMenuItem.category_id == self.category_id)
                query = query.filter(FastFoodMenuItem.category_id == self.category_id)
            
            # Apply text search across name and description
            if self.search_text:
                like = f"%{self.search_text}%"
                count_query = count_query.filter(or_(
                    FastFoodMenuItem.name.ilike(like),
                    FastFoodMenuItem.description.ilike(like)
                ))
                query = query.filter(or_(
                    FastFoodMenuItem.name.ilike(like),
                    FastFoodMenuItem.description.ilike(like)
                ))
            
            # Get total count first
            total_count = count_query.count()
            
            # Apply pagination and ordering
            # IMPORTANT: Sort by Product ID (ascending) instead of name (requested for order view)
            fast_foods = query.order_by(FastFoodMenuItem.id.asc()).offset(self.offset).limit(self.limit).all()
            
            # Prepare product data with sizes pre-loaded (in chunks for efficiency)
            products_data = []
            chunk_size = 10  # Process 10 items at a time to avoid blocking
            for idx, fast_food in enumerate(fast_foods):
                try:
                    # Pre-load sizes to avoid database queries in UI thread
                    custom_sizes = session.query(FastFoodSize).filter_by(
                        fast_food_menu_item_id=fast_food.id
                    ).all()
                    
                    product_data = {
                        'fast_food': fast_food,
                        'sizes': custom_sizes,
                        'category': fast_food.category
                    }
                    products_data.append(product_data)
                    
                    # Emit progress every chunk_size items
                    if (idx + 1) % chunk_size == 0:
                        self.loading_progress.emit(len(products_data), total_count)
                        
                except Exception as e:
                    logger.error(f"Error loading sizes for item {fast_food.id}: {e}")
                    # Add item without sizes if there's an error
                    product_data = {
                        'fast_food': fast_food,
                        'sizes': [],
                        'category': fast_food.category
                    }
                    products_data.append(product_data)
            
            # Emit the loaded products with total count
            self.products_loaded.emit(products_data, total_count)
            
        except Exception as e:
            logger.error(f"Error loading products in background thread: {e}")
            # Emit empty list on error
            self.products_loaded.emit([], 0)
        finally:
            # Always close the session
            session.close()

class OrderItemDialog(QDialog):
    """Dialog for adding items to order with size and quantity selection"""
    
    def __init__(self, menu_item, session, parent=None):
        super().__init__(parent)
        self.menu_item = menu_item
        self.session = session
        self.selected_size = None
        self.quantity = 1
        self.custom_instructions = ""
        
        self.setWindowTitle(f"Add {menu_item.name} to Order")
        self.setModal(True)
        self.setMinimumWidth(450)
        self.setMinimumHeight(400)
        self.init_ui()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Item Info
        info_group = QGroupBox("Item Information")
        info_layout = QGridLayout()
        
        info_layout.addWidget(QLabel("Name:"), 0, 0)
        name_label = QLabel(self.menu_item.name)
        name_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        info_layout.addWidget(name_label, 0, 1)
        
        if self.menu_item.description:
            info_layout.addWidget(QLabel("Description:"), 1, 0)
            desc_label = QLabel(self.menu_item.description)
            desc_label.setWordWrap(True)
            info_layout.addWidget(desc_label, 1, 1)
        
        info_group.setLayout(info_layout)
        layout.addWidget(info_group)
        
        # Size Selection
        size_group = QGroupBox("Size Selection")
        size_layout = QVBoxLayout()
        
        self.size_buttons = {}
        
        # Load custom sizes for this item
        try:
            custom_sizes = self.session.query(FastFoodSize).filter_by(
                fast_food_menu_item_id=self.menu_item.id
            ).all()
            
            if custom_sizes:
                for size in custom_sizes:
                    btn = QPushButton(f"{size.size_name} - Rs. {size.base_price:.2f}")
                    btn.setCheckable(True)
                    btn.clicked.connect(lambda checked, s=size: self.select_size(s))
                    self.size_buttons[size.id] = btn
                    size_layout.addWidget(btn)
            else:
                # Fallback to base price if no custom sizes
                btn = QPushButton(f"Standard - Rs. {self.menu_item.base_price:.2f}")
                btn.setCheckable(True)
                btn.clicked.connect(lambda checked, s=None: self.select_size(s))
                self.size_buttons['standard'] = btn
                size_layout.addWidget(btn)
                
        except Exception as e:
            logger.error(f"Error loading sizes: {e}")
            # Fallback to base price
            btn = QPushButton(f"Standard - Rs. {self.menu_item.base_price:.2f}")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, s=None: self.select_size(s))
            self.size_buttons['standard'] = btn
            size_layout.addWidget(btn)
        
        size_group.setLayout(size_layout)
        layout.addWidget(size_group)
        
        # Quantity
        qty_layout = QHBoxLayout()
        qty_layout.addWidget(QLabel("Quantity:"))
        
        self.qty_spin = QSpinBox()
        self.qty_spin.setMinimum(1)
        self.qty_spin.setMaximum(20)
        self.qty_spin.setValue(1)
        self.qty_spin.valueChanged.connect(self.update_quantity)
        qty_layout.addWidget(self.qty_spin)
        
        layout.addLayout(qty_layout)
        
        # Special Instructions
        instructions_label = QLabel("Special Instructions:")
        layout.addWidget(instructions_label)
        
        self.instructions_input = QTextEdit()
        self.instructions_input.setMaximumHeight(80)
        self.instructions_input.setPlaceholderText("Enter any special instructions...")
        layout.addWidget(self.instructions_input)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        add_btn = QPushButton("➕ Add to Order")
        add_btn.clicked.connect(self.accept)
        add_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 10px; border-radius: 6px;")
        
        cancel_btn = QPushButton("❌ Cancel")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 10px; border-radius: 6px;")
        
        button_layout.addWidget(add_btn)
        button_layout.addWidget(cancel_btn)
        
        layout.addLayout(button_layout)
        self.setLayout(layout)
        
        # Set default size
        if self.size_buttons:
            first_key = list(self.size_buttons.keys())[0]
            if first_key == 'standard':
                self.select_size(None)
            else:
                # Get the size object for the first key
                size_obj = self.session.query(FastFoodSize).filter_by(id=first_key).first()
                self.select_size(size_obj)
        
    def select_size(self, size):
        """Select a size and update button states"""
        self.selected_size = size
        for size_key, btn in self.size_buttons.items():
            btn.setChecked(size_key == (size.id if size else 'standard'))
            
    def update_quantity(self, value):
        """Update quantity value"""
        self.quantity = value
        
    def get_order_item_data(self):
        """Get the order item data"""
        return {
            'menu_item': self.menu_item,
            'menu_item_id': self.menu_item.id,
            'size': self.selected_size.size_name if self.selected_size else 'Standard',
            'quantity': self.quantity,
            'custom_instructions': self.instructions_input.toPlainText().strip(),
            'unit_price': self.selected_size.base_price if self.selected_size else self.menu_item.base_price,
            'total_price': (self.selected_size.base_price if self.selected_size else self.menu_item.base_price) * self.quantity,
            'not_discounted': getattr(self.menu_item, 'not_discounted', False)
        }


class KitchenDisplayDialog(QDialog):
    """Kitchen display for order management"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.session = None  # Will be set by parent
        self.setWindowTitle("🍳 Kitchen Display System")
        self.setModal(False)
        self.setMinimumWidth(800)
        self.setMinimumHeight(600)
        self.init_ui()
    
    def get_deal_name_from_instructions(self, custom_instructions):
        """Extract deal name from custom instructions using DEAL_ID"""
        if not custom_instructions or 'DEAL_ID:' not in custom_instructions:
            return None
        
        try:
            import re
            # Extract DEAL_ID from custom instructions
            deal_id_match = re.search(r'DEAL_ID:(\d+)', custom_instructions)
            if deal_id_match:
                deal_id = int(deal_id_match.group(1))
                # Query the database to get the actual deal name
                deal = self.session.query(FastFoodDeal).filter_by(id=deal_id).first()
                if deal:
                    return deal.name
        except Exception as e:
            logger.error(f"Error extracting deal name: {e}")
        
        return None
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        
        # Header
        header = QLabel("🍳 Kitchen Display System")
        header.setStyleSheet("font-size: 24px; font-weight: bold; color: #2C3E50; margin: 10px;")
        layout.addWidget(header)
        
        # Orders Table
        self.orders_table = QTableWidget()
        self.orders_table.setColumnCount(7)
        self.orders_table.setHorizontalHeaderLabels([
            "Order #", "Time", "Customer", "Items", "Status", "Special Instructions", "Actions"
        ])
        
        # Set table properties
        header = self.orders_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # Order #
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Time
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # Customer
        header.setSectionResizeMode(3, QHeaderView.Stretch)  # Items
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Status
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)  # Special Instructions
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)  # Actions
        
        layout.addWidget(self.orders_table)
        
        # Control Buttons
        button_layout = QHBoxLayout()
        
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self.refresh_orders)
        button_layout.addWidget(refresh_btn)
        
        button_layout.addStretch()
        
        close_btn = QPushButton("❌ Close")
        close_btn.clicked.connect(self.close)
        button_layout.addWidget(close_btn)
        
        layout.addLayout(button_layout)
        self.setLayout(layout)
        
        # Load initial data
        self.refresh_orders()
        
    def refresh_orders(self):
        """Refresh the orders table"""
        if not self.session:
            return
            
        try:
            # IMPORTANT: end any long-running read transaction so we can see new orders committed by other apps
            # (e.g., Waiter App). Without this, MySQL may keep returning a snapshot until POS restarts.
            try:
                self.session.rollback()
            except Exception:
                pass
            try:
                self.session.expire_all()
            except Exception:
                pass

            # Get active orders from database
            orders = self.session.query(FastFoodOrder).filter(
                FastFoodOrder.order_status.in_(['pending', 'preparing'])
            ).order_by(FastFoodOrder.created_at.desc()).all()
            
            self.orders_table.setRowCount(len(orders))
            
            for row, order in enumerate(orders):
                # Order Number
                self.orders_table.setItem(row, 0, QTableWidgetItem(f"#{order.order_number}"))
                
                # Time
                time_str = order.created_at.strftime("%H:%M")
                self.orders_table.setItem(row, 1, QTableWidgetItem(time_str))
                
                # Customer
                customer_text = get_order_customer_display(order, include_phone=True)
                self.orders_table.setItem(row, 2, QTableWidgetItem(customer_text))
                
                # Items
                items_list = []
                for item in order.order_items:
                    if item.fast_food_menu_item:
                        item_name = item.fast_food_menu_item.name
                    else:
                        # Deal item - get actual deal name
                        deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                        item_name = deal_name if deal_name else 'Unknown Deal'
                    items_list.append(f"{item.quantity}x {item_name} ({item.size})")
                
                items_text = ", ".join(items_list)
                self.orders_table.setItem(row, 3, QTableWidgetItem(items_text))
                
                # Status
                status_item = QTableWidgetItem(order.order_status)
                if order.order_status == 'pending':
                    status_item.setBackground(QColor(255, 200, 200))
                elif order.order_status == 'preparing':
                    status_item.setBackground(QColor(255, 255, 200))
                self.orders_table.setItem(row, 4, status_item)
                
                # Special Instructions
                special_instructions = []
                for item in order.order_items:
                    if item.custom_instructions:
                        if item.fast_food_menu_item:
                            item_name = item.fast_food_menu_item.name
                        else:
                            # Deal item - get actual deal name
                            deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                            item_name = deal_name if deal_name else 'Unknown Deal'
                        special_instructions.append(f"{item_name}: {item.custom_instructions}")
                
                instructions_text = "; ".join(special_instructions) if special_instructions else "None"
                self.orders_table.setItem(row, 5, QTableWidgetItem(instructions_text))
                
                # Actions
                actions_widget = QWidget()
                actions_layout = QHBoxLayout()
                
                if order.order_status == 'pending':
                    start_btn = QPushButton("🚀 Start")
                    start_btn.clicked.connect(lambda checked, o=order: self.update_order_status(o, 'preparing'))
                    start_btn.setStyleSheet("background-color: #F39C12; color: white; font-weight: bold;")
                    actions_layout.addWidget(start_btn)

                    cancel_btn = QPushButton("❌ Cancel")
                    cancel_btn.clicked.connect(lambda checked, o=order: self.cancel_order(o))
                    cancel_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold;")
                    actions_layout.addWidget(cancel_btn)
                
                if order.order_status == 'preparing':
                    complete_btn = QPushButton("✅ Complete")
                    complete_btn.clicked.connect(lambda checked, o=order: self.update_order_status(o, 'ready'))
                    complete_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold;")
                    actions_layout.addWidget(complete_btn)
                
                if order.order_status == 'ready' and order.payment_status == 'pending':
                    payment_btn = QPushButton("💳 Mark Paid")
                    payment_btn.clicked.connect(lambda checked, o=order: self.mark_order_paid(o))
                    payment_btn.setStyleSheet("background-color: #9B59B6; color: white; font-weight: bold;")
                    actions_layout.addWidget(payment_btn)
                
                if order.payment_status == 'paid':
                    receipt_btn = QPushButton("🧾 Print Receipt")
                    receipt_btn.clicked.connect(lambda checked, o=order: self.print_payment_receipt(o))
                    receipt_btn.setStyleSheet("background-color: #3498DB; color: white; font-weight: bold;")
                    actions_layout.addWidget(receipt_btn)
                
                actions_layout.setContentsMargins(0, 0, 0, 0)
                actions_widget.setLayout(actions_layout)
                self.orders_table.setCellWidget(row, 6, actions_widget)
                
        except Exception as e:
            logger.error(f"Error refreshing orders: {e}")
            
    def update_order_status(self, order, new_status):
        """Update order status"""
        try:
            order.order_status = new_status
            if new_status == 'ready':
                order.preparation_end_time = datetime.now()
            elif new_status == 'preparing':
                order.preparation_start_time = datetime.now()
            
            self.session.commit()
            self.refresh_orders()
            
            QMessageBox.information(self, "Success", f"Order #{order.order_number} status updated to {new_status}")
            
        except Exception as e:
            logger.error(f"Error updating order status: {e}")
            QMessageBox.critical(self, "Error", f"Failed to update order status: {e}")

    def _restore_ingredient_stock(self, requirements_total: dict):
        """Restore Ingredient.current_stock by requirements_total (ingredient_id -> qty)."""
        if not requirements_total:
            return
        for ing_id, qty in requirements_total.items():
            ing = self.session.query(Ingredient).filter_by(id=ing_id).first()
            if not ing:
                continue
            ing.current_stock = float(getattr(ing, 'current_stock', 0.0) or 0.0) + float(qty or 0.0)
            self.session.add(ing)

    def cancel_order(self, order):
        """
        Cancel order rules:
        - If cancelled BEFORE preparation starts: restore stock, set cost=0, paid=0
        - If cancelled AFTER ready: keep cost (loss), paid=0
        """
        try:
            if not order:
                return

            # Only allow kitchen to cancel pending orders (before preparation)
            if getattr(order, 'order_status', None) != 'pending' or getattr(order, 'preparation_start_time', None):
                QMessageBox.warning(self, "Not Allowed", "Only pending (not started) orders can be cancelled from Kitchen Display.")
                return

            reply = QMessageBox.question(
                self,
                "Confirm Cancellation",
                f"Cancel Order #{order.order_number} before preparation?\n\nThis will restore stock and set cost/paid to 0.",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return

            # Prefer using parent view's cost helpers (KitchenDisplayDialog doesn't own the recipe logic)
            helper = None
            try:
                p = self.parent()
                if p and hasattr(p, '_compute_order_costs'):
                    helper = p
            except Exception:
                helper = None
            if helper is None:
                raise AttributeError("Missing cost helper (_compute_order_costs) on parent view.")

            requirements_total = helper._compute_order_costs(order)

            if getattr(order, 'inventory_applied', False):
                self._restore_ingredient_stock(requirements_total)
                order.inventory_applied = False

            # Zero out costs (no loss) and amounts
            for oi in list(getattr(order, 'order_items', []) or []):
                oi.cost_per_unit = 0.0
                oi.total_cost = 0.0
                self.session.add(oi)
            order.total_cost = 0.0
            order.profit_amount = 0.0

            order.subtotal = 0.0
            order.tax_amount = 0.0
            order.discount_amount = 0.0
            order.delivery_fee = 0.0
            order.additional_charges = 0.0
            order.total_amount = 0.0
            order.payment_status = 'cancelled'
            order.order_status = 'cancelled'

            # Update linked Sale(s) so reports don't count revenue/cost for this cancelled order
            sales = (
                self.session.query(Sale)
                .filter(Sale.fast_food_order_number == getattr(order, 'order_number', None))
                .all()
            )
            for sale in sales:
                sale.total_amount = 0.0
                sale.received_amount = 0.0
                sale.change = 0.0
                sale.discount = 0.0
                sale.delivery_fee = 0.0
                sale.additional_charges = 0.0
                sale.tax_amount = 0.0
                sale.cost_amount = 0.0
                self.session.add(sale)

            self.session.commit()
            self.refresh_orders()
            QMessageBox.information(self, "Cancelled", f"Order #{order.order_number} cancelled (no cost, no payment).")

        except Exception as e:
            logger.error(f"Error cancelling order: {e}")
            QMessageBox.critical(self, "Error", f"Failed to cancel order: {e}")
            try:
                self.session.rollback()
            except Exception:
                pass


class FastFoodOrderView(QWidget):
    """Fast Food Order View - Complete order system with receipt printing and kitchen display"""
    
    data_changed = pyqtSignal()
    
    def __init__(self, session, main_window):
        super().__init__()
        self.session = session
        self.main_window = main_window
        self.current_order_items = []  # List to store current order items
        self.order_number = 1
        # Edit/reopen state (used when processing orders created from waiter app)
        self._editing_fast_food_order_id = None
        self.menu_loader_thread = None  # Track the current loading thread
        # Create a timer for debouncing search input
        self.search_timer = QTimer()
        self.search_timer.setSingleShot(True)
        self.search_timer.timeout.connect(self._perform_search)
        # Pagination state
        self.current_page = 1
        self.items_per_page = 50
        self.total_items = 0
        self.current_search_text = ""
        self.current_category_id = None
        # Image display setting - set to False to hide images completely
        # When False: no image section, no image path checking, no image display
        self.show_images = True  # Change to False to hide all images
        # Table management state
        self._tables_cache = []  # Cache of RestaurantTable objects
        self._waiter_notification_count = 0  # Pending waiter calls
        self._last_waiter_pending_count = 0  # for badge
        self._last_waiter_pending_max_id = 0  # for accurate "new order received" sound trigger
        self._last_voice_notify_ts = 0.0  # throttle voice notifications
        self.init_ui()
        # Start real-time polling timer for table statuses & waiter notifications (every 10s)
        self._table_poll_timer = QTimer(self)
        self._table_poll_timer.timeout.connect(self._poll_table_and_waiter_status)
        self._table_poll_timer.start(3_000)  # 3 seconds (near-instant waiter pending orders)
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        
        # Header with Kitchen Display Button
        header_layout = QHBoxLayout()
        
        header = QLabel("🍔 Fast Food Order System")
        header.setStyleSheet("font-size: 20px; font-weight: bold; color: #2C3E50; margin: 4px;")
        header_layout.addWidget(header)
        
        header_layout.addStretch()
        
        hdr_btn = "color:white;font-weight:bold;padding:6px 10px;border-radius:5px;font-size:11px;"

        # Refresh Button
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.setShortcut(QKeySequence("F5"))
        refresh_btn.setToolTip("Refresh menu (F5)")
        refresh_btn.clicked.connect(self.refresh_menu)
        refresh_btn.setStyleSheet(f"background-color:#3498DB;{hdr_btn}")
        header_layout.addWidget(refresh_btn)
        
        # Order Status Check Button
        status_check_btn = QPushButton("🔍 Check Order Status")
        status_check_btn.setShortcut(QKeySequence("F9"))
        status_check_btn.setToolTip("Check order status (F9)")
        status_check_btn.clicked.connect(self.check_order_status)
        status_check_btn.setStyleSheet(f"background-color:#3498DB;{hdr_btn}")
        header_layout.addWidget(status_check_btn)
        
        # Order History Button
        history_btn = QPushButton("📋 Order History")
        history_btn.setShortcut(QKeySequence("F4"))
        history_btn.setToolTip("Order history (F4)")
        history_btn.clicked.connect(self.show_order_history)
        history_btn.setStyleSheet(f"background-color:#9B59B6;{hdr_btn}")
        header_layout.addWidget(history_btn)

        # Reopen/Edit Button (loads an existing fast food order into the right panel)
        reopen_btn = QPushButton("✏️ Reopen / Edit")
        reopen_btn.setShortcut(QKeySequence("F10"))
        reopen_btn.setToolTip("Reopen order for editing (F10)")
        reopen_btn.clicked.connect(self.reopen_order_dialog)
        reopen_btn.setStyleSheet(f"background-color:#34495E;{hdr_btn}")
        header_layout.addWidget(reopen_btn)
        
        # Manage Deals Button
        manage_deals_btn = QPushButton("🎯 Manage Deals")
        manage_deals_btn.setShortcut(QKeySequence("F6"))
        manage_deals_btn.setToolTip("Manage deals (F6)")
        manage_deals_btn.clicked.connect(self.show_deal_management)
        manage_deals_btn.setStyleSheet(f"background-color:#E67E22;{hdr_btn}")
        header_layout.addWidget(manage_deals_btn)

        # Table Management Button
        table_mgmt_btn = QPushButton("🪑 Manage Tables")
        table_mgmt_btn.setShortcut(QKeySequence("F7"))
        table_mgmt_btn.setToolTip("Manage tables (F7)")
        table_mgmt_btn.clicked.connect(self.show_table_management)
        table_mgmt_btn.setStyleSheet(f"background-color:#1ABC9C;{hdr_btn}")
        header_layout.addWidget(table_mgmt_btn)

        # Waiter Notification Button (shows pending call count)
        self.waiter_notif_btn = QPushButton("🔔 Waiter Calls (0)")
        self.waiter_notif_btn.setShortcut(QKeySequence("F12"))
        self.waiter_notif_btn.setToolTip("Waiter notifications (F12)")
        self.waiter_notif_btn.clicked.connect(self.show_waiter_notifications)
        self.waiter_notif_btn.setStyleSheet(f"background-color:#F39C12;{hdr_btn}")
        header_layout.addWidget(self.waiter_notif_btn)
        
        # Toggle Images Button
        self.toggle_images_btn = QPushButton("🖼️ Show Images")
        self.toggle_images_btn.setShortcut(QKeySequence("F11"))
        self.toggle_images_btn.setToolTip("Toggle images (F11)")
        self.toggle_images_btn.setCheckable(True)
        self.toggle_images_btn.setChecked(self.show_images)
        self.toggle_images_btn.clicked.connect(self.toggle_images_display)
        self.toggle_images_btn.setStyleSheet(f"""
            QPushButton {{ background-color:#16A085;{hdr_btn} }}
            QPushButton:hover {{ background-color:#138D75; }}
            QPushButton:checked {{ background-color:#E74C3C; }}
            QPushButton:checked:hover {{ background-color:#C0392B; }}
        """)
        self.update_toggle_images_button_text()
        header_layout.addWidget(self.toggle_images_btn)
        
        layout.addLayout(header_layout)
        
        # Main splitter – give menu items the lion's share of space
        main_splitter = QSplitter(Qt.Horizontal)
        
        # Left side: Menu and Order (gets ~70 %)
        left_widget = self.create_left_panel()
        main_splitter.addWidget(left_widget)
        
        # Right side: Order Summary and Checkout (compact ~30 %)
        right_widget = self.create_right_panel()
        right_widget.setMinimumWidth(320)
        right_widget.setMaximumWidth(480)
        main_splitter.addWidget(right_widget)
        
        # Set splitter proportions – left much wider
        main_splitter.setStretchFactor(0, 7)   # left stretches 7
        main_splitter.setStretchFactor(1, 3)   # right stretches 3
        main_splitter.setSizes([900, 380])
        
        layout.addWidget(main_splitter)
        self.setLayout(layout)
        self.setup_shortcuts()
        self.destroyed.connect(self._cleanup_shortcuts)

    def _cleanup_shortcuts(self):
        """Remove shortcuts when this tab is closed (avoids duplicates on main window)."""
        for s in getattr(self, '_shortcuts', []):
            try:
                s.deleteLater()
            except Exception:
                pass
        self._shortcuts = []

    def _shortcut_active(self):
        """True if this view is the current tab - shortcuts should run."""
        if not self.main_window or not hasattr(self.main_window, 'tab_widget'):
            return True
        return self.main_window.tab_widget.currentWidget() is self

    def setup_shortcuts(self):
        """Register keyboard shortcuts on main window so they work directly when this tab is active
        (F2 = Process Order, etc.) - no need to select or focus anything first.
        """
        parent = self.main_window if self.main_window else self
        action_shortcuts = [
            (QKeySequence("F2"), self.process_order, "Process Order"),
            (QKeySequence("F3"), self.clear_order, "Clear Order"),
            (QKeySequence("F4"), self.show_order_history, "Order History"),
            (QKeySequence("F5"), self.refresh_menu, "Refresh Menu"),
            (QKeySequence("F6"), self.show_deal_management, "Manage Deals"),
            (QKeySequence("F7"), self.show_table_management, "Manage Tables"),
            (QKeySequence("F8"), self.open_kitchen_display, "Kitchen Display"),
            (QKeySequence("F9"), self.check_order_status, "Check Order Status"),
            (QKeySequence("F10"), self.reopen_order_dialog, "Reopen / Edit Order"),
            (QKeySequence("F11"), self.toggle_images_display, "Toggle Images"),
            (QKeySequence("F12"), self.show_waiter_notifications, "Waiter Calls"),
            (QKeySequence("Ctrl+Return"), self.process_order, "Process Order (alternate)"),
            (QKeySequence("Ctrl+Shift+F"), self._focus_menu_search, "Focus menu search"),
            (QKeySequence("Ctrl+Shift+C"), self._focus_customer_input, "Focus customer name"),
            (QKeySequence("Alt+1"), lambda: self._switch_left_tab(0), "Switch to Menu tab"),
            (QKeySequence("Alt+2"), lambda: self._switch_left_tab(1), "Switch to Deals tab"),
            (QKeySequence("Alt+3"), lambda: self._switch_left_tab(2), "Switch to Custom Order tab"),
            (QKeySequence("Ctrl+Alt+D"), self.apply_percentage_discount, "Apply discount"),
            (QKeySequence("Ctrl+Alt+A"), self.apply_additional_charges, "Apply additional charges"),
        ]
        self._shortcuts = []
        for key, handler, _ in action_shortcuts:
            shortcut = QShortcut(key, parent)
            shortcut.activated.connect(lambda h=handler: h() if self._shortcut_active() else None)
            shortcut.setContext(Qt.WindowShortcut)
            shortcut.setAutoRepeat(False)
            self._shortcuts.append(shortcut)
        # Delete: only when order table has focus (avoids stealing Delete from text inputs)
        del_shortcut = QShortcut(QKeySequence("Delete"), self.order_table)
        del_shortcut.activated.connect(self._remove_selected_order_item)
        del_shortcut.setContext(Qt.WidgetShortcut)
        del_shortcut.setAutoRepeat(False)
        self._shortcuts.append(del_shortcut)

    def _focus_menu_search(self):
        """Focus the menu search input for quick item search."""
        if hasattr(self, "menu_search") and self.menu_search:
            self.menu_search.setFocus()
            self.menu_search.selectAll()

    def _focus_customer_input(self):
        """Focus the customer name input field."""
        if hasattr(self, "customer_input") and self.customer_input:
            self.customer_input.setFocus()
            self.customer_input.selectAll()

    def _remove_selected_order_item(self):
        """Remove the currently selected row from the order."""
        if not hasattr(self, "order_table") or self.order_table is None:
            return
        row = self.order_table.currentRow()
        if row >= 0 and row < len(self.current_order_items):
            self.remove_item_from_order(row)

    def _switch_left_tab(self, index: int):
        """Switch the left panel tab (0=Menu, 1=Deals, 2=Custom)."""
        if hasattr(self, "left_tab_widget") and self.left_tab_widget and 0 <= index < self.left_tab_widget.count():
            self.left_tab_widget.setCurrentIndex(index)

    def load_salespersons(self):
        """Load POS users with salesperson role for waiter selection."""
        try:
            users = (
                self.session.query(User)
                .filter(User.role == UserRoleEnum.salesperson)
                .order_by(User.first_name.asc(), User.username.asc())
                .all()
            )
            suggestions = []
            for u in users:
                fn = (getattr(u, "first_name", "") or "").strip()
                ln = (getattr(u, "last_name", "") or "").strip()
                name = (f"{fn} {ln}".strip()) or (getattr(u, "username", "") or "").strip()
                username = (getattr(u, "username", "") or "").strip()
                if username and name:
                    suggestions.append(f"{name} ({username})")
                elif username:
                    suggestions.append(username)
            return sorted(set([s for s in suggestions if s]), key=lambda s: s.lower())
        except Exception as e:
            logger.error(f"Error loading salespersons: {e}")
            return []

    def setup_waiter_search(self):
        """Autocomplete/search for waiters (salespersons) in fast food view."""
        try:
            if not hasattr(self, "waiter_input") or self.waiter_input is None:
                return
            suggestions = self.load_salespersons()
            if not suggestions:
                return
            completer = QCompleter(suggestions)
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            completer.setFilterMode(Qt.MatchContains)
            completer.setCompletionMode(QCompleter.PopupCompletion)
            self.waiter_input.setCompleter(completer)
        except Exception as e:
            logger.error(f"Error setting up waiter search: {e}")

    def reopen_order_dialog(self):
        """Prompt for an order number and load it for editing."""
        try:
            order_number, ok = QInputDialog.getText(self, "Reopen / Edit Order", "Enter Order Number (e.g. 240214-001 or 001):")
            if not ok:
                return
            order_number = (order_number or "").strip()
            if not order_number:
                return
            self.load_existing_fast_food_order(order_number)
        except Exception as e:
            logger.error(f"Error reopening order: {e}")
            QMessageBox.critical(self, "Error", f"Failed to reopen order: {e}")

    def load_existing_fast_food_order(self, order_number: str):
        """
        Load an existing FastFoodOrder into the right panel so it can be edited and processed further.
        Only allows editing for unpaid orders (and not cancelled/completed).
        """
        try:
            order = (
                self.session.query(FastFoodOrder)
                .options(selectinload(FastFoodOrder.order_items).selectinload(FastFoodOrderItem.fast_food_menu_item),
                         joinedload(FastFoodOrder.customer),
                         joinedload(FastFoodOrder.table))
                .filter(FastFoodOrder.order_number == order_number)
                .first()
            )
            if not order:
                QMessageBox.warning(self, "Not Found", f"Order #{order_number} not found.")
                return

            if getattr(order, "payment_status", None) == "paid":
                QMessageBox.warning(self, "Not Allowed", "Paid orders cannot be edited.")
                return

            if getattr(order, "order_status", None) in ("cancelled", "completed", "delivered"):
                QMessageBox.warning(self, "Not Allowed", f"Order status '{order.order_status}' cannot be edited.")
                return

            # Clear current working state
            self.current_order_items.clear()

            # Populate header fields
            try:
                if getattr(order, "customer", None) and getattr(order.customer, "name", None):
                    self.customer_input.setText(order.customer.name)
                else:
                    self.customer_input.setText((getattr(order, "customer_name", "") or "").strip())
            except Exception:
                self.customer_input.clear()

            # Phone/address: prefer linked customer; else fall back to typed order fields
            try:
                phone = ""
                addr = ""
                if getattr(order, "customer", None):
                    phone = (getattr(order.customer, "phone", "") or "").strip()
                    addr = (getattr(order.customer, "address", "") or "").strip()
                if not phone:
                    phone = (getattr(order, "customer_phone", "") or "").strip()
                if not addr:
                    addr = (getattr(order, "customer_address", "") or "").strip()
                if hasattr(self, "customer_phone_input"):
                    self.customer_phone_input.setText(phone)
                if hasattr(self, "customer_address_input"):
                    self.customer_address_input.setText(addr)
                if hasattr(self, "save_customer_checkbox"):
                    self.save_customer_checkbox.setChecked(False)
            except Exception:
                pass

            try:
                self.waiter_input.setText((getattr(order, "waiter_name", "") or "").strip())
            except Exception:
                pass
            try:
                if hasattr(self, "delivery_boy_phone_input"):
                    self.delivery_boy_phone_input.setText((getattr(order, "delivery_boy_phone", "") or "").strip())
            except Exception:
                pass

            # Order type
            ot = getattr(order, "order_type", None)
            if ot == "delivery":
                self.order_type_combo.setCurrentIndex(1)
            elif ot == "dine_in":
                self.order_type_combo.setCurrentIndex(0)
            else:
                # Take away is stored inconsistently in DB ("Take away")
                idx = self.order_type_combo.findData(ot)
                if idx >= 0:
                    self.order_type_combo.setCurrentIndex(idx)

            # Table selection
            table_id = getattr(order, "table_id", None)
            if table_id:
                idx = self.table_combo.findData(table_id)
                if idx >= 0:
                    self.table_combo.setCurrentIndex(idx)

            # Payment method
            pm = getattr(order, "payment_method", None)
            if pm:
                idx = self.payment_method_combo.findData(pm)
                if idx >= 0:
                    self.payment_method_combo.setCurrentIndex(idx)

            # Charges/discount/tax
            try:
                self.discount_percentage_input.setValue(float(getattr(order, "discount_percentage", 0.0) or 0.0))
            except Exception:
                pass
            try:
                self.fixed_discount_input.setValue(0.0)
            except Exception:
                pass
            try:
                self.additional_charges_input.setValue(float(getattr(order, "additional_charges", 0.0) or 0.0))
            except Exception:
                pass
            try:
                self.delivery_fee_input.setValue(float(getattr(order, "delivery_fee", 0.0) or 0.0))
            except Exception:
                pass
            try:
                self.tax_checkbox.setChecked(float(getattr(order, "tax_amount", 0.0) or 0.0) > 0)
            except Exception:
                pass

            # Populate items
            class _NameOnly:
                def __init__(self, name: str):
                    self.name = name

            for oi in list(getattr(order, "order_items", []) or []):
                if getattr(oi, "fast_food_menu_item_id", None):
                    mi = getattr(oi, "fast_food_menu_item", None)
                    if not mi:
                        mi = self.session.query(FastFoodMenuItem).filter_by(id=oi.fast_food_menu_item_id).first()
                    if not mi:
                        continue
                    self.current_order_items.append({
                        "menu_item": mi,
                        "menu_item_id": oi.fast_food_menu_item_id,
                        "size": getattr(oi, "size", "") or "Regular",
                        "quantity": int(getattr(oi, "quantity", 1) or 1),
                        "unit_price": float(getattr(oi, "unit_price", 0.0) or 0.0),
                        "total_price": float(getattr(oi, "total_price", 0.0) or 0.0),
                        "custom_instructions": (getattr(oi, "custom_instructions", "") or "").strip(),
                        "is_deal": False,
                        "not_discounted": getattr(mi, "not_discounted", False),
                    })
                else:
                    deal_name = self.get_deal_name_from_instructions(getattr(oi, "custom_instructions", "") or "") or "Deal Package"
                    self.current_order_items.append({
                        "menu_item": _NameOnly(deal_name),
                        "menu_item_id": None,
                        "size": getattr(oi, "size", "") or "Deal Package",
                        "quantity": int(getattr(oi, "quantity", 1) or 1),
                        "unit_price": float(getattr(oi, "unit_price", 0.0) or 0.0),
                        "total_price": float(getattr(oi, "total_price", 0.0) or 0.0),
                        "custom_instructions": (getattr(oi, "custom_instructions", "") or "").strip(),
                        "is_deal": True,
                        "not_discounted": False,
                        "deal_id": self._extract_deal_id(getattr(oi, "custom_instructions", "") or ""),
                        "original_price": None,
                    })

            self._editing_fast_food_order_id = order.id

            self.update_order_table()
            self.update_order_summary()
            QMessageBox.information(self, "Loaded", f"Order #{order.order_number} loaded for editing. Click 'Process Order' to update and continue processing.")
        except Exception as e:
            logger.error(f"Error loading existing order: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load order: {e}")
            self.session.rollback()

    def create_left_panel(self):
        """Create the left panel with menu and order building"""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Tab widget for different sections
        self.left_tab_widget = QTabWidget()
        self.left_tab_widget.setStyleSheet("""
            QTabBar::tab { padding: 6px 14px; font-weight: bold; font-size: 12px; }
            QTabBar::tab:selected { background: #3498DB; color: white; border-radius: 4px 4px 0 0; }
        """)
        
        # Tab 1: Fast Food Menu
        self.menu_tab = self.create_menu_tab()
        self.left_tab_widget.addTab(self.menu_tab, "🍔 Fast Food Menu")
        
        # Tab 2: Deals & Combos
        self.deals_tab = self.create_deals_tab()
        self.left_tab_widget.addTab(self.deals_tab, "🎯 Deals _Combos")
        
        # Tab 3: Custom Order
        self.custom_tab = self.create_custom_tab()
        self.left_tab_widget.addTab(self.custom_tab, "⚙️ Custom Order")
        
        layout.addWidget(self.left_tab_widget)
        widget.setLayout(layout)
        return widget
        
    def create_right_panel(self):
        """Create the right panel – compact order summary + checkout"""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setSpacing(4)
        layout.setContentsMargins(4, 4, 4, 4)

        # ── Order header row: Customer | Order-type | Payment  ──────────
        top_form = QFrame()
        top_form.setStyleSheet("""
            QFrame { background: #F8F9FA; border: 1px solid #E1E8ED; border-radius: 6px; }
        """)
        tf = QGridLayout(top_form)
        tf.setSpacing(4)
        tf.setContentsMargins(6, 6, 6, 6)

        # Customer fields (inline, waiter-app style)
        self.customer_input = QLineEdit()
        self.customer_input.setPlaceholderText("Customer name…")
        self.customer_input.setClearButtonEnabled(True)
        self.customer_input.setStyleSheet("padding: 4px 6px; border: 1px solid #CCD1D9; border-radius: 4px; font-size: 12px;")
        self._customers_cache = []
        self._customer_suggestion_to_id = {}
        self.load_customers()
        self.setup_customer_search()

        self.customer_phone_input = QLineEdit()
        self.customer_phone_input.setPlaceholderText("Phone…")
        self.customer_phone_input.setClearButtonEnabled(True)
        self.customer_phone_input.setStyleSheet("padding: 4px 6px; border: 1px solid #CCD1D9; border-radius: 4px; font-size: 12px;")

        self.customer_address_input = QLineEdit()
        self.customer_address_input.setPlaceholderText("Address…")
        self.customer_address_input.setClearButtonEnabled(True)
        self.customer_address_input.setStyleSheet("padding: 4px 6px; border: 1px solid #CCD1D9; border-radius: 4px; font-size: 12px;")

        self.save_customer_checkbox = QCheckBox("Save Customer")
        self.save_customer_checkbox.setToolTip("If checked, customer name/phone/address will be saved/updated in Customer list.")

        cust_box = QVBoxLayout()
        cust_box.setSpacing(3)
        cust_box.addWidget(self.customer_input)
        cust_box.addWidget(self.customer_phone_input)
        cust_box.addWidget(self.customer_address_input)
        cust_box.addWidget(self.save_customer_checkbox)

        tf.addWidget(QLabel("Customer:"), 0, 0)
        tf.addLayout(cust_box, 0, 1)

        # Auto-fill phone/address when an existing customer is selected via suggestions
        try:
            self.customer_input.editingFinished.connect(self.autofill_customer_fields_from_selection)
            # IMPORTANT: prevent previous customer's phone/address leaking into the next order
            self.customer_input.textEdited.connect(self.on_customer_name_edited)
        except Exception:
            pass

        # Order Type
        self.order_type_combo = QComboBox()
        self.order_type_combo.addItem("🍽️ Dine In", "dine_in")
        self.order_type_combo.addItem("🚚 Delivery", "delivery")
        self.order_type_combo.addItem("Take away", "Take away")
        self.order_type_combo.setCurrentText("🍽️ Dine In")
        self.order_type_combo.currentTextChanged.connect(self.on_order_type_changed)
        tf.addWidget(QLabel("Type:"), 1, 0)
        tf.addWidget(self.order_type_combo, 1, 1)

        # Table selection (visible for dine-in orders)
        self.table_label = QLabel("Table:")
        self.table_combo = QComboBox()
        self.table_combo.setStyleSheet("padding: 3px 6px; border: 1px solid #CCD1D9; border-radius: 4px; font-size: 12px;")
        self.table_combo.addItem("-- No Table --", None)
        self.load_tables()
        tf.addWidget(self.table_label, 2, 0)
        tf.addWidget(self.table_combo, 2, 1)

        # Waiter / Delivery boy name (waiter for dine-in, delivery boy for delivery)
        self.waiter_label = QLabel("Waiter:")
        self.waiter_input = QLineEdit()
        self.waiter_input.setPlaceholderText("Waiter name…")
        self.waiter_input.setClearButtonEnabled(True)
        self.waiter_input.setStyleSheet("padding: 4px 6px; border: 1px solid #CCD1D9; border-radius: 4px; font-size: 12px;")
        tf.addWidget(self.waiter_label, 3, 0)
        tf.addWidget(self.waiter_input, 3, 1)
        self.setup_waiter_search()

        # Delivery boy phone (only for delivery orders)
        self.delivery_boy_phone_label = QLabel("Delivery boy phone:")
        self.delivery_boy_phone_input = QLineEdit()
        self.delivery_boy_phone_input.setPlaceholderText("Delivery boy phone…")
        self.delivery_boy_phone_input.setClearButtonEnabled(True)
        self.delivery_boy_phone_input.setStyleSheet("padding: 4px 6px; border: 1px solid #CCD1D9; border-radius: 4px; font-size: 12px;")
        self.delivery_boy_phone_label.setVisible(False)
        self.delivery_boy_phone_input.setVisible(False)
        tf.addWidget(self.delivery_boy_phone_label, 4, 0)
        tf.addWidget(self.delivery_boy_phone_input, 4, 1)

        # Delivery Fee (hidden until delivery selected)
        self.delivery_fee_label = QLabel("Del. Fee:")
        self.delivery_fee_label.setVisible(False)
        self.delivery_fee_input = QDoubleSpinBox()
        self.delivery_fee_input.setMaximum(10000.0)
        self.delivery_fee_input.setSuffix(" Rs.")
        self.delivery_fee_input.setValue(0.0)
        self.delivery_fee_input.setVisible(False)
        self.delivery_fee_input.valueChanged.connect(self.update_order_summary)
        tf.addWidget(self.delivery_fee_label, 5, 0)
        tf.addWidget(self.delivery_fee_input, 5, 1)

        # Payment
        self.payment_method_combo = QComboBox()
        self.payment_method_combo.addItem("💵 Cash", "cash")
        self.payment_method_combo.addItem("💳 Credit", "credit")
        self.payment_method_combo.setCurrentText("💵 Cash")
        tf.addWidget(QLabel("Payment:"), 6, 0)
        tf.addWidget(self.payment_method_combo, 6, 1)

        layout.addWidget(top_form)

        # ── Order Items Table (takes all available vertical space) ──────
        self.order_table = QTableWidget()
        self.order_table.setColumnCount(4)
        self.order_table.setHorizontalHeaderLabels(["Item", "Qty", "Price", ""])
        header = self.order_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.order_table.setStyleSheet("""
            QTableWidget { background:white; border:1px solid #E1E8ED; border-radius:4px; gridline-color:#ECF0F1; }
            QTableWidget::item { padding:2px; }
            QHeaderView::section { background:#2C3E50; color:white; padding:5px; border:none; font-weight:bold; font-size:11px; }
        """)
        vh = self.order_table.verticalHeader()
        vh.setDefaultSectionSize(24)
        vh.setVisible(False)
        layout.addWidget(self.order_table, 1)  # stretch=1 → fills available space

        # ── Financial summary (compact) ─────────────────────────────────
        fin = QFrame()
        fin.setStyleSheet("QFrame{background:#F8F9FA;border:1px solid #E1E8ED;border-radius:5px;}")
        fl = QGridLayout(fin)
        fl.setSpacing(2)
        fl.setContentsMargins(6, 4, 6, 4)

        lbl_style = "font-size:11px;font-weight:bold;color:#2C3E50;"
        val_style = "font-size:11px;font-weight:bold;color:#2C3E50;"

        fl.addWidget(QLabel("Subtotal:", styleSheet=lbl_style), 0, 0)
        self.subtotal_label = QLabel("Rs. 0.00")
        self.subtotal_label.setStyleSheet(val_style)
        fl.addWidget(self.subtotal_label, 0, 1)

        fl.addWidget(QLabel("Tax:", styleSheet=lbl_style), 0, 2)
        self.tax_label = QLabel("Rs. 0.00")
        self.tax_label.setStyleSheet(val_style)
        fl.addWidget(self.tax_label, 0, 3)

        # Discount row
        disc_row = QHBoxLayout()
        disc_row.setSpacing(3)
        disc_row.addWidget(QLabel("Disc:", styleSheet="font-size:10px;font-weight:bold;"))
        self.discount_percentage_input = QDoubleSpinBox()
        self.discount_percentage_input.setMaximum(100.0)
        self.discount_percentage_input.setSuffix("%")
        self.discount_percentage_input.setFixedWidth(62)
        self.discount_percentage_input.setFixedHeight(22)
        self.discount_percentage_input.valueChanged.connect(self.update_order_summary)
        disc_row.addWidget(self.discount_percentage_input)

        self.fixed_discount_input = QDoubleSpinBox()
        self.fixed_discount_input.setMaximum(99999.99)
        self.fixed_discount_input.setPrefix("Rs.")
        self.fixed_discount_input.setDecimals(2)
        self.fixed_discount_input.setFixedWidth(72)
        self.fixed_discount_input.setFixedHeight(22)
        self.fixed_discount_input.valueChanged.connect(self.update_order_summary)
        disc_row.addWidget(self.fixed_discount_input)

        apply_disc_btn = QPushButton("OK")
        apply_disc_btn.setFixedSize(30, 22)
        apply_disc_btn.setShortcut(QKeySequence("Ctrl+Alt+D"))
        apply_disc_btn.setToolTip("Apply discount (Ctrl+Alt+D)")
        apply_disc_btn.clicked.connect(self.apply_percentage_discount)
        apply_disc_btn.setStyleSheet("background:#9B59B6;color:white;font-weight:bold;border-radius:3px;font-size:10px;")
        disc_row.addWidget(apply_disc_btn)

        fl.addLayout(disc_row, 1, 0, 1, 4)

        # Extra charges row
        chg_row = QHBoxLayout()
        chg_row.setSpacing(3)
        chg_row.addWidget(QLabel("Extra:", styleSheet="font-size:10px;font-weight:bold;"))
        self.additional_charges_input = QDoubleSpinBox()
        self.additional_charges_input.setMaximum(99999.99)
        self.additional_charges_input.setPrefix("Rs.")
        self.additional_charges_input.setDecimals(2)
        self.additional_charges_input.setFixedWidth(80)
        self.additional_charges_input.setFixedHeight(22)
        self.additional_charges_input.valueChanged.connect(self.update_order_summary)
        chg_row.addWidget(self.additional_charges_input)

        apply_chg_btn = QPushButton("OK")
        apply_chg_btn.setFixedSize(30, 22)
        apply_chg_btn.setShortcut(QKeySequence("Ctrl+Alt+A"))
        apply_chg_btn.setToolTip("Apply additional charges (Ctrl+Alt+A)")
        apply_chg_btn.clicked.connect(self.apply_additional_charges)
        apply_chg_btn.setStyleSheet("background:#E74C3C;color:white;font-weight:bold;border-radius:3px;font-size:10px;")
        chg_row.addWidget(apply_chg_btn)
        chg_row.addStretch()

        fl.addLayout(chg_row, 2, 0, 1, 4)

        # Hidden labels kept for compatibility
        self.discount_label = QLabel("Rs. 0.00"); self.discount_label.hide()
        self.deal_price_label = QLabel("Rs. 0.00"); self.deal_price_label.hide()
        fl.addWidget(self.discount_label, 3, 0); fl.addWidget(self.deal_price_label, 3, 1)

        # TOTAL – bigger and bold (easy to read from distance)
        total_frame = QFrame()
        total_frame.setStyleSheet("background:#2C3E50;border-radius:4px;")
        tfl = QHBoxLayout(total_frame)
        tfl.setContentsMargins(10, 6, 10, 6)
        tfl.addWidget(QLabel("TOTAL:", styleSheet="color:white;font-weight:bold;font-size:16px;"))
        self.total_label = QLabel("Rs. 0.00")
        self.total_label.setStyleSheet("color:#E74C3C;font-weight:bold;font-size:22px;")
        tfl.addWidget(self.total_label)
        tfl.addStretch()
        fl.addWidget(total_frame, 4, 0, 1, 4)

        layout.addWidget(fin)

        # ── Footer: receipt options + action buttons (two rows) ─────────
        footer = QFrame()
        footer.setStyleSheet("QFrame{background:#F8F9FA;border:1px solid #E1E8ED;border-radius:5px;}")
        flay = QVBoxLayout(footer)
        flay.setSpacing(3)
        flay.setContentsMargins(6, 4, 6, 4)

        # Row 1: checkboxes
        chk_row = QHBoxLayout()
        chk_row.setSpacing(6)
        self.kitchen_receipt_checkbox = QCheckBox("Kitchen")
        self.kitchen_receipt_checkbox.setChecked(True)
        self.kitchen_receipt_checkbox.setStyleSheet("font-size:10px;font-weight:bold;")
        chk_row.addWidget(self.kitchen_receipt_checkbox)

        self.payment_receipt_checkbox = QCheckBox("Payment")
        self.payment_receipt_checkbox.setChecked(True)
        self.payment_receipt_checkbox.setStyleSheet("font-size:10px;font-weight:bold;")
        chk_row.addWidget(self.payment_receipt_checkbox)

        self.tax_checkbox = QCheckBox("Tax 15%")
        self.tax_checkbox.setChecked(False)
        self.tax_checkbox.setStyleSheet("font-size:10px;font-weight:bold;")
        self.tax_checkbox.toggled.connect(self.update_order_summary)
        chk_row.addWidget(self.tax_checkbox)

        chk_row.addStretch()

        # Kitchen printer selection (from Business Details -> CompanyDetails.pn)
        chk_row.addWidget(QLabel("Kitchen Printer:", styleSheet="font-size:9px;color:#7F8C8D;font-weight:bold;"))
        self.kitchen_printer_combo = QComboBox()
        self.kitchen_printer_combo.setFixedHeight(22)
        self.kitchen_printer_combo.setMinimumWidth(220)
        self.kitchen_printer_combo.setToolTip("Kitchen receipts will print to the printer name saved in Business Details (Printer Name).")

        refresh_printers_btn = QPushButton("🔄")
        refresh_printers_btn.setFixedSize(26, 22)
        refresh_printers_btn.setToolTip("Reload printer name from Business Details")
        refresh_printers_btn.setStyleSheet("background:#3498DB;color:white;font-weight:bold;border:none;border-radius:3px;")
        refresh_printers_btn.clicked.connect(self._populate_kitchen_printers)

        self._populate_kitchen_printers()
        chk_row.addWidget(self.kitchen_printer_combo)
        chk_row.addWidget(refresh_printers_btn)

        printer_label = QLabel("75mm", styleSheet="font-size:9px;color:#95A5A6;")
        printer_label.setToolTip("Receipt paper size")
        chk_row.addWidget(printer_label)
        flay.addLayout(chk_row)

        # Row 2: action buttons (full width)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        clear_btn = QPushButton("🗑 Clear")
        clear_btn.setShortcut(QKeySequence("F3"))
        clear_btn.setToolTip("Clear order (F3)")
        clear_btn.clicked.connect(self.clear_order)
        clear_btn.setStyleSheet("background:#E74C3C;color:white;font-weight:bold;padding:6px 10px;border-radius:4px;font-size:11px;")
        btn_row.addWidget(clear_btn)

        checkout_btn = QPushButton("💳 Process Order")
        # No setShortcut on button - F2 is handled by setup_shortcuts to run process_order directly
        # (avoids focus jumping to the button)
        checkout_btn.setToolTip("Process order (F2 or Ctrl+Enter)")
        checkout_btn.clicked.connect(self.process_order)
        checkout_btn.setStyleSheet("background:#27AE60;color:white;font-weight:bold;padding:8px 14px;border-radius:4px;font-size:12px;")
        btn_row.addWidget(checkout_btn, 1)  # stretch so it takes more space
        flay.addLayout(btn_row)

        layout.addWidget(footer)

        widget.setLayout(layout)
        return widget

    def _populate_kitchen_printers(self):
        """Populate the kitchen printer dropdown from CompanyDetails.pn (printer name)."""
        try:
            if not hasattr(self, "kitchen_printer_combo") or self.kitchen_printer_combo is None:
                return
            previous = ""
            try:
                previous = self.kitchen_printer_combo.currentData() or ""
            except Exception:
                previous = ""

            company = None
            try:
                company = self.session.query(CompanyDetails).first()
            except Exception:
                company = None
            configured = (getattr(company, "pn", None) or "").strip() if company else ""

            with QSignalBlocker(self.kitchen_printer_combo):
                self.kitchen_printer_combo.clear()
                self.kitchen_printer_combo.addItem("Default Printer", "")
                if configured:
                    self.kitchen_printer_combo.addItem(f"{configured} (Business Details)", configured)

                # Restore selection if possible
                if previous:
                    idx = self.kitchen_printer_combo.findData(previous)
                    if idx >= 0:
                        self.kitchen_printer_combo.setCurrentIndex(idx)
                elif configured:
                    # Default to configured printer if present
                    idx = self.kitchen_printer_combo.findData(configured)
                    if idx >= 0:
                        self.kitchen_printer_combo.setCurrentIndex(idx)
        except Exception as e:
            logger.error(f"Failed to populate kitchen printers: {e}")

    def _get_selected_kitchen_printer_name(self):
        """
        Returns '' for default, otherwise the printer name.
        Preference:
        - Use CompanyDetails.pn if set (Business Details)
        - Else use current selection in dropdown
        """
        try:
            company = None
            try:
                company = self.session.query(CompanyDetails).first()
            except Exception:
                company = None
            configured = (getattr(company, "pn", None) or "").strip() if company else ""
            if configured:
                return configured
            if hasattr(self, "kitchen_printer_combo") and self.kitchen_printer_combo is not None:
                return self.kitchen_printer_combo.currentData() or ""
        except Exception:
            pass
        return ""

    def _resolve_printer_name(self, preferred_name: str = "") -> str:
        """
        Resolve which printer name to use.
        Priority:
        1. If `preferred_name` is non-empty and available, return it.
        2. If CompanyDetails.pn is set and available, return it.
        3. Fall back to the system default printer name (may be empty).
        """
        return resolve_printer_name(self.session, preferred_name)
        
    def create_menu_tab(self):
        """Create the fast food menu tab with professional scrollable menu"""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)
        
        # Compact Header
        header_frame = QFrame()
        header_frame.setFixedHeight(36)
        header_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #3498DB, stop:1 #2980B9);
                border-radius: 6px;
            }
        """)
        hl = QHBoxLayout(header_frame)
        hl.setContentsMargins(10, 2, 10, 2)
        title_label = QLabel("🍔 Fast Food Menu")
        title_label.setStyleSheet("color:white;font-size:15px;font-weight:bold;")
        hl.addWidget(title_label)
        hl.addStretch()
        stats_label = QLabel("Fresh • Fast • Delicious")
        stats_label.setStyleSheet("color:rgba(255,255,255,0.8);font-size:11px;font-style:italic;")
        hl.addWidget(stats_label)
        layout.addWidget(header_frame)
        
        # Search and Filter Bar (compact)
        filter_frame = QFrame()
        filter_frame.setStyleSheet("QFrame{background:white;border:1px solid #E1E8ED;border-radius:6px;}")
        filter_layout = QHBoxLayout(filter_frame)
        filter_layout.setSpacing(8)
        filter_layout.setContentsMargins(6, 4, 6, 4)
        
        # Search with icon
        search_container = QFrame()
        search_container.setStyleSheet("""
            QFrame {
                background-color: #F8F9FA;
                border: 2px solid #E1E8ED;
                border-radius: 20px;
                padding: 5px;
            }
            QFrame:focus-within {
                border-color: #3498DB;
            }
        """)
        search_layout = QHBoxLayout(search_container)
        search_layout.setContentsMargins(10, 5, 10, 5)
        
        search_icon = QLabel("🔍")
        search_icon.setStyleSheet("font-size: 16px; color: #7F8C8D;")
        search_layout.addWidget(search_icon)
        
        self.menu_search = QLineEdit()
        self.menu_search.setPlaceholderText("Search by name or enter product code and press Enter to add")
        self.menu_search.setClearButtonEnabled(True)
        self.menu_search.setStyleSheet("""
            QLineEdit {
                border: none;
                background: transparent;
                font-size: 14px;
                color: #2C3E50;
                padding: 5px;
            }
            QLineEdit:focus {
                outline: none;
            }
        """)
        # Real-time search with debouncing to prevent system freezing
        # Debounce delay: 300ms - waits for user to stop typing before searching
        self.menu_search.textChanged.connect(self.filter_menu)
        self.menu_search.returnPressed.connect(self._on_search_clicked)
        search_layout.addWidget(self.menu_search)

        # Search button - user must click this to initiate search (or press Enter)
        search_btn = QPushButton("Search")
        search_btn.setFixedHeight(30)
        search_btn.setStyleSheet("background-color: #3498DB; color: white; padding: 6px 12px; border-radius: 6px;")
        search_btn.clicked.connect(self._on_search_clicked)
        search_layout.addWidget(search_btn)
        
        filter_layout.addWidget(search_container, 2)
        
        # Category filter with better styling
        filter_layout.addStretch()
        self.category_filter = QComboBox()
        self.category_filter.addItem("📂 All Categories", None)
        self.category_filter.setMinimumWidth(200)
        self.category_filter.setStyleSheet("""
            QComboBox {
                background-color: white;
                border: 2px solid #E1E8ED;
                border-radius: 6px;
                padding: 8px 12px;
                font-size: 14px;
                color: #2C3E50;
                min-height: 20px;
            }
            QComboBox:focus {
                border-color: #3498DB;
            }
            QComboBox::drop-down {
                border: none;
                width: 20px;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid #7F8C8D;
                margin-right: 5px;
            }
            QComboBox QAbstractItemView {
                border: 1px solid #E1E8ED;
                border-radius: 6px;
                background-color: white;
                selection-background-color: #3498DB;
                selection-color: white;
            }
        """)
        self.load_categories()
        # Connect category filter - reset to page 1 when category changes
        self.category_filter.currentTextChanged.connect(self.on_category_changed)
        filter_layout.addWidget(self.category_filter)
        
        layout.addWidget(filter_frame)
        
        # Create scrollable area for menu items with enhanced styling
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background-color: #F8F9FA;
                border-radius: 8px;
            }
            QScrollBar:vertical {
                background-color: #ECF0F1;
                width: 14px;
                border-radius: 7px;
                margin: 2px;
            }
            QScrollBar::handle:vertical {
                background-color: #BDC3C7;
                border-radius: 7px;
                min-height: 30px;
                margin: 2px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #95A5A6;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)
        
        # Create container widget for menu items
        menu_container = QWidget()
        self.menu_grid = QGridLayout()
        self.menu_grid.setSpacing(8)
        self.menu_grid.setContentsMargins(8, 8, 8, 8)
        
        # 5-column grid – fills the wider left panel nicely
        for c in range(5):
            self.menu_grid.setColumnStretch(c, 1)
        
        # Load fast food menu items asynchronously (page 1)
        self.load_fast_food_menu_async("", None, page=1)
        
        menu_container.setLayout(self.menu_grid)
        scroll_area.setWidget(menu_container)
        
        layout.addWidget(scroll_area)
        
        # Pagination controls
        pagination_frame = QFrame()
        pagination_frame.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 1px solid #E1E8ED;
                border-radius: 6px;
                padding: 8px;
            }
        """)
        pagination_layout = QHBoxLayout()
        pagination_layout.setContentsMargins(10, 5, 10, 5)
        
        # Page info label
        self.page_info_label = QLabel("Page 1 of 1")
        self.page_info_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        pagination_layout.addWidget(self.page_info_label)
        
        pagination_layout.addStretch()
        
        # Previous button
        self.prev_page_btn = QPushButton("◀ Previous")
        self.prev_page_btn.setEnabled(False)
        self.prev_page_btn.clicked.connect(self.go_to_previous_page)
        self.prev_page_btn.setStyleSheet("""
            QPushButton {
                background-color: #95A5A6;
                color: white;
                padding: 6px 12px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover:enabled {
                background-color: #7F8C8D;
            }
            QPushButton:disabled {
                background-color: #ECF0F1;
                color: #BDC3C7;
            }
        """)
        pagination_layout.addWidget(self.prev_page_btn)
        
        # Next button
        self.next_page_btn = QPushButton("Next ▶")
        self.next_page_btn.setEnabled(False)
        self.next_page_btn.clicked.connect(self.go_to_next_page)
        self.next_page_btn.setStyleSheet("""
            QPushButton {
                background-color: #3498DB;
                color: white;
                padding: 6px 12px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover:enabled {
                background-color: #2980B9;
            }
            QPushButton:disabled {
                background-color: #ECF0F1;
                color: #BDC3C7;
            }
        """)
        pagination_layout.addWidget(self.next_page_btn)
        
        pagination_frame.setLayout(pagination_layout)
        layout.addWidget(pagination_frame)
        
        widget.setLayout(layout)
        return widget
        
    def create_deals_tab(self):
        """Create the deals and combos tab with scrollable deals list"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Deals List with scrollable area
        deals_scroll = QScrollArea()
        deals_scroll.setWidgetResizable(True)
        deals_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        deals_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        deals_scroll.setStyleSheet("""
            QScrollArea {
                border: 1px solid #BDC3C7;
                border-radius: 5px;
                background-color: #F8F9FA;
            }
            QScrollBar:vertical {
                background-color: #ECF0F1;
                width: 12px;
                border-radius: 6px;
            }
            QScrollBar::handle:vertical {
                background-color: #BDC3C7;
                border-radius: 6px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #95A5A6;
            }
        """)
        
        # Create container for deals list
        deals_container = QWidget()
        deals_layout = QVBoxLayout()
        
        # Deals List
        self.deals_list = QListWidget()
        self.deals_list.setIconSize(QSize(100, 80))  # Larger icons for better visibility
        self.deals_list.setSpacing(5)  # Add spacing between items
        self.deals_list.setStyleSheet("""
            QListWidget {
                background-color: white;
                border: none;
                border-radius: 3px;
                padding: 5px;
            }
            QListWidget::item {
                padding: 8px;
                margin: 2px 0;
                border: 1px solid #ECF0F1;
                border-radius: 4px;
                background-color: white;
            }
            QListWidget::item:hover {
                background-color: #F8F9FA;
                border-color: #BDC3C7;
            }
            QListWidget::item:selected {
                background-color: #3498DB;
                color: white;
                border-color: #2980B9;
            }
        """)
        self.load_deals()
        deals_layout.addWidget(self.deals_list)
        
        deals_container.setLayout(deals_layout)
        deals_scroll.setWidget(deals_container)
        
        layout.addWidget(deals_scroll)
        
        # Add Deal Button
        add_deal_btn = QPushButton("➕ Add Deal to Order")
        add_deal_btn.clicked.connect(self.add_deal_to_order)
        add_deal_btn.setStyleSheet("""
            QPushButton {
                background-color: #E67E22;
                color: white;
                border: none;
                padding: 10px;
                border-radius: 5px;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #D35400;
            }
        """)
        layout.addWidget(add_deal_btn)
        
        widget.setLayout(layout)
        return widget
        
    def create_custom_tab(self):
        """Create the custom order tab"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Custom Order Form
        form_layout = QGridLayout()
        
        # Fast Food Selection
        form_layout.addWidget(QLabel("Fast Food:"), 0, 0)
        self.custom_fast_food_combo = QComboBox()
        self.load_fast_food_for_custom()
        form_layout.addWidget(self.custom_fast_food_combo, 0, 1)
        
        # Size Selection
        form_layout.addWidget(QLabel("Size:"), 1, 0)
        self.custom_size_combo = QComboBox()
        self.custom_size_combo.addItems(["Small", "Medium", "Large", "XL"])
        form_layout.addWidget(self.custom_size_combo, 1, 1)
        
        # Quantity
        form_layout.addWidget(QLabel("Quantity:"), 2, 0)
        self.custom_qty_spin = QSpinBox()
        self.custom_qty_spin.setMinimum(1)
        self.custom_qty_spin.setMaximum(10)
        self.custom_qty_spin.setValue(1)
        form_layout.addWidget(self.custom_qty_spin, 2, 1)
        
        # Special Instructions
        form_layout.addWidget(QLabel("Special Instructions:"), 3, 0)
        self.custom_instructions = QTextEdit()
        self.custom_instructions.setMaximumHeight(80)
        form_layout.addWidget(self.custom_instructions, 3, 1)
        
        layout.addLayout(form_layout)
        
        # Add to Order Button
        add_custom_btn = QPushButton("➕ Add to Order")
        add_custom_btn.clicked.connect(self.add_custom_to_order)
        layout.addWidget(add_custom_btn)
        
        layout.addStretch()
        widget.setLayout(layout)
        return widget
        
    def load_categories(self):
        """Load fast food categories into combo box with icons"""
        try:
            categories = self.session.query(FastFoodCategory).filter_by(is_active=True).all()
            for category in categories:
                category_style = self.get_category_style(category.name)
                icon_text = f"{category_style['icon']} {category.name}"
                self.category_filter.addItem(icon_text, category.id)
        except Exception as e:
            logger.error(f"Error loading categories: {e}")
        
    def load_customers(self):
        """Load customers cache (for autocomplete + resolving typed name -> id)."""
        try:
            self._customers_cache = list(self.session.query(Customer).all())
        except Exception as e:
            logger.error(f"Error loading customers: {e}")

    # ── Table management helpers ─────────────────────────────────────
    def load_tables(self):
        """Load restaurant tables into the table combo box"""
        try:
            self._tables_cache = list(
                self.session.query(RestaurantTable)
                .filter_by(is_active=True)
                .order_by(RestaurantTable.table_number)
                .all()
            )
            current_data = self.table_combo.currentData()
            self.table_combo.blockSignals(True)
            self.table_combo.clear()
            self.table_combo.addItem("-- No Table --", None)
            for tbl in self._tables_cache:
                status_icon = {
                    'available': '🟢', 'occupied': '🔴',
                    'reserved': '🟡', 'cleaning': '🟠', 'inactive': '⚫'
                }.get(tbl.status, '⚪')
                label = f"{status_icon} {tbl.table_number}"
                if tbl.table_name:
                    label += f" – {tbl.table_name}"
                label += f" ({tbl.capacity} seats) [{tbl.status}]"
                self.table_combo.addItem(label, tbl.id)
            # Restore previous selection
            if current_data is not None:
                idx = self.table_combo.findData(current_data)
                if idx >= 0:
                    self.table_combo.setCurrentIndex(idx)
            self.table_combo.blockSignals(False)
        except Exception as e:
            logger.error(f"Error loading tables: {e}")

    def get_selected_table_id(self):
        """Return selected table id or None"""
        try:
            return self.table_combo.currentData()
        except Exception:
            return None

    def _update_table_status(self, table_id, new_status, order_id=None):
        """Update a restaurant table's status"""
        try:
            table = self.session.query(RestaurantTable).filter_by(id=table_id).first()
            if table:
                table.status = new_status
                if new_status == 'occupied':
                    table.current_order_id = order_id
                    table.occupied_since = datetime.now()
                elif new_status == 'available':
                    table.current_order_id = None
                    table.occupied_since = None
                self.session.commit()
                self.load_tables()
        except Exception as e:
            logger.error(f"Error updating table status: {e}")
            self.session.rollback()

    def setup_customer_search(self):
        """Setup customer autocomplete on the typing field."""
        try:
            customers = list(getattr(self, "_customers_cache", []) or [])

            suggestions = []
            suggestion_to_id = {}
            for c in customers:
                name = (getattr(c, "name", "") or "").strip()
                phone = (getattr(c, "phone", "") or "").strip()
                contact = (getattr(c, "contact_person", "") or "").strip()
                if not name:
                    continue

                # Primary suggestion
                if phone:
                    display = f"{name} - {phone}"
                    suggestions.append(display)
                    suggestion_to_id[display] = c.id
                    # Allow typing just phone
                    suggestions.append(phone)
                    suggestion_to_id[phone] = c.id
                else:
                    suggestions.append(name)
                    suggestion_to_id[name] = c.id

                # Allow typing just name too
                suggestions.append(name)
                suggestion_to_id.setdefault(name, c.id)

                if contact:
                    contact_display = f"{name} ({contact})"
                    suggestions.append(contact_display)
                    suggestion_to_id[contact_display] = c.id
                    suggestions.append(contact)
                    suggestion_to_id.setdefault(contact, c.id)

            self._customer_suggestion_to_id = suggestion_to_id

            completer = QCompleter(sorted(set(suggestions), key=lambda s: s.lower()))
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            completer.setFilterMode(Qt.MatchContains)  # Match any part of the text
            completer.setCompletionMode(QCompleter.PopupCompletion)
            
            # Set completer on the line edit
            self.customer_input.setCompleter(completer)
            
        except Exception as e:
            logger.error(f"Error setting up customer search: {e}")
            
    def get_selected_customer_id(self):
        """
        Resolve typed customer text to customer_id (or None for walk-in).
        This keeps UI as a pure typing field with suggestions.
        """
        try:
            text = (self.customer_input.text() or "").strip()
            if not text:
                return None

            # Exact suggestion match
            m = getattr(self, "_customer_suggestion_to_id", {}) or {}
            if text in m:
                return m[text]

            # Try normalized comparisons
            text_l = text.lower()

            # If user typed "Name - Phone", extract name/phone
            if " - " in text:
                parts = [p.strip() for p in text.split(" - ", 1)]
                if len(parts) == 2 and parts[1]:
                    phone = parts[1]
                    if phone in m:
                        return m[phone]

            # Try match by name (case-insensitive)
            for c in (getattr(self, "_customers_cache", []) or []):
                name = (getattr(c, "name", "") or "").strip()
                if name and name.lower() == text_l:
                    return c.id

            # Try match by phone
            for c in (getattr(self, "_customers_cache", []) or []):
                phone = (getattr(c, "phone", "") or "").strip()
                if phone and phone == text:
                    return c.id

            # Try match by separately typed phone input
            try:
                phone2 = (getattr(self, "customer_phone_input", None).text() or "").strip()
                if phone2:
                    for c in (getattr(self, "_customers_cache", []) or []):
                        phone = (getattr(c, "phone", "") or "").strip()
                        if phone and phone == phone2:
                            return c.id
            except Exception:
                pass

            return None
        except Exception:
            return None

    def get_customer_fields_for_order(self):
        """Return (name, phone, address, save_customer_bool) from the inline inputs."""
        name = (self.customer_input.text() or "").strip()
        phone = (getattr(self, "customer_phone_input", None).text() or "").strip() if hasattr(self, "customer_phone_input") else ""
        address = (getattr(self, "customer_address_input", None).text() or "").strip() if hasattr(self, "customer_address_input") else ""
        save_customer = bool(getattr(self, "save_customer_checkbox", None).isChecked()) if hasattr(self, "save_customer_checkbox") else False
        return name, phone, address, save_customer

    def autofill_customer_fields_from_selection(self):
        """If customer_input matches an existing customer, fill phone/address (without saving)."""
        try:
            cid = self.get_selected_customer_id()
            if not cid:
                return
            cust = self.session.query(Customer).filter_by(id=cid).first()
            if not cust:
                return
            if hasattr(self, "customer_phone_input") and not (self.customer_phone_input.text() or "").strip():
                self.customer_phone_input.setText((getattr(cust, "phone", "") or "").strip())
            if hasattr(self, "customer_address_input") and not (self.customer_address_input.text() or "").strip():
                self.customer_address_input.setText((getattr(cust, "address", "") or "").strip())
        except Exception:
            return

    def on_customer_name_edited(self, _text: str):
        """
        When cashier changes the customer name field, clear phone/address so we don't reuse a previous customer's data
        on the next order/receipt. Autocomplete (editingFinished) will refill if it matches an existing customer.
        """
        try:
            if hasattr(self, "customer_phone_input"):
                self.customer_phone_input.clear()
            if hasattr(self, "customer_address_input"):
                self.customer_address_input.clear()
            if hasattr(self, "save_customer_checkbox"):
                self.save_customer_checkbox.setChecked(False)
        except Exception:
            pass

    def get_or_create_customer_id_inline(self, name: str, phone: str, address: str):
        """
        Save/update a Customer record from inline fields and return customer_id.
        - Prefer existing by phone
        - Else by exact name (case-insensitive)
        - Else create new
        """
        name = (name or "").strip()
        phone = (phone or "").strip()
        address = (address or "").strip()
        if not name or not phone:
            raise ValueError("Customer name and phone are required.")

        # 1) Existing by phone
        existing = self.session.query(Customer).filter(Customer.phone == phone).first()
        if existing:
            if address:
                existing.address = address
            self.session.flush()
            return existing.id

        # 2) Existing by exact name (case-insensitive)
        try:
            by_name = self.session.query(Customer).filter(func.lower(Customer.name) == name.lower()).first()
        except Exception:
            by_name = self.session.query(Customer).filter(Customer.name == name).first()
        if by_name:
            if not (getattr(by_name, "phone", "") or "").strip():
                by_name.phone = phone
            if address:
                by_name.address = address
            self.session.flush()
            return by_name.id

        # 3) Create new (minimal fields)
        cust = Customer(
            name=name,
            phone=phone,
            address=address or None,
            category="Customer",
            credit_limit=0.0,
            current_credit=0.0,
            opening_balance=0.0,
        )
        self.session.add(cust)
        self.session.flush()
        return cust.id
            
    def apply_percentage_discount(self):
        """Apply the percentage discount to the order"""
        try:
            discount_percentage = self.discount_percentage_input.value()
            if discount_percentage > 0:
                self.update_order_summary()
                QMessageBox.information(self, "Success", f"Discount of {discount_percentage:.1f}% applied!")
            else:
                QMessageBox.warning(self, "Warning", "Please enter a discount percentage greater than 0!")
        except Exception as e:
            logger.error(f"Error applying percentage discount: {e}")
            QMessageBox.critical(self, "Error", f"Failed to apply discount: {e}")
            
    def apply_fixed_discount(self):
        """Apply the fixed amount discount to the order"""
        try:
            fixed_discount = self.fixed_discount_input.value()
            if fixed_discount > 0:
                self.update_order_summary()
                QMessageBox.information(self, "Success", f"Fixed discount of Rs. {fixed_discount:.2f} applied!")
            else:
                QMessageBox.warning(self, "Warning", "Please enter a fixed discount amount greater than 0!")
        except Exception as e:
            logger.error(f"Error applying fixed discount: {e}")
            QMessageBox.critical(self, "Error", f"Failed to apply fixed discount: {e}")
            
    def apply_additional_charges(self):
        """Apply additional charges to the order"""
        try:
            additional_charges = self.additional_charges_input.value()
            if additional_charges > 0:
                self.update_order_summary()
                QMessageBox.information(self, "Success", f"Additional charges of Rs. {additional_charges:.2f} applied!")
            else:
                QMessageBox.warning(self, "Warning", "Please enter additional charges amount greater than 0!")
        except Exception as e:
            logger.error(f"Error applying additional charges: {e}")
            QMessageBox.critical(self, "Error", f"Failed to apply additional charges: {e}")
            
    def load_fast_food_menu(self, search_text: str = "", category_id: int = None):
        """Load fast food menu items into grid with optional filters"""
        try:
            # Clear existing grid
            for i in reversed(range(self.menu_grid.count())):
                widget = self.menu_grid.itemAt(i).widget()
                if widget:
                    widget.setParent(None)
            
            # Build base query
            query = self.session.query(FastFoodMenuItem).filter_by(is_available=True)
            
            # Apply category filter
            if category_id:
                query = query.filter(FastFoodMenuItem.category_id == category_id)
            
            # Apply text search across name and description
            if search_text:
                like = f"%{search_text}%"
                query = query.filter(or_(
                    FastFoodMenuItem.name.ilike(like),
                    FastFoodMenuItem.description.ilike(like)
                ))
            
            # Sort by Product ID (ascending) instead of name (requested for order view)
            fast_foods = query.order_by(FastFoodMenuItem.id.asc()).all()
            
            row = 0
            col = 0
            max_cols = 5  # 5 columns for wider left panel
            
            for fast_food in fast_foods:
                fast_food_card = self.create_fast_food_card(fast_food)
                
                fast_food_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
                fast_food_card.setMinimumSize(155, 240)
                fast_food_card.setMaximumSize(210, 320)
                
                self.menu_grid.addWidget(fast_food_card, row, col)
                
                col += 1
                if col >= max_cols:
                    col = 0
                    row += 1
            
            for c in range(max_cols):
                self.menu_grid.setColumnStretch(c, 1)
                    
        except Exception as e:
            logger.error(f"Error loading fast food menu: {e}")
    
    def load_fast_food_menu_async(self, search_text: str = "", category_id: int = None, page: int = 1):
        """Load fast food menu items asynchronously to prevent UI blocking with pagination"""
        try:
            # Stop and cleanup any existing thread to prevent multiple threads running
            if self.menu_loader_thread is not None:
                if self.menu_loader_thread.isRunning():
                    self.menu_loader_thread.terminate()
                    self.menu_loader_thread.wait(1000)  # Wait up to 1 second for thread to finish
                # Disconnect the signal to prevent stale callbacks
                try:
                    self.menu_loader_thread.products_loaded.disconnect()
                    self.menu_loader_thread.loading_progress.disconnect()
                except:
                    pass
                self.menu_loader_thread = None
            
            # Update current search state
            self.current_search_text = search_text
            self.current_category_id = category_id
            self.current_page = page
            
            # Calculate offset for pagination
            offset = (page - 1) * self.items_per_page
            
            # Show loading indicator
            self.show_loading_indicator()
            
            # Create a worker thread for loading products with pagination
            self.menu_loader_thread = MenuLoaderThread(
                self.session, 
                search_text, 
                category_id,
                offset=offset,
                limit=self.items_per_page
            )
            self.menu_loader_thread.products_loaded.connect(self.on_products_loaded)
            self.menu_loader_thread.loading_progress.connect(self.on_loading_progress)
            self.menu_loader_thread.start()
            
        except Exception as e:
            logger.error(f"Error starting async menu loading: {e}")
            self.hide_loading_indicator()
    
    def show_loading_indicator(self):
        """Show a loading indicator while products are being loaded"""
        try:
            # Create loading label if it doesn't exist
            if not hasattr(self, 'loading_label'):
                self.loading_label = QLabel("🔄 Loading products...")
                self.loading_label.setStyleSheet("""
                    QLabel {
                        font-size: 16px;
                        color: #3498DB;
                        font-weight: bold;
                        padding: 20px;
                        background-color: rgba(255, 255, 255, 0.9);
                        border-radius: 10px;
                        border: 2px solid #3498DB;
                    }
                """)
                self.loading_label.setAlignment(Qt.AlignCenter)
                self.loading_label.setMinimumHeight(100)
            
            # Add loading label to the grid
            self.menu_grid.addWidget(self.loading_label, 0, 0, 1, 4)
            
        except Exception as e:
            logger.error(f"Error showing loading indicator: {e}")
    
    def hide_loading_indicator(self):
        """Hide the loading indicator"""
        try:
            if hasattr(self, 'loading_label') and self.loading_label:
                self.loading_label.setParent(None)
                self.loading_label = None
        except Exception as e:
            logger.error(f"Error hiding loading indicator: {e}")
    
    def on_products_loaded(self, products_data, total_count):
        """Handle products loaded from background thread with pagination info"""
        try:
            # Hide loading indicator
            self.hide_loading_indicator()
            
            # Update total items count
            self.total_items = total_count
            
            # Clear existing grid
            for i in reversed(range(self.menu_grid.count())):
                widget = self.menu_grid.itemAt(i).widget()
                if widget:
                    widget.setParent(None)
            
            # Add products to grid – 5 columns for wider left panel
            row = 0
            col = 0
            max_cols = 5
            
            for product_data in products_data:
                try:
                    fast_food_card = self.create_fast_food_card_optimized(product_data)
                    
                    if fast_food_card is not None:
                        fast_food_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
                        fast_food_card.setMinimumSize(155, 240)
                        fast_food_card.setMaximumSize(210, 320)
                        
                        self.menu_grid.addWidget(fast_food_card, row, col)
                        
                        col += 1
                        if col >= max_cols:
                            col = 0
                            row += 1
                    else:
                        logger.warning("Failed to create card for product")
                        
                except Exception as e:
                    logger.error(f"Error creating card for product: {e}")
                    continue
            
            for c in range(max_cols):
                self.menu_grid.setColumnStretch(c, 1)
            
            # Update pagination controls
            self.update_pagination_controls()
            
        except Exception as e:
            logger.error(f"Error handling loaded products: {e}")
            self.hide_loading_indicator()
    
    def on_loading_progress(self, current, total):
        """Handle loading progress updates (optional - can show progress bar)"""
        # This can be used to show a progress bar if needed
        pass
    
    def filter_menu(self):
        """Filter the fast food menu based on search and category - debounced"""
        # Stop the timer if user is still typing
        self.search_timer.stop()
        # Restart the timer - will trigger search after 300ms of no typing
        # This prevents system freezing by waiting for user to stop typing
        self.search_timer.start(300)
    
    def _perform_search(self):
        """Perform the actual search after debounce delay - requires minimum 2 characters"""
        try:
            search_text = self.menu_search.text().strip()
            selected_category = self.category_filter.currentData()
            
            # If search is empty, reset to show all items
            if not search_text:
                self.current_search_text = ""
                self.current_page = 1
                self.load_fast_food_menu_async("", selected_category, page=1)
                return
            
            # Only perform search if at least 2 characters are typed
            if len(search_text) >= 2:
                # Reset to page 1 when searching
                self.current_page = 1
                self.current_search_text = search_text
                self.load_fast_food_menu_async(search_text, selected_category, page=1)
            # If less than 2 characters, don't search yet (wait for more input)
            
        except Exception as e:
            logger.error(f"Error performing search: {e}")

    def _find_menu_item_by_code(self, code: str):
        """Find a menu item by exact product code (case-insensitive). Returns item or None."""
        if not code or not code.strip():
            return None
        try:
            item = (
                self.session.query(FastFoodMenuItem)
                .filter(FastFoodMenuItem.code.isnot(None))
                .filter(func.upper(FastFoodMenuItem.code) == code.strip().upper())
                .filter_by(is_available=True)
                .first()
            )
            return item
        except Exception as e:
            logger.error(f"Error looking up menu item by code: {e}")
            return None

    def _on_search_clicked(self):
        """Handler for explicit search actions (search button click or Enter key).
        If text matches a product code exactly, add that item to cart directly.
        Otherwise performs search (min 2 characters).
        """
        try:
            if hasattr(self, 'search_timer'):
                self.search_timer.stop()

            search_text = self.menu_search.text().strip()
            selected_category = self.category_filter.currentData()
            
            if not search_text:
                self.current_search_text = ""
                self.current_page = 1
                self.load_fast_food_menu_async("", selected_category, page=1)
                return
            
            # First try product code lookup - add to cart directly if found
            item = self._find_menu_item_by_code(search_text)
            if item:
                self.quick_add_fast_food(item)
                self.menu_search.clear()
                self.current_search_text = ""
                self.current_page = 1
                self.load_fast_food_menu_async("", selected_category, page=1)
                if self.main_window and hasattr(self.main_window, 'status_bar'):
                    self.main_window.status_bar.showMessage(f"Added '{item.name}' to order", 2500)
                return
            
            # No code match - perform normal search (min 2 characters)
            if len(search_text) >= 2:
                self.current_page = 1
                self.current_search_text = search_text
                self.load_fast_food_menu_async(search_text, selected_category, page=1)
            else:
                self.current_search_text = ""
                self.current_page = 1
                self.load_fast_food_menu_async("", selected_category, page=1)
                
        except Exception as e:
            logger.error(f"Error on manual search click: {e}")
    
    def update_pagination_controls(self):
        """Update pagination button states and page info"""
        try:
            total_pages = max(1, (self.total_items + self.items_per_page - 1) // self.items_per_page)
            
            # Update page info label
            self.page_info_label.setText(f"Page {self.current_page} of {total_pages} ({self.total_items} items)")
            
            # Enable/disable navigation buttons
            self.prev_page_btn.setEnabled(self.current_page > 1)
            self.next_page_btn.setEnabled(self.current_page < total_pages)
            
        except Exception as e:
            logger.error(f"Error updating pagination controls: {e}")
    
    def go_to_next_page(self):
        """Navigate to the next page"""
        try:
            total_pages = max(1, (self.total_items + self.items_per_page - 1) // self.items_per_page)
            if self.current_page < total_pages:
                self.current_page += 1
                self.load_fast_food_menu_async(
                    self.current_search_text, 
                    self.current_category_id, 
                    page=self.current_page
                )
        except Exception as e:
            logger.error(f"Error going to next page: {e}")
    
    def go_to_previous_page(self):
        """Navigate to the previous page"""
        try:
            if self.current_page > 1:
                self.current_page -= 1
                self.load_fast_food_menu_async(
                    self.current_search_text, 
                    self.current_category_id, 
                    page=self.current_page
                )
        except Exception as e:
            logger.error(f"Error going to previous page: {e}")
    
    def closeEvent(self, event):
        """Clean up threads and timers when widget is closed"""
        try:
            # Stop the search timer
            if hasattr(self, 'search_timer'):
                self.search_timer.stop()
            
            # Stop and cleanup any running thread
            if hasattr(self, 'menu_loader_thread') and self.menu_loader_thread is not None:
                if self.menu_loader_thread.isRunning():
                    self.menu_loader_thread.terminate()
                    self.menu_loader_thread.wait(1000)
                try:
                    self.menu_loader_thread.products_loaded.disconnect()
                except:
                    pass
                self.menu_loader_thread = None
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
        finally:
            event.accept()
    
    def toggle_images_display(self):
        """Toggle image display on/off"""
        self.show_images = self.toggle_images_btn.isChecked()
        self.update_toggle_images_button_text()
        # Refresh the menu to apply the change
        self.refresh_menu()
    
    def update_toggle_images_button_text(self):
        """Update the toggle images button text based on current state"""
        if self.show_images:
            self.toggle_images_btn.setText("🖼️ Hide Images")
        else:
            self.toggle_images_btn.setText("🖼️ Show Images")
    
    def refresh_menu(self):
        """Refresh the menu and reload all data"""
        try:
            # Reset to page 1 and clear search
            self.current_page = 1
            self.current_search_text = ""
            self.current_category_id = None
            self.menu_search.clear()
            self.load_fast_food_menu_async("", None, page=1)
            self.load_categories()
            self.load_deals()
            self.load_customers()
            self.setup_customer_search()  # Refresh customer search suggestions
            QMessageBox.information(self, "Success", "Menu refreshed successfully!")
        except Exception as e:
            logger.error(f"Error refreshing menu: {e}")
            QMessageBox.critical(self, "Error", f"Failed to refresh menu: {e}")
    
    def on_category_changed(self):
        """Handle category filter change - reset to page 1"""
        try:
            self.current_page = 1
            self.filter_menu()  # Use the debounced filter method
        except Exception as e:
            logger.error(f"Error handling category change: {e}")
    
    def add_customer(self):
        """Open the dialog to add a new customer."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Add New Customer")
        dialog.setModal(True)
        dialog.setFixedSize(400, 600)
        layout = QVBoxLayout(dialog)

        # Form Group
        form_group = QGroupBox("Customer Details")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        # Fields
        name_input = QLineEdit()
        contact_person_input = QLineEdit()
        phone_input = QLineEdit()
        whatsapp_input = QLineEdit()
        opening_balance_input = QLineEdit()
        address_input = QTextEdit()
        address_input.setMaximumHeight(80)
        credit_limit_input = QLineEdit()
        notes_input = QTextEdit()
        notes_input.setMaximumHeight(80)

        # Add fields to the form layout
        form_layout.addRow(QLabel("Name:"), name_input)
        form_layout.addRow(QLabel("Opening Balance (RS):"), opening_balance_input)
        form_layout.addRow(QLabel("Contact Person:"), contact_person_input)
        form_layout.addRow(QLabel("Phone:"), phone_input)
        form_layout.addRow(QLabel("WhatsApp Number:"), whatsapp_input)
        form_layout.addRow(QLabel("Address:"), address_input)
        form_layout.addRow(QLabel("Credit Limit (RS):"), credit_limit_input)
        form_layout.addRow(QLabel("Notes:"), notes_input)
        
        category_input = QComboBox()
        category_input.addItems(['Dealer', 'Customer', 'Employ', 'other'])
        form_layout.addRow(QLabel("Category:"), category_input)
        
        layout.addWidget(form_group)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("Save")
        btn_save.clicked.connect(lambda: self.save_new_customer(dialog, name_input, contact_person_input, 
                                                              phone_input, whatsapp_input, opening_balance_input,
                                                              address_input, credit_limit_input, notes_input, category_input))
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(dialog.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_cancel)
        layout.addLayout(btn_layout)

        dialog.exec_()
    
    def save_new_customer(self, dialog, name_input, contact_person_input, phone_input, whatsapp_input, 
                         opening_balance_input, address_input, credit_limit_input, notes_input, category_input):
        """Save the new customer to the database."""
        try:
            name = name_input.text().strip()
            contact_person = contact_person_input.text().strip()
            phone = phone_input.text().strip()
            address = address_input.toPlainText().strip()
            credit_limit_str = credit_limit_input.text().strip()
            notes = notes_input.toPlainText().strip()

            if not name:
                raise ValueError("Customer name is required.")

            credit_limit = float(credit_limit_str) if credit_limit_str else 0.0
            whatsapp_number = whatsapp_input.text().strip()
            opening_balance_str = opening_balance_input.text().strip()
            category = category_input.currentText()
            opening_balance = float(opening_balance_str) if opening_balance_str else 0.0

            new_customer = Customer(
                name=name,
                contact_person=contact_person,
                phone=phone,
                whatsapp_number=whatsapp_number,
                address=address,
                credit_limit=credit_limit,
                current_credit=opening_balance,
                opening_balance=opening_balance,
                notes=notes,
                category=category
            )

            self.session.add(new_customer)
            self.session.commit()

            QMessageBox.information(self, "Success", "Customer added successfully!")
            logger.info(f"Added new customer: {name}")
            self.load_customers()  # Refresh customer list
            self.setup_customer_search()  # Refresh search suggestions
            dialog.accept()
            
        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
            logger.warning(f"Input error while adding customer: {ve}")
        except IntegrityError:
            self.session.rollback()
            QMessageBox.warning(self, "Database Error", "A customer with this name already exists.")
            logger.warning("Attempted to add a duplicate customer.")
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
            logger.exception("Unexpected error while adding customer.")
            
    def create_fast_food_card(self, fast_food):
        """Create a professional fast food card widget"""
        card = QFrame()
        card.setFrameStyle(QFrame.NoFrame)
        card.setFixedSize(180, 280)  # More compact size for better space utilization
        card.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 2px solid #E1E8ED;
                border-radius: 12px;
                padding: 0px;
            }
            QFrame:hover {
                border-color: #3498DB;
                background-color: #F8F9FA;
                transform: translateY(-2px);
            }
        """)
        
        layout = QVBoxLayout()
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Category-specific header with gradient
        header_frame = QFrame()
        header_frame.setFixedHeight(35)  # Reduced height for more space
        
        # Get category-specific styling
        category_style = self.get_category_style(fast_food.category.name if fast_food.category else "General")
        
        header_frame.setStyleSheet(f"""
            QFrame {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {category_style['color1']}, stop:1 {category_style['color2']});
                border-radius: 10px 10px 0px 0px;
            }}
        """)
        
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(8, 3, 8, 3)  # Reduced margins for more space
        
        # Category icon
        icon_label = QLabel(category_style['icon'])
        icon_label.setStyleSheet("font-size: 16px; color: white;")
        header_layout.addWidget(icon_label)
        
        # Category name
        category_label = QLabel(fast_food.category.name if fast_food.category else "General")
        category_label.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 11px;
                font-weight: bold;
                text-transform: uppercase;
                letter-spacing: 1px;
            }
        """)
        header_layout.addWidget(category_label)
        
        header_layout.addStretch()
        
        # Availability indicator - clickable to quickly add item with qty 1
        if fast_food.is_available:
            status_btn = QPushButton("✓")
            status_btn.setFlat(True)
            status_btn.setCursor(Qt.PointingHandCursor)
            status_btn.setToolTip("Quick add (qty 1)")
            status_btn.setFixedSize(26, 22)
            status_btn.setStyleSheet("font-size: 14px; color: white; font-weight: bold; background: transparent; border: none;")
            header_layout.addWidget(status_btn)
            # Connect to quick add handler
            status_btn.clicked.connect(lambda checked, item=fast_food: self.quick_add_fast_food(item))
        
        layout.addWidget(header_frame)
        
        # Main content area
        content_frame = QFrame()
        content_frame.setStyleSheet("background-color: white; border-radius: 0px 0px 10px 10px;")
        content_layout = QVBoxLayout(content_frame)
        content_layout.setSpacing(6)  # Reduced spacing for more compact layout
        content_layout.setContentsMargins(10, 10, 10, 10)  # Reduced margins
        
        # Fast Food Name
        name_label = QLabel(fast_food.name)
        name_label.setStyleSheet("""
            QLabel {
                font-weight: bold; 
                font-size: 14px; 
                color: #2C3E50;
                line-height: 1.2;
            }
        """)
        name_label.setAlignment(Qt.AlignCenter)
        name_label.setWordWrap(True)
        name_label.setMaximumHeight(30)  # Reduced height for more space
        content_layout.addWidget(name_label)
        
        # Fast Food Image - only show if images are enabled
        # When show_images is False: skip entire image section, no path checking
        if self.show_images:
            image_label = QLabel()
            image_label.setFixedSize(120, 75)  # Smaller image for more compact layout
            image_label.setAlignment(Qt.AlignCenter)
            image_label.setStyleSheet("""
                QLabel {
                    border: 2px solid #E1E8ED;
                    border-radius: 8px;
                    background-color: #F8F9FA;
                }
            """)

            # Use category-specific default icon if no image
            default_icon = category_style['icon']

            # Only check image path if images are enabled
            if hasattr(fast_food, 'image_path') and fast_food.image_path and os.path.exists(fast_food.image_path):
                pixmap = QPixmap(fast_food.image_path)
                if not pixmap.isNull():
                    # Scale image to fit the card while maintaining aspect ratio
                    scaled_pixmap = pixmap.scaled(
                        120, 75,
                        Qt.KeepAspectRatio,
                        Qt.SmoothTransformation
                    )
                    image_label.setPixmap(scaled_pixmap)
                else:
                    image_label.setText(default_icon)
                    image_label.setStyleSheet(f"""
                        QLabel {{
                            font-size: 36px;
                            text-align: center;
                            border: 2px solid #E1E8ED;
                            border-radius: 8px;
                            background-color: #F8F9FA;
                        }}
                    """)
            else:
                image_label.setText(default_icon)
                image_label.setStyleSheet(f"""
                    QLabel {{
                        font-size: 36px;
                        text-align: center;
                        border: 2px solid #E1E8ED;
                        border-radius: 8px;
                        background-color: #F8F9FA;
                    }}
                """)

            content_layout.addWidget(image_label)
        
        # Fast Food Description (truncated for better layout)
        if fast_food.description:
            desc_text = fast_food.description[:45] + "..." if len(fast_food.description) > 45 else fast_food.description
            desc_label = QLabel(desc_text)
            desc_label.setStyleSheet("""
                QLabel {
                    font-size: 9px;
                    color: #7F8C8D;
                    line-height: 1.2;
                }
            """)
            desc_label.setWordWrap(True)
            desc_label.setAlignment(Qt.AlignCenter)
            desc_label.setMaximumHeight(20)  # Reduced height for more space
            content_layout.addWidget(desc_label)
        
        # Enhanced pricing section
        try:
            custom_sizes = self.session.query(FastFoodSize).filter_by(
                fast_food_menu_item_id=fast_food.id
            ).all()
            
            if custom_sizes:
                price_frame = QFrame()
                price_frame.setStyleSheet("""
                    QFrame {
                        background-color: #F8F9FA;
                        border: 1px solid #E1E8ED;
                        border-radius: 6px;
                        padding: 5px;
                    }
                """)
                price_layout = QVBoxLayout(price_frame)
                price_layout.setSpacing(2)
                
                price_title = QLabel("Available Sizes:")
                price_title.setStyleSheet("font-size: 9px; font-weight: bold; color: #7F8C8D;")
                price_layout.addWidget(price_title)
                
                for i, size in enumerate(custom_sizes):
                    if i < 2:  # Limit to 2 sizes for better layout
                        size_layout = QHBoxLayout()
                        size_name = QLabel(f"{size.size_name}:")
                        size_name.setStyleSheet("font-size: 9px; color: #2C3E50; font-weight: bold;")
                        size_price = QLabel(f"Rs. {size.base_price:.2f}")
                        size_price.setStyleSheet("font-size: 9px; color: #27AE60; font-weight: bold;")
                        
                        size_layout.addWidget(size_name)
                        size_layout.addStretch()
                        size_layout.addWidget(size_price)
                        price_layout.addLayout(size_layout)
                
                content_layout.addWidget(price_frame)
            else:
                # Show base price with enhanced styling
                price_frame = QFrame()
                price_frame.setStyleSheet("""
                    QFrame {
                        background-color: #F8F9FA;
                        border: 1px solid #E1E8ED;
                        border-radius: 6px;
                        padding: 8px;
                    }
                """)
                price_layout = QVBoxLayout(price_frame)
                
                price_label = QLabel(f"Rs. {fast_food.base_price:.2f}")
                price_label.setStyleSheet("""
                    QLabel {
                        font-size: 16px;
                        font-weight: bold;
                        color: #27AE60;
                        text-align: center;
                    }
                """)
                price_label.setAlignment(Qt.AlignCenter)
                price_layout.addWidget(price_label)
                
                content_layout.addWidget(price_frame)
                
        except Exception as e:
            logger.error(f"Error loading sizes for pricing: {e}")
            # Fallback to base price
            price_frame = QFrame()
            price_frame.setStyleSheet("""
                QFrame {
                    background-color: #F8F9FA;
                    border: 1px solid #E1E8ED;
                    border-radius: 6px;
                    padding: 8px;
                }
            """)
            price_layout = QVBoxLayout(price_frame)
            
            price_label = QLabel(f"Rs. {fast_food.base_price:.2f}")
            price_label.setStyleSheet("""
                QLabel {
                    font-size: 16px;
                    font-weight: bold;
                    color: #27AE60;
                    text-align: center;
                }
            """)
            price_label.setAlignment(Qt.AlignCenter)
            price_layout.addWidget(price_label)
            
            content_layout.addWidget(price_frame)
        
        layout.addWidget(content_frame)
        
        # Enhanced Add to Order Button
        add_btn = QPushButton("🛒 Add to Order")
        add_btn.clicked.connect(lambda: self.add_fast_food_to_order(fast_food))
        add_btn.setFixedHeight(35)  # Reduced height for more space
        add_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #27AE60, stop:1 #229954);
                color: white;
                border: none;
                padding: 10px;
                border-radius: 8px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #229954, stop:1 #1E8449);
            }
            QPushButton:pressed {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #1E8449, stop:1 #196F3D);
            }
        """)
        layout.addWidget(add_btn)
        
        card.setLayout(layout)
        return card
    
    def create_fast_food_card_optimized(self, product_data):
        """Create an optimized fast food card widget using pre-loaded data"""
        try:
            fast_food = product_data['fast_food']
            custom_sizes = product_data.get('sizes', [])
            category = product_data.get('category')
            
            if not fast_food:
                logger.error("No fast_food data provided")
                return None
                
            card = QFrame()
            card.setFrameStyle(QFrame.NoFrame)
            card.setFixedSize(180, 280)
            card.setStyleSheet("""
                QFrame {
                    background-color: white;
                    border: 2px solid #E1E8ED;
                    border-radius: 12px;
                    padding: 0px;
                }
                QFrame:hover {
                    border-color: #3498DB;
                    background-color: #F8F9FA;
                    transform: translateY(-2px);
                }
            """)
            
            layout = QVBoxLayout()
            layout.setSpacing(0)
            layout.setContentsMargins(0, 0, 0, 0)
            
            # Category-specific header with gradient
            header_frame = QFrame()
            header_frame.setFixedHeight(35)
            
            # Get category-specific styling
            category_style = self.get_category_style(category.name if category else "General")
            
            header_frame.setStyleSheet(f"""
                QFrame {{
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                        stop:0 {category_style['color1']}, stop:1 {category_style['color2']});
                    border-radius: 10px 10px 0px 0px;
                }}
            """)
            
            header_layout = QHBoxLayout(header_frame)
            header_layout.setContentsMargins(8, 3, 8, 3)
            
            # Category icon
            icon_label = QLabel(category_style['icon'])
            icon_label.setStyleSheet("font-size: 16px; color: white;")
            header_layout.addWidget(icon_label)
            
            # Category name
            category_label = QLabel(category.name if category else "General")
            category_label.setStyleSheet("""
                QLabel {
                    color: white;
                    font-size: 11px;
                    font-weight: bold;
                    text-transform: uppercase;
                    letter-spacing: 1px;
                }
            """)
            header_layout.addWidget(category_label)
            
            header_layout.addStretch()
            
            # Availability indicator - clickable to quickly add item with qty 1
            if fast_food.is_available:
                status_btn = QPushButton("✓")
                status_btn.setFlat(True)
                status_btn.setCursor(Qt.PointingHandCursor)
                status_btn.setToolTip("Quick add (qty 1)")
                status_btn.setFixedSize(26, 22)
                status_btn.setStyleSheet("font-size: 14px; color: white; font-weight: bold; background: transparent; border: none;")
                header_layout.addWidget(status_btn)
                status_btn.clicked.connect(lambda checked, item=fast_food: self.quick_add_fast_food(item))
            
            layout.addWidget(header_frame)
            
            # Main content area
            content_frame = QFrame()
            content_frame.setStyleSheet("background-color: white; border-radius: 0px 0px 10px 10px;")
            content_layout = QVBoxLayout(content_frame)
            content_layout.setSpacing(6)
            content_layout.setContentsMargins(10, 10, 10, 10)
            
            # Fast Food Name
            name_label = QLabel(fast_food.name)
            name_label.setStyleSheet("""
                QLabel {
                    font-weight: bold; 
                    font-size: 14px; 
                    color: #2C3E50;
                    line-height: 1.2;
                }
            """)
            name_label.setAlignment(Qt.AlignCenter)
            name_label.setWordWrap(True)
            name_label.setMaximumHeight(30)
            content_layout.addWidget(name_label)
            
            # Fast Food Image - only show if images are enabled
            # When show_images is False: skip entire image section, no path checking
            if self.show_images:
                image_label = QLabel()
                image_label.setFixedSize(120, 75)
                image_label.setAlignment(Qt.AlignCenter)
                image_label.setStyleSheet("""
                    QLabel {
                        border: 2px solid #E1E8ED;
                        border-radius: 8px;
                        background-color: #F8F9FA;
                    }
                """)

                # Use category-specific default icon if no image
                default_icon = category_style['icon']

                # Only check image path if images are enabled
                if hasattr(fast_food, 'image_path') and fast_food.image_path and os.path.exists(fast_food.image_path):
                    pixmap = QPixmap(fast_food.image_path)
                    if not pixmap.isNull():
                        # Scale image to fit the card while maintaining aspect ratio
                        scaled_pixmap = pixmap.scaled(
                            120, 75,
                            Qt.KeepAspectRatio,
                            Qt.SmoothTransformation
                        )
                        image_label.setPixmap(scaled_pixmap)
                    else:
                        image_label.setText(default_icon)
                        image_label.setStyleSheet(f"""
                            QLabel {{
                                font-size: 36px;
                                text-align: center;
                                border: 2px solid #E1E8ED;
                                border-radius: 8px;
                                background-color: #F8F9FA;
                            }}
                        """)
            else:
                image_label.setText(default_icon)
                image_label.setStyleSheet(f"""
                    QLabel {{
                        font-size: 36px;
                        text-align: center;
                        border: 2px solid #E1E8ED;
                        border-radius: 8px;
                        background-color: #F8F9FA;
                    }}
                """)
            
            content_layout.addWidget(image_label)
            
            # Fast Food Description (truncated for better layout)
            if fast_food.description:
                desc_text = fast_food.description[:45] + "..." if len(fast_food.description) > 45 else fast_food.description
                desc_label = QLabel(desc_text)
                desc_label.setStyleSheet("""
                    QLabel {
                        font-size: 9px;
                        color: #7F8C8D;
                        line-height: 1.2;
                    }
                """)
                desc_label.setWordWrap(True)
                desc_label.setAlignment(Qt.AlignCenter)
                desc_label.setMaximumHeight(20)
                content_layout.addWidget(desc_label)
            
            # Enhanced pricing section using pre-loaded sizes
            try:
                if custom_sizes:
                    price_frame = QFrame()
                    price_frame.setStyleSheet("""
                        QFrame {
                            background-color: #F8F9FA;
                            border: 1px solid #E1E8ED;
                            border-radius: 6px;
                            padding: 5px;
                        }
                    """)
                    price_layout = QVBoxLayout(price_frame)
                    price_layout.setSpacing(2)
                    
                    price_title = QLabel("Available Sizes:")
                    price_title.setStyleSheet("font-size: 9px; font-weight: bold; color: #7F8C8D;")
                    price_layout.addWidget(price_title)
                    
                    for i, size in enumerate(custom_sizes):
                        if i < 2:  # Limit to 2 sizes for better layout
                            size_layout = QHBoxLayout()
                            size_name = QLabel(f"{size.size_name}:")
                            size_name.setStyleSheet("font-size: 9px; color: #2C3E50; font-weight: bold;")
                            size_price = QLabel(f"Rs. {size.base_price:.2f}")
                            size_price.setStyleSheet("font-size: 9px; color: #27AE60; font-weight: bold;")
                            
                            size_layout.addWidget(size_name)
                            size_layout.addStretch()
                            size_layout.addWidget(size_price)
                            price_layout.addLayout(size_layout)
                    
                    content_layout.addWidget(price_frame)
                else:
                    # Show base price with enhanced styling
                    price_frame = QFrame()
                    price_frame.setStyleSheet("""
                        QFrame {
                            background-color: #F8F9FA;
                            border: 1px solid #E1E8ED;
                            border-radius: 6px;
                            padding: 8px;
                        }
                    """)
                    price_layout = QHBoxLayout(price_frame)
                    
                    price_label = QLabel(f"Rs. {fast_food.base_price:.2f}")
                    price_label.setStyleSheet("""
                        QLabel {
                            font-size: 14px;
                            font-weight: bold;
                            color: #27AE60;
                        }
                    """)
                    price_layout.addWidget(price_label)
                    
                    content_layout.addWidget(price_frame)
                    
            except Exception as e:
                logger.error(f"Error creating pricing section: {e}")
            
            # Add to Order Button with enhanced styling
            add_button = QPushButton("➕ Add to Order")
            add_button.setStyleSheet("""
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 #27AE60, stop:1 #229954);
                    color: white;
                    border: none;
                    border-radius: 6px;
                    padding: 8px;
                    font-weight: bold;
                    font-size: 12px;
                }
                QPushButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 #229954, stop:1 #1E8449);
                }
                QPushButton:pressed {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 #1E8449, stop:1 #196F3D);
                }
            """)
            add_button.clicked.connect(lambda checked, item=fast_food: self.add_fast_food_to_order(item))
            content_layout.addWidget(add_button)
            
            layout.addWidget(content_frame)
            card.setLayout(layout)
            
            return card
            
        except Exception as e:
            logger.error(f"Error creating optimized card: {e}")
            return None
    
    def get_category_style(self, category_name):
        """Get category-specific styling information"""
        category_styles = {
            'Burgers': {
                'icon': '🍔',
                'color1': '#E74C3C',
                'color2': '#C0392B'
            },
            'Pizzas': {
                'icon': '🍕',
                'color1': '#F39C12',
                'color2': '#E67E22'
            },
            'Sandwiches': {
                'icon': '🥪',
                'color1': '#8E44AD',
                'color2': '#7D3C98'
            },
            'Sides': {
                'icon': '🍟',
                'color1': '#F1C40F',
                'color2': '#D4AC0D'
            },
            'Beverages': {
                'icon': '🥤',
                'color1': '#3498DB',
                'color2': '#2980B9'
            },
            'Desserts': {
                'icon': '🍰',
                'color1': '#E91E63',
                'color2': '#C2185B'
            },
            'Salads': {
                'icon': '🥗',
                'color1': '#27AE60',
                'color2': '#229954'
            },
            'Wings': {
                'icon': '🍗',
                'color1': '#FF5722',
                'color2': '#E64A19'
            },
            'Tacos': {
                'icon': '🌮',
                'color1': '#FF9800',
                'color2': '#F57C00'
            },
            'Breakfast': {
                'icon': '🥞',
                'color1': '#795548',
                'color2': '#6D4C41'
            }
        }
        
        return category_styles.get(category_name, {
            'icon': '🍽️',
            'color1': '#95A5A6',
            'color2': '#7F8C8D'
        })
        
    def load_deals(self):
        """Load deals into list with images"""
        try:
            deals = self.session.query(FastFoodDeal).filter_by(is_active=True).all()
            self.deals_list.clear()
            
            for deal in deals:
                # Create detailed deal description
                items_text = ", ".join([f"{item.quantity}x {item.fast_food_menu_item.name if item.fast_food_menu_item else 'Unknown'}" 
                                      for item in deal.deal_items])
                
                deal_text = f"{deal.name} - Rs. {deal.deal_price:.2f} (Save Rs. {deal.original_price - deal.deal_price:.2f})"
                if items_text:
                    deal_text += f"\nIncludes: {items_text}"
                
                # Create list item with image
                item = QListWidgetItem()
                item.setData(Qt.UserRole, deal)
                
                # Set image if available
                if deal.image_path and os.path.exists(deal.image_path):
                    pixmap = QPixmap(deal.image_path)
                    if not pixmap.isNull():
                        scaled_pixmap = pixmap.scaled(100, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                        item.setIcon(QIcon(scaled_pixmap))
                
                # Set text
                item.setText(deal_text)
                self.deals_list.addItem(item)
                
        except Exception as e:
            logger.error(f"Error loading deals: {e}")
            
    def load_fast_food_for_custom(self):
        """Load fast foods for custom order"""
        try:
            fast_foods = self.session.query(FastFoodMenuItem).filter_by(is_available=True).all()
            for fast_food in fast_foods:
                self.custom_fast_food_combo.addItem(fast_food.name, fast_food.id)
        except Exception as e:
            logger.error(f"Error loading fast foods for custom order: {e}")
            
    def add_fast_food_to_order(self, fast_food):
        """Add a fast food to the order"""
        dialog = OrderItemDialog(fast_food, self.session, self)
        if dialog.exec_() == QDialog.Accepted:
            order_data = dialog.get_order_item_data()
            self.add_item_to_order(order_data)

    def quick_add_fast_food(self, fast_food):
        """Quickly add a fast food item with quantity 1.

        Preference: use first available custom size (if any) otherwise use standard base price.
        """
        try:
            # Try to fetch custom sizes for this item
            try:
                sizes = self.session.query(FastFoodSize).filter_by(fast_food_menu_item_id=fast_food.id).all()
            except Exception:
                sizes = []

            if sizes:
                size_obj = sizes[0]
                unit_price = size_obj.base_price
                size_name = size_obj.size_name
            else:
                unit_price = getattr(fast_food, 'base_price', 0.0)
                size_name = 'Standard'

            order_data = {
                'menu_item': fast_food,
                'menu_item_id': fast_food.id,
                'size': size_name,
                'quantity': 1,
                'custom_instructions': '',
                'unit_price': unit_price,
                'total_price': unit_price * 1,
                'not_discounted': getattr(fast_food, 'not_discounted', False)
            }

            self.add_item_to_order(order_data)
        except Exception as e:
            logger.error(f"Error quick-adding fast food item: {e}")
        
    def add_deal_to_order(self):
        """Add a deal to the order as a single line item with deal price"""
        current_item = self.deals_list.currentItem()
        if current_item:
            deal = current_item.data(Qt.UserRole)
            
            try:
                # Get all items in the deal to calculate original total
                deal_items = self.session.query(FastFoodDealItem).filter_by(deal_id=deal.id).all()
                
                if not deal_items:
                    QMessageBox.warning(self, "Warning", "This deal has no items!")
                    return
                
                # Calculate original total price of all items in the deal
                original_total = 0.0
                items_description = []
                
                for deal_item in deal_items:
                    if deal_item.fast_food_menu_item:
                        item_price = deal_item.fast_food_menu_item.base_price * deal_item.quantity
                        original_total += item_price
                        items_description.append(f"{deal_item.quantity}x {deal_item.fast_food_menu_item.name}")
                
                # Create a single order item representing the entire deal
                deal_description = f"Deal: {deal.name} ({', '.join(items_description)})"
                
                order_data = {
                    'menu_item': deal,  # Store the deal object
                    'menu_item_id': deal.id,  # Use deal ID
                    'size': 'Deal Package',
                    'quantity': 1,
                    'custom_instructions': deal_description,
                    'unit_price': deal.deal_price,  # Use the deal price
                    'total_price': deal.deal_price,  # Total is the same as deal price
                    'is_deal': True,  # Flag to identify this is a deal
                    'not_discounted': False,  # Deals receive order-level discount
                    'original_price': original_total,  # Store original total for reference
                    'deal_discount': original_total - deal.deal_price,  # Calculate discount amount
                    'deal_id': deal.id  # Store the actual deal ID for retrieval
                }
                
                # Add the deal to the order
                self.add_item_to_order(order_data)
                
                QMessageBox.information(self, "Success", f"Deal '{deal.name}' added to order!\nOriginal Price: Rs. {original_total:.2f}\nDeal Price: Rs. {deal.deal_price:.2f}\nYou Save: Rs. {original_total - deal.deal_price:.2f}")
                
            except Exception as e:
                logger.error(f"Error adding deal to order: {e}")
                QMessageBox.critical(self, "Error", f"Failed to add deal to order: {e}")
        else:
            QMessageBox.warning(self, "Warning", "Please select a deal first!")
            
    def add_custom_to_order(self):
        """Add custom order to the order"""
        fast_food_id = self.custom_fast_food_combo.currentData()
        if not fast_food_id:
            QMessageBox.warning(self, "Warning", "Please select a fast food item!")
            return
            
        fast_food = self.session.query(FastFoodMenuItem).filter_by(id=fast_food_id).first()
        if not fast_food:
            QMessageBox.warning(self, "Warning", "Selected fast food not found!")
            return
            
        size = self.custom_size_combo.currentText()
        quantity = self.custom_qty_spin.value()
        instructions = self.custom_instructions.toPlainText().strip()
        
        # Get price based on size
        unit_price = getattr(fast_food, f'base_price_{size.lower()}', fast_food.base_price)
        
        order_data = {
            'menu_item': fast_food,
            'menu_item_id': getattr(fast_food, 'id', None),
            'size': size,
            'quantity': quantity,
            'custom_instructions': instructions,
            'special_instructions': instructions,
            'unit_price': unit_price,
            'total_price': unit_price * quantity,
            'not_discounted': getattr(fast_food, 'not_discounted', False)
        }
        
        self.add_item_to_order(order_data)
        
    def _items_match(self, existing, new_data):
        """Check if two order items are the same (can be merged)."""
        if existing.get('is_deal') != new_data.get('is_deal'):
            return False
        if new_data.get('is_deal'):
            return (existing.get('deal_id') == new_data.get('deal_id') and
                    (existing.get('custom_instructions') or '').strip() == (new_data.get('custom_instructions') or '').strip())
        # Regular item: same menu_item_id, size, and custom_instructions
        return (
            existing.get('menu_item_id') == new_data.get('menu_item_id') and
            (existing.get('size') or '') == (new_data.get('size') or '') and
            (existing.get('custom_instructions') or '').strip() == (new_data.get('custom_instructions') or '').strip()
        )

    def add_item_to_order(self, order_data):
        """Add an item to the current order. If same item exists, merge by increasing quantity."""
        for i, existing in enumerate(self.current_order_items):
            if self._items_match(existing, order_data):
                # Merge: add quantities and recalculate total
                existing['quantity'] = existing['quantity'] + order_data.get('quantity', 1)
                unit_price = existing.get('unit_price') or order_data.get('unit_price', 0.0)
                existing['total_price'] = unit_price * existing['quantity']
                self.update_order_table()
                self.update_order_summary()
                return
        self.current_order_items.append(order_data)
        self.update_order_table()
        self.update_order_summary()
        
    def update_order_table(self):
        """Update the order table display - Concise version"""
        self.order_table.setRowCount(len(self.current_order_items))
        
        for row, item in enumerate(self.current_order_items):
            # Item Name - Simplified, no savings info
            if item.get('is_deal', False):
                item_name = f"🎯 {item['menu_item'].name}"
            else:
                item_name = item['menu_item'].name
            
            self.order_table.setItem(row, 0, QTableWidgetItem(item_name))
            
            # Quantity
            self.order_table.setItem(row, 1, QTableWidgetItem(str(item['quantity'])))
            
            # Price - Just current price, no "was" info
            price_text = f"Rs. {item['total_price']:.2f}"
            self.order_table.setItem(row, 2, QTableWidgetItem(price_text))
            
            # Actions
            actions_widget = QWidget()
            actions_layout = QHBoxLayout()
            actions_layout.setContentsMargins(2, 2, 2, 2)
            
            remove_btn = QPushButton("🗑️")
            remove_btn.setFixedSize(25, 20)
            remove_btn.setStyleSheet("""
                QPushButton {
                    background-color: #E74C3C;
                    color: white;
                    border: none;
                    border-radius: 3px;
                    font-size: 10px;
                }
                QPushButton:hover {
                    background-color: #C0392B;
                }
            """)
            remove_btn.clicked.connect(lambda checked, row=row: self.remove_item_from_order(row))
            
            actions_layout.addWidget(remove_btn)
            actions_layout.addStretch()
            actions_widget.setLayout(actions_layout)
            
            self.order_table.setCellWidget(row, 3, actions_widget)
        
    def remove_item_from_order(self, row):
        """Remove an item from the order"""
        if 0 <= row < len(self.current_order_items):
            del self.current_order_items[row]
            self.update_order_table()
            self.update_order_summary()
        
    def clear_order(self):
        """Clear the current order"""
        reply = QMessageBox.question(
            self, "Confirm Clear", 
            "Are you sure you want to clear the entire order?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.current_order_items.clear()
            self.discount_percentage_input.setValue(0.0)  # Reset discount percentage
            self.fixed_discount_input.setValue(0.0)  # Reset fixed discount
            self.additional_charges_input.setValue(0.0)  # Reset additional charges
            self.delivery_fee_input.setValue(0.0)  # Reset delivery fee
            
            # Reset customer selection, table, waiter and payment method
            self.customer_input.clear()
            try:
                self.customer_phone_input.clear()
                self.customer_address_input.clear()
                self.save_customer_checkbox.setChecked(False)
            except Exception:
                pass
            self.waiter_input.clear()
            if hasattr(self, "delivery_boy_phone_input"):
                self.delivery_boy_phone_input.clear()
            self.table_combo.setCurrentIndex(0)
            self.payment_method_combo.setCurrentText("💵 Cash")  # Reset to cash
            self.order_type_combo.setCurrentText("🍽️ Dine In")  # Reset to dine in
            
            self.update_order_table()
            self.update_order_summary()
            QMessageBox.information(self, "Success", "Order cleared successfully!")
            
    def process_order(self):
        """Process the order and print kitchen receipt"""
        # If an existing order is loaded for edit/reopen, update it instead of creating a new one
        if getattr(self, "_editing_fast_food_order_id", None):
            return self.process_existing_order()

        if not self.current_order_items:
            QMessageBox.warning(self, "Warning", "Please add items to the order first!")
            return
            
        try:
            # Ensure customer fields are synced if user selected from suggestions
            try:
                self.autofill_customer_fields_from_selection()
            except Exception:
                pass

            # Customer (inline fields)
            customer_name, customer_phone, customer_address, save_customer = self.get_customer_fields_for_order()
            customer_id = None
            
            # Temporary order number; after flush we will use short sequential order number like 001, 002...
            order_number = f"TMP{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
            
            subtotal = sum(item['total_price'] for item in self.current_order_items)
            discountable_subtotal = sum(
                item['total_price'] for item in self.current_order_items
                if not item.get('not_discounted', False)
            )
            tax_amount = subtotal * 0.15 if self.tax_checkbox.isChecked() else 0.0
            
            # Get percentage discount (applied only to discountable items)
            discount_percentage = self.discount_percentage_input.value()
            percentage_discount_amount = (discountable_subtotal * discount_percentage) / 100
            
            # Get fixed discount (capped at discountable subtotal)
            fixed_discount_amount = min(
                self.fixed_discount_input.value(),
                discountable_subtotal
            )
            
            # Apply the greater of percentage discount or fixed discount
            discount_amount = max(percentage_discount_amount, fixed_discount_amount)
            
            # Get selected order type and delivery fee
            order_type = self.order_type_combo.currentData()
            delivery_fee = 0.0
            if order_type == "delivery":
                delivery_fee = self.delivery_fee_input.value()
            
            # Get selected payment method
            payment_method = self.payment_method_combo.currentData()
            
            # Validate credit sales require a customer
            if payment_method == 'credit' and not save_customer:
                QMessageBox.warning(self, "Customer Required", "Credit sales require a saved customer. Please enable 'Save Customer' and enter name/phone.")
                return

            if save_customer:
                if not customer_name or not customer_phone:
                    QMessageBox.warning(self, "Customer Required", "To save customer, please enter customer name and phone.")
                    return
                # Save/update customer inline
                customer_id = self.get_or_create_customer_id_inline(customer_name, customer_phone, customer_address)
            
            # Get additional charges
            additional_charges = self.additional_charges_input.value()
            
            # Calculate total including delivery fee and additional charges
            total_amount = subtotal + tax_amount - discount_amount + delivery_fee + additional_charges
            
            # Get table assignment for dine-in, waiter/delivery boy for dine-in/delivery
            table_id = None
            waiter_name = None
            delivery_boy_phone = None
            if order_type == "dine_in":
                table_id = self.get_selected_table_id()
                waiter_name = self.waiter_input.text().strip() or None
            elif order_type == "delivery":
                waiter_name = self.waiter_input.text().strip() or None
                delivery_boy_phone = self.delivery_boy_phone_input.text().strip() or None

            order = FastFoodOrder(
                order_number=order_number,
                customer_id=customer_id,
                customer_name=customer_name or None,
                customer_phone=customer_phone or None,
                customer_address=customer_address or None,
                table_id=table_id,
                order_status='pending',
                order_type=order_type,
                waiter_name=waiter_name,
                delivery_boy_phone=delivery_boy_phone,
                subtotal=subtotal,
                tax_amount=tax_amount,
                discount_percentage=discount_percentage,
                discount_amount=discount_amount,
                additional_charges=additional_charges,
                delivery_fee=delivery_fee,
                total_amount=total_amount,
                total_cost=0.0,
                profit_amount=0.0,
                inventory_applied=False,
                payment_method=payment_method,
                payment_status='pending',
                created_at=datetime.now()
            )
            
            self.session.add(order)
            self.session.flush()  # Get the order ID

            # Daily-reset order number for billing: YYMMDD-001, 002... resets to 1 each new day
            try:
                from datetime import date
                today = date.today()
                count = (self.session.query(func.count(FastFoodOrder.id))
                         .filter(func.date(FastFoodOrder.created_at) == today)
                         .scalar() or 0)
                order.order_number = f"{today.strftime('%y%m%d')}-{count:03d}"
                self.session.flush()
            except Exception as e:
                logger.warning(f"Daily order number failed, using fallback: {e}")
                try:
                    order.order_number = str(int(order.id)).zfill(3)
                    self.session.flush()
                except Exception:
                    pass
            
            # Create order items
            created_order_items = []
            for item_data in self.current_order_items:
                if item_data.get('is_deal', False):
                    # This is a deal item - create a special order item
                    order_item = FastFoodOrderItem(
                        order_id=order.id,
                        fast_food_menu_item_id=None,  # No specific menu item for deals
                        size='Deal Package',
                        quantity=item_data['quantity'],
                        unit_price=item_data['unit_price'],
                        total_price=item_data['total_price'],
                        custom_instructions=item_data['custom_instructions']
                    )
                    # Store deal information in custom_instructions for receipt generation
                    deal_info = f"DEAL_ID:{item_data['deal_id']}|ORIGINAL_PRICE:{item_data['original_price']}|DEAL_PRICE:{item_data['unit_price']}"
                    order_item.custom_instructions = f"{item_data['custom_instructions']} | {deal_info}"
                else:
                    # Regular menu item
                    order_item = FastFoodOrderItem(
                        order_id=order.id,
                        fast_food_menu_item_id=item_data['menu_item_id'],
                        size=item_data['size'],
                        quantity=item_data['quantity'],
                        unit_price=item_data['unit_price'],
                        total_price=item_data['total_price'],
                        custom_instructions=item_data.get('custom_instructions', '')
                    )
                
                self.session.add(order_item)
                created_order_items.append(order_item)
            
            # Flush so order items exist for queries and cost calculation
            self.session.flush()

            # Compute ingredient-based costs and store on order/items (no stock deduction here)
            order.order_items = created_order_items
            requirements_total = self._compute_order_costs(order)

            # Apply ingredient stock deduction at the time of sale/order processing (covers deals too).
            # This prevents cases where orders are never "marked paid" but inventory must still decrease.
            # Deduction is protected by `inventory_applied` to avoid double-minusing later.
            if not getattr(order, 'inventory_applied', False):
                self._deduct_ingredient_stock(requirements_total)
                order.inventory_applied = True

            self.session.commit()

            # Mark table as occupied if a dine-in table was selected
            if table_id:
                self._update_table_status(table_id, 'occupied', order.id)

            # Create corresponding Sale record for sales tracking (in separate session)
            self.create_sale_record_separate_session(order)
            
            # Print receipts based on checkbox settings
            
            if self.kitchen_receipt_checkbox.isChecked():
                self.print_receipt(order)  # Kitchen receipt
            
            if self.payment_receipt_checkbox.isChecked():
                self.print_payment_receipt(order)  # Payment receipt
            # Clear current order
            self.current_order_items.clear()
            self.update_order_table()
            self.update_order_summary()
            
            # Reset discount inputs and charges
            self.discount_percentage_input.setValue(0.0)
            self.fixed_discount_input.setValue(0.0)
            self.additional_charges_input.setValue(0.0)
            self.delivery_fee_input.setValue(0.0)  # Reset delivery fee
            
            # Reset customer selection, table, waiter and payment method
            self.customer_input.clear()
            if hasattr(self, "customer_phone_input"):
                self.customer_phone_input.clear()
            if hasattr(self, "customer_address_input"):
                self.customer_address_input.clear()
            if hasattr(self, "save_customer_checkbox"):
                self.save_customer_checkbox.setChecked(False)
            self.waiter_input.clear()
            if hasattr(self, "delivery_boy_phone_input"):
                self.delivery_boy_phone_input.clear()
            self.table_combo.setCurrentIndex(0)
            self.payment_method_combo.setCurrentText("💵 Cash")  # Reset to cash
            self.order_type_combo.setCurrentText("🍽️ Dine In")  # Reset to dine in
            
            # Create success message based on which receipts were printed
            receipt_messages = []
            if self.kitchen_receipt_checkbox.isChecked():
                receipt_messages.append("kitchen receipt")
            if self.payment_receipt_checkbox.isChecked():
                receipt_messages.append("payment receipt")
            
            if receipt_messages:
                receipt_text = " and ".join(receipt_messages) + " printed"
            else:
                receipt_text = "processed (no receipts printed)"
            
            QMessageBox.information(self, "Success", f"Order #{order.order_number} processed successfully! {receipt_text}.")

            # Refresh views immediately (active orders + history) so UI updates without waiting for timers
            try:
                self.refresh_orders()
            except Exception:
                pass
            try:
                self.filter_orders(keep_page=True)
            except Exception:
                try:
                    self.filter_orders()
                except Exception:
                    pass
            
        except Exception as e:
            logger.error(f"Error creating order: {e}")
            QMessageBox.critical(self, "Error", f"Failed to create order: {e}")
            self.session.rollback()

    def ensure_sale_record(self, order: FastFoodOrder):
        """Create a Sale record if missing (avoid duplicates)."""
        try:
            if not order or not getattr(order, "order_number", None):
                return
            existing = self.session.query(Sale).filter(Sale.fast_food_order_number == order.order_number).first()
            if existing:
                return
            self.create_sale_record_separate_session(order)
        except Exception as e:
            logger.error(f"Error ensuring sale record: {e}")

    def process_existing_order(self):
        """
        Update an existing fast food order (typically created from waiter app) and continue processing in POS.
        This keeps the same order number and updates items/totals, then creates Sale record if missing.
        """
        if not self.current_order_items:
            QMessageBox.warning(self, "Warning", "Please add items to the order first!")
            return

        try:
            # Ensure customer fields are synced if user selected from suggestions
            try:
                self.autofill_customer_fields_from_selection()
            except Exception:
                pass

            order_id = self._editing_fast_food_order_id
            order = self.session.query(FastFoodOrder).options(selectinload(FastFoodOrder.order_items)).filter_by(id=order_id).first()
            if not order:
                QMessageBox.warning(self, "Not Found", "Order no longer exists.")
                self._editing_fast_food_order_id = None
                return

            if getattr(order, "payment_status", None) == "paid":
                QMessageBox.warning(self, "Not Allowed", "Paid orders cannot be edited.")
                return

            # Update fields (similar to new order logic but keep order_number)
            customer_name, customer_phone, customer_address, save_customer = self.get_customer_fields_for_order()
            customer_id = None
            subtotal = sum(item['total_price'] for item in self.current_order_items)
            discountable_subtotal = self._get_discountable_subtotal()
            tax_amount = subtotal * 0.15 if self.tax_checkbox.isChecked() else 0.0

            discount_percentage = self.discount_percentage_input.value()
            percentage_discount_amount = (discountable_subtotal * discount_percentage) / 100
            fixed_discount_amount = min(self.fixed_discount_input.value(), discountable_subtotal)
            discount_amount = max(percentage_discount_amount, fixed_discount_amount)

            order_type = self.order_type_combo.currentData()
            delivery_fee = self.delivery_fee_input.value() if order_type == "delivery" else 0.0
            payment_method = self.payment_method_combo.currentData()

            if payment_method == 'credit' and not save_customer:
                QMessageBox.warning(self, "Customer Required", "Credit sales require a saved customer. Please enable 'Save Customer' and enter name/phone.")
                return

            if save_customer:
                if not customer_name or not customer_phone:
                    QMessageBox.warning(self, "Customer Required", "To save customer, please enter customer name and phone.")
                    return
                customer_id = self.get_or_create_customer_id_inline(customer_name, customer_phone, customer_address)

            additional_charges = self.additional_charges_input.value()
            total_amount = subtotal + tax_amount - discount_amount + delivery_fee + additional_charges

            table_id = None
            waiter_name = None
            delivery_boy_phone = None
            if order_type == "dine_in":
                table_id = self.get_selected_table_id()
                waiter_name = self.waiter_input.text().strip() or None
            elif order_type == "delivery":
                waiter_name = self.waiter_input.text().strip() or None
                delivery_boy_phone = self.delivery_boy_phone_input.text().strip() or None

            order.customer_id = customer_id
            order.customer_name = customer_name or None
            order.customer_phone = customer_phone or None
            order.customer_address = customer_address or None
            order.table_id = table_id
            order.order_type = order_type
            order.waiter_name = waiter_name
            order.delivery_boy_phone = delivery_boy_phone
            order.subtotal = subtotal
            order.tax_amount = tax_amount
            order.discount_percentage = discount_percentage
            order.discount_amount = discount_amount
            order.additional_charges = additional_charges
            order.delivery_fee = delivery_fee
            order.total_amount = total_amount
            order.payment_method = payment_method
            order.payment_status = getattr(order, "payment_status", "pending") or "pending"

            # Replace items
            self.session.query(FastFoodOrderItem).filter(FastFoodOrderItem.order_id == order.id).delete(synchronize_session=False)
            self.session.flush()

            created_items = []
            for item_data in self.current_order_items:
                if item_data.get('is_deal', False):
                    order_item = FastFoodOrderItem(
                        order_id=order.id,
                        fast_food_menu_item_id=None,
                        size='Deal Package',
                        quantity=item_data['quantity'],
                        unit_price=item_data['unit_price'],
                        total_price=item_data['total_price'],
                        custom_instructions=item_data.get('custom_instructions', '')
                    )
                    deal_id = item_data.get('deal_id')
                    if deal_id:
                        deal_info = f"DEAL_ID:{deal_id}"
                        if deal_info not in (order_item.custom_instructions or ""):
                            order_item.custom_instructions = (order_item.custom_instructions or "").strip()
                            order_item.custom_instructions = (order_item.custom_instructions + (" | " if order_item.custom_instructions else "") + deal_info)
                else:
                    order_item = FastFoodOrderItem(
                        order_id=order.id,
                        fast_food_menu_item_id=item_data['menu_item_id'],
                        size=item_data['size'],
                        quantity=item_data['quantity'],
                        unit_price=item_data['unit_price'],
                        total_price=item_data['total_price'],
                        custom_instructions=item_data.get('custom_instructions', '')
                    )
                self.session.add(order_item)
                created_items.append(order_item)

            self.session.flush()

            # Mark table occupied if needed
            if table_id:
                self._update_table_status(table_id, 'occupied', order.id)

            # Create sale record if missing (for waiter-created orders)
            self.session.commit()
            self.ensure_sale_record(order)

            # Refresh UI + clear edit state
            QMessageBox.information(self, "Updated", f"Order #{order.order_number} updated successfully and is ready to be processed further in POS.")
            self._editing_fast_food_order_id = None
            self.current_order_items.clear()
            self.update_order_table()
            self.update_order_summary()
            self.discount_percentage_input.setValue(0.0)
            self.fixed_discount_input.setValue(0.0)
            self.additional_charges_input.setValue(0.0)
            self.delivery_fee_input.setValue(0.0)
            self.customer_input.clear()
            if hasattr(self, "customer_phone_input"):
                self.customer_phone_input.clear()
            if hasattr(self, "customer_address_input"):
                self.customer_address_input.clear()
            if hasattr(self, "save_customer_checkbox"):
                self.save_customer_checkbox.setChecked(False)
            self.waiter_input.clear()
            self.table_combo.setCurrentIndex(0)
            self.payment_method_combo.setCurrentText("💵 Cash")
            self.order_type_combo.setCurrentText("🍽️ Dine In")

            # Notify other POS tabs (order history) to refresh immediately
            try:
                if self.main_window and hasattr(self.main_window, "data_changed"):
                    self.main_window.data_changed.emit()
            except Exception:
                pass

        except Exception as e:
            logger.error(f"Error processing existing order: {e}")
            QMessageBox.critical(self, "Error", f"Failed to update order: {e}")
            self.session.rollback()
            
    def create_sale_record(self, fast_food_order):
        """Create a corresponding Sale record for the fast food order"""
        try:
            # Get current user (cashier)
            current_user = self.session.query(User).first()  # Default to first user if no specific user
            
            # Get current open register session
            from models import RegisterSession, RegisterSessionStatus
            open_register = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            register_id = open_register.id if open_register else 0
            
            # Create Sale record
            if fast_food_order.payment_method == 'credit':
                received_amount = 0.0
                credit_amount = fast_food_order.total_amount
            else:
                received_amount = fast_food_order.total_amount
                credit_amount = 0.0

            # Populate phone number for billing/receipt if we have a customer
            phone_number = None
            customer = None
            try:
                if getattr(fast_food_order, "customer_id", None):
                    customer = self.session.query(Customer).filter_by(id=fast_food_order.customer_id).first()
                    phone_number = (getattr(customer, "phone", "") or "").strip() or None
            except Exception:
                phone_number = None
            
            sale = Sale(
                customer_id=fast_food_order.customer_id,
                phone_number=phone_number,
                total_amount=fast_food_order.total_amount,
                cost_amount=(
                    getattr(fast_food_order, 'cost_amount', None)
                    if getattr(fast_food_order, 'cost_amount', None) is not None
                    else (getattr(fast_food_order, 'total_cost', 0.0) or 0.0)
                ),
                fast_food_order_number=getattr(fast_food_order, 'order_number', None),
                discount=fast_food_order.discount_amount,
                delivery_fee=fast_food_order.delivery_fee,  # Store delivery fee in sales
                tax_amount=fast_food_order.tax_amount,
                payment_method=fast_food_order.payment_method,
                cashier_id=current_user.id if current_user else 1,
                received_amount=received_amount,
                change=0.0,
                sale_date=fast_food_order.created_at,
                register_id=register_id,  # Set to current open register ID
                has_pending_payments=False,
                is_return=False
            )
            
            self.session.add(sale)
            self.session.commit()
            
            # Create CreditTransaction if payment method is credit
            if fast_food_order.payment_method == 'credit' and fast_food_order.customer_id:
                if customer is None:
                    customer = self.session.query(Customer).filter_by(id=fast_food_order.customer_id).first()
                if customer:
                    credit_transaction = CreditTransaction(
                        customer_id=fast_food_order.customer_id,
                        register_id=register_id,
                        transaction_date=fast_food_order.created_at,
                        amount=credit_amount,
                        description=f"Fast Food Order #{fast_food_order.order_number}",
                        via="sale",
                        current_credit=customer.current_credit,
                        remaining_credit=customer.current_credit + credit_amount,
                        bank=None
                    )
                    self.session.add(credit_transaction)
                    customer.current_credit += credit_amount
                    self.session.commit()
            
            logger.info(f"Created Sale record {sale.id} for Fast Food Order {fast_food_order.order_number} with register_id {register_id}")
            
            # Update the register view if it exists
            if hasattr(self.main_window, 'register_view') and self.main_window.register_view:
                if fast_food_order.payment_method == 'credit':
                    self.main_window.register_view.update_credit_sales()
                else:
                    self.main_window.register_view.update_cash_sales()
                self.main_window.register_view.update_total_sales()
                self.main_window.register_view.update_closing_balance()
            
        except Exception as e:
            logger.error(f"Error creating sale record: {e}")
            # Don't rollback the main order, just log the error
            # This ensures fast food orders still work even if sales integration fails
            
    def create_sale_record_separate_session(self, fast_food_order):
        """Create a corresponding Sale record using a separate database session"""
        try:
            order_num = getattr(fast_food_order, "order_number", None)
            if not order_num:
                return
            # Create session and check for existing Sale (avoid duplicates)
            sales_session = SessionLocal()
            existing = sales_session.query(Sale).filter(Sale.fast_food_order_number == order_num).first()
            if existing:
                sales_session.close()
                return
            
            # Get current user (cashier)
            current_user = sales_session.query(User).first()  # Default to first user if no specific user
            
            # Get current open register session
            from models import RegisterSession, RegisterSessionStatus
            open_register = sales_session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            register_id = open_register.id if open_register else 0
            
            # Create Sale record
            if fast_food_order.payment_method == 'credit':
                received_amount = 0.0
                credit_amount = fast_food_order.total_amount
            else:
                received_amount = fast_food_order.total_amount
                credit_amount = 0.0

            # Populate phone number for billing/receipt if we have a customer
            phone_number = None
            customer = None
            try:
                if getattr(fast_food_order, "customer_id", None):
                    customer = sales_session.query(Customer).filter_by(id=fast_food_order.customer_id).first()
                    phone_number = (getattr(customer, "phone", "") or "").strip() or None
            except Exception:
                phone_number = None
            
            sale = Sale(
                customer_id=fast_food_order.customer_id,
                phone_number=phone_number,
                total_amount=fast_food_order.total_amount,
                cost_amount=(
                    getattr(fast_food_order, 'cost_amount', None)
                    if getattr(fast_food_order, 'cost_amount', None) is not None
                    else (getattr(fast_food_order, 'total_cost', 0.0) or 0.0)
                ),
                fast_food_order_number=getattr(fast_food_order, 'order_number', None),
                discount=fast_food_order.discount_amount,
                delivery_fee=fast_food_order.delivery_fee,  # Store delivery fee in sales
                tax_amount=fast_food_order.tax_amount,
                payment_method=fast_food_order.payment_method,
                cashier_id=current_user.id if current_user else 1,
                received_amount=received_amount,
                change=0.0,
                sale_date=fast_food_order.created_at,
                register_id=register_id,  # Set to current open register ID
                has_pending_payments=False,
                is_return=False
            )
            
            sales_session.add(sale)
            sales_session.commit()
            
            # Create CreditTransaction if payment method is credit
            if fast_food_order.payment_method == 'credit' and fast_food_order.customer_id:
                if customer is None:
                    customer = sales_session.query(Customer).filter_by(id=fast_food_order.customer_id).first()
                if customer:
                    credit_transaction = CreditTransaction(
                        customer_id=fast_food_order.customer_id,
                        register_id=register_id,
                        transaction_date=fast_food_order.created_at,
                        amount=credit_amount,
                        description=f"Fast Food Order #{fast_food_order.order_number}",
                        via="sale",
                        current_credit=customer.current_credit,
                        remaining_credit=customer.current_credit + credit_amount,
                        bank=None
                    )
                    sales_session.add(credit_transaction)
                    customer.current_credit += credit_amount
                    sales_session.commit()
            
            logger.info(f"Created Sale record {sale.id} for Fast Food Order {fast_food_order.order_number} with register_id {register_id}")
            
            # Close the sales session
            sales_session.close()
            
            # Update the register view if it exists
            if hasattr(self.main_window, 'register_view') and self.main_window.register_view:
                if fast_food_order.payment_method == 'credit':
                    self.main_window.register_view.update_credit_sales()
                else:
                    self.main_window.register_view.update_cash_sales()
                self.main_window.register_view.update_total_sales()
                self.main_window.register_view.update_closing_balance()
            
        except Exception as e:
            logger.error(f"Error creating sale record: {e}")
            # Close the session if it exists
            try:
                sales_session.close()
            except:
                pass
            # This ensures fast food orders still work even if sales integration fails
            
    def calculate_total(self):
        """Calculate the total order amount"""
        subtotal = sum(item['total_price'] for item in self.current_order_items)
        discountable_subtotal = self._get_discountable_subtotal()
        tax = subtotal * 0.15 if self.tax_checkbox.isChecked() else 0.0
        
        # Get percentage discount (applied only to discountable items)
        discount_percentage = self.discount_percentage_input.value()
        percentage_discount_amount = (discountable_subtotal * discount_percentage) / 100
        
        # Get fixed discount (capped at discountable subtotal)
        fixed_discount = min(self.fixed_discount_input.value(), discountable_subtotal)
        
        # Apply the greater of percentage discount or fixed discount
        discount = max(percentage_discount_amount, fixed_discount)
        
        # Get additional charges
        additional_charges = self.additional_charges_input.value()
        
        total = subtotal + tax - discount + additional_charges
        return total

    # -----------------------------
    # Ingredient cost + stock logic
    # -----------------------------
    def _extract_deal_id(self, custom_instructions: str):
        if not custom_instructions or 'DEAL_ID:' not in custom_instructions:
            return None
        try:
            import re
            m = re.search(r'DEAL_ID:(\d+)', custom_instructions)
            return int(m.group(1)) if m else None
        except Exception:
            return None

    def _get_recipe_requirements_for_menu_item(self, menu_item_id: int, size_name: str = None):
        """
        Returns (cost_per_unit, requirements_dict) where requirements_dict is ingredient_id -> qty_per_unit
        """
        requirements = {}
        cost_per_unit = 0.0
        # Prefer a size-specific recipe; fallback to Standard (NULL fast_food_size_id)
        size_obj = None
        try:
            s = (size_name or "").strip()
            if s and s.lower() != "standard" and s.lower() != "deal package":
                size_obj = (
                    self.session.query(FastFoodSize)
                    .filter_by(fast_food_menu_item_id=menu_item_id, size_name=s)
                    .first()
                )
        except Exception:
            size_obj = None

        q = (
            self.session.query(FastFoodIngredient)
            .options(joinedload(FastFoodIngredient.ingredient))
            .filter(FastFoodIngredient.fast_food_menu_item_id == menu_item_id)
        )
        if size_obj is not None:
            mappings = q.filter(FastFoodIngredient.fast_food_size_id == size_obj.id).all()
            if not mappings:
                mappings = q.filter(FastFoodIngredient.fast_food_size_id.is_(None)).all()
        else:
            mappings = q.filter(FastFoodIngredient.fast_food_size_id.is_(None)).all()

        for m in mappings:
            qty = float(m.quantity or 0.0)
            if not m.ingredient_id or qty <= 0:
                continue
            requirements[m.ingredient_id] = requirements.get(m.ingredient_id, 0.0) + qty
            price = float(getattr(m.ingredient, 'purchase_price_per_unit', 0.0) or 0.0) if m.ingredient else 0.0
            cost_per_unit += qty * price
        return cost_per_unit, requirements

    def _compute_order_costs(self, order: FastFoodOrder):
        """
        Computes and stores:
        - FastFoodOrderItem.cost_per_unit / total_cost
        - FastFoodOrder.total_cost / profit_amount
        Does NOT deduct stock.
        Returns requirements dict: ingredient_id -> total_qty_for_entire_order
        """
        requirements_total = {}
        total_cost = 0.0

        # Ensure order items are available
        items = list(getattr(order, 'order_items', []) or [])
        if not items and order.id:
            items = self.session.query(FastFoodOrderItem).filter_by(order_id=order.id).all()

        for oi in items:
            cost_per_unit = 0.0
            req = {}

            if oi.fast_food_menu_item_id:
                cost_per_unit, req = self._get_recipe_requirements_for_menu_item(oi.fast_food_menu_item_id, getattr(oi, "size", None))

            else:
                # Deal package (or custom item). If it contains DEAL_ID, compute from deal items.
                deal_id = self._extract_deal_id(getattr(oi, 'custom_instructions', None))
                if deal_id:
                    deal_items = self.session.query(FastFoodDealItem).filter_by(deal_id=deal_id).all()
                    # For one "deal package", compute cost from contained items/ingredients
                    for di in deal_items:
                        di_qty = float(getattr(di, 'quantity', 0) or 0.0)
                        if di_qty <= 0:
                            continue
                        if di.fast_food_menu_item_id:
                            sub_cost, sub_req = self._get_recipe_requirements_for_menu_item(di.fast_food_menu_item_id, getattr(di, "size", None))
                            cost_per_unit += sub_cost * di_qty
                            for ing_id, q in sub_req.items():
                                req[ing_id] = req.get(ing_id, 0.0) + (q * di_qty)
                        elif di.ingredient_id:
                            ing = self.session.query(Ingredient).filter_by(id=di.ingredient_id).first()
                            price = float(getattr(ing, 'purchase_price_per_unit', 0.0) or 0.0) if ing else 0.0
                            cost_per_unit += di_qty * price
                            req[di.ingredient_id] = req.get(di.ingredient_id, 0.0) + di_qty

            qty_ordered = float(getattr(oi, 'quantity', 0) or 0.0)
            oi.cost_per_unit = float(cost_per_unit or 0.0)
            oi.total_cost = float((cost_per_unit or 0.0) * qty_ordered)
            total_cost += oi.total_cost

            for ing_id, per_unit_qty in req.items():
                requirements_total[ing_id] = requirements_total.get(ing_id, 0.0) + (float(per_unit_qty) * qty_ordered)

        # Persist cost into the DB-backed column (`cost_amount`) used by reports.
        # Keep legacy attributes for any screens still reading them.
        order.cost_amount = float(total_cost or 0.0)
        order.total_cost = float(total_cost or 0.0)
        order.profit_amount = float((float(getattr(order, 'total_amount', 0.0) or 0.0) - float(order.cost_amount or 0.0)))
        return requirements_total

    def _deduct_ingredient_stock(self, requirements_total: dict):
        """Deduct Ingredient.current_stock by requirements_total (ingredient_id -> qty)."""
        if not requirements_total:
            return

        company = self.session.query(CompanyDetails).first()
        raw_allow_negative = getattr(company, 'allow_negative_stock', False) if company else False
        if isinstance(raw_allow_negative, str):
            allow_negative = raw_allow_negative.strip().lower() in ("1", "true", "yes", "y", "on")
        else:
            allow_negative = bool(raw_allow_negative)

        # Validate if negative is not allowed
        if not allow_negative:
            shortages = []
            for ing_id, needed in requirements_total.items():
                ing = self.session.query(Ingredient).filter_by(id=ing_id).first()
                current = float(getattr(ing, 'current_stock', 0.0) or 0.0) if ing else 0.0
                if ing and current < float(needed or 0.0):
                    shortages.append(f"{ing.name}: need {needed:.3f} {ing.unit}, have {current:.3f} {ing.unit}")
            if shortages:
                raise ValueError("Not enough ingredient stock:\n" + "\n".join(shortages))

        # Apply deductions
        for ing_id, needed in requirements_total.items():
            ing = self.session.query(Ingredient).filter_by(id=ing_id).first()
            if not ing:
                continue
            ing.current_stock = float(getattr(ing, 'current_stock', 0.0) or 0.0) - float(needed or 0.0)
            self.session.add(ing)
        
    def _get_discountable_subtotal(self):
        """Return subtotal of items that accept order-level discount (excludes not_discounted menu items)."""
        total = 0.0
        for item in self.current_order_items:
            if item.get('not_discounted', False):
                continue
            total += float(item.get('total_price', 0.0) or 0.0)
        return total

    def update_order_summary(self):
        """Update the order summary calculations"""
        subtotal = sum(item['total_price'] for item in self.current_order_items)
        discountable_subtotal = self._get_discountable_subtotal()
        tax = subtotal * 0.15 if self.tax_checkbox.isChecked() else 0.0
        
        # Get percentage discount (applied only to discountable items)
        discount_percentage = self.discount_percentage_input.value()
        percentage_discount_amount = (discountable_subtotal * discount_percentage) / 100
        
        # Get fixed discount (capped at discountable subtotal to avoid discounting excluded items)
        fixed_discount_amount = min(
            self.fixed_discount_input.value(),
            discountable_subtotal
        )
        
        # Calculate deal discount for display (deals already discounted in subtotal)
        deal_discount = 0.0
        deal_price = 0.0  # Not calculating deal price anymore
        
        # Apply the greater of percentage discount or fixed discount
        discount = max(percentage_discount_amount, fixed_discount_amount)
        
        # Add delivery fee if delivery order
        delivery_fee = 0.0
        if self.order_type_combo.currentData() == "delivery":
            delivery_fee = self.delivery_fee_input.value()
        
        # Get additional charges
        additional_charges = self.additional_charges_input.value()
        
        total = subtotal + tax - discount + delivery_fee + additional_charges
        
        self.subtotal_label.setText(f"Rs. {subtotal:.2f}")
        self.tax_label.setText(f"Rs. {tax:.2f}")
        
        # Display discount with type information
        if discount > 0:
            if discount == percentage_discount_amount and discount_percentage > 0:
                self.discount_label.setText(f"Rs. {discount:.2f} ({discount_percentage:.1f}%)")
            elif discount == fixed_discount_amount and fixed_discount_amount > 0:
                self.discount_label.setText(f"Rs. {discount:.2f} (Fixed)")
            else:
                self.discount_label.setText(f"Rs. {discount:.2f}")
        else:
            self.discount_label.setText("Rs. 0.00")
        
        if deal_price > 0 and deal_discount > 0:
            self.deal_price_label.setText(f"Rs. {deal_price:.2f} (Save Rs. {deal_discount:.2f})")
        else:
            self.deal_price_label.setText("Rs. 0.00")
            
        self.total_label.setText(f"Rs. {total:.2f}")

    def on_order_type_changed(self):
        """Handle order type change (dine-in vs delivery vs takeaway)"""
        order_type = self.order_type_combo.currentData()

        is_dine_in = (order_type == "dine_in")
        is_delivery = (order_type == "delivery")

        # Table only for dine-in
        self.table_label.setVisible(is_dine_in)
        self.table_combo.setVisible(is_dine_in)

        # Waiter (dine-in) or Delivery boy name+phone (delivery)
        self.waiter_label.setVisible(is_dine_in or is_delivery)
        self.waiter_input.setVisible(is_dine_in or is_delivery)
        if is_delivery:
            self.waiter_label.setText("Delivery boy:")
            self.waiter_input.setPlaceholderText("Delivery boy name…")
        else:
            self.waiter_label.setText("Waiter:")
            self.waiter_input.setPlaceholderText("Waiter name…")

        # Delivery boy phone only for delivery
        self.delivery_boy_phone_label.setVisible(is_delivery)
        self.delivery_boy_phone_input.setVisible(is_delivery)

        # Delivery fee only for delivery
        self.delivery_fee_label.setVisible(is_delivery)
        self.delivery_fee_input.setVisible(is_delivery)

        # Refresh tables when switching to dine-in
        if is_dine_in:
            self.load_tables()

        # Update order summary to include/exclude delivery fee
        self.update_order_summary()

    def calculate_deal_price(self):
        """Calculate the deal price if items are from deals"""
        try:
            total_deal_price = 0.0
            has_deal_items = False
            
            for item in self.current_order_items:
                # Check if this item is a deal
                if item.get('is_deal', False):
                    has_deal_items = True
                    # For deal items, use the deal price
                    total_deal_price += item['total_price']
                else:
                    # Regular items
                    total_deal_price += item['total_price']
            
            # If we have deal items, return the deal price
            if has_deal_items:
                return total_deal_price
            else:
                return 0.0
                
        except Exception as e:
            logger.error(f"Error calculating deal price: {e}")
            return 0.0
        
    def open_kitchen_display(self):
        """Open the kitchen display system"""
        dialog = KitchenDisplayDialog(self)
        dialog.session = self.session  # Pass session to kitchen display
        dialog.show()
        
    def check_order_status(self):
        """Open a dialog to check the status of a specific order"""
        order_number = QInputDialog.getText(self, "Check Order Status", "Enter Order Number:")[0]
        if order_number:
            try:
                order = self.session.query(FastFoodOrder).filter_by(order_number=order_number).first()
                if order:
                    QMessageBox.information(self, "Order Status", f"""
                        Order #{order.order_number}
                        Status: {order.order_status}
                        Payment Status: {order.payment_status}
                        Total Amount: Rs. {order.total_amount:.2f}
                        Created At: {order.created_at.strftime('%Y-%m-%d %H:%M')}
                    """)
                else:
                    QMessageBox.warning(self, "Order Not Found", f"Order #{order_number} not found.")
            except Exception as e:
                logger.error(f"Error checking order status: {e}")
                QMessageBox.critical(self, "Error", f"Failed to check order status: {e}")
        
    def show_order_history(self):
        """Open fast food order history as a new tab (auto-refreshed)"""
        try:
            tab_title = "📋 Fast Food Order History"
            history_widget = OrderHistoryDialog(self.session, main_window=self.main_window, parent=self.main_window)
            # Make it embeddable inside the main tab widget (non-modal)
            history_widget.setModal(False)
            history_widget.setWindowFlags(Qt.Widget)
            history_widget.setWindowTitle(tab_title)
            self.main_window.add_tab(history_widget, tab_title)
        except Exception as e:
            logger.error(f"Error opening order history tab: {e}")
            QMessageBox.critical(self, "Error", f"Failed to open order history: {e}")
        
    def show_deal_management(self):
        """Open a dialog to manage deals"""
        dialog = DealManagementDialog(self.session, self)
        dialog.exec_()
        # Refresh deals list after management
        self.load_deals()
        
    def refresh_deals_list(self):
        """Refresh the deals list display"""
        self.load_deals()
        
    def print_receipt(self, order):
        """Print kitchen receipt for order processing"""
        try:
            # Only print kitchen receipt automatically
            self.print_kitchen_receipt_html(order)
                
        except Exception as e:
            logger.error(f"Error printing kitchen receipt: {e}")
            QMessageBox.warning(self, "Print Error", f"Failed to print kitchen receipt: {e}")
            

            
    def print_payment_receipt(self, order):
        """Print payment receipt directly to default printer - EXACTLY like kitchen receipt"""
        try:
            logger.info(f"Starting to print payment receipt for order #{order.order_number}")
            
            # Create payment receipt content
            html = self.generate_payment_receipt_content(order)
            if not html:
                QMessageBox.warning(self, "Receipt Generation Error", "Failed to generate receipt HTML.")
                return

            doc = QTextDocument()
            doc.setHtml(html)

            # Set up the printer - PAYMENT receipt always goes to DEFAULT printer
            printer = QPrinter(QPrinter.HighResolution)
            resolved_name = resolve_default_printer_only()
            if not resolved_name:
                QMessageBox.critical(
                    self,
                    "Printer Error",
                    "No default printer is set in Windows.\n\nPlease set a default printer (Settings → Printers & scanners)."
                )
                return
            printer.setPrinterName(resolved_name)

            # Use 80mm thermal printer size for receipts 
            # Set custom size for 80mm thermal printer (80mm = 3.15 inches = 226.8 points)
            width_pt = 78 * 72 / 25.4  # Convert mm to points
            height_pt = 297 * 72 / 25.4  # 300mm height for adequate content
            custom_size = QSizeF(width_pt, height_pt)
            doc.setPageSize(custom_size)
            printer.setPageSize(QPrinter.Custom)
            printer.setPaperSize(custom_size, QPrinter.Point)

            # Configure margins and print
            printer.setPageMargins(0, 0, 0, 0, QPrinter.Point)
            printer.setFullPage(True)
            doc.print_(printer)

            QMessageBox.information(self, "Printed", f"Receipt has been sent to the printer '{printer.printerName()}'.")
        except Exception as e:
            logger.error(f"Error printing payment receipt: {e}")
            QMessageBox.warning(self, "Print Error", f"Failed to print payment receipt: {e}")
    
    def get_deal_name_from_instructions(self, custom_instructions):
        """Extract deal name from custom instructions using DEAL_ID"""
        if not custom_instructions or 'DEAL_ID:' not in custom_instructions:
            return None
        
        try:
            import re
            # Extract DEAL_ID from custom instructions
            deal_id_match = re.search(r'DEAL_ID:(\d+)', custom_instructions)
            if deal_id_match:
                deal_id = int(deal_id_match.group(1))
                # Query the database to get the actual deal name
                deal = self.session.query(FastFoodDeal).filter_by(id=deal_id).first()
                if deal:
                    return deal.name
        except Exception as e:
            logger.error(f"Error extracting deal name: {e}")
        
        return None

    def clean_custom_instructions(self, custom_instructions):
        """Remove deal details from custom instructions for receipt display"""
        if not custom_instructions:
            return ""
        
        # Remove deal information patterns
        import re
        # Remove DEAL_ID, ORIGINAL_PRICE, DEAL_PRICE patterns
        cleaned = re.sub(r'\s*\|\s*DEAL_ID:\d+', '', custom_instructions)
        cleaned = re.sub(r'\s*\|\s*ORIGINAL_PRICE:[0-9.]+', '', cleaned)
        cleaned = re.sub(r'\s*\|\s*DEAL_PRICE:[0-9.]+', '', cleaned)
        
        # Clean up any remaining pipe separators at the end
        cleaned = re.sub(r'\s*\|\s*$', '', cleaned)
        cleaned = cleaned.strip()
        
        return cleaned
            
    def generate_payment_receipt_content(self, order):
        try:
            logo_path =(os.path.join(os.path.dirname(__file__), 'pics', 'shoplogo.png'))
            company = None
            try:
                company = self.session.query(CompanyDetails).first()
            except Exception:
                company = None
            company_name = (getattr(company, "name", None) or "").strip() if company else ""
            company_phone = (getattr(company, "phone", None) or "").strip() if company else ""
            company_address = (getattr(company, "address", None) or "").strip() if company else ""

            # Convert Windows path to file:// URL for HTML display
            if logo_path:
                import urllib.parse
                logo_path = logo_path.replace('\\', '/')
                logo_path = f"file:///{urllib.parse.quote(logo_path, safe=':/')}"

            order_items = order.order_items
            if not order_items:
                logger.warning("No items found in relationship, trying direct query")
                order_items = self.session.query(FastFoodOrderItem).filter_by(order_id=order.id).all()
                logger.info(f"Direct query found {len(order_items)} items")
           
                # Fallback to order total if no items found
            subtotal = order.subtotal
            tax_amount = order.tax_amount
            discount_amount = order.discount_amount
            total_amount = order.total_amount
            logger.warning(f"Using fallback totals - Subtotal: {subtotal}, Tax: {tax_amount}, Discount: {discount_amount}, Total: {total_amount}")
            
            logger.info(f"Calculated totals - Subtotal: {subtotal}, Tax: {tax_amount}, Discount: {discount_amount}, Total: {total_amount}")
            items_html = ""
            if order_items:
                for item in order_items:
                    logger.info(f"Processing item: {item}")
                    if item.fast_food_menu_item_id:
                        # Regular menu item
                        menu_item = self.session.query(FastFoodMenuItem).get(item.fast_food_menu_item_id)
                        item_name = menu_item.name if menu_item else "Unknown Item"
                        logger.info(f"Menu item: {item_name}")
                    else:
                        # Deal item - get actual deal name
                        deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                        item_name = deal_name if deal_name else "Deal Package"
                        logger.info(f"Deal item: {item_name}")
                    
                    items_html += f"""
                        <tr>
                            <td style="font-size: 8px; padding: 4px 8px;">{item_name}</td>
                            <td style="font-size: 8px; padding: 4px 8px;">{item.size}</td>
                            <td style="font-size: 8px; padding: 4px 8px; text-align: center;">{item.quantity}</td>
                            <td style="font-size: 8px; padding: 4px 8px; text-align: right;">{item.unit_price:.2f}</td>
                            <td style="font-size: 8px; padding: 4px 8px; text-align: right;">{item.total_price:.2f}</td>
                        </tr>
                    """
                    
                    # Add custom instructions if any (cleaned of deal details)
                    cleaned_instructions = self.clean_custom_instructions(item.custom_instructions)
                    if cleaned_instructions:
                        items_html += f"""
                        <tr>
                            <td colspan="5" style="font-size: 7px; padding: 2px 0; color: #666; font-style: italic;">
                                📝 {cleaned_instructions}
                            </td>
                        </tr>
                        """
            else:
                # Fallback if no items found
                items_html = f"""
                    <tr>
                        <td colspan="5" style="text-align: center; font-style: italic; color: #666;">
                            Order Total: Rs. {order.total_amount:.2f}
                        </td>
                    </tr>
                """
                logger.warning("No items found, using fallback items table")
            

            # Beautiful receipt HTML
            html = f"""
            <!DOCTYPE html>
            <html lang="en">
            <head>
                <meta charset="UTF-8">
                <title>Receipt</title>
                <style>
                    body {{
                        font-family: Arial, Helvetica, sans-serif;
                        margin: 0px;
                        padding: 0px;
                        background-color: white;
                    }}
                    .receipt-container {{
                        width: 320px;
                        background: white;
                        padding: 0px;
                        margin: 0px;
                        
                    }}
                    .header {{
                        text-align: center;
                        border-bottom: 0px solid #000;
                        padding-bottom: 0px;
                        margin: 0px;
                    }}
                    .header h2 {{
                        font-size: 11px;
                        margin: 0px;
                        padding: 0px;
                        color: #000;
                    }}
                    .header p {{
                        font-size: 8px;
                        margin: 0px;
                        padding: 0px;
                        color: #000;
                    }}
                    .info, .totals {{
                        font-size: 8px;
                        margin: 0px;
                        padding: 0px;
                    }}
                    .info p {{
                        margin: 0px;
                        padding: 0px;
                        line-height: 1;
                    }}
                    .info-row {{
                        display: block;
                        margin: 0px;
                        padding: 0px;
                        width: 100%;
                        overflow: hidden;
                    }}
                    .info-row span {{
                        display: inline-block;
                        float: left;
                    }}
                    .info-row span.right-align {{
                        float: right;
                        text-align: right;
                    }}
                    .info p, .totals p {{
                        margin: 0px;
                        padding: 0px;
                    }}
                    .info strong, .totals strong {{
                        color: #000;
                    }}
                    table {{
                        width: 100%;
                        border-collapse: collapse;
                        margin: 0px;
                        padding: 0px;
                        table-layout: fixed;  /* Ensures fixed column widths */
                        border-bottom: 1px solid #000; /* Complete table border */
                        border-spacing: 0px;
                    }}
                    th {{
                        font-size: 10px;
                        padding: 2px 0px 2px 0px;
                        margin: 0px;
                        text-align: center;
                        background: white;
                        border-bottom: 1px solid #000; /* Complete border for header cells */
                        line-height: 1;
                        vertical-align: top;
                    }}
                     td {{
                        font-size: 9px;
                        padding: 2px 0px 2px 0px;
                        margin: 0px;
                        text-align: center;
                        border-bottom: 1px solid #000; /* Complete border for all cells */
                        line-height: 1;
                        vertical-align: top;
                    }}
                    .logo-container {{
                        display: flex;
                        flex-direction: column;
                        align-items: center;
                        margin: 0; /* Remove any default margins */
                        padding: 0; /* Remove any default padding */
                    
                    }}

                    .logo {{
                        max-height: 50px; /* Reduced from 50px, adjust based on your logo */
                        margin-bottom: 0px; /* Further reduced space, adjust as needed */
                        vertical-align: middle;
                                        }}
                    th {{
                        background: #dad9db;
                        color: #000;
                        text-align: left;
                        margin: 0px;
                        padding: 0px;
                    }}
                    /* Ensure proper column width distribution */
                    th.product {{ width: 40%; }}  
                    th.price, th.qty, th.size {{ width: 20%; }}
                    
                    tr {{
                        margin: 0px;
                        padding: 0px;
                        line-height: 1;
                    }}  

                    .footer {{
                        text-align: center;
                        font-size: 8px;
                        margin: 0px;
                        border-top: 0px solid #000;
                        padding: 0px;
                    }}
                    .footer .policy-item {{
                        text-align: left; /* Ensure left alignment for policy items */
                        margin: 0px; /* Reset margin to start from the left edge */
                        padding: 0px;
                    }}
                    .website-text {{
                        font-style: italic;
                        color: #555;
                        text-decoration: underline;
                    }}
                    .footer p {{
                        margin: 0px;
                        padding: 0px;
                    }}
                </style>
            </head>
            <body>
                <div class="receipt-container">
                    <div class="header">
                       <div class="logo-container">
                        {'<img src="' + logo_path + '" alt="Company Logo" class="logo">' if logo_path else ''}
                    </div>
                        {f'<p style="font-size: 12px; font-weight: bold;"><strong>{company_name}</strong></p>' if company_name else ''}
                        {f'<p><strong>Phone: {company_phone}</strong></p>' if company_phone else ''}
                        {f'<p style="text-align:left;">{company_address}</p>' if company_address else ''}
                         <hr>
                    </div>
                    <div class="info" style="margin: 0px; padding: 0px;">
                        <p style="margin: 0px; padding: 0px; display: flex; justify-content: space-between;"><span>Order #: {get_receipt_order_number(order.order_number)}</span><span>&nbsp;&nbsp;&nbsp;Date: {order.created_at.strftime('%Y-%m-%d %H:%M')}</span></p>
                        <p style="margin: 0px; padding: 0px;">Table: {(getattr(getattr(order, "table", None), "table_number", None) or "N/A")} | Order taker: {(getattr(order, "waiter_name", None) or "N/A")}</p>
                        {(f'<p style="margin: 0px; padding: 0px;">Delivery boy: {(getattr(order, "waiter_name", None) or "N/A")} | Phone: {(getattr(order, "delivery_boy_phone", None) or "N/A")}</p>' if (getattr(order, "order_type", "") or "").strip().lower() == "delivery" else "")}
                        <p style="margin: 0px; padding: 0px;">Customer: {get_order_customer_display(order, include_phone=False)}</p>
                        <p style="margin: 0px; padding: 0px;">Address: {get_order_customer_address(order)}</p>
                        <p style="margin: 0px; padding: 0px;">Phone no: {(order.customer.phone if order.customer and getattr(order.customer, 'phone', None) else (getattr(order, 'customer_phone', None) or 'N/A'))}</p>
                        <p style="margin: 0px; padding: 0px; display: flex; justify-content: space-between;"><span>Status: {order.order_status.upper()}</span><span>&nbsp;&nbsp;Type: {get_order_type_label(order)}</span></p>
                    </div>

                    <table>
                        <thead>
                            <tr>
                                
                                <th class="product">Item Description</th>
                                <th class="size">_Size</th>
                                <th class="qty">_Qty</th> 
                                <th class="price">_Price</th>
                               
                            </tr>
                        </thead>
                        <tbody>
                        <tbody>
                       
                     """
            if order_items:
                for item in order_items:
                    logger.info(f"Processing item: {item}")
                    if item.fast_food_menu_item_id:
                        # Regular menu item
                        menu_item = self.session.query(FastFoodMenuItem).get(item.fast_food_menu_item_id)
                        item_name = menu_item.name if menu_item else "Unknown Item"
                        logger.info(f"Menu item: {item_name}")
                    else:
                        # Deal item - get actual deal name
                        deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                        item_name = deal_name if deal_name else "Deal Package"
                        logger.info(f"Deal item: {item_name}")
                    
                    html += f"""
                        <tr>
                            <td>{item_name}</td>
                            <td>{item.size}</td>
                            <td>{item.quantity}</td>
                            <td>{item.total_price:.2f}</td>
                        </tr>
                    """
                    
                    # Add custom instructions if any (cleaned of deal details)
            
            else:
                # Fallback if no items found
                items_html = f"""
                    <tr>
                        <td colspan="5" style="text-align: center; font-style: italic; color: #666;">
                            Order Total: Rs. {order.total_amount:.2f}
                        </td>
                    </tr>
                """
                logger.warning("No items found, using fallback items table")
                     
            discount=order.discount_amount if order.discount_amount else 0
            total_tax=order.tax_amount if order.tax_amount else 0
            total_amount=order.total_amount if order.total_amount else 0
            delivery_fee=order.delivery_fee if order.delivery_fee else 0
            additional_chargess=order.additional_charges if order.additional_charges else 0
            html += f"""
                         </tbody>
                    </table>
                   
                    
                    <div class="totals">
                    <p style="font-size: 10px;"><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Sub Total:&nbsp;&nbsp; {order.subtotal:.2f}</strong></p>

                    <p>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Discount:&nbsp;&nbsp; {discount:.2f}</p>
                    <p>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total Tax:&nbsp;&nbsp; {total_tax:.2f}</p>
                    <p>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Delivery Fee:&nbsp;&nbsp; {delivery_fee:.2f}</p>
                    <p>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Additional Charges:&nbsp;&nbsp; {additional_chargess:.2f}</p>
                    <p style="font-size: 10px;"><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total:&nbsp;&nbsp; {total_amount:.2f}</strong></p>
                    </div>
               
               """
            
           
            html += f"""
             <hr>
                    <div class="footer">
                        <p>Thank you for your order!</p>
                        
                    <p>Developed by:</p>
                    <p> UR SOFT VEHARI ,03196958176</p>
                            
                        </div>
                    </div>
                </body>
                </html>
                """

            return html
        except Exception as e:
            return ""
        
    def generate_receipt_content(self, order):
        """Generate HTML content for the receipt"""
        html = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; font-size: 12px; }}
                .header {{ text-align: center; font-size: 18px; font-weight: bold; margin: 10px 0; }}
                .order-info {{ margin: 10px 0; }}
                .items {{ margin: 10px 0; }}
                .total {{ font-weight: bold; font-size: 14px; margin: 10px 0; }}
                table {{ width: 100%; border-collapse: collapse; }}
                th, td {{ border: 1px solid #ddd; padding: 5px; text-align: left; }}
                th {{ background-color: #f2f2f2; }}
            </style>
        </head>
        <body>
            <div class="header">🍔 Fast Food Restaurant</div>
            <div class="order-info">
                <strong>Order #:</strong> {get_receipt_order_number(order.order_number)}<br>
                <strong>Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}<br>
                <strong>Customer:</strong> {get_order_customer_display(order, include_phone=True)}<br>
                <strong>Status:</strong> {order.order_status}
            </div>
            
            <div class="items">
                <table>
                    <tr>
                        <th>Item</th>
                        <th>Size</th>
                        <th>Qty</th>
                        <th>Price</th>
                        <th>Total</th>
                    </tr>
        """
        
        for item in order.order_items:
            html += f"""
                    <tr>
                        <td>{item.fast_food_menu_item.name if item.fast_food_menu_item else 'Unknown Item'}</td>
                        <td>{item.size}</td>
                        <td>{item.quantity}</td>
                        <td>${item.unit_price:.2f}</td>
                        <td>${item.total_price:.2f}</td>
                    </tr>
            """
            cleaned_instructions = self.clean_custom_instructions(item.custom_instructions)
            if cleaned_instructions:
                html += f"""
                <tr class="instructions">
                    <td colspan="5"><em>Special: {cleaned_instructions}</em></td>
                </tr>
                """
        
        html += "</table>"
        
        html += f"""
            </div>
            
            <div class="total">
                <strong>Total Amount: Rs. {order.total_amount:.2f}</strong>
            </div>
            
            <div style="text-align: center; margin-top: 20px;">
                Thank you for your order!<br>
                Please wait for your number to be called.
            </div>
        </body>
        </html>
        """
        
        return html

    def generate_kitchen_receipt_content_with_cutting(self, order):
        """Generate HTML content for kitchen receipt with cutting instructions"""
        try:
            # Get order items
            order_items = self.session.query(FastFoodOrderItem).filter_by(order_id=order.id).all()
            
            # Build items table
            items_html = ""
            for item in order_items:
                if item.fast_food_menu_item_id:
                    # Regular menu item
                    menu_item = self.session.query(FastFoodMenuItem).get(item.fast_food_menu_item_id)
                    item_name = menu_item.name if menu_item else "Unknown Item"
                else:
                    # Deal item - get actual deal name
                    deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                    item_name = deal_name if deal_name else "Deal Package"
                
                items_html += f"""
                    <tr>
                        <td>{item_name}</td>
                        <td>{item.size}</td>
                        <td>{item.quantity}</td>
                        <td>Rs. {item.unit_price:.2f}</td>
                        <td>Rs. {item.total_price:.2f}</td>
                    </tr>
                """
                
                # Add custom instructions if any (cleaned of deal details)
                cleaned_instructions = self.clean_custom_instructions(item.custom_instructions)
                if cleaned_instructions:
                    items_html += f"""
                        <tr>
                            <td colspan="5" style="font-style: italic; color: #666;">
                                📝 {cleaned_instructions}
                            </td>
                        </tr>
                    """
            
            html = f"""
            <html>
            <head>
                <style>
                    * {{
                        margin: 0 !important;
                        padding: 0 !important;
                        box-sizing: border-box !important;
                    }}
                    body {{ 
                        font-family: 'Courier New', monospace; 
                        font-size: 18px; 
                        margin: 0 !important; 
                        padding: 0 !important;
                        width: 80mm !important;
                        max-width: 80mm !important;
                        min-width: 80mm !important;
                        text-align: left;
                        overflow-wrap: break-word;
                        word-wrap: break-word;
                        box-sizing: border-box;
                    }}
                    .header {{ 
                        text-align: left; 
                        font-size: 22px; 
                        font-weight: bold; 
                        margin: 4px 0; 
                        border-bottom: 1px solid #000;
                        padding-bottom: 6px;
                    }}
                    .order-info {{ 
                        margin: 4px 0; 
                        font-size: 18px;
                        text-align: left;
                        line-height: 1.3;
                    }}
                    .items {{ 
                        margin: 1px 0; 
                        text-align: left;
                    }}
                    .total {{ 
                        font-weight: bold; 
                        font-size: 20px; 
                        margin: 2px 0; 
                        border-top: 1px solid #000;
                        padding-top: 3px;
                        text-align: left;
                    }}
                    table {{ 
                        width: 100%; 
                        border-collapse: collapse; 
                        font-size: 16px;
                        text-align: left;
                        table-layout: fixed;
                    }}
                    th, td {{ 
                        padding: 3px 0; 
                        text-align: left; 
                        border: none;
                        overflow: hidden;
                        text-overflow: ellipsis;
                        white-space: nowrap;
                    }}
                    th {{ 
                        background-color: #f0f0f0; 
                        font-weight: bold;
                        text-align: left;
                    }}
                    .cut-instruction {{
                        text-align: center;
                        font-size: 20px;
                        font-weight: bold;
                        color: #ff0000;
                        margin: 8px 0;
                        border: 2px dashed #ff0000;
                        padding: 6px;
                    }}
                </style>
            </head>
            <body>
                <div class="header">🍔 PIZZA CONNECT</div>
                <div class="header">Fast Food Kitchen Order</div>
                
                <div class="order-info">
                    <strong>Order #:</strong> {get_receipt_order_number(order.order_number)}<br>
                    <strong>Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}<br>
                    <strong>Customer:</strong> {get_order_customer_display(order, include_phone=True)}<br>
                    <strong>Status:</strong> {order.order_status.upper()}<br>
                    <strong>Type:</strong> {get_order_type_label(order)}
                </div>
                
                <div class="items">
                    <table>
                        <tr>
                            <th>Item</th>
                            <th>Size</th>
                            <th>Qty</th>
                            <th>Price</th>
                            <th>Total</th>
                        </tr>
                        {items_html}
                    </table>
                </div>
                
                <div class="total">
                    <strong>Subtotal:</strong> Rs. {order.subtotal:.2f}<br>
                    <strong>Tax (15%):</strong> Rs. {order.tax_amount:.2f}<br>
                    <strong>Discount:</strong> Rs. {order.discount_amount:.2f}<br>
                    <strong>Total Amount:</strong> Rs. {order.total_amount:.2f}
                </div>
                
                <div class="cut-instruction">
                    ✂️ CUT HERE ✂️
                </div>
                
                <div style="text-align: left; font-size: 8px; margin-top: 10px;">
                    Thank you for your order!<br>
                    Please prepare with care.
                </div>
            </body>
            </html>
            """
            
            return html
            
        except Exception as e:
            logger.error(f"Error generating kitchen receipt content: {e}")
            return f"<html><body>Error generating receipt: {e}</body></html>"

    def generate_kitchen_receipt_content(self, order):
        """Generate content for kitchen receipt optimized for 75mm thermal printer on A4 page"""
        try:
            content = f"""
            <div style="font-family: 'Courier New', monospace; width: 78mm; max-width: 78mm; margin: 0; font-size: 12px; line-height: 1.0; letter-spacing: 0px; word-spacing: 0px;">
                <div style="text-align: left; border-bottom: 1px solid #000; padding-bottom: 8px; margin-bottom: 15px;">
                    <div style="font-size: 16px; font-weight: bold; margin-bottom: 5px;">🍳 KITCHEN RECEIPT</div>
                    <div style="font-size: 10px; margin: 2px 0;">Order #{get_receipt_order_number(order.order_number)}</div>
                    <div style="font-size: 10px; margin: 2px 0;">Date & Time: {order.created_at.strftime('%Y-%m-%d %H:%M:%S')}</div>
                    <div style="font-size: 10px; margin: 2px 0;">Type: {get_order_type_label(order)}</div>
                </div>
                
                <div style="margin-bottom: 15px;">
                    <div style="font-size: 11px; font-weight: bold; margin-bottom: 8px; text-align: center;">📋 ORDER ITEMS:</div>
            """
            
            # Group items by type (deals vs regular items)
            deal_items = []
            regular_items = []
            
            for item in order.order_items:
                if item.size == 'Deal Package':
                    # This is a deal item - parse deal information from custom_instructions
                    deal_info = {}
                    deal_object = None
                    
                    if 'DEAL_ID:' in item.custom_instructions:
                        # Parse deal information
                        parts = item.custom_instructions.split(' | ')
                        for part in parts:
                            if part.startswith('DEAL_ID:'):
                                try:
                                    deal_info['deal_id'] = int(part.split(':')[1])
                                except (ValueError, IndexError):
                                    continue
                            elif part.startswith('ORIGINAL_PRICE:'):
                                try:
                                    deal_info['original_price'] = float(part.split(':')[1])
                                except (ValueError, IndexError):
                                    continue
                            elif part.startswith('DEAL_PRICE:'):
                                try:
                                    deal_info['deal_price'] = float(part.split(':')[1])
                                except (ValueError, IndexError):
                                    continue
                        
                        if 'deal_id' in deal_info:
                            deal_object = self.session.query(FastFoodDeal).filter_by(id=deal_info['deal_id']).first()
                    
                    if deal_object:
                        deal_items.append((deal_object, item, deal_info))
                    else:
                        # Fallback - treat as regular item with deal package size
                        regular_items.append(item)
                else:
                    # Regular menu item
                    regular_items.append(item)
            
            # Show regular items first in thermal printer format
            if regular_items:
                content += "<div style='font-size: 10px; font-weight: bold; margin: 8px 0; text-align: center;'>🍽️ Individual Items:</div>"
                content += "<div style='border: 1px solid #000; margin-bottom: 10px;'>"
                
                for item in regular_items:
                    if item.fast_food_menu_item:  # Check if menu item exists
                        content += f"""
                        <div style="border-bottom: 1px solid #ccc; padding: 5px;">
                            <div style="font-weight: bold; font-size: 10px;">{item.fast_food_menu_item.name}</div>
                            <div style="font-size: 9px; margin: 2px 0;">
                                Size: {item.size} | Qty: {item.quantity} | Price: Rs. {item.unit_price:.2f}
                            </div>
                        """
                        cleaned_instructions = self.clean_custom_instructions(item.custom_instructions)
                        if cleaned_instructions:
                            content += f"""
                            <div style="font-size: 8px; color: #666; font-style: italic; margin-top: 2px;">
                                Note: {cleaned_instructions}
                            </div>
                            """
                        content += "</div>"
                    else:
                        # Handle items without menu item (like deals)
                        content += f"""
                        <div style="border-bottom: 1px solid #ccc; padding: 5px;">
                            <div style="font-weight: bold; font-size: 10px;">{item.size} Package</div>
                            <div style="font-size: 9px; margin: 2px 0;">
                                Qty: {item.quantity} | Price: Rs. {item.unit_price:.2f}
                            </div>
                        """
                        cleaned_instructions = self.clean_custom_instructions(item.custom_instructions)
                        if cleaned_instructions:
                            content += f"""
                            <div style="font-size: 8px; color: #666; font-style: italic; margin-top: 2px;">
                                Note: {cleaned_instructions}
                            </div>
                            """
                        content += "</div>"
                
                content += "</div>"
            
            # Show deal items with their individual components in thermal printer format
            if deal_items:
                content += "<div style='font-size: 10px; font-weight: bold; margin: 8px 0; text-align: center;'>🎯 Deal Items:</div>"
                for deal, order_item, deal_info in deal_items:
                    original_price = deal_info.get('original_price', 0)
                    deal_price = deal_info.get('deal_price', order_item.unit_price)
                    
                    content += f"""
                    <div style="border: 1px solid #000; margin: 8px 0; padding: 8px;">
                        <div style="font-weight: bold; font-size: 11px; text-align: center; margin-bottom: 5px;">🎯 {deal.name}</div>
                        <div style="font-size: 9px; margin-bottom: 5px; text-align: center;">
                            Deal Price: Rs. {deal_price:.2f} (Original: Rs. {original_price:.2f})
                        </div>
                        <div style="font-weight: bold; font-size: 9px; margin-bottom: 3px;">Items to Prepare:</div>
                    """
                    
                    # Get individual items in the deal
                    deal_items_detail = self.session.query(FastFoodDealItem).filter_by(deal_id=deal.id).all()
                    for deal_item in deal_items_detail:
                        if deal_item.fast_food_menu_item:
                            content += f"""
                            <div style="margin-left: 8px; padding: 2px 0; border-left: 2px solid #000;">
                                <div style="font-weight: bold; font-size: 9px;">{deal_item.fast_food_menu_item.name}</div>
                                <div style="font-size: 8px;">
                                    Qty: {deal_item.quantity} | Size: {deal_item.size or 'Standard'}
                                </div>
                            </div>
                            """
                    
                    content += "</div>"
            
            content += f"""
                </div>
                
                <div style="border-top: 1px solid #000; padding-top: 10px; margin-top: 15px;">
                    <div style="text-align: center; font-size: 9px;">
                        <div style="margin: 3px 0;">Total Items: {len(order.order_items)}</div>
                        <div style="margin: 3px 0;">Order Total: Rs. {order.total_amount:.2f}</div>
                        <div style="font-weight: bold; font-size: 10px; margin-top: 8px;">Please prepare all items carefully!</div>
                    </div>
                </div>
            </div>
            """
            
            return content
            
        except Exception as e:
            logger.error(f"Error generating kitchen receipt content: {e}")
            return f"<html><body>Error generating receipt: {e}</body></html>"

    def generate_simple_text_receipt(self, order):
        """Generate simple text-based receipt for better positioning control"""
        try:
            # Get order items
            order_items = self.session.query(FastFoodOrderItem).filter_by(order_id=order.id).all()
            
            # Build items text
            items_text = ""
            for item in order_items:
                if item.fast_food_menu_item_id:
                    menu_item = self.session.query(FastFoodMenuItem).get(item.fast_food_menu_item_id)
                    item_name = menu_item.name if menu_item else "Unknown Item"
                else:
                    # Deal item - get actual deal name
                    deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                    item_name = deal_name if deal_name else "Deal Package"
                
                items_text += f"{item_name:<25} {item.size:<10} {item.quantity:<3} Rs. {item.unit_price:>8.2f} Rs. {item.total_price:>8.2f}\n"
                
                cleaned_instructions = self.clean_custom_instructions(item.custom_instructions)
                if cleaned_instructions:
                    items_text += f"  📝 {cleaned_instructions}\n"
            
            # Create simple text receipt
            receipt_text = f"""
🍔 PIZZA CONNECT
Fast Food Kitchen Order
{'='*50}
Order #: {get_receipt_order_number(order.order_number)}
Date: {order.created_at.strftime('%Y-%m-%d %H:%M')}
Customer: {get_order_customer_display(order, include_phone=True)}
{f'Phone: {order.customer.phone}' if order.customer and order.customer.phone else ''}
  {f'Address: {get_order_customer_address(order)}' if get_order_customer_address(order) != 'N/A' else ''}
Status: {order.order_status.upper()}
Type: {get_order_type_label(order)}
{'='*50}
Item Name                 Size       Qty    Unit Price  Total Price
{'-'*50}
{items_text}
{'-'*50}
Subtotal:     Rs. {order.subtotal:>8.2f}
Tax (15%):    Rs. {order.tax_amount:>8.2f}
Discount ({order.discount_percentage:>4.1f}%): Rs. {order.discount_amount:>8.2f}
{f'Delivery Fee: Rs. {order.delivery_fee:>8.2f}' if order.delivery_fee > 0 else ''}
Total Amount: Rs. {order.total_amount:>8.2f}
{'='*50}
✂️ CUT HERE ✂️
{'='*50}
Thank you for your order!
Please prepare with care.
"""
            
            return receipt_text
            
        except Exception as e:
            logger.error(f"Error generating simple text receipt: {e}")
            return f"Error generating receipt: {e}"

    def generate_kitchen_receipt_html(self, order):
        try:
            logo_path =(os.path.join(os.path.dirname(__file__), 'pics', 'shoplogo.png'))
            # Convert Windows path to file:// URL for HTML display
            if logo_path:
                import urllib.parse
                logo_path = logo_path.replace('\\', '/')
                logo_path = f"file:///{urllib.parse.quote(logo_path, safe=':/')}"

            order_items = order.order_items
            if not order_items:
                logger.warning("No items found in relationship, trying direct query")
                order_items = self.session.query(FastFoodOrderItem).filter_by(order_id=order.id).all()
                logger.info(f"Direct query found {len(order_items)} items")
           
                # Fallback to order total if no items found
            subtotal = order.subtotal
            tax_amount = order.tax_amount
            discount_amount = order.discount_amount
            total_amount = order.total_amount
            logger.warning(f"Using fallback totals - Subtotal: {subtotal}, Tax: {tax_amount}, Discount: {discount_amount}, Total: {total_amount}")
            
            logger.info(f"Calculated totals - Subtotal: {subtotal}, Tax: {tax_amount}, Discount: {discount_amount}, Total: {total_amount}")
            items_html = ""
            if order_items:
                for item in order_items:
                    logger.info(f"Processing item: {item}")
                    if item.fast_food_menu_item_id:
                        # Regular menu item
                        menu_item = self.session.query(FastFoodMenuItem).get(item.fast_food_menu_item_id)
                        item_name = menu_item.name if menu_item else "Unknown Item"
                        logger.info(f"Menu item: {item_name}")
                    else:
                        # Deal item - get actual deal name
                        deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                        item_name = deal_name if deal_name else "Deal Package"
                        logger.info(f"Deal item: {item_name}")
                    
                    items_html += f"""
                        <tr>
                            <td style="font-size: 10px; padding: 4px 8px;">{item_name}</td>
                            <td style="font-size: 10px; padding: 4px 8px;">{item.size}</td>
                            <td style="font-size: 10px; padding: 4px 8px; text-align: center;">{item.quantity}</td>
                            <td style="font-size: 10px; padding: 4px 8px; text-align: right;">{item.unit_price:.2f}</td>
                            <td style="font-size: 10px; padding: 4px 8px; text-align: right;">{item.total_price:.2f}</td>
                        </tr>
                    """
                    
                    # Add custom instructions if any (cleaned of deal details)
                    cleaned_instructions = self.clean_custom_instructions(item.custom_instructions)
                    if cleaned_instructions:
                        items_html += f"""
                        <tr>
                            <td colspan="5" style="font-size: 9px; padding: 2px 0; color: #666; font-style: italic;">
                                📝 {cleaned_instructions}
                            </td>
                        </tr>
                        """
            else:
                # Fallback if no items found
                items_html = f"""
                    <tr>
                        <td colspan="5" style="text-align: center; font-style: italic; color: #666;">
                            Order Total: Rs. {order.total_amount:.2f}
                        </td>
                    </tr>
                """
                logger.warning("No items found, using fallback items table")
            

            # Beautiful receipt HTML
            html = f"""
            <!DOCTYPE html>
            <html lang="en">
            <head>
                <meta charset="UTF-8">
                <title>Receipt</title>
                <style>
                    body {{
                        font-family: Arial, Helvetica, sans-serif;
                        margin: 0px;
                        padding: 0px;
                        background-color: white;
                    }}
                    .receipt-container {{
                        width: 320px;
                        background: white;
                        padding: 0px;
                        margin: 0px;
                        
                    }}
                    .header {{
                        text-align: center;
                        border-bottom: 0px solid #000;
                        padding-bottom: 0px;
                        margin: 0px;
                    }}
                    .header h2 {{
                        font-size: 11px;
                        margin: 0px;
                        padding: 0px;
                        color: #000;
                    }}
                    .header p {{
                        font-size: 8px;
                        margin: 0px;
                        padding: 0px;
                        color: #000;
                    }}
                    .info, .totals {{
                        font-size: 8px;
                        margin: 0px;
                        padding: 0px;
                    }}
                    .info p {{
                        margin: 0px;
                        padding: 0px;
                        line-height: 1;
                    }}
                    .info-row {{
                        display: block;
                        margin: 0px;
                        padding: 0px;
                        width: 100%;
                        overflow: hidden;
                    }}
                    .info-row span {{
                        display: inline-block;
                        float: left;
                    }}
                    .info-row span.right-align {{
                        float: right;
                        text-align: right;
                    }}
                    .info p, .totals p {{
                        margin: 0px;
                        padding: 0px;
                    }}
                    .info strong, .totals strong {{
                        color: #000;
                    }}
                    table {{
                        width: 100%;
                        border-collapse: collapse;
                        margin: 0px;
                        padding: 0px;
                        table-layout: fixed;  /* Ensures fixed column widths */
                        border-bottom: 1px solid #000; /* Complete table border */
                        border-spacing: 0px;
                    }}
                    th {{
                        font-size: 10px;
                        padding: 2px 0px 2px 0px;
                        margin: 0px;
                        text-align: center;
                        background: white;
                        border-bottom: 1px solid #000; /* Complete border for header cells */
                        line-height: 1;
                        vertical-align: top;
                    }}
                     td {{
                        font-size: 9px;
                        padding: 2px 0px 2px 0px;
                        margin: 0px;
                        text-align: center;
                        border-bottom: 1px solid #000; /* Complete border for all cells */
                        line-height: 1;
                        vertical-align: top;
                    }}
                    .logo-container {{
                        display: flex;
                        flex-direction: column;
                        align-items: center;
                        margin: 0; /* Remove any default margins */
                        padding: 0; /* Remove any default padding */
                    
                    }}

                    .logo {{
                        max-height: 50px; /* Reduced from 50px, adjust based on your logo */
                        margin-bottom: 0px; /* Further reduced space, adjust as needed */
                        vertical-align: middle;
                                        }}
                    th {{
                        background: #dad9db;
                        color: #000;
                        text-align: left;
                        margin: 0px;
                        padding: 0px;
                    }}
                    /* Ensure proper column width distribution */
                    th.product {{ width: 40%; }}  
                    th.price, th.qty, th.size {{ width: 20%; }}
                    
                    tr {{
                        margin: 0px;
                        padding: 0px;
                        line-height: 1;
                    }}  

                    .footer {{
                        text-align: center;
                        font-size: 8px;
                        margin: 0px;
                        border-top: 0px solid #000;
                        padding: 0px;
                    }}
                    .footer .policy-item {{
                        text-align: left; /* Ensure left alignment for policy items */
                        margin: 0px; /* Reset margin to start from the left edge */
                        padding: 0px;
                    }}
                    .website-text {{
                        font-style: italic;
                        color: #555;
                        text-decoration: underline;
                    }}
                    .footer p {{
                        margin: 0px;
                        padding: 0px;
                    }}
                </style>
            </head>
            <body>
                <div class="receipt-container">
                    <div class="header">
                      
                        
                        <div class="header">Fast Food Kitchen Order</div>
                         <hr>
                    </div>
                    <div class="info" style="margin: 0px; padding: 0px;">
                        <p style="margin: 0px; padding: 0px; line-height: 1;"><strong>Order #:</strong> {get_receipt_order_number(order.order_number)}</p>
                        <p style="margin: 0px; padding: 0px; line-height: 1;"><strong>Date & Time:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M:%S')}</p>
                        <p style="margin: 0px; padding: 0px; line-height: 1;"><strong>Type:</strong> {get_order_type_label(order)}</p>
                    </div>

                    <table>
                        <thead>
                            <tr>
                                
                                <th class="product">Item Description</th>
                                <th class="size">__Size</th>
                                <th class="qty">__Qty</th> 
                               
                            </tr>
                        </thead>
                        <tbody>
                        <tbody>
                       
                     """
            if order_items:
                for item in order_items:
                    logger.info(f"Processing item: {item}")
                    if item.fast_food_menu_item_id:
                        # Regular menu item
                        menu_item = self.session.query(FastFoodMenuItem).get(item.fast_food_menu_item_id)
                        item_name = menu_item.name if menu_item else "Unknown Item"
                        logger.info(f"Menu item: {item_name}")
                    else:
                        # Deal item - get actual deal name
                        deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                        item_name = deal_name if deal_name else "Deal Package"
                        logger.info(f"Deal item: {item_name}")
                    
                    html += f"""
                        <tr>
                            <td>{item_name}</td>
                            <td>{item.size}</td>
                            <td>{item.quantity}</td>
                        </tr>
                    """
                    
                    # Add custom instructions if any (cleaned of deal details)
            
            else:
                # Fallback if no items found
                items_html = f"""
                    <tr>
                        <td colspan="5" style="text-align: center; font-style: italic; color: #666;">
                        </td>
                    </tr>
                """
                logger.warning("No items found, using fallback items table")
                     
            discount=order.discount_amount if order.discount_amount else 0
            total_tax=order.tax_amount if order.tax_amount else 0
            total_amount=order.total_amount if order.total_amount else 0
            delivery_fee=order.delivery_fee if order.delivery_fee else 0
            additional_chargess=order.additional_charges if order.additional_charges else 0
            html += f"""
                         </tbody>
                    </table>
                   
                    
                    <div class="totals">
                    </div>
               
               """
            
           
            html += f"""
             <hr>
                    <div class="footer">
                      
                    <p>Developed by:</p>
                    <p> UR SOFT VEHARI ,03196958176</p>
                            
                        </div>
                    </div>
                </body>
                </html>
                """

            return html
        except Exception as e:
            return ""  
    
    def print_kitchen_receipt_html(self, order):
        """Print kitchen receipt using HTML with larger fonts and centered headings"""
        try:
            # Check if kitchen receipt printing is enabled
            if not self.kitchen_receipt_checkbox.isChecked():
                QMessageBox.information(self, "Info", "Kitchen receipt printing is disabled.")
                return
            
            # Create HTML receipt with larger fonts and centered headings
            html = self.generate_kitchen_receipt_html(order)
            
            # Debug: Check if content is generated
            if not html:
                QMessageBox.warning(self, "Receipt Generation Error", "Failed to generate receipt HTML.")
                return

            doc = QTextDocument()
            doc.setHtml(html)

            # Set up the printer - KITCHEN receipt always goes to Company Details printer
            printer = QPrinter(QPrinter.HighResolution)
            resolved_name = resolve_company_printer_only(self.session)
            if not resolved_name:
                QMessageBox.critical(
                    self,
                    "Printer Error",
                    "No printer could be resolved.\n\n"
                    "Configure 'Printer Name' in Company Details or set a Windows default printer."
                )
                return
            printer.setPrinterName(resolved_name)

            # Use 80mm thermal printer size for receipts
            # Set custom size for 80mm thermal printer (80mm = 3.15 inches = 226.8 points)
            width_pt = 78 * 72 / 25.4  # Convert mm to points
            height_pt = 297 * 72 / 25.4  # 300mm height for adequate content
            custom_size = QSizeF(width_pt, height_pt)
            doc.setPageSize(custom_size)
            printer.setPageSize(QPrinter.Custom)
            printer.setPaperSize(custom_size, QPrinter.Point)

            # Configure margins and print
            printer.setPageMargins(0, 0, 0, 0, QPrinter.Point)
            printer.setFullPage(True)
            doc.print_(printer)

            QMessageBox.information(self, "Printed", f"Receipt has been sent to the printer '{printer.printerName()}'.")
        except Exception as e:
            logger.error(f"Error printing payment receipt: {e}")
            QMessageBox.warning(self, "Print Error", f"Failed to print payment receipt: {e}")

    
    # ══════════════════════════════════════════════════════════════════
    # TABLE MANAGEMENT & WAITER NOTIFICATIONS
    # ══════════════════════════════════════════════════════════════════

    def show_table_management(self):
        """Open the Table Management CRUD dialog"""
        try:
            dialog = TableManagementDialog(self.session, parent=self)
            dialog.exec_()
            self.load_tables()  # Refresh table combo after changes
        except Exception as e:
            logger.error(f"Error opening table management: {e}")
            QMessageBox.critical(self, "Error", f"Failed to open table management: {e}")

    def show_waiter_notifications(self):
        """Show a dialog listing ALL waiters pending orders, with a button to load into edit panel."""
        try:
            # Ensure we see the latest orders committed by waiter app
            try:
                self.session.rollback()
            except Exception:
                pass
            try:
                self.session.expire_all()
            except Exception:
                pass

            dialog = QDialog(self)
            dialog.setWindowTitle("🧑‍🍳 Waiters Pending Orders")
            dialog.setMinimumSize(980, 520)
            layout = QVBoxLayout(dialog)

            header_row = QHBoxLayout()
            header_row.addWidget(QLabel("Pending orders from all waiters (click Load to open in edit panel)"))
            header_row.addStretch()
            btn_refresh = QPushButton("🔄 Refresh")
            header_row.addWidget(btn_refresh)
            layout.addLayout(header_row)

            table = QTableWidget()
            table.setColumnCount(6)
            table.setHorizontalHeaderLabels(["Order #", "Time", "Table/Type", "Waiter", "Amount", ""])
            table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            table.setSelectionBehavior(QAbstractItemView.SelectRows)
            table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
            table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
            table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
            table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
            table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
            table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
            layout.addWidget(table)

            # Initialize "seen" set so opening the dialog never triggers voice
            dialog._seen_order_numbers = set()
            dialog._seen_initialized = False

            def load_rows():
                try:
                    try:
                        self.session.rollback()
                    except Exception:
                        pass
                    try:
                        self.session.expire_all()
                    except Exception:
                        pass

                    orders = (
                        self.session.query(FastFoodOrder)
                        .options(joinedload(FastFoodOrder.table))
                        # Show only active-in-progress orders; once it becomes READY it disappears from this list
                        .filter(FastFoodOrder.order_status.in_(['pending', 'preparing']))
                        # Only waiter orders
                        .filter(FastFoodOrder.waiter_user_id.isnot(None))
                        .order_by(FastFoodOrder.created_at.desc())
                        .limit(200)
                        .all()
                    )
                    # Track and highlight new arrivals while dialog is open
                    current_set = set([getattr(o, "order_number", "") for o in orders if getattr(o, "order_number", "")])
                    if not getattr(dialog, "_seen_initialized", False):
                        # First load: mark all as seen (no voice, no highlight)
                        dialog._seen_order_numbers = current_set
                        dialog._seen_initialized = True
                        new_orders = set()
                    else:
                        new_orders = current_set - (getattr(dialog, "_seen_order_numbers", set()) or set())
                        dialog._seen_order_numbers = current_set

                    table.setRowCount(len(orders))
                    for row, o in enumerate(orders):
                        table.setItem(row, 0, QTableWidgetItem(f"#{o.order_number}"))
                        try:
                            table.setItem(row, 1, QTableWidgetItem(o.created_at.strftime("%H:%M:%S")))
                        except Exception:
                            table.setItem(row, 1, QTableWidgetItem(""))

                        tbl = getattr(o, "table", None)
                        table_type = tbl.table_number if tbl else (getattr(o, "order_type", "") or "")
                        table.setItem(row, 2, QTableWidgetItem(table_type))
                        table.setItem(row, 3, QTableWidgetItem(getattr(o, "waiter_name", "") or ""))
                        table.setItem(row, 4, QTableWidgetItem(f"Rs.{float(getattr(o, 'total_amount', 0.0) or 0.0):.0f}"))

                        load_btn = QPushButton("⬇ Load / Edit")
                        load_btn.clicked.connect(lambda checked, order_no=o.order_number: self.load_existing_fast_food_order(order_no))
                        table.setCellWidget(row, 5, load_btn)

                        # Highlight brand-new orders
                        if getattr(o, "order_number", "") in new_orders:
                            highlight = QColor(255, 244, 204)  # light yellow
                            for c in range(0, 5):
                                itm = table.item(row, c)
                                if itm:
                                    itm.setBackground(highlight)
                            load_btn.setStyleSheet("background:#27AE60;color:white;font-weight:bold;")

                    # Update badge count immediately
                    self._waiter_notification_count = len(orders)
                    self._update_waiter_badge()
                    if new_orders:
                        self._notify_new_waiter_orders()
                except Exception as e:
                    logger.error(f"Error loading pending waiter orders: {e}")

            btn_refresh.clicked.connect(load_rows)
            load_rows()

            # Auto-refresh every 1s so list removes orders instantly when they become READY
            auto_timer = QTimer(dialog)
            auto_timer.timeout.connect(load_rows)
            auto_timer.start(1000)
            dialog.finished.connect(lambda *_: auto_timer.stop())

            dialog.exec_()

        except Exception as e:
            logger.error(f"Error showing waiter notifications: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load waiter notifications: {e}")

    def _free_table_dialog(self, occupied_tables):
        """Let the user pick an occupied table to mark as available."""
        try:
            items = [f"Table {t.table_number} – {t.table_name or 'No Name'}" for t in occupied_tables]
            choice, ok = QInputDialog.getItem(
                self, "Free Table", "Select table to mark as available:", items, 0, False
            )
            if ok and choice:
                idx = items.index(choice)
                tbl = occupied_tables[idx]
                self._update_table_status(tbl.id, 'available')
                QMessageBox.information(self, "Done", f"Table {tbl.table_number} is now available.")
        except Exception as e:
            logger.error(f"Error freeing table: {e}")

    def _update_waiter_badge(self):
        """Update the waiter notification button badge count."""
        try:
            count = self._waiter_notification_count
            if count > 0:
                self.waiter_notif_btn.setText(f"🧑‍🍳 Pending Orders ({count})")
                self.waiter_notif_btn.setStyleSheet(
                    "background-color:#E74C3C;color:white;font-weight:bold;padding:6px 10px;"
                    "border-radius:5px;font-size:11px;"
                )
            else:
                self.waiter_notif_btn.setText("🧑‍🍳 Pending Orders (0)")
                self.waiter_notif_btn.setStyleSheet(
                    "background-color:#F39C12;color:white;font-weight:bold;padding:6px 10px;"
                    "border-radius:5px;font-size:11px;"
                )
        except Exception:
            pass

    def _poll_table_and_waiter_status(self):
        """Polled frequently — refreshes table statuses and waiter pending orders count."""
        try:
            # Refresh tables in the combo box silently
            self.load_tables()

            # Count pending orders (all waiters) for the badge
            try:
                self.session.rollback()
            except Exception:
                pass
            try:
                self.session.expire_all()
            except Exception:
                pass
            # Only trigger voice for orders that came from waiter app (waiter_user_id set)
            base_q = self.session.query(FastFoodOrder).filter(
                FastFoodOrder.order_status.in_(['pending', 'preparing']),
                FastFoodOrder.waiter_user_id.isnot(None),
            )
            count = base_q.count()
            # Detect truly new orders by max(id)
            try:
                max_id = base_q.with_entities(func.max(FastFoodOrder.id)).scalar() or 0
            except Exception:
                max_id = 0
            self._waiter_notification_count = count
            self._update_waiter_badge()
            # Baseline: don't speak on startup
            if int(getattr(self, "_last_waiter_pending_max_id", 0) or 0) == 0:
                self._last_waiter_pending_max_id = int(max_id or 0)
            elif int(max_id or 0) > int(getattr(self, "_last_waiter_pending_max_id", 0) or 0):
                self._notify_new_waiter_orders()
            self._last_waiter_pending_count = count
            self._last_waiter_pending_max_id = int(max_id or 0)
        except Exception as e:
            logger.debug(f"Poll table/waiter status error (non-critical): {e}")

    def _notify_new_waiter_orders(self):
        """Sound + highlight when new waiter order arrives."""
        try:
            def _play_voice():
                """
                Speak "New order received" using Windows built-in TTS (no extra dependencies).
                Runs via PowerShell + .NET System.Speech.
                """
                try:
                    # Throttle so multiple new orders in a burst don't overlap voice
                    now_ts = time.time()
                    if (now_ts - float(getattr(self, "_last_voice_notify_ts", 0.0) or 0.0)) < 2.0:
                        return
                    self._last_voice_notify_ts = now_ts

                    # Use PowerShell to speak text (hidden window, async)
                    ps_cmd = (
                        "Add-Type -AssemblyName System.Speech; "
                        "$speak = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                        "$speak.Rate = 0; "
                        "$speak.Volume = 100; "
                        "$speak.Speak('New order received');"
                    )
                    subprocess.Popen(
                        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_cmd],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        stdin=subprocess.DEVNULL,
                        close_fds=True,
                    )
                except Exception:
                    # If voice fails, ignore (beep already covers notification)
                    pass

            # Voice (spoken "New order received")
            try:
                threading.Thread(target=_play_voice, daemon=True).start()
            except Exception:
                _play_voice()

            # Flash/highlight the notification button briefly
            try:
                if not hasattr(self, "waiter_notif_btn") or self.waiter_notif_btn is None:
                    return
                original = self.waiter_notif_btn.styleSheet()
                flash_style = (
                    "background-color:#2ECC71;color:white;font-weight:bold;padding:6px 10px;"
                    "border-radius:5px;font-size:11px;"
                )
                self.waiter_notif_btn.setStyleSheet(flash_style)
                QTimer.singleShot(800, lambda: self.waiter_notif_btn.setStyleSheet(original))
            except Exception:
                pass
        except Exception:
            pass


class TableManagementDialog(QDialog):
    """Full CRUD dialog for managing restaurant tables"""

    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.setWindowTitle("🪑 Table Management")
        self.setMinimumSize(820, 520)
        self.init_ui()
        self.load_table_data()

    def init_ui(self):
        layout = QVBoxLayout(self)

        # ── Header ──
        header = QLabel("🪑 Restaurant Table Management")
        header.setStyleSheet("font-size:18px;font-weight:bold;color:#2C3E50;margin-bottom:6px;")
        layout.addWidget(header)

        # ── Toolbar ──
        toolbar = QHBoxLayout()
        add_btn = QPushButton("➕ Add Table")
        add_btn.setStyleSheet("background:#27AE60;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;")
        add_btn.clicked.connect(self.add_table)
        toolbar.addWidget(add_btn)

        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.setStyleSheet("background:#3498DB;color:white;font-weight:bold;padding:6px 14px;border-radius:5px;")
        refresh_btn.clicked.connect(self.load_table_data)
        toolbar.addWidget(refresh_btn)

        toolbar.addStretch()
        layout.addLayout(toolbar)

        # ── Table widget ──
        self.table_widget = QTableWidget()
        self.table_widget.setColumnCount(10)
        self.table_widget.setHorizontalHeaderLabels([
            "ID", "Table #", "Name", "Capacity", "Section", "Status",
            "Active", "Free", "Edit", "Delete"
        ])
        h = self.table_widget.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        h.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(7, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(8, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(9, QHeaderView.ResizeToContents)
        self.table_widget.setStyleSheet("""
            QTableWidget { background:white; border:1px solid #E1E8ED; border-radius:4px; gridline-color:#ECF0F1; }
            QHeaderView::section { background:#2C3E50; color:white; padding:6px; border:none; font-weight:bold; font-size:11px; }
        """)
        self.table_widget.verticalHeader().setVisible(False)
        self.table_widget.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table_widget.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.table_widget)

        # ── Close button ──
        close_btn = QPushButton("Close")
        close_btn.setStyleSheet("background:#95A5A6;color:white;font-weight:bold;padding:8px 20px;border-radius:5px;")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)

    def load_table_data(self):
        """Load all tables into the grid"""
        try:
            tables = (
                self.session.query(RestaurantTable)
                .order_by(RestaurantTable.table_number)
                .all()
            )
            self.table_widget.setRowCount(len(tables))
            status_colors = {
                'available': '#27AE60', 'occupied': '#E74C3C',
                'reserved': '#F39C12', 'cleaning': '#E67E22', 'inactive': '#95A5A6'
            }
            for row, tbl in enumerate(tables):
                self.table_widget.setItem(row, 0, QTableWidgetItem(str(tbl.id)))
                self.table_widget.setItem(row, 1, QTableWidgetItem(tbl.table_number))
                self.table_widget.setItem(row, 2, QTableWidgetItem(tbl.table_name or ""))
                self.table_widget.setItem(row, 3, QTableWidgetItem(str(tbl.capacity)))
                self.table_widget.setItem(row, 4, QTableWidgetItem(tbl.section or ""))

                # Status badge
                status_item = QTableWidgetItem(tbl.status.upper())
                color = status_colors.get(tbl.status, '#95A5A6')
                status_item.setForeground(QColor(color))
                status_item.setFont(QFont("Arial", 10, QFont.Bold))
                self.table_widget.setItem(row, 5, status_item)

                active_item = QTableWidgetItem("Yes" if tbl.is_active else "No")
                active_item.setForeground(QColor('#27AE60' if tbl.is_active else '#E74C3C'))
                self.table_widget.setItem(row, 6, active_item)

                # Free button (only for occupied/reserved/cleaning tables)
                can_free = tbl.status in ('occupied', 'reserved', 'cleaning')
                free_btn = QPushButton("✅ Free")
                free_btn.setStyleSheet("background:#1ABC9C;color:white;font-weight:bold;padding:3px 8px;border-radius:3px;font-size:10px;")
                free_btn.setEnabled(can_free)
                free_btn.setToolTip("Mark this table as available" if can_free else "Already available")
                free_btn.clicked.connect(lambda checked, t=tbl: self.free_single_table(t.id))
                self.table_widget.setCellWidget(row, 7, free_btn)

                # Edit button
                edit_btn = QPushButton("✏️ Edit")
                edit_btn.setStyleSheet("background:#3498DB;color:white;font-weight:bold;padding:3px 8px;border-radius:3px;font-size:10px;")
                edit_btn.clicked.connect(lambda checked, t=tbl: self.edit_table(t.id))
                self.table_widget.setCellWidget(row, 8, edit_btn)

                # Delete button
                del_btn = QPushButton("🗑️ Del")
                del_btn.setStyleSheet("background:#E74C3C;color:white;font-weight:bold;padding:3px 8px;border-radius:3px;font-size:10px;")
                del_btn.clicked.connect(lambda checked, t=tbl: self.delete_table(t.id))
                self.table_widget.setCellWidget(row, 9, del_btn)
        except Exception as e:
            logger.error(f"Error loading table data: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load tables: {e}")

    def add_table(self):
        """Add a new restaurant table"""
        dlg = _TableFormDialog(self.session, parent=self)
        if dlg.exec_() == QDialog.Accepted:
            self.load_table_data()

    def edit_table(self, table_id):
        """Edit an existing restaurant table"""
        try:
            table = self.session.query(RestaurantTable).filter_by(id=table_id).first()
            if table:
                dlg = _TableFormDialog(self.session, table=table, parent=self)
                if dlg.exec_() == QDialog.Accepted:
                    self.load_table_data()
        except Exception as e:
            logger.error(f"Error editing table: {e}")

    def delete_table(self, table_id):
        """Delete a restaurant table"""
        try:
            table = self.session.query(RestaurantTable).filter_by(id=table_id).first()
            if not table:
                return
            reply = QMessageBox.question(
                self, "Confirm Delete",
                f"Are you sure you want to delete Table {table.table_number}?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                # Check if table has active orders
                active_orders = (
                    self.session.query(FastFoodOrder)
                    .filter(FastFoodOrder.table_id == table_id,
                            FastFoodOrder.order_status.in_(['pending', 'preparing', 'ready']))
                    .count()
                )
                if active_orders > 0:
                    QMessageBox.warning(
                        self, "Cannot Delete",
                        f"Table {table.table_number} has {active_orders} active order(s). "
                        "Please complete or cancel them first."
                    )
                    return
                self.session.delete(table)
                self.session.commit()
                self.load_table_data()
                QMessageBox.information(self, "Deleted", f"Table {table.table_number} deleted.")
        except Exception as e:
            logger.error(f"Error deleting table: {e}")
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"Failed to delete table: {e}")

    def free_single_table(self, table_id):
        """Mark one table as available"""
        try:
            table = self.session.query(RestaurantTable).filter_by(id=table_id).first()
            if not table:
                return
            if table.status == 'available':
                QMessageBox.information(self, "Already Available", f"Table {table.table_number} is already available.")
                return
            table.status = 'available'
            table.current_order_id = None
            table.occupied_since = None
            self.session.commit()
            self.load_table_data()
            QMessageBox.information(self, "Done", f"Table {table.table_number} is now available.")
        except Exception as e:
            logger.error(f"Error freeing table: {e}")
            self.session.rollback()


class _TableFormDialog(QDialog):
    """Add / Edit form for a single restaurant table"""

    def __init__(self, session, table=None, parent=None):
        super().__init__(parent)
        self.session = session
        self.table = table  # None → Add mode
        self.setWindowTitle("Edit Table" if table else "Add New Table")
        self.setMinimumWidth(400)
        self._build_ui()

    def _build_ui(self):
        form = QFormLayout(self)

        self.number_input = QLineEdit()
        self.number_input.setPlaceholderText("e.g. T1, A2, VIP-1")
        form.addRow("Table Number *:", self.number_input)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Window Seat, VIP Room 1")
        form.addRow("Table Name:", self.name_input)

        self.capacity_spin = QSpinBox()
        self.capacity_spin.setRange(1, 50)
        self.capacity_spin.setValue(4)
        form.addRow("Capacity:", self.capacity_spin)

        self.section_input = QLineEdit()
        self.section_input.setPlaceholderText("e.g. Main Hall, Outdoor, VIP")
        form.addRow("Section:", self.section_input)

        self.status_combo = QComboBox()
        for s in ['available', 'occupied', 'reserved', 'cleaning', 'inactive']:
            self.status_combo.addItem(s.capitalize(), s)
        form.addRow("Status:", self.status_combo)

        self.active_check = QCheckBox("Active")
        self.active_check.setChecked(True)
        form.addRow("", self.active_check)

        # Pre-fill for edit mode
        if self.table:
            self.number_input.setText(self.table.table_number)
            self.name_input.setText(self.table.table_name or "")
            self.capacity_spin.setValue(self.table.capacity)
            self.section_input.setText(self.table.section or "")
            idx = self.status_combo.findData(self.table.status)
            if idx >= 0:
                self.status_combo.setCurrentIndex(idx)
            self.active_check.setChecked(self.table.is_active)

        # Buttons
        btn_box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btn_box.accepted.connect(self._save)
        btn_box.rejected.connect(self.reject)
        form.addRow(btn_box)

    def _save(self):
        number = self.number_input.text().strip()
        if not number:
            QMessageBox.warning(self, "Validation", "Table Number is required.")
            return

        try:
            if self.table:
                # Edit existing
                self.table.table_number = number
                self.table.table_name = self.name_input.text().strip() or None
                self.table.capacity = self.capacity_spin.value()
                self.table.section = self.section_input.text().strip() or None
                self.table.status = self.status_combo.currentData()
                self.table.is_active = self.active_check.isChecked()
            else:
                # Check uniqueness
                existing = self.session.query(RestaurantTable).filter_by(table_number=number).first()
                if existing:
                    QMessageBox.warning(self, "Duplicate", f"Table '{number}' already exists.")
                    return
                new_table = RestaurantTable(
                    table_number=number,
                    table_name=self.name_input.text().strip() or None,
                    capacity=self.capacity_spin.value(),
                    section=self.section_input.text().strip() or None,
                    status=self.status_combo.currentData(),
                    is_active=self.active_check.isChecked()
                )
                self.session.add(new_table)
            self.session.commit()
            self.accept()
        except IntegrityError:
            self.session.rollback()
            QMessageBox.warning(self, "Error", f"Table number '{number}' is already in use.")
        except Exception as e:
            self.session.rollback()
            logger.error(f"Error saving table: {e}")
            QMessageBox.critical(self, "Error", f"Failed to save table: {e}")


class OrderHistoryDialog(QDialog):
    """Dialog for viewing order history and managing orders"""
    
    def __init__(self, session, main_window=None, parent=None):
        super().__init__(parent)
        self.session = session
        self.main_window = main_window
        self.setWindowTitle("📋 Order History & Management")
        self.setModal(True)
        self.setMinimumWidth(1000)
        self.setMinimumHeight(600)
        
        # Pagination attributes
        self.current_page = 1
        self.page_size = 50  # Load 50 orders per page for better performance
        self.total_pages = 1
        self.total_orders = 0
        self.current_orders = []  # Cache current orders for efficient updates

        # Auto-refresh when other POS views emit a data change (instant update in lists)
        try:
            if self.main_window is not None and hasattr(self.main_window, "data_changed"):
                self.main_window.data_changed.connect(lambda: self.filter_orders(keep_page=True))
        except Exception:
            pass

        # Fast auto-refresh to show waiter-app orders instantly (shared DB, no push events)
        self._last_refresh_signature = None
        self._auto_refresh_timer = QTimer(self)
        self._auto_refresh_timer.timeout.connect(self.refresh_if_changed)
        self._auto_refresh_timer.start(1000)  # 1s
        
        self.init_ui()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        
        # Header
        header = QLabel("📋 Order History & Management")
        header.setStyleSheet("font-size: 20px; font-weight: bold; color: #2C3E50; margin: 10px;")
        layout.addWidget(header)
        
        # Printer Info Group
        printer_group = QGroupBox("🖨️ Printer Information")
        printer_layout = QGridLayout()
        
        # Printer Info
        printer_layout.addWidget(QLabel("All receipts print to default printer (75mm thermal)"), 0, 0, 1, 2)
        
        # Kitchen Receipt Checkbox
        self.kitchen_receipt_checkbox = QCheckBox("Print Kitchen Receipt")
        self.kitchen_receipt_checkbox.setChecked(True)
        printer_layout.addWidget(self.kitchen_receipt_checkbox, 1, 0, 1, 2)
        
        printer_group.setLayout(printer_layout)
        layout.addWidget(printer_group)
        
        # Filter Controls
        filter_layout = QHBoxLayout()
        
        # Status Filter
        filter_layout.addWidget(QLabel("Status:"))
        self.status_filter = QComboBox()
        self.status_filter.addItems(["All", "pending", "preparing", "ready", "completed", "cancelled"])
        self.status_filter.currentTextChanged.connect(self.filter_orders)
        filter_layout.addWidget(self.status_filter)
        
        # Payment Filter
        filter_layout.addWidget(QLabel("Payment:"))
        self.payment_filter = QComboBox()
        self.payment_filter.addItems(["All", "pending", "paid", "cancelled"])
        self.payment_filter.currentTextChanged.connect(self.filter_orders)
        filter_layout.addWidget(self.payment_filter)
        
        # Date Filter
        filter_layout.addWidget(QLabel("Date:"))
        self.date_filter = QComboBox()
        self.date_filter.addItems(["Today", "Yesterday", "This Week", "This Month", "All"])
        self.date_filter.setCurrentText("Today")  # Set Today as default
        self.date_filter.currentTextChanged.connect(self.filter_orders)
        filter_layout.addWidget(self.date_filter)
        
        filter_layout.addStretch()
        
        # Refresh Button
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self.filter_orders)  # Use filter_orders instead of load_orders
        filter_layout.addWidget(refresh_btn)
        
        layout.addLayout(filter_layout)
        
        # Pagination Controls
        pagination_layout = QHBoxLayout()
        pagination_layout.setSpacing(10)
        
        # Previous Page Button
        self.btn_prev_page = QPushButton("◀ Previous")
        self.btn_prev_page.clicked.connect(self.prev_page)
        self.btn_prev_page.setEnabled(False)
        pagination_layout.addWidget(self.btn_prev_page)
        
        # Page Indicator Label
        self.lbl_page_indicator = QLabel("Page 1 of 1")
        self.lbl_page_indicator.setAlignment(Qt.AlignCenter)
        pagination_layout.addWidget(self.lbl_page_indicator)
        
        # Next Page Button
        self.btn_next_page = QPushButton("Next ▶")
        self.btn_next_page.clicked.connect(self.next_page)
        self.btn_next_page.setEnabled(False)
        pagination_layout.addWidget(self.btn_next_page)
        
        # Total Orders Label
        self.lbl_total_orders = QLabel("Total Orders: 0")
        pagination_layout.addStretch()
        pagination_layout.addWidget(self.lbl_total_orders)
        
        layout.addLayout(pagination_layout)
        
        # Orders Table
        self.orders_table = QTableWidget()
        self.orders_table.setColumnCount(10)
        self.orders_table.setHorizontalHeaderLabels([
            "Order #", "Date/Time", "Customer", "Items", "Status", "Payment", "Discount", "Total", "Actions", "Receipt"
        ])
        
        # Set table properties
        header = self.orders_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # Order #
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Date/Time
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # Customer
        header.setSectionResizeMode(3, QHeaderView.Stretch)  # Items
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Status
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)  # Payment
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)  # Discount
        header.setSectionResizeMode(7, QHeaderView.ResizeToContents)  # Total
        header.setSectionResizeMode(8, QHeaderView.ResizeToContents)  # Actions
        header.setSectionResizeMode(9, QHeaderView.ResizeToContents)  # Receipt
        
        layout.addWidget(self.orders_table)
        
        # Close Button
        close_btn = QPushButton("❌ Close")
        close_btn.clicked.connect(self.close)
        close_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 10px;")
        layout.addWidget(close_btn)
        
        self.setLayout(layout)
        
        # Load initial data with today's filter
        self.filter_orders()
        
    def load_orders(self):
        """Load orders from database - deprecated, use filter_orders instead"""
        # Redirect to filter_orders for consistency
        self.filter_orders()
            
    def filter_orders(self, keep_page: bool = False):
        """Filter orders based on selected criteria with pagination"""
        try:
            # IMPORTANT: end any long-running read transaction so we can see new/updated orders committed by other apps
            try:
                self.session.rollback()
            except Exception:
                pass
            try:
                self.session.expire_all()
            except Exception:
                pass

            # Reset to first page when filtering (unless requested to keep current page)
            if not keep_page:
                self.current_page = 1
            
            status_filter = self.status_filter.currentText()
            payment_filter = self.payment_filter.currentText()
            date_filter = self.date_filter.currentText()
            
            # Build base query with eager loading to prevent N+1 queries
            query = self.session.query(FastFoodOrder).options(
                selectinload(FastFoodOrder.order_items).selectinload(FastFoodOrderItem.fast_food_menu_item),
                joinedload(FastFoodOrder.customer)
            )
            
            # Apply status filter
            if status_filter != "All":
                query = query.filter(FastFoodOrder.order_status == status_filter)
                
            # Apply payment filter
            if payment_filter != "All":
                query = query.filter(FastFoodOrder.payment_status == payment_filter)
                
            # Apply date filter
            if date_filter == "Today":
                today = datetime.now().date()
                tomorrow = today + timedelta(days=1)
                query = query.filter(FastFoodOrder.created_at >= today)
                query = query.filter(FastFoodOrder.created_at < tomorrow)
            elif date_filter == "Yesterday":
                yesterday = datetime.now().date() - timedelta(days=1)
                today = datetime.now().date()
                query = query.filter(FastFoodOrder.created_at >= yesterday)
                query = query.filter(FastFoodOrder.created_at < today)
            elif date_filter == "This Week":
                week_start = datetime.now().date() - timedelta(days=datetime.now().weekday())
                query = query.filter(FastFoodOrder.created_at >= week_start)
            elif date_filter == "This Month":
                month_start = datetime.now().date().replace(day=1)
                query = query.filter(FastFoodOrder.created_at >= month_start)
            
            # Count total orders for pagination
            self.total_orders = query.count()
            self.total_pages = max(1, (self.total_orders + self.page_size - 1) // self.page_size)

            # Clamp page if keeping page
            if keep_page:
                self.current_page = max(1, min(self.current_page, self.total_pages))
            
            # Apply pagination
            offset = (self.current_page - 1) * self.page_size
            orders = query.order_by(FastFoodOrder.created_at.desc()).offset(offset).limit(self.page_size).all()
            
            # Cache current orders for efficient updates
            self.current_orders = orders
            
            self.display_orders(orders)
            
            # Update pagination controls
            self.update_pagination_controls()
            
            # Update window title with filter info
            filter_info = f"📋 Order History & Management - {self.total_orders} orders"
            if date_filter != "All":
                filter_info += f" ({date_filter})"
            self.setWindowTitle(filter_info)

            # Update signature after a successful refresh
            try:
                self._last_refresh_signature = self._compute_refresh_signature()
            except Exception:
                pass
            
        except Exception as e:
            logger.error(f"Error filtering orders: {e}")
            QMessageBox.warning(self, "Filter Error", f"Failed to filter orders: {e}")

    def _base_filtered_query(self):
        """Build the base filtered query (no pagination) used by both filter + signature checks."""
        status_filter = self.status_filter.currentText()
        payment_filter = self.payment_filter.currentText()
        date_filter = self.date_filter.currentText()

        query = self.session.query(FastFoodOrder)

        if status_filter != "All":
            query = query.filter(FastFoodOrder.order_status == status_filter)

        if payment_filter != "All":
            query = query.filter(FastFoodOrder.payment_status == payment_filter)

        if date_filter == "Today":
            today = datetime.now().date()
            tomorrow = today + timedelta(days=1)
            query = query.filter(FastFoodOrder.created_at >= today)
            query = query.filter(FastFoodOrder.created_at < tomorrow)
        elif date_filter == "Yesterday":
            yesterday = datetime.now().date() - timedelta(days=1)
            today = datetime.now().date()
            query = query.filter(FastFoodOrder.created_at >= yesterday)
            query = query.filter(FastFoodOrder.created_at < today)
        elif date_filter == "This Week":
            week_start = datetime.now().date() - timedelta(days=datetime.now().weekday())
            query = query.filter(FastFoodOrder.created_at >= week_start)
        elif date_filter == "This Month":
            month_start = datetime.now().date().replace(day=1)
            query = query.filter(FastFoodOrder.created_at >= month_start)

        return query

    def _compute_refresh_signature(self):
        """
        Compute a lightweight signature to detect DB changes (new orders or edits)
        without re-rendering the whole table every tick.
        """
        # Ensure we don't keep stale state when other app (waiter) writes
        try:
            # End any open read transaction so we don't keep a snapshot
            self.session.rollback()
        except Exception:
            pass
        try:
            self.session.expire_all()
        except Exception:
            pass

        q = self._base_filtered_query()
        updated_col = getattr(FastFoodOrder, "updated_at", FastFoodOrder.created_at)
        sig = q.with_entities(
            func.count(FastFoodOrder.id),
            func.max(FastFoodOrder.id),
            func.max(updated_col),
        ).first()
        return (int(sig[0] or 0), int(sig[1] or 0), sig[2].isoformat() if sig[2] else None)

    def refresh_if_changed(self):
        """Auto-refresh order history quickly when DB changes are detected."""
        try:
            new_sig = self._compute_refresh_signature()
            if self._last_refresh_signature != new_sig:
                self.filter_orders(keep_page=True)
        except Exception:
            # Never crash UI because of the timer
            pass
    
    def update_pagination_controls(self):
        """Update pagination control states"""
        self.btn_prev_page.setEnabled(self.current_page > 1)
        self.btn_next_page.setEnabled(self.current_page < self.total_pages)
        self.lbl_page_indicator.setText(f"Page {self.current_page} of {self.total_pages}")
        self.lbl_total_orders.setText(f"Total Orders: {self.total_orders}")
    
    def prev_page(self):
        """Navigate to previous page"""
        if self.current_page > 1:
            self.current_page -= 1
            self.filter_orders()
    
    def next_page(self):
        """Navigate to next page"""
        if self.current_page < self.total_pages:
            self.current_page += 1
            self.filter_orders()
            
    def display_orders(self, orders):
        """Display orders in the table with optimized rendering"""
        # Disable table updates during population for better performance
        self.orders_table.setUpdatesEnabled(False)
        self.orders_table.setRowCount(0)
        self.orders_table.setRowCount(len(orders))
        
        try:
            for row, order in enumerate(orders):
                # Order Number
                self.orders_table.setItem(row, 0, QTableWidgetItem(f"#{order.order_number}"))
                
                # Date/Time
                datetime_str = order.created_at.strftime("%m/%d %H:%M")
                self.orders_table.setItem(row, 1, QTableWidgetItem(datetime_str))
                
                # Customer
                customer_text = get_order_customer_display(order, include_phone=True)
                self.orders_table.setItem(row, 2, QTableWidgetItem(customer_text))
                
                # Items - optimized to handle large item lists
                items_list = []
                if order.order_items:
                    for item in order.order_items[:5]:  # Limit to first 5 items for display
                        if item.fast_food_menu_item:
                            item_name = item.fast_food_menu_item.name
                        else:
                            # Deal item - get actual deal name
                            deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                            item_name = deal_name if deal_name else 'Unknown Deal'
                        items_list.append(f"{item.quantity}x {item_name} ({item.size})")
                    
                    if len(order.order_items) > 5:
                        items_list.append(f"... +{len(order.order_items) - 5} more")
                
                items_text = ", ".join(items_list) if items_list else "No items"
                items_item = QTableWidgetItem(items_text)
                items_item.setToolTip(items_text)  # Show full list on hover
                self.orders_table.setItem(row, 3, items_item)
                
                # Status
                status_item = QTableWidgetItem(order.order_status.title())
                if order.order_status == 'pending':
                    status_item.setBackground(QColor(255, 200, 200))
                elif order.order_status == 'preparing':
                    status_item.setBackground(QColor(255, 255, 200))
                elif order.order_status == 'ready':
                    status_item.setBackground(QColor(200, 255, 200))
                elif order.order_status == 'completed':
                    status_item.setBackground(QColor(200, 255, 200))
                self.orders_table.setItem(row, 4, status_item)
                
                # Payment Status
                payment_item = QTableWidgetItem(order.payment_status.title())
                if order.payment_status == 'paid':
                    payment_item.setBackground(QColor(200, 255, 200))
                elif order.payment_status == 'cancelled':
                    payment_item.setBackground(QColor(220, 220, 220))
                else:
                    payment_item.setBackground(QColor(255, 200, 200))
                self.orders_table.setItem(row, 5, payment_item)
                
                # Discount
                disc_amt = float(getattr(order, "discount_amount", 0.0) or 0.0)
                self.orders_table.setItem(row, 6, QTableWidgetItem(f"Rs. {disc_amt:.2f}"))
                
                # Total
                total_item = QTableWidgetItem(f"Rs. {order.total_amount:.2f}")
                self.orders_table.setItem(row, 7, total_item)
                
                # Actions
                actions_widget = self.create_actions_widget(order, row)
                self.orders_table.setCellWidget(row, 8, actions_widget)
                
                # Receipt
                receipt_widget = self.create_receipt_widget(order, row)
                self.orders_table.setCellWidget(row, 9, receipt_widget)
        finally:
            # Re-enable table updates
            self.orders_table.setUpdatesEnabled(True)
    
    def update_single_order_row(self, order, row=None):
        """Update a single order row in the table without reloading everything"""
        if row is None:
            # Find the row for this order
            for i in range(self.orders_table.rowCount()):
                order_num_item = self.orders_table.item(i, 0)
                if order_num_item and order_num_item.text() == f"#{order.order_number}":
                    row = i
                    break
        
        if row is None or row >= self.orders_table.rowCount():
            # Order not in current view, just refresh filters
            self.filter_orders()
            return
        
        try:
            # Refresh order from database to get latest data
            self.session.refresh(order)
            
            # Update Status
            status_item = QTableWidgetItem(order.order_status.title())
            if order.order_status == 'pending':
                status_item.setBackground(QColor(255, 200, 200))
            elif order.order_status == 'preparing':
                status_item.setBackground(QColor(255, 255, 200))
            elif order.order_status == 'ready':
                status_item.setBackground(QColor(200, 255, 200))
            elif order.order_status == 'completed':
                status_item.setBackground(QColor(200, 255, 200))
            self.orders_table.setItem(row, 4, status_item)
            
            # Update Payment Status
            payment_item = QTableWidgetItem(order.payment_status.title())
            if order.payment_status == 'paid':
                payment_item.setBackground(QColor(200, 255, 200))
            elif order.payment_status == 'cancelled':
                payment_item.setBackground(QColor(220, 220, 220))
            else:
                payment_item.setBackground(QColor(255, 200, 200))
            self.orders_table.setItem(row, 5, payment_item)
            
            # Update Discount
            disc_amt = float(getattr(order, "discount_amount", 0.0) or 0.0)
            self.orders_table.setItem(row, 6, QTableWidgetItem(f"Rs. {disc_amt:.2f}"))
            
            # Update Total
            self.orders_table.setItem(row, 7, QTableWidgetItem(f"Rs. {order.total_amount:.2f}"))
            
            # Update Actions widget
            actions_widget = self.create_actions_widget(order, row)
            self.orders_table.setCellWidget(row, 8, actions_widget)
            
            # Update Receipt widget
            receipt_widget = self.create_receipt_widget(order, row)
            self.orders_table.setCellWidget(row, 9, receipt_widget)
            
        except Exception as e:
            logger.error(f"Error updating order row: {e}")
            # Fallback to full refresh if update fails
            self.filter_orders()
            
    def create_actions_widget(self, order, row=None):
        """Create actions widget for order management"""
        widget = QWidget()
        layout = QHBoxLayout()
        
        # Edit/reopen for unpaid, not-cancelled orders
        if getattr(order, "payment_status", None) != "paid" and getattr(order, "order_status", None) not in ("cancelled", "completed", "delivered"):
            edit_btn = QPushButton("✏️ Edit")
            edit_btn.clicked.connect(lambda checked, o=order: self.open_in_fast_food_edit(o))
            edit_btn.setStyleSheet("background-color: #34495E; color: white; font-weight: bold; font-size: 10px;")
            layout.addWidget(edit_btn)

        if order.order_status == 'pending':
            start_btn = QPushButton("🚀 Start")
            start_btn.clicked.connect(lambda checked, o=order, r=row: self.update_order_status(o, 'preparing', r))
            start_btn.setStyleSheet("background-color: #F39C12; color: white; font-weight: bold; font-size: 10px;")
            layout.addWidget(start_btn)

            cancel_btn = QPushButton("❌ Cancel")
            cancel_btn.clicked.connect(lambda checked, o=order, r=row: self.cancel_order(o, r))
            cancel_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; font-size: 10px;")
            layout.addWidget(cancel_btn)
            
        elif order.order_status == 'preparing':
            complete_btn = QPushButton("✅ Ready")
            complete_btn.clicked.connect(lambda checked, o=order, r=row: self.update_order_status(o, 'ready', r))
            complete_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; font-size: 10px;")
            layout.addWidget(complete_btn)
            
        elif order.order_status == 'ready' and order.payment_status == 'pending':
            payment_btn = QPushButton("💳 Mark Paid")
            payment_btn.clicked.connect(lambda checked, o=order, r=row: self.mark_order_paid(o, r))
            payment_btn.setStyleSheet("background-color: #9B59B6; color: white; font-weight: bold; font-size: 10px;")
            layout.addWidget(payment_btn)

            cancel_btn = QPushButton("❌ Cancel")
            cancel_btn.clicked.connect(lambda checked, o=order, r=row: self.cancel_order(o, r))
            cancel_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; font-size: 10px;")
            layout.addWidget(cancel_btn)
            
        layout.setContentsMargins(0, 0, 0, 0)
        widget.setLayout(layout)
        return widget

    def open_in_fast_food_edit(self, order):
        """Open Fast Food Orders tab and load this order for editing."""
        try:
            mw = self.main_window
            if mw is None or not hasattr(mw, "open_tab") or not hasattr(mw, "tab_widget"):
                QMessageBox.warning(self, "Not Available", "Main window not available to open Fast Food Orders.")
                return

            mw.open_tab("FastFoodOrderView", "Fast Food Orders")
            view = mw.tab_widget.currentWidget()
            if not view or not hasattr(view, "load_existing_fast_food_order"):
                QMessageBox.warning(self, "Not Available", "Fast Food Orders view not available.")
                return

            view.load_existing_fast_food_order(getattr(order, "order_number", ""))
        except Exception as e:
            logger.error(f"Error opening order in edit: {e}")
            QMessageBox.critical(self, "Error", f"Failed to open for edit: {e}")

    def _restore_ingredient_stock(self, requirements_total: dict):
        """Restore Ingredient.current_stock by requirements_total (ingredient_id -> qty)."""
        if not requirements_total:
            return
        for ing_id, qty in requirements_total.items():
            ing = self.session.query(Ingredient).filter_by(id=ing_id).first()
            if not ing:
                continue
            ing.current_stock = float(getattr(ing, 'current_stock', 0.0) or 0.0) + float(qty or 0.0)
            self.session.add(ing)
        
    def create_receipt_widget(self, order, row=None):
        """Create receipt widget for printing receipts"""
        widget = QWidget()
        layout = QHBoxLayout()
        
        if order.order_status == 'preparing':
            kitchen_receipt_btn = QPushButton("🍳 Kitchen")
            kitchen_receipt_btn.clicked.connect(lambda checked, o=order: self.print_kitchen_receipt_html(o))
            kitchen_receipt_btn.setStyleSheet("background-color: #E67E22; color: white; font-weight: bold; font-size: 10px;")
            layout.addWidget(kitchen_receipt_btn)
            
        if order.payment_status == 'paid':
            payment_receipt_btn = QPushButton("💳 Payment")
            payment_receipt_btn.clicked.connect(lambda checked, o=order: self.print_payment_receipt(o))
            payment_receipt_btn.setStyleSheet("background-color: #3498DB; color: white; font-weight: bold; font-size: 10px;")
            layout.addWidget(payment_receipt_btn)
            
        layout.setContentsMargins(0, 0, 0, 0)
        widget.setLayout(layout)
        return widget
        
    def update_order_status(self, order, new_status, row=None):
        """Update order status efficiently - only update affected row"""
        try:
            order.order_status = new_status
            if new_status == 'ready':
                order.preparation_end_time = datetime.now()
            elif new_status == 'preparing':
                order.preparation_start_time = datetime.now()
            
            self.session.commit()
            
            # Update only the affected row instead of reloading everything
            self.update_single_order_row(order, row)

            # Notify other tabs/widgets (order history, pending orders list) to refresh instantly
            try:
                if self.main_window is not None and hasattr(self.main_window, "data_changed"):
                    self.main_window.data_changed.emit()
            except Exception:
                pass
            
            QMessageBox.information(self, "Success", f"Order #{order.order_number} status updated to {new_status}")
            
        except Exception as e:
            logger.error(f"Error updating order status: {e}")
            QMessageBox.critical(self, "Error", f"Failed to update order status: {e}")
            # Fallback to full refresh on error
            self.filter_orders()

    def cancel_order(self, order, row=None):
        """
        Cancel order rules:
        - Cancel BEFORE preparation starts (pending, no preparation_start_time):
          restore stock, set cost=0, paid=0
        - Cancel AFTER fully ready (ready, unpaid):
          keep cost (loss), paid=0
        """
        try:
            if not order:
                return

            status = getattr(order, 'order_status', None)
            payment_status = getattr(order, 'payment_status', None)
            started = bool(getattr(order, 'preparation_start_time', None))

            if payment_status == 'paid':
                QMessageBox.warning(self, "Not Allowed", "Paid orders cannot be cancelled.")
                return

            cancel_before_prep = (status == 'pending' and not started)
            cancel_after_ready = (status == 'ready' and payment_status == 'pending')

            if not (cancel_before_prep or cancel_after_ready):
                QMessageBox.warning(
                    self,
                    "Not Allowed",
                    "This order can only be cancelled when:\n"
                    "- Pending (not started), or\n"
                    "- Ready (unpaid)."
                )
                return

            if cancel_before_prep:
                msg = (
                    f"Cancel Order #{order.order_number} before preparation?\n\n"
                    "Result:\n"
                    "- Paid Amount = 0\n"
                    "- Cost = 0 (no loss)\n"
                    "- Stock will be restored"
                )
            else:
                msg = (
                    f"Cancel Order #{order.order_number} after it is ready?\n\n"
                    "Result:\n"
                    "- Paid Amount = 0\n"
                    "- Cost will remain (loss)"
                )

            reply = QMessageBox.question(
                self,
                "Confirm Cancellation",
                msg,
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return

            # Keep originals for financial reversal logic
            original_total_amount = float(getattr(order, 'total_amount', 0.0) or 0.0)

            # If cancelling before prep, restore stock + zero out costs
            if cancel_before_prep:
                helper = self._get_cost_stock_helper()
                requirements_total = helper._compute_order_costs(order)  # ensures requirements are accurate

                if getattr(order, 'inventory_applied', False):
                    self._restore_ingredient_stock(requirements_total)
                    order.inventory_applied = False

                # Zero out stored costs for item-level reports
                for oi in list(getattr(order, 'order_items', []) or []):
                    oi.cost_per_unit = 0.0
                    oi.total_cost = 0.0
                    self.session.add(oi)
                order.total_cost = 0.0
                order.profit_amount = 0.0

            # Always: cancelled => no revenue, no payment
            order.subtotal = 0.0
            order.tax_amount = 0.0
            order.discount_amount = 0.0
            order.delivery_fee = 0.0
            order.additional_charges = 0.0
            order.total_amount = 0.0
            order.payment_status = 'cancelled'
            order.order_status = 'cancelled'
            # Keep stored profit_amount consistent for any screens that use it
            order.profit_amount = float(0.0 - float(getattr(order, "total_cost", 0.0) or 0.0))

            # Update linked Sale(s) (fast food orders are linked by order_number string)
            sale_q = self.session.query(Sale).filter(Sale.fast_food_order_number == getattr(order, 'order_number', None))
            sales = sale_q.all()
            for sale in sales:
                sale_original_total = float(getattr(sale, 'total_amount', 0.0) or 0.0)
                sale.total_amount = 0.0
                sale.received_amount = 0.0
                sale.change = 0.0
                sale.discount = 0.0
                sale.delivery_fee = 0.0
                sale.additional_charges = 0.0
                sale.tax_amount = 0.0

                if cancel_before_prep:
                    sale.cost_amount = 0.0

                # Reverse customer credit if this was a credit sale (avoid double reversal)
                if getattr(sale, 'payment_method', None) == 'credit' and getattr(sale, 'customer_id', None):
                    customer = self.session.query(Customer).filter_by(id=sale.customer_id).first()
                    if customer and sale_original_total > 0:
                        existing_rev = (
                            self.session.query(CreditTransaction)
                            .filter(CreditTransaction.customer_id == customer.id)
                            .filter(CreditTransaction.description == f"Cancelled Fast Food Order #{order.order_number}")
                            .first()
                        )
                        if not existing_rev:
                            credit_amount = sale_original_total
                            ct = CreditTransaction(
                                customer_id=customer.id,
                                register_id=getattr(sale, 'register_id', None),
                                transaction_date=datetime.now(),
                                amount=float(-credit_amount),
                                description=f"Cancelled Fast Food Order #{order.order_number}",
                                via="sale",
                                current_credit=float(getattr(customer, 'current_credit', 0.0) or 0.0),
                                remaining_credit=float((getattr(customer, 'current_credit', 0.0) or 0.0) - credit_amount),
                                bank_id=None
                            )
                            self.session.add(ct)
                            customer.current_credit = float((getattr(customer, 'current_credit', 0.0) or 0.0) - credit_amount)
                            self.session.add(customer)

                self.session.add(sale)

            self.session.commit()

            # Notify other tabs/widgets to refresh instantly
            try:
                if self.main_window is not None and hasattr(self.main_window, "data_changed"):
                    self.main_window.data_changed.emit()
            except Exception:
                pass

            # Update only the affected row
            self.update_single_order_row(order, row)
            QMessageBox.information(self, "Cancelled", f"Order #{order.order_number} cancelled successfully.")

        except Exception as e:
            logger.error(f"Error cancelling order: {e}")
            QMessageBox.critical(self, "Error", f"Failed to cancel order: {e}")
            try:
                self.session.rollback()
            except Exception:
                pass
            
    # -----------------------------
    # Ingredient cost + stock logic
    # (Order History dialog also needs this for "Mark Paid")
    # -----------------------------
    def _get_cost_stock_helper(self):
        """
        Prefer delegating to parent view if it has the helper methods, otherwise use local copies.
        This avoids missing-attribute errors when OrderHistoryDialog is used standalone.
        """
        try:
            p = self.parent()
            if p and hasattr(p, '_compute_order_costs') and hasattr(p, '_deduct_ingredient_stock'):
                return p
        except Exception:
            pass
        return self

    def _extract_deal_id(self, custom_instructions: str):
        if not custom_instructions or 'DEAL_ID:' not in custom_instructions:
            return None
        try:
            import re
            m = re.search(r'DEAL_ID:(\d+)', custom_instructions)
            return int(m.group(1)) if m else None
        except Exception:
            return None

    def _get_recipe_requirements_for_menu_item(self, menu_item_id: int, size_name: str = None):
        """
        Returns (cost_per_unit, requirements_dict) where requirements_dict is ingredient_id -> qty_per_unit
        """
        requirements = {}
        cost_per_unit = 0.0

        size_obj = None
        try:
            s = (size_name or "").strip()
            if s and s.lower() != "standard" and s.lower() != "deal package":
                size_obj = (
                    self.session.query(FastFoodSize)
                    .filter_by(fast_food_menu_item_id=menu_item_id, size_name=s)
                    .first()
                )
        except Exception:
            size_obj = None

        q = (
            self.session.query(FastFoodIngredient)
            .options(joinedload(FastFoodIngredient.ingredient))
            .filter(FastFoodIngredient.fast_food_menu_item_id == menu_item_id)
        )
        if size_obj is not None:
            mappings = q.filter(FastFoodIngredient.fast_food_size_id == size_obj.id).all()
            if not mappings:
                mappings = q.filter(FastFoodIngredient.fast_food_size_id.is_(None)).all()
        else:
            mappings = q.filter(FastFoodIngredient.fast_food_size_id.is_(None)).all()

        for m in mappings:
            qty = float(m.quantity or 0.0)
            if not m.ingredient_id or qty <= 0:
                continue
            requirements[m.ingredient_id] = requirements.get(m.ingredient_id, 0.0) + qty
            price = float(getattr(m.ingredient, 'purchase_price_per_unit', 0.0) or 0.0) if m.ingredient else 0.0
            cost_per_unit += qty * price
        return cost_per_unit, requirements

    def _compute_order_costs(self, order: FastFoodOrder):
        """
        Computes and stores:
        - FastFoodOrderItem.cost_per_unit / total_cost
        - FastFoodOrder.total_cost / profit_amount
        Does NOT deduct stock.
        Returns requirements dict: ingredient_id -> total_qty_for_entire_order
        """
        requirements_total = {}
        total_cost = 0.0

        items = list(getattr(order, 'order_items', []) or [])
        if not items and order.id:
            items = self.session.query(FastFoodOrderItem).filter_by(order_id=order.id).all()

        for oi in items:
            cost_per_unit = 0.0
            req = {}

            if oi.fast_food_menu_item_id:
                cost_per_unit, req = self._get_recipe_requirements_for_menu_item(oi.fast_food_menu_item_id, getattr(oi, "size", None))
            else:
                deal_id = self._extract_deal_id(getattr(oi, 'custom_instructions', None))
                if deal_id:
                    deal_items = self.session.query(FastFoodDealItem).filter_by(deal_id=deal_id).all()
                    for di in deal_items:
                        di_qty = float(getattr(di, 'quantity', 0) or 0.0)
                        if di_qty <= 0:
                            continue
                        if di.fast_food_menu_item_id:
                            sub_cost, sub_req = self._get_recipe_requirements_for_menu_item(di.fast_food_menu_item_id, getattr(di, "size", None))
                            cost_per_unit += sub_cost * di_qty
                            for ing_id, q in sub_req.items():
                                req[ing_id] = req.get(ing_id, 0.0) + (q * di_qty)
                        elif di.ingredient_id:
                            ing = self.session.query(Ingredient).filter_by(id=di.ingredient_id).first()
                            price = float(getattr(ing, 'purchase_price_per_unit', 0.0) or 0.0) if ing else 0.0
                            cost_per_unit += di_qty * price
                            req[di.ingredient_id] = req.get(di.ingredient_id, 0.0) + di_qty

            qty_ordered = float(getattr(oi, 'quantity', 0) or 0.0)
            oi.cost_per_unit = float(cost_per_unit or 0.0)
            oi.total_cost = float((cost_per_unit or 0.0) * qty_ordered)
            total_cost += oi.total_cost

            for ing_id, per_unit_qty in req.items():
                requirements_total[ing_id] = requirements_total.get(ing_id, 0.0) + (float(per_unit_qty) * qty_ordered)

        order.total_cost = float(total_cost or 0.0)
        order.profit_amount = float((float(getattr(order, 'total_amount', 0.0) or 0.0) - order.total_cost))
        return requirements_total

    def _deduct_ingredient_stock(self, requirements_total: dict):
        """Deduct Ingredient.current_stock by requirements_total (ingredient_id -> qty)."""
        if not requirements_total:
            return

        company = self.session.query(CompanyDetails).first()
        raw_allow_negative = getattr(company, 'allow_negative_stock', False) if company else False
        if isinstance(raw_allow_negative, str):
            allow_negative = raw_allow_negative.strip().lower() in ("1", "true", "yes", "y", "on")
        else:
            allow_negative = bool(raw_allow_negative)

        if not allow_negative:
            shortages = []
            for ing_id, needed in requirements_total.items():
                ing = self.session.query(Ingredient).filter_by(id=ing_id).first()
                current = float(getattr(ing, 'current_stock', 0.0) or 0.0) if ing else 0.0
                if ing and current < float(needed or 0.0):
                    shortages.append(f"{ing.name}: need {needed:.3f} {ing.unit}, have {current:.3f} {ing.unit}")
            if shortages:
                raise ValueError("Not enough ingredient stock:\n" + "\n".join(shortages))

        for ing_id, needed in requirements_total.items():
            ing = self.session.query(Ingredient).filter_by(id=ing_id).first()
            if not ing:
                continue
            ing.current_stock = float(getattr(ing, 'current_stock', 0.0) or 0.0) - float(needed or 0.0)
            self.session.add(ing)

    def mark_order_paid(self, order, row=None):
        """Mark order as paid efficiently - only update affected row"""
        try:
            # Deduct ingredient stock once (based on recipe)
            if not getattr(order, 'inventory_applied', False):
                helper = self._get_cost_stock_helper()
                requirements_total = helper._compute_order_costs(order)  # also refreshes stored costs
                helper._deduct_ingredient_stock(requirements_total)
                order.inventory_applied = True

            order.payment_status = 'paid'
            order.payment_completed_at = datetime.now()
            
            self.session.commit()
            
            # Update only the affected row instead of reloading everything
            self.update_single_order_row(order, row)

            # Notify other tabs/widgets to refresh instantly
            try:
                if self.main_window is not None and hasattr(self.main_window, "data_changed"):
                    self.main_window.data_changed.emit()
            except Exception:
                pass
            
            QMessageBox.information(self, "Success", f"Order #{order.order_number} marked as paid!")
            
        except Exception as e:
            logger.error(f"Error marking order as paid: {e}")
            QMessageBox.critical(self, "Error", f"Failed to mark order as paid: {e}")
            self.session.rollback()
            # Fallback to full refresh on error
            self.filter_orders()
    
    def get_deal_name_from_instructions(self, custom_instructions):
        """Extract deal name from custom instructions using DEAL_ID"""
        if not custom_instructions or 'DEAL_ID:' not in custom_instructions:
            return None
        
        try:
            import re
            # Extract DEAL_ID from custom instructions
            deal_id_match = re.search(r'DEAL_ID:(\d+)', custom_instructions)
            if deal_id_match:
                deal_id = int(deal_id_match.group(1))
                # Query the database to get the actual deal name
                deal = self.session.query(FastFoodDeal).filter_by(id=deal_id).first()
                if deal:
                    return deal.name
        except Exception as e:
            logger.error(f"Error extracting deal name: {e}")
        
        return None

    def clean_custom_instructions(self, custom_instructions):
        """Remove deal details from custom instructions for receipt display"""
        if not custom_instructions:
            return ""
        
        # Remove deal information patterns
        import re
        # Remove DEAL_ID, ORIGINAL_PRICE, DEAL_PRICE patterns
        cleaned = re.sub(r'\s*\|\s*DEAL_ID:\d+', '', custom_instructions)
        cleaned = re.sub(r'\s*\|\s*ORIGINAL_PRICE:[0-9.]+', '', cleaned)
        cleaned = re.sub(r'\s*\|\s*DEAL_PRICE:[0-9.]+', '', cleaned)
        
        # Clean up any remaining pipe separators at the end
        cleaned = re.sub(r'\s*\|\s*$', '', cleaned)
        cleaned = cleaned.strip()
        
        return cleaned
            
    def generate_payment_receipt_content(self, order):
        try:
            logo_path =(os.path.join(os.path.dirname(__file__), 'pics', 'shoplogo.png'))
            company = None
            try:
                company = self.session.query(CompanyDetails).first()
            except Exception:
                company = None
            company_name = (getattr(company, "name", None) or "").strip() if company else ""
            company_phone = (getattr(company, "phone", None) or "").strip() if company else ""
            company_address = (getattr(company, "address", None) or "").strip() if company else ""

            # Convert Windows path to file:// URL for HTML display
            if logo_path:
                import urllib.parse
                logo_path = logo_path.replace('\\', '/')
                logo_path = f"file:///{urllib.parse.quote(logo_path, safe=':/')}"

            order_items = order.order_items
            if not order_items:
                logger.warning("No items found in relationship, trying direct query")
                order_items = self.session.query(FastFoodOrderItem).filter_by(order_id=order.id).all()
                logger.info(f"Direct query found {len(order_items)} items")
           
                # Fallback to order total if no items found
            subtotal = order.subtotal
            tax_amount = order.tax_amount
            discount_amount = order.discount_amount
            total_amount = order.total_amount
            logger.warning(f"Using fallback totals - Subtotal: {subtotal}, Tax: {tax_amount}, Discount: {discount_amount}, Total: {total_amount}")
            
            logger.info(f"Calculated totals - Subtotal: {subtotal}, Tax: {tax_amount}, Discount: {discount_amount}, Total: {total_amount}")
            items_html = ""
            if order_items:
                for item in order_items:
                    logger.info(f"Processing item: {item}")
                    if item.fast_food_menu_item_id:
                        # Regular menu item
                        menu_item = self.session.query(FastFoodMenuItem).get(item.fast_food_menu_item_id)
                        item_name = menu_item.name if menu_item else "Unknown Item"
                        logger.info(f"Menu item: {item_name}")
                    else:
                        # Deal item - get actual deal name
                        deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                        item_name = deal_name if deal_name else "Deal Package"
                        logger.info(f"Deal item: {item_name}")
                    
                    items_html += f"""
                        <tr>
                            <td style="font-size: 8px; padding: 4px 8px;">{item_name}</td>
                            <td style="font-size: 8px; padding: 4px 8px;">{item.size}</td>
                            <td style="font-size: 8px; padding: 4px 8px; text-align: center;">{item.quantity}</td>
                            <td style="font-size: 8px; padding: 4px 8px; text-align: right;">{item.unit_price:.2f}</td>
                            <td style="font-size: 8px; padding: 4px 8px; text-align: right;">{item.total_price:.2f}</td>
                        </tr>
                    """
                    
                    # Add custom instructions if any (cleaned of deal details)
                    cleaned_instructions = self.clean_custom_instructions(item.custom_instructions)
                    if cleaned_instructions:
                        items_html += f"""
                        <tr>
                            <td colspan="5" style="font-size: 7px; padding: 2px 0; color: #666; font-style: italic;">
                                📝 {cleaned_instructions}
                            </td>
                        </tr>
                        """
            else:
                # Fallback if no items found
                items_html = f"""
                    <tr>
                        <td colspan="5" style="text-align: center; font-style: italic; color: #666;">
                            Order Total: Rs. {order.total_amount:.2f}
                        </td>
                    </tr>
                """
                logger.warning("No items found, using fallback items table")
            

            # Beautiful receipt HTML
            html = f"""
            <!DOCTYPE html>
            <html lang="en">
            <head>
                <meta charset="UTF-8">
                <title>Receipt</title>
                <style>
                    body {{
                        font-family: Arial, Helvetica, sans-serif;
                        margin: 0px;
                        padding: 0px;
                        background-color: white;
                    }}
                    .receipt-container {{
                        width: 320px;
                        background: white;
                        padding: 0px;
                        margin: 0px;
                        
                    }}
                    .header {{
                        text-align: center;
                        border-bottom: 0px solid #000;
                        padding-bottom: 0px;
                        margin: 0px;
                    }}
                    .header h2 {{
                        font-size: 11px;
                        margin: 0px;
                        padding: 0px;
                        color: #000;
                    }}
                    .header p {{
                        font-size: 8px;
                        margin: 0px;
                        padding: 0px;
                        color: #000;
                    }}
                    .info, .totals {{
                        font-size: 8px;
                        margin: 0px;
                        padding: 0px;
                    }}
                    .info p {{
                        margin: 0px;
                        padding: 0px;
                        line-height: 1;
                    }}
                    .info-row {{
                        display: block;
                        margin: 0px;
                        padding: 0px;
                        width: 100%;
                        overflow: hidden;
                    }}
                    .info-row span {{
                        display: inline-block;
                        float: left;
                    }}
                    .info-row span.right-align {{
                        float: right;
                        text-align: right;
                    }}
                    .info p, .totals p {{
                        margin: 0px;
                        padding: 0px;
                    }}
                    .info strong, .totals strong {{
                        color: #000;
                    }}
                    table {{
                        width: 100%;
                        border-collapse: collapse;
                        margin: 0px;
                        padding: 0px;
                        table-layout: fixed;  /* Ensures fixed column widths */
                        border-bottom: 1px solid #000; /* Complete table border */
                        border-spacing: 0px;
                    }}
                    th {{
                        font-size: 10px;
                        padding: 2px 0px 2px 0px;
                        margin: 0px;
                        text-align: center;
                        background: white;
                        border-bottom: 1px solid #000; /* Complete border for header cells */
                        line-height: 1;
                        vertical-align: top;
                    }}
                     td {{
                        font-size: 9px;
                        padding: 2px 0px 2px 0px;
                        margin: 0px;
                        text-align: center;
                        border-bottom: 1px solid #000; /* Complete border for all cells */
                        line-height: 1;
                        vertical-align: top;
                    }}
                    .logo-container {{
                        display: flex;
                        flex-direction: column;
                        align-items: center;
                        margin: 0; /* Remove any default margins */
                        padding: 0; /* Remove any default padding */
                    
                    }}

                    .logo {{
                        max-height: 50px; /* Reduced from 50px, adjust based on your logo */
                        margin-bottom: 0px; /* Further reduced space, adjust as needed */
                        vertical-align: middle;
                                        }}
                    th {{
                        background: #dad9db;
                        color: #000;
                        text-align: left;
                        margin: 0px;
                        padding: 0px;
                    }}
                    /* Ensure proper column width distribution */
                    th.product {{ width: 40%; }}  
                    th.price, th.qty, th.size {{ width: 20%; }}
                    
                    tr {{
                        margin: 0px;
                        padding: 0px;
                        line-height: 1;
                    }}  

                    .footer {{
                        text-align: center;
                        font-size: 8px;
                        margin: 0px;
                        border-top: 0px solid #000;
                        padding: 0px;
                    }}
                    .footer .policy-item {{
                        text-align: left; /* Ensure left alignment for policy items */
                        margin: 0px; /* Reset margin to start from the left edge */
                        padding: 0px;
                    }}
                    .website-text {{
                        font-style: italic;
                        color: #555;
                        text-decoration: underline;
                    }}
                    .footer p {{
                        margin: 0px;
                        padding: 0px;
                    }}
                </style>
            </head>
            <body>
                <div class="receipt-container">
                    <div class="header">
                       <div class="logo-container">
                        {'<img src="' + logo_path + '" alt="Company Logo" class="logo">' if logo_path else ''}
                    </div>
                        {f'<p style="font-size: 12px; font-weight: bold;"><strong>{company_name}</strong></p>' if company_name else ''}
                        {f'<p><strong>Phone: {company_phone}</strong></p>' if company_phone else ''}
                        {f'<p style="text-align:left;">{company_address}</p>' if company_address else ''}
                         <hr>
                    </div>
                    <div class="info" style="margin: 0px; padding: 0px;">
                        <p style="margin: 0px; padding: 0px; display: flex; justify-content: space-between;"><span>Order #: {get_receipt_order_number(order.order_number)}</span><span>&nbsp;&nbsp;&nbsp;Date: {order.created_at.strftime('%Y-%m-%d %H:%M')}</span></p>
                        <p style="margin: 0px; padding: 0px;">Table: {(getattr(getattr(order, "table", None), "table_number", None) or "N/A")} | Order taker: {(getattr(order, "waiter_name", None) or "N/A")}</p>
                        {(f'<p style="margin: 0px; padding: 0px;">Delivery boy: {(getattr(order, "waiter_name", None) or "N/A")} | Phone: {(getattr(order, "delivery_boy_phone", None) or "N/A")}</p>' if (getattr(order, "order_type", "") or "").strip().lower() == "delivery" else "")}
                        <p style="margin: 0px; padding: 0px;">Customer: {get_order_customer_display(order, include_phone=False)}</p>
                        <p style="margin: 0px; padding: 0px;">Address: {get_order_customer_address(order)}</p>
                        <p style="margin: 0px; padding: 0px;">Phone no: {(order.customer.phone if order.customer and getattr(order.customer, 'phone', None) else (getattr(order, 'customer_phone', None) or 'N/A'))}</p>
                        <p style="margin: 0px; padding: 0px; display: flex; justify-content: space-between;"><span>Status: {order.order_status.upper()}</span><span>&nbsp;&nbsp;Type: {get_order_type_label(order)}</span></p>
                    </div>

                    <table>
                        <thead>
                            <tr>
                                
                                <th class="product">Item Description</th>
                                <th class="size">_Size</th>
                                <th class="qty">_Qty</th> 
                                <th class="price">_Price</th>
                               
                            </tr>
                        </thead>
                        <tbody>
                        <tbody>
                       
                     """
            if order_items:
                for item in order_items:
                    logger.info(f"Processing item: {item}")
                    if item.fast_food_menu_item_id:
                        # Regular menu item
                        menu_item = self.session.query(FastFoodMenuItem).get(item.fast_food_menu_item_id)
                        item_name = menu_item.name if menu_item else "Unknown Item"
                        logger.info(f"Menu item: {item_name}")
                    else:
                        # Deal item - get actual deal name
                        deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                        item_name = deal_name if deal_name else "Deal Package"
                        logger.info(f"Deal item: {item_name}")
                    
                    html += f"""
                        <tr>
                            <td>{item_name}</td>
                            <td>{item.size}</td>
                            <td>{item.quantity}</td>
                            <td>{item.total_price:.2f}</td>
                        </tr>
                    """
                    
                    # Add custom instructions if any (cleaned of deal details)
            
            else:
                # Fallback if no items found
                items_html = f"""
                    <tr>
                        <td colspan="5" style="text-align: center; font-style: italic; color: #666;">
                            Order Total: Rs. {order.total_amount:.2f}
                        </td>
                    </tr>
                """
                logger.warning("No items found, using fallback items table")
                     
            discount=order.discount_amount if order.discount_amount else 0
            total_tax=order.tax_amount if order.tax_amount else 0
            total_amount=order.total_amount if order.total_amount else 0
            delivery_fee=order.delivery_fee if order.delivery_fee else 0
            additional_chargess=order.additional_charges if order.additional_charges else 0
            html += f"""
                         </tbody>
                    </table>
                   
                    
                    <div class="totals">
                    <p style="font-size: 10px;"><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Sub Total:&nbsp;&nbsp; {order.subtotal:.2f}</strong></p>

                    <p>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Discount:&nbsp;&nbsp; {discount:.2f}</p>
                    <p>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total Tax:&nbsp;&nbsp; {total_tax:.2f}</p>
                    <p>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Delivery Fee:&nbsp;&nbsp; {delivery_fee:.2f}</p>
                    <p>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Additional Charges:&nbsp;&nbsp; {additional_chargess:.2f}</p>
                    <p style="font-size: 10px;"><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total:&nbsp;&nbsp; {total_amount:.2f}</strong></p>
                    </div>
               
               """
            
           
            html += f"""
             <hr>
                    <div class="footer">
                        <p>Thank you for your order!</p>
                        
                    <p>Developed by:</p>
                    <p> UR SOFT VEHARI ,03196958176</p>
                            
                        </div>
                    </div>
                </body>
                </html>
                """

            return html
        except Exception as e:
            return ""
        
    
    def generate_kitchen_receipt_html(self, order):
        try:
            logo_path =(os.path.join(os.path.dirname(__file__), 'pics', 'shoplogo.png'))
            # Convert Windows path to file:// URL for HTML display
            if logo_path:
                import urllib.parse
                logo_path = logo_path.replace('\\', '/')
                logo_path = f"file:///{urllib.parse.quote(logo_path, safe=':/')}"

            order_items = order.order_items
            if not order_items:
                logger.warning("No items found in relationship, trying direct query")
                order_items = self.session.query(FastFoodOrderItem).filter_by(order_id=order.id).all()
                logger.info(f"Direct query found {len(order_items)} items")
           
                # Fallback to order total if no items found
            subtotal = order.subtotal
            tax_amount = order.tax_amount
            discount_amount = order.discount_amount
            total_amount = order.total_amount
            logger.warning(f"Using fallback totals - Subtotal: {subtotal}, Tax: {tax_amount}, Discount: {discount_amount}, Total: {total_amount}")
            
            logger.info(f"Calculated totals - Subtotal: {subtotal}, Tax: {tax_amount}, Discount: {discount_amount}, Total: {total_amount}")
            items_html = ""
            if order_items:
                for item in order_items:
                    logger.info(f"Processing item: {item}")
                    if item.fast_food_menu_item_id:
                        # Regular menu item
                        menu_item = self.session.query(FastFoodMenuItem).get(item.fast_food_menu_item_id)
                        item_name = menu_item.name if menu_item else "Unknown Item"
                        logger.info(f"Menu item: {item_name}")
                    else:
                        # Deal item - get actual deal name
                        deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                        item_name = deal_name if deal_name else "Deal Package"
                        logger.info(f"Deal item: {item_name}")
                    
                    items_html += f"""
                        <tr>
                            <td style="font-size: 10px; padding: 4px 8px;">{item_name}</td>
                            <td style="font-size: 10px; padding: 4px 8px;">{item.size}</td>
                            <td style="font-size: 10px; padding: 4px 8px; text-align: center;">{item.quantity}</td>
                            <td style="font-size: 10px; padding: 4px 8px; text-align: right;">{item.unit_price:.2f}</td>
                            <td style="font-size: 10px; padding: 4px 8px; text-align: right;">{item.total_price:.2f}</td>
                        </tr>
                    """
                    
                    # Add custom instructions if any (cleaned of deal details)
                    cleaned_instructions = self.clean_custom_instructions(item.custom_instructions)
                    if cleaned_instructions:
                        items_html += f"""
                        <tr>
                            <td colspan="5" style="font-size: 9px; padding: 2px 0; color: #666; font-style: italic;">
                                📝 {cleaned_instructions}
                            </td>
                        </tr>
                        """
            else:
                # Fallback if no items found
                items_html = f"""
                    <tr>
                        <td colspan="5" style="text-align: center; font-style: italic; color: #666;">
                            Order Total: Rs. {order.total_amount:.2f}
                        </td>
                    </tr>
                """
                logger.warning("No items found, using fallback items table")
            

            # Beautiful receipt HTML
            html = f"""
            <!DOCTYPE html>
            <html lang="en">
            <head>
                <meta charset="UTF-8">
                <title>Receipt</title>
                <style>
                    body {{
                        font-family: Arial, Helvetica, sans-serif;
                        margin: 0px;
                        padding: 0px;
                        background-color: white;
                    }}
                    .receipt-container {{
                        width: 320px;
                        background: white;
                        padding: 0px;
                        margin: 0px;
                        
                    }}
                    .header {{
                        text-align: center;
                        border-bottom: 0px solid #000;
                        padding-bottom: 0px;
                        margin: 0px;
                    }}
                    .header h2 {{
                        font-size: 11px;
                        margin: 0px;
                        padding: 0px;
                        color: #000;
                    }}
                    .header p {{
                        font-size: 8px;
                        margin: 0px;
                        padding: 0px;
                        color: #000;
                    }}
                    .info, .totals {{
                        font-size: 8px;
                        margin: 0px;
                        padding: 0px;
                    }}
                    .info p {{
                        margin: 0px;
                        padding: 0px;
                        line-height: 1;
                    }}
                    .info-row {{
                        display: block;
                        margin: 0px;
                        padding: 0px;
                        width: 100%;
                        overflow: hidden;
                    }}
                    .info-row span {{
                        display: inline-block;
                        float: left;
                    }}
                    .info-row span.right-align {{
                        float: right;
                        text-align: right;
                    }}
                    .info p, .totals p {{
                        margin: 0px;
                        padding: 0px;
                    }}
                    .info strong, .totals strong {{
                        color: #000;
                    }}
                    table {{
                        width: 100%;
                        border-collapse: collapse;
                        margin: 0px;
                        padding: 0px;
                        table-layout: fixed;  /* Ensures fixed column widths */
                        border-bottom: 1px solid #000; /* Complete table border */
                        border-spacing: 0px;
                    }}
                    th {{
                        font-size: 8px;
                        padding: 2px 0px 2px 0px;
                        margin: 0px;
                        text-align: center;
                        background: white;
                        border-bottom: 1px solid #000; /* Complete border for header cells */
                        line-height: 1;
                        vertical-align: top;
                    }}
                     td {{
                        font-size: 7px;
                        padding: 2px 0px 2px 0px;
                        margin: 0px;
                        text-align: center;
                        border-bottom: 1px solid #000; /* Complete border for all cells */
                        line-height: 1;
                        vertical-align: top;
                    }}
                    .logo-container {{
                        display: flex;
                        flex-direction: column;
                        align-items: center;
                        margin: 0; /* Remove any default margins */
                        padding: 0; /* Remove any default padding */
                    
                    }}

                    .logo {{
                        max-height: 50px; /* Reduced from 50px, adjust based on your logo */
                        margin-bottom: 0px; /* Further reduced space, adjust as needed */
                        vertical-align: middle;
                                        }}
                    th {{
                        background: #dad9db;
                        color: #000;
                        text-align: left;
                        margin: 0px;
                        padding: 0px;
                    }}
                    /* Ensure proper column width distribution */
                    th.product {{ width: 40%; }}  
                    th.price, th.qty, th.size {{ width: 20%; }}
                    
                    tr {{
                        margin: 0px;
                        padding: 0px;
                        line-height: 1;
                    }}  

                    .footer {{
                        text-align: center;
                        font-size: 8px;
                        margin: 0px;
                        border-top: 0px solid #000;
                        padding: 0px;
                    }}
                    .footer .policy-item {{
                        text-align: left; /* Ensure left alignment for policy items */
                        margin: 0px; /* Reset margin to start from the left edge */
                        padding: 0px;
                    }}
                    .website-text {{
                        font-style: italic;
                        color: #555;
                        text-decoration: underline;
                    }}
                    .footer p {{
                        margin: 0px;
                        padding: 0px;
                    }}
                </style>
            </head>
            <body>
                <div class="receipt-container">
                    <div class="header">
                       
                        <div class="header">Fast Food Kitchen Order</div>
                         <hr>
                    </div>
                    <div class="info" style="margin: 0px; padding: 0px;">
                        <p style="margin: 0px; padding: 0px; line-height: 1;"><strong>Order #:</strong> {get_receipt_order_number(order.order_number)}</p>
                        <p style="margin: 0px; padding: 0px; line-height: 1;"><strong>Date & Time:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M:%S')}</p>
                        <p style="margin: 0px; padding: 0px; line-height: 1;"><strong>Type:</strong> {get_order_type_label(order)}</p>
                    </div>

                    <table>
                        <thead>
                            <tr>
                                
                                <th class="product">Item Description</th>
                                <th class="size">__Size</th>
                                <th class="qty">__Qty</th> 
                               
                            </tr>
                        </thead>
                        <tbody>
                       
                     """
            if order_items:
                for item in order_items:
                    logger.info(f"Processing item: {item}")
                    if item.fast_food_menu_item_id:
                        # Regular menu item
                        menu_item = self.session.query(FastFoodMenuItem).get(item.fast_food_menu_item_id)
                        item_name = menu_item.name if menu_item else "Unknown Item"
                        logger.info(f"Menu item: {item_name}")
                    else:
                        # Deal item - get actual deal name
                        deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                        item_name = deal_name if deal_name else "Deal Package"
                        logger.info(f"Deal item: {item_name}")
                    
                    html += f"""
                        <tr>
                            <td class="product">{item_name}</td>
                            <td class="size">{item.size}</td>
                            <td class="qty">{item.quantity}</td>
                        </tr>
                    """
                    
                    # Add custom instructions if any (cleaned of deal details)
            
            else:
                # Fallback if no items found
                items_html = f"""
                    <tr>
                        <td colspan="5" style="text-align: center; font-style: italic; color: #666;">
                        </td>
                    </tr>
                """
                logger.warning("No items found, using fallback items table")
                     
            discount=order.discount_amount if order.discount_amount else 0
            total_tax=order.tax_amount if order.tax_amount else 0
            total_amount=order.total_amount if order.total_amount else 0
            delivery_fee=order.delivery_fee if order.delivery_fee else 0
            html += f"""
                         </tbody>
                    </table>
                   
                    
                    <div class="totals">
                    </div>
               
               """
            
           
            html += f"""
             <hr>
                    <div class="footer">
                       
                        
                    <p>Developed by:</p>
                    <p> UR SOFT VEHARI ,03196958176</p>
                            
                        </div>
                    </div>
                </body>
                </html>
                """

            return html
        except Exception as e:
            return ""
    
    def print_kitchen_receipt_html(self, order):
        """Print kitchen receipt using HTML with larger fonts and centered headings"""
        try:
            # Check if kitchen receipt printing is enabled
            if not self.kitchen_receipt_checkbox.isChecked():
                QMessageBox.information(self, "Info", "Kitchen receipt printing is disabled.")
                return
            
            # Create HTML receipt with larger fonts and centered headings
            html = self.generate_kitchen_receipt_html(order)
            
            # Debug: Check if content is generated
            if not html:
                QMessageBox.warning(self, "Receipt Generation Error", "Failed to generate receipt HTML.")
                return

            doc = QTextDocument()
            doc.setHtml(html)

            # Set up the printer - KITCHEN receipt always goes to Company Details printer
            printer = QPrinter(QPrinter.HighResolution)
            resolved_name = resolve_company_printer_only(self.session)
            if not resolved_name:
                QMessageBox.critical(
                    self,
                    "Printer Error",
                    "No printer could be resolved.\n\n"
                    "Please set a Windows default printer or configure 'Printer Name' in Company Details."
                )
                return
            printer.setPrinterName(resolved_name)

            # Use 80mm thermal printer size for receipts
            # Set custom size for 80mm thermal printer (80mm = 3.15 inches = 226.8 points)
            width_pt = 78 * 72 / 25.4  # Convert mm to points
            height_pt = 297 * 72 / 25.4  # 300mm height for adequate content
            custom_size = QSizeF(width_pt, height_pt)
            doc.setPageSize(custom_size)
            printer.setPageSize(QPrinter.Custom)
            printer.setPaperSize(custom_size, QPrinter.Point)

            # Configure margins and print
            printer.setPageMargins(0, 0, 0, 0, QPrinter.Point)
            printer.setFullPage(True)
            doc.print_(printer)

            QMessageBox.information(self, "Printed", f"Receipt has been sent to the printer '{printer.printerName()}'.")
        except Exception as e:
            logger.error(f"Error printing payment receipt: {e}")
            QMessageBox.warning(self, "Print Error", f"Failed to print payment receipt: {e}")

    
    def _print_html_to_default_printer(self, html: str):
        """Print given HTML directly to the system default printer (no dialogs)."""
        if not html:
            raise ValueError("Empty receipt content.")

        # Build document
        doc = QTextDocument()
        doc.setHtml(html)

        # Determine default printer name (Windows)
        printer_info = QPrinterInfo()
        default_printer_name = printer_info.defaultPrinterName()
        if not default_printer_name:
            raise ValueError(
                "No default printer is set in Windows. "
                "Please set a default printer (Settings → Printers & scanners) and try again."
            )

        # Configure printer
        printer = QPrinter(QPrinter.HighResolution)
        printer.setPrinterName(default_printer_name)

        # 80mm thermal size
        width_pt = 80 * 72 / 25.4
        height_pt = 300 * 72 / 25.4
        custom_size = QSizeF(width_pt, height_pt)
        doc.setPageSize(custom_size)
        printer.setPageSize(QPrinter.Custom)
        printer.setPaperSize(custom_size, QPrinter.Point)
        printer.setPageMargins(0, 0, 0, 0, QPrinter.Point)
        printer.setFullPage(True)

        doc.print_(printer)

    def _print_html_to_named_printer(self, html: str, printer_name: str):
        """
        Backward-compatible wrapper.
        We now always print kitchen + payment receipts via the system default printer.
        """
        # Intentionally ignore printer_name and use default printer.
        return self._print_html_to_default_printer(html)

    def _generate_kitchen_section_receipt_html(self, order, order_items, section_label: str):
        """
        Minimal kitchen receipt:
          - Same Order #
          - Customer name only
          - Items table (Item / Size / Qty)
        """
        section = (section_label or "").strip() or "Kitchen"
        customer_name = get_order_customer_display(order, include_phone=False)
        order_type_raw = (getattr(order, "order_type", "") or "").strip()
        ot = order_type_raw.lower().replace("-", "_").replace(" ", "_")
        if ot in ("dine_in", "dinein"):
            order_type_label = "Dine In (ڈائن اِن)"
        elif ot in ("delivery",):
            order_type_label = "Delivery (ڈیلیوری)"
        else:
            # POS has stored variants like "Take away"
            order_type_label = "Take Away (ٹیک اوے)"

        table_no = ""
        try:
            t = getattr(order, "table", None)
            if t and getattr(t, "table_number", None):
                table_no = str(t.table_number)
        except Exception:
            table_no = ""

        rows_html = ""
        for item in list(order_items or []):
            try:
                if getattr(item, "fast_food_menu_item_id", None):
                    mi = getattr(item, "fast_food_menu_item", None)
                    if mi is None:
                        mi = self.session.query(FastFoodMenuItem).get(item.fast_food_menu_item_id)
                    item_name = getattr(mi, "name", None) or "Item"
                else:
                    # Deal item
                    deal_name = ""
                    try:
                        deal_name = self.get_deal_name_from_instructions(getattr(item, "custom_instructions", None))
                    except Exception:
                        deal_name = ""
                    item_name = deal_name or "Deal"
            except Exception:
                item_name = "Item"

            size = getattr(item, "size", "") or ""
            qty = getattr(item, "quantity", 1) or 1
            rows_html += f"""
                <tr>
                    <td style="padding:4px 6px;font-size:10px;">{item_name}</td>
                    <td style="padding:4px 6px;font-size:10px;text-align:center;">{size}</td>
                    <td style="padding:4px 6px;font-size:10px;text-align:center;">{qty}</td>
                </tr>
            """

        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <style>
                body {{ font-family: Arial, Helvetica, sans-serif; margin: 0; padding: 0; }}
                .wrap {{ width: 320px; margin: 0; padding: 0; }}
                .title {{ text-align: center; font-weight: bold; font-size: 14px; padding: 6px 0; }}
                .sub {{ text-align: center; font-size: 11px; padding-bottom: 4px; }}
                .info {{ font-size: 11px; padding: 2px 8px; }}
                .info div {{ margin: 0; padding: 0; line-height: 1.2; }}
                table {{ width: 100%; border-collapse: collapse; }}
                th {{ font-size: 10px; text-align: left; border-top: 1px solid #000; border-bottom: 1px solid #000; padding: 4px 6px; }}
                th.c {{ text-align: center; }}
                .foot {{ text-align: center; font-size: 9px; padding: 6px 0; }}
            </style>
        </head>
        <body>
            <div class="wrap">
                <div class="title">Kitchen Order</div>
                <div class="sub">{section}</div>
                <div class="info">
                    <div><strong>Order #:</strong> {get_receipt_order_number(getattr(order, "order_number", ""))}</div>
                    <div><strong>Date & Time:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M:%S') if getattr(order, 'created_at', None) else 'N/A'}</div>
                    <div><strong>Type:</strong> {order_type_label}{f" | Table: {table_no}" if table_no else ""}</div>
                    <div><strong>Customer:</strong> {customer_name}</div>
                </div>
                <table>
                    <thead>
                        <tr>
                            <th>Item</th>
                            <th class="c">Size</th>
                            <th class="c">Qty</th>
                        </tr>
                    </thead>
                    <tbody>
                        {rows_html}
                    </tbody>
                </table>
                <div class="foot"></div>
            </div>
        </body>
        </html>
        """
        return html

    
    def print_payment_receipt(self, order):
        """Print payment receipt directly to default printer - EXACTLY like kitchen receipt"""
        try:
            logger.info(f"Starting to print payment receipt for order #{order.order_number}")
            
            # Create payment receipt content
            html = self.generate_payment_receipt_content(order)
            if not html:
                QMessageBox.warning(self, "Receipt Generation Error", "Failed to generate receipt HTML.")
                return

            doc = QTextDocument()
            doc.setHtml(html)

            # Set up the printer - PAYMENT receipt always goes to DEFAULT printer
            printer = QPrinter(QPrinter.HighResolution)
            resolved_name = resolve_default_printer_only()
            if not resolved_name:
                QMessageBox.critical(
                    self,
                    "Printer Error",
                    "No default printer is set in Windows.\n\n"
                    "Please set a default printer (Settings → Printers & scanners)."
                )
                return
            printer.setPrinterName(resolved_name)

            # Use 80mm thermal printer size for receipts
            width_pt = 78 * 72 / 25.4
            height_pt = 297 * 72 / 25.4
            custom_size = QSizeF(width_pt, height_pt)
            doc.setPageSize(custom_size)
            printer.setPageSize(QPrinter.Custom)
            printer.setPaperSize(custom_size, QPrinter.Point)
            printer.setPageMargins(0, 0, 0, 0, QPrinter.Point)
            printer.setFullPage(True)
            doc.print_(printer)

            QMessageBox.information(self, "Printed", f"Receipt has been sent to the printer '{printer.printerName()}'.")
        except Exception as e:
            logger.error(f"Error printing payment receipt: {e}")
            QMessageBox.warning(self, "Print Error", f"Failed to print payment receipt: {e}")
            
    def generate_kitchen_receipt_content_with_cutting(self, order):
        """Generate HTML content for kitchen receipt with cutting instructions"""
        try:
            # Get order items
            order_items = self.session.query(FastFoodOrderItem).filter_by(order_id=order.id).all()
            
            # Build items table
            items_html = ""
            for item in order_items:
                if item.fast_food_menu_item_id:
                    # Regular menu item
                    menu_item = self.session.query(FastFoodMenuItem).get(item.fast_food_menu_item_id)
                    item_name = menu_item.name if menu_item else "Unknown Item"
                else:
                    # Deal item - get actual deal name
                    deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                    item_name = deal_name if deal_name else "Deal Package"
                
                items_html += f"""
                    <tr>
                        <td>{item_name}</td>
                        <td>{item.size}</td>
                        <td>{item.quantity}</td>
                        <td>Rs. {item.unit_price:.2f}</td>
                        <td>Rs. {item.total_price:.2f}</td>
                    </tr>
                """
                
                # Add custom instructions if any
                if item.custom_instructions:
                    items_html += f"""
                    <tr>
                        <td colspan="5" style="font-style: italic; color: #666;">
                            📝 {item.custom_instructions}
                        </td>
                    </tr>
                    """
            
            html = f"""
            <html>
            <head>
                <style>
                    * {{
                        margin: 0 !important;
                        padding: 0 !important;
                        box-sizing: border-box !important;
                    }}
                    body {{ 
                        font-family: 'Courier New', monospace; 
                        font-size: 18px; 
                        margin: 0 !important; 
                        padding: 0 !important;
                        width: 78mm !important;
                        max-width: 78mm !important;
                        min-width: 78mm !important;
                        text-align: left;
                        overflow-wrap: break-word;
                        word-wrap: break-word;
                        box-sizing: border-box;
                    }}
                    .header {{ 
                        text-align: left; 
                        font-size: 22px; 
                        font-weight: bold; 
                        margin: 4px 0; 
                        border-bottom: 1px solid #000;
                        padding-bottom: 6px;
                    }}
                    .order-info {{ 
                        margin: 4px 0; 
                        font-size: 18px;
                        text-align: left;
                        line-height: 1.3;
                    }}
                    .order-info strong {{
                        font-size: 18px;
                    }}
                    .items {{ 
                        margin: 1px 0; 
                        text-align: left;
                    }}
                    .total {{ 
                        font-weight: bold; 
                        font-size: 20px; 
                        margin: 2px 0; 
                        border-top: 1px solid #000;
                        padding-top: 3px;
                        text-align: left;
                    }}
                    .total strong {{
                        font-size: 19px;
                    }}
                    table {{ 
                        width: 100%; 
                        border-collapse: collapse; 
                        font-size: 16px;
                        text-align: left;
                        table-layout: fixed;
                    }}
                    th, td {{ 
                        padding: 3px 0; 
                        text-align: left; 
                        border: none;
                        overflow: hidden;
                        text-overflow: ellipsis;
                        white-space: nowrap;
                    }}
                    th {{ 
                        background-color: #f0f0f0; 
                        font-weight: bold;
                        text-align: left;
                    }}
                    .cut-instruction {{
                        text-align: center;
                        font-size: 20px;
                        font-weight: bold;
                        color: #ff0000;
                        margin: 8px 0;
                        border: 2px dashed #ff0000;
                        padding: 6px;
                    }}
                    .footer {{
                        text-align: left;
                        font-size: 16px;
                        margin-top: 2px;
                        line-height: 1.3;
                    }}
                </style>
            </head>
            <body>
                <div class="header">🍔 PIZZA CONNECT</div>
                <div class="header">Fast Food Kitchen Order</div>
                
                <div class="order-info">
                    <strong>Order #:</strong> {get_receipt_order_number(order.order_number)}<br>
                    <strong>Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}<br>
                    <strong>Customer:</strong> {get_order_customer_display(order, include_phone=True)}<br>
                    <strong>Status:</strong> {order.order_status.upper()}<br>
                    <strong>Type:</strong> {get_order_type_label(order)}
                </div>
                
                <div class="items">
                    <table>
                        <tr>
                            <th>Item</th>
                            <th>Size</th>
                            <th>Qty</th>
                            <th>Price</th>
                            <th>Total</th>
                        </tr>
                        {items_html}
                    </table>
                </div>
                
                <div class="total">
                    <strong>Subtotal:</strong> Rs. {order.subtotal:.2f}<br>
                    <strong>Tax (15%):</strong> Rs. {order.tax_amount:.2f}<br>
                    <strong>Discount:</strong> Rs. {order.discount_amount:.2f}<br>
                    <strong>Total Amount:</strong> Rs. {order.total_amount:.2f}
                </div>
                
                <div class="cut-instruction">
                    ✂️ CUT HERE ✂️
                </div>
                
                <div class="footer">
                    Thank you for your order!<br>
                    Please prepare with care.
                </div>
            </body>
            </html>
            """
            
            return html
            
        except Exception as e:
            logger.error(f"Error generating kitchen receipt content: {e}")
            return f"<html><body>Error generating receipt: {e}</body></html>"
            
    def generate_kitchen_receipt_content(self, order):
        """Generate content for kitchen receipt optimized for 75mm thermal printer"""
        try:
            content = f"""
            <div style="font-family: 'Courier New', monospace; width: 72mm; max-width: 72mm; margin: 0 auto; font-size: 10px; line-height: 1.2;">
                <div style="text-align: center; border-bottom: 1px solid #000; padding-bottom: 8px; margin-bottom: 15px;">
                    <div style="font-size: 14px; font-weight: bold; margin-bottom: 5px;">🍳 KITCHEN RECEIPT</div>
                    <div style="font-size: 9px; margin: 3px 0;">Order #{get_receipt_order_number(order.order_number)}</div>
                    <div style="font-size: 9px; margin: 3px 0;">{order.created_at.strftime('%Y-%m-%d %H:%M')}</div>
                    <div style="font-size: 9px; margin: 3px 0;">Type: {get_order_type_label(order)}</div>
                </div>
                
                <div style="margin-bottom: 15px;">
                    <div style="font-size: 11px; font-weight: bold; margin-bottom: 8px; text-align: center;">📋 ORDER ITEMS:</div>
            """
            
            # Group items by type (deals vs regular items)
            deal_items = []
            regular_items = []
            
            for item in order.order_items:
                if item.size == 'Deal Package':
                    # This is a deal item - parse deal information from custom_instructions
                    deal_info = {}
                    deal_object = None
                    
                    if 'DEAL_ID:' in item.custom_instructions:
                        # Parse deal information
                        parts = item.custom_instructions.split(' | ')
                        for part in parts:
                            if part.startswith('DEAL_ID:'):
                                try:
                                    deal_info['deal_id'] = int(part.split(':')[1])
                                except (ValueError, IndexError):
                                    continue
                            elif part.startswith('ORIGINAL_PRICE:'):
                                try:
                                    deal_info['original_price'] = float(part.split(':')[1])
                                except (ValueError, IndexError):
                                    continue
                            elif part.startswith('DEAL_PRICE:'):
                                try:
                                    deal_info['deal_price'] = float(part.split(':')[1])
                                except (ValueError, IndexError):
                                    continue
                        
                        if 'deal_id' in deal_info:
                            deal_object = self.session.query(FastFoodDeal).filter_by(id=deal_info['deal_id']).first()
                    
                    if deal_object:
                        deal_items.append((deal_object, item, deal_info))
                    else:
                        # Fallback - treat as regular item with deal package size
                        regular_items.append(item)
                else:
                    # Regular menu item
                    regular_items.append(item)
            
            # Show regular items first in thermal printer format
            if regular_items:
                content += "<div style='font-size: 10px; font-weight: bold; margin: 8px 0; text-align: center;'>🍽️ Individual Items:</div>"
                content += "<div style='border: 1px solid #000; margin-bottom: 10px;'>"
                
                for item in regular_items:
                    if item.fast_food_menu_item:  # Check if menu item exists
                        content += f"""
                        <div style="border-bottom: 1px solid #ccc; padding: 5px;">
                            <div style="font-weight: bold; font-size: 10px;">{item.fast_food_menu_item.name}</div>
                            <div style="font-size: 9px; margin: 2px 0;">
                                Size: {item.size} | Qty: {item.quantity} | Price: Rs. {item.unit_price:.2f}
                            </div>
                        """
                        cleaned_instructions = self.clean_custom_instructions(item.custom_instructions)
                        if cleaned_instructions:
                            content += f"""
                            <div style="font-size: 8px; color: #666; font-style: italic; margin-top: 2px;">
                                Note: {cleaned_instructions}
                            </div>
                            """
                        content += "</div>"
                    else:
                        # Handle items without menu item (like deals)
                        content += f"""
                        <div style="border-bottom: 1px solid #ccc; padding: 5px;">
                            <div style="font-weight: bold; font-size: 10px;">{item.size} Package</div>
                            <div style="font-size: 9px; margin: 2px 0;">
                                Qty: {item.quantity} | Price: Rs. {item.unit_price:.2f}
                            </div>
                        """
                        cleaned_instructions = self.clean_custom_instructions(item.custom_instructions)
                        if cleaned_instructions:
                            content += f"""
                            <div style="font-size: 8px; color: #666; font-style: italic; margin-top: 2px;">
                                Note: {cleaned_instructions}
                            </div>
                            """
                        content += "</div>"
                
                content += "</div>"
            
            # Show deal items with their individual components in thermal printer format
            if deal_items:
                content += "<div style='font-size: 10px; font-weight: bold; margin: 8px 0; text-align: center;'>🎯 Deal Items:</div>"
                for deal, order_item, deal_info in deal_items:
                    original_price = deal_info.get('original_price', 0)
                    deal_price = deal_info.get('deal_price', order_item.unit_price)
                    
                    content += f"""
                    <div style="border: 1px solid #000; margin: 8px 0; padding: 8px;">
                        <div style="font-weight: bold; font-size: 11px; text-align: center; margin-bottom: 5px;">🎯 {deal.name}</div>
                        <div style="font-size: 9px; margin-bottom: 5px; text-align: center;">
                            Deal Price: Rs. {deal_price:.2f} (Original: Rs. {original_price:.2f})
                        </div>
                        <div style="font-weight: bold; font-size: 9px; margin-bottom: 3px;">Items to Prepare:</div>
                    """
                    
                    # Get individual items in the deal
                    deal_items_detail = self.session.query(FastFoodDealItem).filter_by(deal_id=deal.id).all()
                    for deal_item in deal_items_detail:
                        if deal_item.fast_food_menu_item:
                            content += f"""
                            <div style="margin-left: 8px; padding: 2px 0; border-left: 2px solid #000;">
                                <div style="font-weight: bold; font-size: 9px;">{deal_item.fast_food_menu_item.name}</div>
                                <div style="font-size: 8px;">
                                    Qty: {deal_item.quantity} | Size: {deal_item.size or 'Standard'}
                                </div>
                            </div>
                            """
                    
                    content += "</div>"
            
            content += f"""
                </div>
                
                <div style="border-top: 1px solid #000; padding-top: 10px; margin-top: 15px;">
                    <div style="text-align: center; font-size: 9px;">
                        <div style="margin: 3px 0;">Total Items: {len(order.order_items)}</div>
                        <div style="margin: 3px 0;">Order Total: Rs. {order.total_amount:.2f}</div>
                        <div style="font-weight: bold; font-size: 10px; margin-top: 8px;">Please prepare all items carefully!</div>
                    </div>
                </div>
            </div>
            """
            
            return content
            
        except Exception as e:
            logger.error(f"Error generating kitchen receipt content: {e}")
            return f"<p>Error generating receipt: {e}</p>"




class DealManagementDialog(QDialog):
    """Dialog for creating and managing fast food deals"""
    
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.setWindowTitle("🎯 Deal Management")
        self.setModal(True)
        self.setMinimumWidth(800)
        self.setMinimumHeight(600)
        self.init_ui()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        
        # Header
        header = QLabel("🎯 Fast Food Deal Management")
        header.setStyleSheet("font-size: 20px; font-weight: bold; color: #2C3E50; margin: 10px;")
        layout.addWidget(header)
        
        # Deal List and Creation Tabs
        tab_widget = QTabWidget()
        
        # Tab 1: Existing Deals
        existing_deals_tab = self.create_existing_deals_tab()
        tab_widget.addTab(existing_deals_tab, "📋 Existing Deals")
        
        # Tab 2: Create New Deal
        create_deal_tab = self.create_new_deal_tab()
        tab_widget.addTab(create_deal_tab, "➕ Create New Deal")
        
        layout.addWidget(tab_widget)
        
        # Close Button
        close_btn = QPushButton("❌ Close")
        close_btn.clicked.connect(self.close)
        close_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 10px;")
        layout.addWidget(close_btn)
        
        self.setLayout(layout)
        
        # Load initial data
        self.load_deals()
        
    def create_existing_deals_tab(self):
        """Create tab for viewing existing deals"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Deals Table
        self.deals_table = QTableWidget()
        self.deals_table.setColumnCount(9)
        self.deals_table.setHorizontalHeaderLabels([
            "Image", "Deal Name", "Description", "Original Price", "Deal Price", "Discount %", "Status", "Items", "Actions"
        ])
        
        # Set table properties
        header = self.deals_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # Image
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Deal Name
        header.setSectionResizeMode(2, QHeaderView.Stretch)  # Description
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Original Price
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Deal Price
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)  # Discount %
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)  # Status
        header.setSectionResizeMode(7, QHeaderView.Stretch)  # Items
        header.setSectionResizeMode(8, QHeaderView.ResizeToContents)  # Actions
        
        layout.addWidget(self.deals_table)
        
        widget.setLayout(layout)
        return widget
        
    def create_new_deal_tab(self):
        """Create tab for creating new deals"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Deal Information Group
        deal_info_group = QGroupBox("Deal Information")
        deal_info_layout = QGridLayout()
        
        deal_info_layout.addWidget(QLabel("Deal Name:"), 0, 0)
        self.deal_name_input = QLineEdit()
        self.deal_name_input.setPlaceholderText("e.g., Family Pack, Lunch Special")
        deal_info_layout.addWidget(self.deal_name_input, 0, 1)
        
        deal_info_layout.addWidget(QLabel("Description:"), 1, 0)
        self.deal_description_input = QTextEdit()
        self.deal_description_input.setMaximumHeight(60)
        self.deal_description_input.setPlaceholderText("Describe what's included in this deal...")
        deal_info_layout.addWidget(self.deal_description_input, 1, 1)
        
        deal_info_layout.addWidget(QLabel("Original Price (Auto):"), 2, 0)
        self.original_price_input = QDoubleSpinBox()
        self.original_price_input.setMaximum(10000.0)
        self.original_price_input.setSuffix(" Rs.")
        self.original_price_input.setReadOnly(True)  # Auto-calculated
        self.original_price_input.setStyleSheet("background-color: #f0f0f0;")
        deal_info_layout.addWidget(self.original_price_input, 2, 1)
        
        deal_info_layout.addWidget(QLabel("Discount %:"), 3, 0)
        self.discount_percentage_input = QDoubleSpinBox()
        self.discount_percentage_input.setMaximum(100.0)
        self.discount_percentage_input.setSuffix(" %")
        self.discount_percentage_input.setValue(0.0)
        # Discount % is auto-calculated from (original - deal_price); user should NOT edit it
        self.discount_percentage_input.setReadOnly(True)
        try:
            self.discount_percentage_input.setButtonSymbols(QAbstractSpinBox.NoButtons)
        except Exception:
            pass
        self.discount_percentage_input.setStyleSheet("background-color: #f0f0f0;")
        deal_info_layout.addWidget(self.discount_percentage_input, 3, 1)
        
        deal_info_layout.addWidget(QLabel("Deal Price:"), 4, 0)
        self.deal_price_input = QDoubleSpinBox()
        self.deal_price_input.setMaximum(10000.0)
        self.deal_price_input.setSuffix(" Rs.")
        self.deal_price_input.valueChanged.connect(self.calculate_discount_from_deal_price)
        deal_info_layout.addWidget(self.deal_price_input, 4, 1)
        
        deal_info_layout.addWidget(QLabel("You Save:"), 5, 0)
        self.savings_label = QLabel("Rs. 0.00")
        self.savings_label.setStyleSheet("font-weight: bold; color: #27AE60; font-size: 14px;")
        deal_info_layout.addWidget(self.savings_label, 5, 1)
        
        # Image Upload Section
        deal_info_layout.addWidget(QLabel("Deal Image:"), 6, 0)
        image_layout = QHBoxLayout()
        
        self.image_label = QLabel("📷 No Image")
        self.image_label.setFixedSize(150, 100)
        self.image_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #BDC3C7;
                border-radius: 8px;
                background-color: #F8F9FA;
                color: #7F8C8D;
                font-size: 12px;
                text-align: center;
                padding: 10px;
            }
        """)
        self.image_label.setAlignment(Qt.AlignCenter)
        image_layout.addWidget(self.image_label)
        
        image_buttons_layout = QVBoxLayout()
        
        upload_btn = QPushButton("📁 Upload Image")
        upload_btn.clicked.connect(self.upload_deal_image)
        upload_btn.setStyleSheet("background-color: #3498DB; color: white; font-weight: bold; padding: 8px; border-radius: 4px;")
        image_buttons_layout.addWidget(upload_btn)
        
        remove_btn = QPushButton("🗑️ Remove Image")
        remove_btn.clicked.connect(self.remove_deal_image)
        remove_btn.setEnabled(False)
        remove_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 8px; border-radius: 4px;")
        image_buttons_layout.addWidget(remove_btn)
        
        self.remove_image_btn = remove_btn
        image_layout.addLayout(image_buttons_layout)
        
        deal_info_layout.addLayout(image_layout, 6, 1)
        
        deal_info_group.setLayout(deal_info_layout)
        layout.addWidget(deal_info_group)
        
        # Deal Items Group
        items_group = QGroupBox("Deal Items")
        items_layout = QVBoxLayout()
        
        # Add Item Controls
        add_item_layout = QHBoxLayout()
        
        add_item_layout.addWidget(QLabel("Menu Item:"))
        self.item_combo = QComboBox()
        self.load_menu_items()
        self.item_combo.currentIndexChanged.connect(self.on_item_selection_changed)
        add_item_layout.addWidget(self.item_combo)
        
        add_item_layout.addWidget(QLabel("Size:"))
        self.size_combo = QComboBox()
        self.size_combo.addItems(["Standard"])
        self.size_combo.currentIndexChanged.connect(self.on_size_selection_changed)
        add_item_layout.addWidget(self.size_combo)
        
        add_item_layout.addWidget(QLabel("Quantity:"))
        self.item_qty_spin = QSpinBox()
        self.item_qty_spin.setMinimum(1)
        self.item_qty_spin.setMaximum(10)
        add_item_layout.addWidget(self.item_qty_spin)
        
        add_item_layout.addWidget(QLabel("Unit Price:"))
        self.unit_price_label = QLabel("Rs. 0.00")
        self.unit_price_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        add_item_layout.addWidget(self.unit_price_label)
        
        add_item_btn = QPushButton("➕ Add Item")
        add_item_btn.clicked.connect(self.add_item_to_deal)
        add_item_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold;")
        add_item_layout.addWidget(add_item_btn)
        
        # Add help button for size management
        help_btn = QPushButton("ℹ️ Manage Sizes")
        help_btn.clicked.connect(self.show_size_management_help)
        help_btn.setStyleSheet("background-color: #3498DB; color: white; font-weight: bold;")
        add_item_layout.addWidget(help_btn)
        
        # Add button to create sample sizes for testing
        create_sizes_btn = QPushButton("🔧 Create Sample Sizes")
        create_sizes_btn.clicked.connect(self.create_sample_sizes)
        create_sizes_btn.setStyleSheet("background-color: #E67E22; color: white; font-weight: bold;")
        add_item_layout.addWidget(create_sizes_btn)
        
        # Add refresh button to reload sizes
        refresh_btn = QPushButton("🔄 Refresh Sizes")
        refresh_btn.clicked.connect(self.refresh_current_item_sizes)
        refresh_btn.setStyleSheet("background-color: #9B59B6; color: white; font-weight: bold;")
        add_item_layout.addWidget(refresh_btn)
        
        # Add debug button to check database
        debug_btn = QPushButton("🔍 Debug Info")
        debug_btn.clicked.connect(self.show_debug_info)
        debug_btn.setStyleSheet("background-color: #34495E; color: white; font-weight: bold;")
        add_item_layout.addWidget(debug_btn)
        
        items_layout.addLayout(add_item_layout)
        
        # Deal Items Table
        self.deal_items_table = QTableWidget()
        self.deal_items_table.setColumnCount(6)
        self.deal_items_table.setHorizontalHeaderLabels([
            "Item Name", "Size", "Quantity", "Unit Price", "Total Price", "Actions"
        ])
        
        header = self.deal_items_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)  # Item Name
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Size
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # Quantity
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Unit Price
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Total Price
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)  # Actions
        
        items_layout.addWidget(self.deal_items_table)
        
        items_group.setLayout(items_layout)
        layout.addWidget(items_group)
        
        # Create Deal Button
        create_deal_btn = QPushButton("🎯 Create Deal")
        create_deal_btn.clicked.connect(self.create_deal)
        create_deal_btn.setStyleSheet("background-color: #3498DB; color: white; font-weight: bold; padding: 15px; font-size: 14px;")
        layout.addWidget(create_deal_btn)
        
        widget.setLayout(layout)
        return widget
        
    def load_deals(self):
        """Load existing deals into the table"""
        try:
            deals = self.session.query(FastFoodDeal).all()
            self.deals_table.setRowCount(len(deals))
            
            for row, deal in enumerate(deals):
                # Image
                if deal.image_path and os.path.exists(deal.image_path):
                    image_label = QLabel()
                    pixmap = QPixmap(deal.image_path)
                    if not pixmap.isNull():
                        scaled_pixmap = pixmap.scaled(60, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                        image_label.setPixmap(scaled_pixmap)
                        image_label.setAlignment(Qt.AlignCenter)
                        image_label.setStyleSheet("border: 1px solid #ddd; border-radius: 4px;")
                    else:
                        image_label.setText("❌")
                else:
                    image_label = QLabel("📷")
                    image_label.setAlignment(Qt.AlignCenter)
                    image_label.setStyleSheet("color: #999; font-size: 20px;")
                
                self.deals_table.setCellWidget(row, 0, image_label)
                
                # Deal Name
                self.deals_table.setItem(row, 1, QTableWidgetItem(deal.name))
                
                # Description
                desc = deal.description or "No description"
                self.deals_table.setItem(row, 2, QTableWidgetItem(desc))
                
                # Original Price
                self.deals_table.setItem(row, 3, QTableWidgetItem(f"Rs. {deal.original_price:.2f}"))
                
                # Deal Price
                self.deals_table.setItem(row, 4, QTableWidgetItem(f"Rs. {deal.deal_price:.2f}"))
                
                # Discount %
                self.deals_table.setItem(row, 5, QTableWidgetItem(f"{deal.discount_percentage:.1f}%"))
                
                # Status
                status = "Active" if deal.is_active else "Inactive"
                status_item = QTableWidgetItem(status)
                status_item.setBackground(QColor(200, 255, 200) if deal.is_active else QColor(255, 200, 200))
                self.deals_table.setItem(row, 6, status_item)
                
                # Items
                items_text = ", ".join([f"{item.quantity}x {item.fast_food_menu_item.name if item.fast_food_menu_item else 'Unknown'}" 
                                      for item in deal.deal_items])
                self.deals_table.setItem(row, 7, QTableWidgetItem(items_text))
                
                # Actions
                actions_widget = QWidget()
                actions_layout = QHBoxLayout()
                
                edit_btn = QPushButton("✏️")
                edit_btn.setToolTip("Edit Deal")
                edit_btn.clicked.connect(lambda checked, d=deal: self.edit_deal(d))
                edit_btn.setStyleSheet("background-color: #F39C12; color: white; border: none; border-radius: 3px;")
                
                toggle_btn = QPushButton("🔄" if deal.is_active else "✅")
                toggle_btn.setToolTip("Toggle Status")
                toggle_btn.clicked.connect(lambda checked, d=deal: self.toggle_deal_status(d))
                toggle_btn.setStyleSheet("background-color: #9B59B6; color: white; border: none; border-radius: 3px;")
                
                delete_btn = QPushButton("🗑️")
                delete_btn.setToolTip("Delete Deal")
                delete_btn.clicked.connect(lambda checked, d=deal: self.delete_deal(d))
                delete_btn.setStyleSheet("background-color: #E74C3C; color: white; border: none; border-radius: 3px;")
                
                actions_layout.addWidget(edit_btn)
                actions_layout.addWidget(toggle_btn)
                actions_layout.addWidget(delete_btn)
                actions_layout.setContentsMargins(0, 0, 0, 0)
                actions_widget.setLayout(actions_layout)
                
                self.deals_table.setCellWidget(row, 8, actions_widget)
                
        except Exception as e:
            logger.error(f"Error loading deals: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load deals: {e}")
            
    def load_menu_items(self):
        """Load menu items into combo box"""
        try:
            items = self.session.query(FastFoodMenuItem).filter_by(is_available=True).all()
            self.item_combo.clear()
            for item in items:
                # Check if item has sizes defined
                sizes_count = self.session.query(FastFoodSize).filter_by(
                    fast_food_menu_item_id=item.id,
                    is_available=True
                ).count()
                
                # Add item with size info in display text
                display_text = f"{item.name}"
                if sizes_count > 0:
                    display_text += f" ({sizes_count} sizes)"
                elif item.base_price > 0:
                    display_text += f" (Rs. {item.base_price:.2f})"
                else:
                    display_text += " (No price set)"
                    
                self.item_combo.addItem(display_text, item)
        except Exception as e:
            logger.error(f"Error loading menu items: {e}")
            
    def on_item_selection_changed(self):
        """Handle when a menu item is selected"""
        try:
            current_item = self.item_combo.currentData()
            if current_item:
                # Load available sizes for this item
                self.load_item_sizes(current_item)
                # Update unit price display
                self.update_unit_price_display(current_item)
                
                # Log for debugging
                sizes_count = self.session.query(FastFoodSize).filter_by(
                    fast_food_menu_item_id=current_item.id,
                    is_available=True
                ).count()
                logger.info(f"Selected item: {current_item.name}, Base price: {current_item.base_price}, Sizes available: {sizes_count}")
        except Exception as e:
            logger.error(f"Error handling item selection change: {e}")
            
    def on_size_selection_changed(self):
        """Handle when a size is selected"""
        try:
            current_item = self.item_combo.currentData()
            if current_item:
                self.update_unit_price_display(current_item)
        except Exception as e:
            logger.error(f"Error handling size selection change: {e}")
            
    def load_item_sizes(self, menu_item):
        """Load available sizes for a specific menu item"""
        try:
            self.size_combo.clear()
            
            # Debug: Log the item details
            logger.info(f"Loading sizes for item: {menu_item.name} (ID: {menu_item.id})")
            logger.info(f"Item base price: {menu_item.base_price}")
            
            # Check if item has custom sizes
            custom_sizes = self.session.query(FastFoodSize).filter_by(
                fast_food_menu_item_id=menu_item.id,
                is_available=True
            ).order_by(FastFoodSize.base_price.asc()).all()
            
            logger.info(f"Found {len(custom_sizes)} custom sizes for item {menu_item.name}")
            for size in custom_sizes:
                logger.info(f"  - Size: {size.size_name}, Price: {size.base_price}")
            
            if custom_sizes:
                # Add custom sizes with their prices
                for size in custom_sizes:
                    self.size_combo.addItem(f"{size.size_name} - Rs. {size.base_price:.2f}", size)
                # Add standard size as fallback if it's different from custom sizes
                if menu_item.base_price > 0:
                    self.size_combo.addItem(f"Standard - Rs. {menu_item.base_price:.2f}", None)
            else:
                # Only standard size available - but check if base price is set
                if menu_item.base_price > 0:
                    self.size_combo.addItem(f"Standard - Rs. {menu_item.base_price:.2f}", None)
                else:
                    # If no base price, show a warning
                    self.size_combo.addItem("No price set - Rs. 0.00", None)
                
        except Exception as e:
            logger.error(f"Error loading item sizes: {e}")
            # Fallback to standard
            if menu_item.base_price > 0:
                self.size_combo.addItem(f"Standard - Rs. {menu_item.base_price:.2f}", None)
            else:
                self.size_combo.addItem("No price set - Rs. 0.00", None)
            
    def update_unit_price_display(self, menu_item):
        """Update the unit price display when item or size changes"""
        try:
            current_size = self.size_combo.currentData()
            
            if current_size:
                # Custom size selected
                unit_price = current_size.base_price
            else:
                # Standard size or no size selected
                unit_price = menu_item.base_price if menu_item.base_price > 0 else 0.0
                
            self.unit_price_label.setText(f"Rs. {unit_price:.2f}")
            
        except Exception as e:
            logger.error(f"Error updating unit price display: {e}")
            self.unit_price_label.setText("Rs. 0.00")
            
    def show_size_management_help(self):
        """Show help dialog for size management"""
        current_item = self.item_combo.currentData()
        if not current_item:
            QMessageBox.information(self, "Size Management Help", 
                "Please select a menu item first to manage its sizes.\n\n"
                "To add sizes for menu items:\n"
                "1. Go to Menu Management\n"
                "2. Edit the menu item\n"
                "3. Add different sizes (Small, Medium, Large, etc.)\n"
                "4. Set prices for each size\n\n"
                "This will allow you to create deals with proper size-based pricing.")
            return
            
        # Check current sizes
        sizes = self.session.query(FastFoodSize).filter_by(
            fast_food_menu_item_id=current_item.id,
            is_available=True
        ).all()
        
        if sizes:
            size_info = "\n".join([f"• {size.size_name}: Rs. {size.base_price:.2f}" for size in sizes])
            QMessageBox.information(self, f"Sizes for {current_item.name}", 
                f"Current sizes available:\n\n{size_info}\n\n"
                f"Base price: Rs. {current_item.base_price:.2f}\n\n"
                "To modify sizes, go to Menu Management and edit this item.")
        else:
            QMessageBox.information(self, f"No Sizes for {current_item.name}", 
                f"This item has no custom sizes defined.\n\n"
                f"Base price: Rs. {current_item.base_price:.2f}\n\n"
                "To add sizes:\n"
                "1. Go to Menu Management\n"
                "2. Edit '{current_item.name}'\n"
                "3. Add sizes like Small, Medium, Large\n"
                "4. Set different prices for each size\n\n"
                "This will give you more pricing flexibility in deals.")
    
    def create_sample_sizes(self):
        """Create sample sizes for the selected item for testing"""
        current_item = self.item_combo.currentData()
        if not current_item:
            QMessageBox.warning(self, "No Item Selected", "Please select a menu item first.")
            return
            
        try:
            # Check if sizes already exist
            existing_sizes = self.session.query(FastFoodSize).filter_by(
                fast_food_menu_item_id=current_item.id
            ).count()
            
            if existing_sizes > 0:
                reply = QMessageBox.question(self, "Sizes Already Exist", 
                    f"This item already has {existing_sizes} size(s). Do you want to add more sample sizes?",
                    QMessageBox.Yes | QMessageBox.No)
                if reply != QMessageBox.Yes:
                    return
            
            # Create sample sizes
            sample_sizes = [
                {"name": "Small", "price": current_item.base_price * 0.7 if current_item.base_price > 0 else 100},
                {"name": "Medium", "price": current_item.base_price * 1.0 if current_item.base_price > 0 else 150},
                {"name": "Large", "price": current_item.base_price * 1.3 if current_item.base_price > 0 else 200},
            ]
            
            created_count = 0
            for size_data in sample_sizes:
                # Check if this size already exists
                existing = self.session.query(FastFoodSize).filter_by(
                    fast_food_menu_item_id=current_item.id,
                    size_name=size_data["name"]
                ).first()
                
                if not existing:
                    new_size = FastFoodSize(
                        fast_food_menu_item_id=current_item.id,
                        size_name=size_data["name"],
                        size_description=f"{size_data['name']} size",
                        base_price=size_data["price"],
                        is_available=True
                    )
                    self.session.add(new_size)
                    created_count += 1
            
            if created_count > 0:
                self.session.commit()
                QMessageBox.information(self, "Sample Sizes Created", 
                    f"Created {created_count} sample sizes for '{current_item.name}'.\n\n"
                    f"• Small: Rs. {sample_sizes[0]['price']:.2f}\n"
                    f"• Medium: Rs. {sample_sizes[1]['price']:.2f}\n"
                    f"• Large: Rs. {sample_sizes[2]['price']:.2f}\n\n"
                    "Now reload the item to see the sizes.")
                
                # Reload the item to show new sizes
                self.load_item_sizes(current_item)
                self.update_unit_price_display(current_item)
            else:
                QMessageBox.information(self, "No New Sizes Created", 
                    "All sample sizes already exist for this item.")
                
        except Exception as e:
            logger.error(f"Error creating sample sizes: {e}")
            QMessageBox.critical(self, "Error", f"Failed to create sample sizes: {e}")
    
    def refresh_current_item_sizes(self):
        """Refresh sizes for the currently selected item"""
        current_item = self.item_combo.currentData()
        if not current_item:
            QMessageBox.warning(self, "No Item Selected", "Please select a menu item first.")
            return
            
        try:
            # Force reload sizes
            self.load_item_sizes(current_item)
            self.update_unit_price_display(current_item)
            
            # Show current sizes count
            sizes_count = self.session.query(FastFoodSize).filter_by(
                fast_food_menu_item_id=current_item.id,
                is_available=True
            ).count()
            
            QMessageBox.information(self, "Sizes Refreshed", 
                f"Refreshed sizes for '{current_item.name}'.\n\n"
                f"Found {sizes_count} available sizes.\n"
                f"Base price: Rs. {current_item.base_price:.2f}")
                
        except Exception as e:
            logger.error(f"Error refreshing sizes: {e}")
            QMessageBox.critical(self, "Error", f"Failed to refresh sizes: {e}")
    
    def show_debug_info(self):
        """Show debug information about the current item and its sizes"""
        current_item = self.item_combo.currentData()
        if not current_item:
            QMessageBox.warning(self, "No Item Selected", "Please select a menu item first.")
            return
            
        try:
            # Get all sizes for this item (including inactive ones)
            all_sizes = self.session.query(FastFoodSize).filter_by(
                fast_food_menu_item_id=current_item.id
            ).all()
            
            # Get active sizes only
            active_sizes = self.session.query(FastFoodSize).filter_by(
                fast_food_menu_item_id=current_item.id,
                is_available=True
            ).all()
            
            # Build debug info
            debug_info = f"DEBUG INFO for '{current_item.name}':\n\n"
            debug_info += f"Item ID: {current_item.id}\n"
            debug_info += f"Item Base Price: Rs. {current_item.base_price:.2f}\n"
            debug_info += f"Item Available: {current_item.is_available}\n\n"
            
            debug_info += f"Total Sizes in DB: {len(all_sizes)}\n"
            debug_info += f"Active Sizes: {len(active_sizes)}\n\n"
            
            if all_sizes:
                debug_info += "All Sizes:\n"
                for size in all_sizes:
                    status = "Active" if size.is_available else "Inactive"
                    debug_info += f"  • {size.size_name}: Rs. {size.base_price:.2f} ({status})\n"
            else:
                debug_info += "No sizes found in database!\n"
            
            debug_info += f"\nCurrent Size Combo Count: {self.size_combo.count()}\n"
            debug_info += f"Current Size Combo Items:\n"
            for i in range(self.size_combo.count()):
                text = self.size_combo.itemText(i)
                data = self.size_combo.itemData(i)
                debug_info += f"  {i}: '{text}' -> {data}\n"
            
            # Show in a scrollable dialog
            dialog = QDialog(self)
            dialog.setWindowTitle("Debug Information")
            dialog.setModal(True)
            dialog.setFixedSize(500, 400)
            
            layout = QVBoxLayout(dialog)
            
            text_area = QTextEdit()
            text_area.setPlainText(debug_info)
            text_area.setReadOnly(True)
            layout.addWidget(text_area)
            
            close_btn = QPushButton("Close")
            close_btn.clicked.connect(dialog.close)
            layout.addWidget(close_btn)
            
            dialog.exec_()
                
        except Exception as e:
            logger.error(f"Error showing debug info: {e}")
            QMessageBox.critical(self, "Error", f"Failed to show debug info: {e}")
            
    def calculate_deal_price_from_discount(self):
        """Calculate deal price based on discount percentage"""
        try:
            original_price = self.original_price_input.value()
            discount_percent = self.discount_percentage_input.value()
            
            if original_price > 0:
                discount_amount = (original_price * discount_percent) / 100
                deal_price = original_price - discount_amount
                
                self.deal_price_input.setValue(deal_price)
                self.update_savings_display()
                
        except Exception as e:
            logger.error(f"Error calculating deal price from discount: {e}")
            
    def calculate_discount_from_deal_price(self):
        """Calculate discount percentage based on deal price"""
        try:
            original_price = self.original_price_input.value()
            deal_price = self.deal_price_input.value()
            
            if original_price > 0 and deal_price > 0 and deal_price < original_price:
                discount_percent = ((original_price - deal_price) / original_price) * 100
                self.discount_percentage_input.setValue(discount_percent)
            else:
                self.discount_percentage_input.setValue(0.0)

            self.update_savings_display()
                
        except Exception as e:
            logger.error(f"Error calculating discount from deal price: {e}")
            
    def update_savings_display(self):
        """Update the savings display"""
        try:
            original_price = self.original_price_input.value()
            deal_price = self.deal_price_input.value()
            
            if original_price > 0:
                savings = original_price - deal_price
                self.savings_label.setText(f"Rs. {savings:.2f}")
            else:
                self.savings_label.setText("Rs. 0.00")
                
        except Exception as e:
            logger.error(f"Error updating savings display: {e}")
            
    def calculate_discount(self):
        """Calculate discount percentage based on prices"""
        try:
            original = self.original_price_input.value()
            deal = self.deal_price_input.value()
            
            if original > 0:
                discount = ((original - deal) / original) * 100
                self.discount_percentage_label.setText(f"{discount:.1f}%")
            else:
                self.discount_percentage_label.setText("0.00%")
        except Exception as e:
            logger.error(f"Error calculating discount: {e}")
            
    def add_item_to_deal(self):
        """Add an item to the current deal"""
        try:
            current_item = self.item_combo.currentData()
            if not current_item:
                QMessageBox.warning(self, "Warning", "Please select a menu item!")
                return
                
            current_size = self.size_combo.currentData()
            size_name = current_size.size_name if current_size else "Standard"
            quantity = self.item_qty_spin.value()
            
            # Get unit price based on size
            if current_size:
                unit_price = current_size.base_price
            else:
                unit_price = current_item.base_price if current_item.base_price > 0 else 0.0
                
            total_price = unit_price * quantity
            
            # Add to table
            row = self.deal_items_table.rowCount()
            self.deal_items_table.insertRow(row)
            
            self.deal_items_table.setItem(row, 0, QTableWidgetItem(current_item.name))
            self.deal_items_table.setItem(row, 1, QTableWidgetItem(size_name))
            self.deal_items_table.setItem(row, 2, QTableWidgetItem(str(quantity)))
            self.deal_items_table.setItem(row, 3, QTableWidgetItem(f"Rs. {unit_price:.2f}"))
            self.deal_items_table.setItem(row, 4, QTableWidgetItem(f"Rs. {total_price:.2f}"))
            
            # Actions
            actions_widget = QWidget()
            actions_layout = QHBoxLayout()
            
            remove_btn = QPushButton("🗑️")
            remove_btn.setToolTip("Remove Item")
            remove_btn.clicked.connect(lambda checked, r=row: self.remove_item_from_deal(r))
            remove_btn.setStyleSheet("background-color: #E74C3C; color: white; border: none; border-radius: 3px;")
            
            actions_layout.addWidget(remove_btn)
            actions_layout.setContentsMargins(0, 0, 0, 0)
            actions_widget.setLayout(actions_layout)
            
            self.deal_items_table.setCellWidget(row, 5, actions_widget)
            
            # Update original price total
            self.update_original_price_total()
            
        except Exception as e:
            logger.error(f"Error adding item to deal: {e}")
            QMessageBox.critical(self, "Error", f"Failed to add item: {e}")
            
    def remove_item_from_deal(self, row):
        """Remove an item from the deal"""
        try:
            # Remove from table
            self.deal_items_table.removeRow(row)
            
            # Update original price total
            self.update_original_price_total()
            
        except Exception as e:
            logger.error(f"Error removing item from deal: {e}")
            
    def update_original_price_total(self):
        """Update the original price total based on all items in the deal"""
        try:
            total = 0.0
            
            for row in range(self.deal_items_table.rowCount()):
                total_price_text = self.deal_items_table.item(row, 4).text()
                price = float(total_price_text.replace("Rs. ", ""))
                total += price
                
            self.original_price_input.setValue(total)
            
            # Original price changed => recompute discount % from the currently typed deal price
            self.calculate_discount_from_deal_price()
                
        except Exception as e:
            logger.error(f"Error updating original price total: {e}")
            
    def create_deal(self):
        """Create a new deal"""
        try:
            # Validate inputs
            name = self.deal_name_input.text().strip()
            if not name:
                QMessageBox.warning(self, "Warning", "Please enter a deal name!")
                return
                
            if self.deal_items_table.rowCount() == 0:
                QMessageBox.warning(self, "Warning", "Please add at least one item to the deal!")
                return
                
            original_price = self.original_price_input.value()
            deal_price = self.deal_price_input.value()

            if deal_price <= 0:
                QMessageBox.warning(self, "Warning", "Please enter a valid deal price!")
                return

            if deal_price >= original_price:
                QMessageBox.warning(self, "Warning", "Deal price must be less than original price!")
                return
                
            # Calculate discount percentage
            discount_percentage = ((original_price - deal_price) / original_price) * 100
            
            # Create deal
            deal = FastFoodDeal(
                name=name,
                description=self.deal_description_input.toPlainText().strip(),
                original_price=original_price,
                deal_price=deal_price,
                discount_percentage=discount_percentage,
                is_active=True
            )
            
            self.session.add(deal)
            self.session.flush()  # Get the deal ID
            
            # Handle image upload if selected
            if hasattr(self, 'selected_image_path') and self.selected_image_path:
                try:
                    import os
                    import shutil
                    from datetime import datetime
                    
                    # Create deals images directory if it doesn't exist
                    deals_images_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'images', 'deals')
                    if not os.path.exists(deals_images_dir):
                        os.makedirs(deals_images_dir)
                    
                    # Generate filename
                    file_extension = os.path.splitext(self.selected_image_path)[1]
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    filename = f"deal_{deal.id}_{timestamp}{file_extension}"
                    new_image_path = os.path.join(deals_images_dir, filename)
                    
                    # Copy image to deals directory
                    shutil.copy2(self.selected_image_path, new_image_path)
                    
                    # Create thumbnail
                    from PyQt5.QtGui import QPixmap
                    pixmap = QPixmap(new_image_path)
                    if not pixmap.isNull():
                        thumbnail = pixmap.scaled(200, 150, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                        thumbnail_filename = f"thumb_{filename}"
                        thumbnail_path = os.path.join(deals_images_dir, thumbnail_filename)
                        thumbnail.save(thumbnail_path)
                        
                        # Update deal with image paths
                        deal.image_path = new_image_path
                        deal.thumbnail_path = thumbnail_path
                    
                except Exception as e:
                    logger.error(f"Error saving deal image: {e}")
                    # Continue without image if there's an error
            
            # Create deal items
            for row in range(self.deal_items_table.rowCount()):
                item_name = self.deal_items_table.item(row, 0).text()
                size_name = self.deal_items_table.item(row, 1).text()
                quantity = int(self.deal_items_table.item(row, 2).text())
                
                # Find the menu item
                menu_item = self.session.query(FastFoodMenuItem).filter_by(name=item_name).first()
                if menu_item:
                    # Find the size if it's custom
                    size_obj = None
                    if size_name != "Standard":
                        size_obj = self.session.query(FastFoodSize).filter_by(
                            fast_food_menu_item_id=menu_item.id,
                            size_name=size_name
                        ).first()
                    
                    deal_item = FastFoodDealItem(
                        deal_id=deal.id,
                        fast_food_menu_item_id=menu_item.id,
                        item_type="menu_item",
                        quantity=quantity,
                        size=size_name
                    )
                    self.session.add(deal_item)
            
            self.session.commit()
            
            QMessageBox.information(self, "Success", f"Deal '{name}' created successfully!")
            
            # Clear form
            self.clear_deal_form()
            
            # Refresh deals list
            self.load_deals()
            
        except Exception as e:
            logger.error(f"Error creating deal: {e}")
            QMessageBox.critical(self, "Error", f"Failed to create deal: {e}")
            self.session.rollback()
            
    def clear_deal_form(self):
        """Clear the deal creation form"""
        self.deal_name_input.clear()
        self.deal_description_input.clear()
        self.original_price_input.setValue(0.0)
        self.discount_percentage_input.setValue(0.0)
        self.deal_price_input.setValue(0.0)
        self.savings_label.setText("Rs. 0.00")
        self.unit_price_label.setText("Rs. 0.00")
        self.deal_items_table.setRowCount(0)
        self.size_combo.clear()
        self.size_combo.addItems(["Standard"])
        
        # Clear image
        self.remove_deal_image()
        
    def edit_deal(self, deal):
        """Edit an existing deal"""
        # Open edit dialog
        edit_dialog = DealEditDialog(self.session, deal, self)
        if edit_dialog.exec_() == QDialog.Accepted:
            # Refresh deals list after successful edit
            self.load_deals()
            QMessageBox.information(self, "Success", f"Deal '{deal.name}' updated successfully!")
        
    def toggle_deal_status(self, deal):
        """Toggle deal active status"""
        try:
            deal.is_active = not deal.is_active
            self.session.commit()
            self.load_deals()
            
            status = "activated" if deal.is_active else "deactivated"
            QMessageBox.information(self, "Success", f"Deal '{deal.name}' {status}!")
            
        except Exception as e:
            logger.error(f"Error toggling deal status: {e}")
            QMessageBox.critical(self, "Error", f"Failed to toggle deal status: {e}")
            
    def delete_deal(self, deal):
        """Delete a deal"""
        reply = QMessageBox.question(
            self, "Confirm Delete", 
            f"Are you sure you want to delete deal '{deal.name}'?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            try:
                # Delete deal items first to avoid foreign key constraint issues
                deal_items = self.session.query(FastFoodDealItem).filter_by(deal_id=deal.id).all()
                for item in deal_items:
                    self.session.delete(item)
                
                # Now delete the deal
                self.session.delete(deal)
                self.session.commit()
                self.load_deals()
                QMessageBox.information(self, "Success", f"Deal '{deal.name}' deleted!")
            except Exception as e:
                logger.error(f"Error deleting deal: {e}")
                QMessageBox.critical(self, "Error", f"Failed to delete deal: {e}")
                self.session.rollback()
    
    def upload_deal_image(self):
        """Upload an image for the deal"""
        from PyQt5.QtWidgets import QFileDialog
        from PyQt5.QtGui import QPixmap
        import os
        
        # Open file dialog for image selection
        file_path, _ = QFileDialog.getOpenFileName(
            self, 
            "Select Deal Image", 
            "", 
            "Image Files (*.png *.jpg *.jpeg *.bmp *.gif);;All Files (*)"
        )
        
        if file_path:
            # Validate file size (max 5MB)
            file_size = os.path.getsize(file_path) / (1024 * 1024)  # Convert to MB
            if file_size > 5:
                QMessageBox.warning(self, "File Too Large", "Image file size must be less than 5MB!")
                return
            
            # Load and display the image
            pixmap = QPixmap(file_path)
            if pixmap.isNull():
                QMessageBox.warning(self, "Invalid Image", "Selected file is not a valid image!")
                return
            
            # Store the file path for later use
            self.selected_image_path = file_path
            self.load_deal_image(file_path)
    
    def load_deal_image(self, image_path):
        """Load and display a deal image"""
        from PyQt5.QtGui import QPixmap
        
        pixmap = QPixmap(image_path)
        if not pixmap.isNull():
            # Scale image to fit the label while maintaining aspect ratio
            scaled_pixmap = pixmap.scaled(
                150, 100, 
                Qt.KeepAspectRatio, 
                Qt.SmoothTransformation
            )
            self.image_label.setPixmap(scaled_pixmap)
            self.image_label.setStyleSheet("border: 2px solid #27AE60; border-radius: 8px; background-color: white;")
            self.remove_image_btn.setEnabled(True)
        else:
            self.image_label.setText("Failed to load image")
            self.remove_image_btn.setEnabled(False)
    
    def remove_deal_image(self):
        """Remove the current deal image"""
        self.image_label.setText("📷 No Image")
        self.image_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #BDC3C7;
                border-radius: 8px;
                background-color: #F8F9FA;
                color: #7F8C8D;
                font-size: 12px;
                text-align: center;
                padding: 10px;
            }
        """)
        self.remove_image_btn.setEnabled(False)
        self.selected_image_path = None


class DealEditDialog(QDialog):
    """Dialog for editing existing fast food deals"""
    
    def __init__(self, session, deal, parent=None):
        super().__init__(parent)
        self.session = session
        self.deal = deal
        self.selected_image_path = None
        
        self.setWindowTitle(f"Edit Deal: {deal.name}")
        self.setModal(True)
        self.setMinimumWidth(800)
        self.setMinimumHeight(700)
        self.init_ui()
        self.load_deal_data()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Header
        header = QLabel(f"✏️ Edit Deal: {self.deal.name}")
        header.setStyleSheet("font-size: 20px; font-weight: bold; color: #2C3E50; margin: 10px;")
        layout.addWidget(header)
        
        # Deal Information Group
        deal_info_group = QGroupBox("Deal Information")
        deal_info_layout = QGridLayout()
        
        deal_info_layout.addWidget(QLabel("Deal Name:"), 0, 0)
        self.deal_name_input = QLineEdit()
        self.deal_name_input.setPlaceholderText("e.g., Family Pack, Lunch Special")
        deal_info_layout.addWidget(self.deal_name_input, 0, 1)
        
        deal_info_layout.addWidget(QLabel("Description:"), 1, 0)
        self.deal_description_input = QTextEdit()
        self.deal_description_input.setMaximumHeight(60)
        self.deal_description_input.setPlaceholderText("Describe what's included in this deal...")
        deal_info_layout.addWidget(self.deal_description_input, 1, 1)
        
        deal_info_layout.addWidget(QLabel("Original Price (Auto):"), 2, 0)
        self.original_price_input = QDoubleSpinBox()
        self.original_price_input.setMaximum(10000.0)
        self.original_price_input.setSuffix(" Rs.")
        self.original_price_input.setReadOnly(True)  # Auto-calculated
        self.original_price_input.setStyleSheet("background-color: #f0f0f0;")
        deal_info_layout.addWidget(self.original_price_input, 2, 1)
        
        deal_info_layout.addWidget(QLabel("Discount %:"), 3, 0)
        self.discount_percentage_input = QDoubleSpinBox()
        self.discount_percentage_input.setMaximum(100.0)
        self.discount_percentage_input.setSuffix(" %")
        self.discount_percentage_input.setValue(0.0)
        # Discount % is auto-calculated from (original - deal_price); user should NOT edit it
        self.discount_percentage_input.setReadOnly(True)
        try:
            self.discount_percentage_input.setButtonSymbols(QAbstractSpinBox.NoButtons)
        except Exception:
            pass
        self.discount_percentage_input.setStyleSheet("background-color: #f0f0f0;")
        deal_info_layout.addWidget(self.discount_percentage_input, 3, 1)
        
        deal_info_layout.addWidget(QLabel("Deal Price:"), 4, 0)
        self.deal_price_input = QDoubleSpinBox()
        self.deal_price_input.setMaximum(10000.0)
        self.deal_price_input.setSuffix(" Rs.")
        self.deal_price_input.valueChanged.connect(self.calculate_discount_from_deal_price)
        deal_info_layout.addWidget(self.deal_price_input, 4, 1)
        
        deal_info_layout.addWidget(QLabel("You Save:"), 5, 0)
        self.savings_label = QLabel("Rs. 0.00")
        self.savings_label.setStyleSheet("font-weight: bold; color: #27AE60; font-size: 14px;")
        deal_info_layout.addWidget(self.savings_label, 5, 1)
        
        # Image Upload Section
        deal_info_layout.addWidget(QLabel("Deal Image:"), 6, 0)
        image_layout = QHBoxLayout()
        
        self.image_label = QLabel("📷 No Image")
        self.image_label.setFixedSize(150, 100)
        self.image_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #BDC3C7;
                border-radius: 8px;
                background-color: #F8F9FA;
                color: #7F8C8D;
                font-size: 12px;
                text-align: center;
                padding: 10px;
            }
        """)
        self.image_label.setAlignment(Qt.AlignCenter)
        image_layout.addWidget(self.image_label)
        
        image_buttons_layout = QVBoxLayout()
        
        upload_btn = QPushButton("📁 Upload Image")
        upload_btn.clicked.connect(self.upload_deal_image)
        upload_btn.setStyleSheet("background-color: #3498DB; color: white; font-weight: bold; padding: 8px; border-radius: 4px;")
        image_buttons_layout.addWidget(upload_btn)
        
        remove_btn = QPushButton("🗑️ Remove Image")
        remove_btn.clicked.connect(self.remove_deal_image)
        remove_btn.setEnabled(False)
        remove_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 8px; border-radius: 4px;")
        image_buttons_layout.addWidget(remove_btn)
        
        self.remove_image_btn = remove_btn
        image_layout.addLayout(image_buttons_layout)
        
        deal_info_layout.addLayout(image_layout, 6, 1)
        
        deal_info_group.setLayout(deal_info_layout)
        layout.addWidget(deal_info_group)
        
        # Deal Items Group
        items_group = QGroupBox("Deal Items")
        items_layout = QVBoxLayout()
        
        # Add Item Controls
        add_item_layout = QHBoxLayout()
        
        add_item_layout.addWidget(QLabel("Menu Item:"))
        self.item_combo = QComboBox()
        self.load_menu_items()
        self.item_combo.currentIndexChanged.connect(self.on_item_selection_changed)
        add_item_layout.addWidget(self.item_combo)
        
        add_item_layout.addWidget(QLabel("Size:"))
        self.size_combo = QComboBox()
        self.size_combo.addItems(["Standard"])
        self.size_combo.currentIndexChanged.connect(self.on_size_selection_changed)
        add_item_layout.addWidget(self.size_combo)
        
        add_item_layout.addWidget(QLabel("Quantity:"))
        self.item_qty_spin = QSpinBox()
        self.item_qty_spin.setMinimum(1)
        self.item_qty_spin.setMaximum(10)
        add_item_layout.addWidget(self.item_qty_spin)
        
        add_item_layout.addWidget(QLabel("Unit Price:"))
        self.unit_price_label = QLabel("Rs. 0.00")
        self.unit_price_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        add_item_layout.addWidget(self.unit_price_label)
        
        add_item_btn = QPushButton("➕ Add Item")
        add_item_btn.clicked.connect(self.add_item_to_deal)
        add_item_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold;")
        add_item_layout.addWidget(add_item_btn)
        
        # Add help button for size management
        help_btn = QPushButton("ℹ️ Manage Sizes")
        help_btn.clicked.connect(self.show_size_management_help)
        help_btn.setStyleSheet("background-color: #3498DB; color: white; font-weight: bold;")
        add_item_layout.addWidget(help_btn)
        
        # Add button to create sample sizes for testing
        create_sizes_btn = QPushButton("🔧 Create Sample Sizes")
        create_sizes_btn.clicked.connect(self.create_sample_sizes)
        create_sizes_btn.setStyleSheet("background-color: #E67E22; color: white; font-weight: bold;")
        add_item_layout.addWidget(create_sizes_btn)
        
        # Add refresh button to reload sizes
        refresh_btn = QPushButton("🔄 Refresh Sizes")
        refresh_btn.clicked.connect(self.refresh_current_item_sizes)
        refresh_btn.setStyleSheet("background-color: #9B59B6; color: white; font-weight: bold;")
        add_item_layout.addWidget(refresh_btn)
        
        # Add debug button to check database
        debug_btn = QPushButton("🔍 Debug Info")
        debug_btn.clicked.connect(self.show_debug_info)
        debug_btn.setStyleSheet("background-color: #34495E; color: white; font-weight: bold;")
        add_item_layout.addWidget(debug_btn)
        
        items_layout.addLayout(add_item_layout)
        
        # Deal Items Table
        self.deal_items_table = QTableWidget()
        self.deal_items_table.setColumnCount(6)
        self.deal_items_table.setHorizontalHeaderLabels([
            "Item Name", "Size", "Quantity", "Unit Price", "Total Price", "Actions"
        ])
        
        header = self.deal_items_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)  # Item Name
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Size
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # Quantity
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Unit Price
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Total Price
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)  # Actions
        
        items_layout.addWidget(self.deal_items_table)
        
        items_group.setLayout(items_layout)
        layout.addWidget(items_group)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        save_btn = QPushButton("💾 Save Changes")
        save_btn.clicked.connect(self.save_changes)
        save_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 10px;")
        
        cancel_btn = QPushButton("❌ Cancel")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 10px;")
        
        button_layout.addWidget(save_btn)
        button_layout.addWidget(cancel_btn)
        
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
        
    def load_deal_data(self):
        """Load existing deal data into the form"""
        try:
            # Load basic deal information
            self.deal_name_input.setText(self.deal.name)
            self.deal_description_input.setPlainText(self.deal.description or "")
            self.deal_price_input.setValue(self.deal.deal_price)
            self.discount_percentage_input.setValue(self.deal.discount_percentage)
            
            # Load existing image if available
            if self.deal.image_path and os.path.exists(self.deal.image_path):
                self.load_deal_image(self.deal.image_path)
            
            # Load existing deal items
            self.load_existing_deal_items()
            
            # Calculate original price and savings
            self.update_original_price_total()
            
        except Exception as e:
            logger.error(f"Error loading deal data: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load deal data: {e}")
    
    def load_existing_deal_items(self):
        """Load existing items in the deal"""
        try:
            deal_items = self.session.query(FastFoodDealItem).filter_by(deal_id=self.deal.id).all()
            
            for deal_item in deal_items:
                if deal_item.fast_food_menu_item:
                    # Calculate unit price based on size
                    unit_price = deal_item.fast_food_menu_item.base_price
                    if deal_item.size and deal_item.size != "Standard":
                        size_obj = self.session.query(FastFoodSize).filter_by(
                            fast_food_menu_item_id=deal_item.fast_food_menu_item.id,
                            size_name=deal_item.size
                        ).first()
                        if size_obj:
                            unit_price = size_obj.base_price
                    
                    total_price = unit_price * deal_item.quantity
                    
                    # Add to table
                    row = self.deal_items_table.rowCount()
                    self.deal_items_table.insertRow(row)
                    
                    self.deal_items_table.setItem(row, 0, QTableWidgetItem(deal_item.fast_food_menu_item.name))
                    self.deal_items_table.setItem(row, 1, QTableWidgetItem(deal_item.size or "Standard"))
                    self.deal_items_table.setItem(row, 2, QTableWidgetItem(str(deal_item.quantity)))
                    self.deal_items_table.setItem(row, 3, QTableWidgetItem(f"Rs. {unit_price:.2f}"))
                    self.deal_items_table.setItem(row, 4, QTableWidgetItem(f"Rs. {total_price:.2f}"))
                    
                    # Actions
                    actions_widget = QWidget()
                    actions_layout = QHBoxLayout()
                    
                    remove_btn = QPushButton("🗑️")
                    remove_btn.setToolTip("Remove Item")
                    remove_btn.clicked.connect(lambda checked, r=row: self.remove_item_from_deal(r))
                    remove_btn.setStyleSheet("background-color: #E74C3C; color: white; border: none; border-radius: 3px;")
                    
                    actions_layout.addWidget(remove_btn)
                    actions_layout.setContentsMargins(0, 0, 0, 0)
                    actions_widget.setLayout(actions_layout)
                    
                    self.deal_items_table.setCellWidget(row, 5, actions_widget)
                    
        except Exception as e:
            logger.error(f"Error loading existing deal items: {e}")
    
    def load_menu_items(self):
        """Load menu items into combo box"""
        try:
            items = self.session.query(FastFoodMenuItem).filter_by(is_available=True).all()
            self.item_combo.clear()
            for item in items:
                # Check if item has sizes defined
                sizes_count = self.session.query(FastFoodSize).filter_by(
                    fast_food_menu_item_id=item.id,
                    is_available=True
                ).count()
                
                # Add item with size info in display text
                display_text = f"{item.name}"
                if sizes_count > 0:
                    display_text += f" ({sizes_count} sizes)"
                elif item.base_price > 0:
                    display_text += f" (Rs. {item.base_price:.2f})"
                else:
                    display_text += " (No price set)"
                    
                self.item_combo.addItem(display_text, item)
        except Exception as e:
            logger.error(f"Error loading menu items: {e}")
    
    def on_item_selection_changed(self):
        """Handle when a menu item is selected"""
        try:
            current_item = self.item_combo.currentData()
            if current_item:
                # Load available sizes for this item
                self.load_item_sizes(current_item)
                # Update unit price display
                self.update_unit_price_display(current_item)
                
                # Log for debugging
                sizes_count = self.session.query(FastFoodSize).filter_by(
                    fast_food_menu_item_id=current_item.id,
                    is_available=True
                ).count()
                logger.info(f"Selected item: {current_item.name}, Base price: {current_item.base_price}, Sizes available: {sizes_count}")
        except Exception as e:
            logger.error(f"Error handling item selection change: {e}")
    
    def on_size_selection_changed(self):
        """Handle when a size is selected"""
        try:
            current_item = self.item_combo.currentData()
            if current_item:
                self.update_unit_price_display(current_item)
        except Exception as e:
            logger.error(f"Error handling size selection change: {e}")
    
    def load_item_sizes(self, menu_item):
        """Load available sizes for a specific menu item"""
        try:
            self.size_combo.clear()
            
            # Debug: Log the item details
            logger.info(f"Loading sizes for item: {menu_item.name} (ID: {menu_item.id})")
            logger.info(f"Item base price: {menu_item.base_price}")
            
            # Check if item has custom sizes
            custom_sizes = self.session.query(FastFoodSize).filter_by(
                fast_food_menu_item_id=menu_item.id,
                is_available=True
            ).order_by(FastFoodSize.base_price.asc()).all()
            
            logger.info(f"Found {len(custom_sizes)} custom sizes for item {menu_item.name}")
            for size in custom_sizes:
                logger.info(f"  - Size: {size.size_name}, Price: {size.base_price}")
            
            if custom_sizes:
                # Add custom sizes with their prices
                for size in custom_sizes:
                    self.size_combo.addItem(f"{size.size_name} - Rs. {size.base_price:.2f}", size)
                # Add standard size as fallback if it's different from custom sizes
                if menu_item.base_price > 0:
                    self.size_combo.addItem(f"Standard - Rs. {menu_item.base_price:.2f}", None)
            else:
                # Only standard size available - but check if base price is set
                if menu_item.base_price > 0:
                    self.size_combo.addItem(f"Standard - Rs. {menu_item.base_price:.2f}", None)
                else:
                    # If no base price, show a warning
                    self.size_combo.addItem("No price set - Rs. 0.00", None)
                
        except Exception as e:
            logger.error(f"Error loading item sizes: {e}")
            # Fallback to standard
            if menu_item.base_price > 0:
                self.size_combo.addItem(f"Standard - Rs. {menu_item.base_price:.2f}", None)
            else:
                self.size_combo.addItem("No price set - Rs. 0.00", None)
    
    def update_unit_price_display(self, menu_item):
        """Update the unit price display when item or size changes"""
        try:
            current_size = self.size_combo.currentData()
            
            if current_size:
                # Custom size selected
                unit_price = current_size.base_price
            else:
                # Standard size or no size selected
                unit_price = menu_item.base_price if menu_item.base_price > 0 else 0.0
                
            self.unit_price_label.setText(f"Rs. {unit_price:.2f}")
            
        except Exception as e:
            logger.error(f"Error updating unit price display: {e}")
            self.unit_price_label.setText("Rs. 0.00")
    
    def show_size_management_help(self):
        """Show help dialog for size management"""
        current_item = self.item_combo.currentData()
        if not current_item:
            QMessageBox.information(self, "Size Management Help", 
                "Please select a menu item first to manage its sizes.\n\n"
                "To add sizes for menu items:\n"
                "1. Go to Menu Management\n"
                "2. Edit the menu item\n"
                "3. Add different sizes (Small, Medium, Large, etc.)\n"
                "4. Set prices for each size\n\n"
                "This will allow you to create deals with proper size-based pricing.")
            return
            
        # Check current sizes
        sizes = self.session.query(FastFoodSize).filter_by(
            fast_food_menu_item_id=current_item.id,
            is_available=True
        ).all()
        
        if sizes:
            size_info = "\n".join([f"• {size.size_name}: Rs. {size.base_price:.2f}" for size in sizes])
            QMessageBox.information(self, f"Sizes for {current_item.name}", 
                f"Current sizes available:\n\n{size_info}\n\n"
                f"Base price: Rs. {current_item.base_price:.2f}\n\n"
                "To modify sizes, go to Menu Management and edit this item.")
        else:
            QMessageBox.information(self, f"No Sizes for {current_item.name}", 
                f"This item has no custom sizes defined.\n\n"
                f"Base price: Rs. {current_item.base_price:.2f}\n\n"
                "To add sizes:\n"
                "1. Go to Menu Management\n"
                "2. Edit '{current_item.name}'\n"
                "3. Add sizes like Small, Medium, Large\n"
                "4. Set different prices for each size\n\n"
                "This will give you more pricing flexibility in deals.")
    
    def create_sample_sizes(self):
        """Create sample sizes for the selected item for testing"""
        current_item = self.item_combo.currentData()
        if not current_item:
            QMessageBox.warning(self, "No Item Selected", "Please select a menu item first.")
            return
            
        try:
            # Check if sizes already exist
            existing_sizes = self.session.query(FastFoodSize).filter_by(
                fast_food_menu_item_id=current_item.id
            ).count()
            
            if existing_sizes > 0:
                reply = QMessageBox.question(self, "Sizes Already Exist", 
                    f"This item already has {existing_sizes} size(s). Do you want to add more sample sizes?",
                    QMessageBox.Yes | QMessageBox.No)
                if reply != QMessageBox.Yes:
                    return
            
            # Create sample sizes
            sample_sizes = [
                {"name": "Small", "price": current_item.base_price * 0.7 if current_item.base_price > 0 else 100},
                {"name": "Medium", "price": current_item.base_price * 1.0 if current_item.base_price > 0 else 150},
                {"name": "Large", "price": current_item.base_price * 1.3 if current_item.base_price > 0 else 200},
            ]
            
            created_count = 0
            for size_data in sample_sizes:
                # Check if this size already exists
                existing = self.session.query(FastFoodSize).filter_by(
                    fast_food_menu_item_id=current_item.id,
                    size_name=size_data["name"]
                ).first()
                
                if not existing:
                    new_size = FastFoodSize(
                        fast_food_menu_item_id=current_item.id,
                        size_name=size_data["name"],
                        size_description=f"{size_data['name']} size",
                        base_price=size_data["price"],
                        is_available=True
                    )
                    self.session.add(new_size)
                    created_count += 1
            
            if created_count > 0:
                self.session.commit()
                QMessageBox.information(self, "Sample Sizes Created", 
                    f"Created {created_count} sample sizes for '{current_item.name}'.\n\n"
                    f"• Small: Rs. {sample_sizes[0]['price']:.2f}\n"
                    f"• Medium: Rs. {sample_sizes[1]['price']:.2f}\n"
                    f"• Large: Rs. {sample_sizes[2]['price']:.2f}\n\n"
                    "Now reload the item to see the sizes.")
                
                # Reload the item to show new sizes
                self.load_item_sizes(current_item)
                self.update_unit_price_display(current_item)
            else:
                QMessageBox.information(self, "No New Sizes Created", 
                    "All sample sizes already exist for this item.")
                
        except Exception as e:
            logger.error(f"Error creating sample sizes: {e}")
            QMessageBox.critical(self, "Error", f"Failed to create sample sizes: {e}")
    
    def refresh_current_item_sizes(self):
        """Refresh sizes for the currently selected item"""
        current_item = self.item_combo.currentData()
        if not current_item:
            QMessageBox.warning(self, "No Item Selected", "Please select a menu item first.")
            return
            
        try:
            # Force reload sizes
            self.load_item_sizes(current_item)
            self.update_unit_price_display(current_item)
            
            # Show current sizes count
            sizes_count = self.session.query(FastFoodSize).filter_by(
                fast_food_menu_item_id=current_item.id,
                is_available=True
            ).count()
            
            QMessageBox.information(self, "Sizes Refreshed", 
                f"Refreshed sizes for '{current_item.name}'.\n\n"
                f"Found {sizes_count} available sizes.\n"
                f"Base price: Rs. {current_item.base_price:.2f}")
                
        except Exception as e:
            logger.error(f"Error refreshing sizes: {e}")
            QMessageBox.critical(self, "Error", f"Failed to refresh sizes: {e}")
    
    def show_debug_info(self):
        """Show debug information about the current item and its sizes"""
        current_item = self.item_combo.currentData()
        if not current_item:
            QMessageBox.warning(self, "No Item Selected", "Please select a menu item first.")
            return
            
        try:
            # Get all sizes for this item (including inactive ones)
            all_sizes = self.session.query(FastFoodSize).filter_by(
                fast_food_menu_item_id=current_item.id
            ).all()
            
            # Get active sizes only
            active_sizes = self.session.query(FastFoodSize).filter_by(
                fast_food_menu_item_id=current_item.id,
                is_available=True
            ).all()
            
            # Build debug info
            debug_info = f"DEBUG INFO for '{current_item.name}':\n\n"
            debug_info += f"Item ID: {current_item.id}\n"
            debug_info += f"Item Base Price: Rs. {current_item.base_price:.2f}\n"
            debug_info += f"Item Available: {current_item.is_available}\n\n"
            
            debug_info += f"Total Sizes in DB: {len(all_sizes)}\n"
            debug_info += f"Active Sizes: {len(active_sizes)}\n\n"
            
            if all_sizes:
                debug_info += "All Sizes:\n"
                for size in all_sizes:
                    status = "Active" if size.is_available else "Inactive"
                    debug_info += f"  • {size.size_name}: Rs. {size.base_price:.2f} ({status})\n"
            else:
                debug_info += "No sizes found in database!\n"
            
            debug_info += f"\nCurrent Size Combo Count: {self.size_combo.count()}\n"
            debug_info += f"Current Size Combo Items:\n"
            for i in range(self.size_combo.count()):
                text = self.size_combo.itemText(i)
                data = self.size_combo.itemData(i)
                debug_info += f"  {i}: '{text}' -> {data}\n"
            
            # Show in a scrollable dialog
            dialog = QDialog(self)
            dialog.setWindowTitle("Debug Information")
            dialog.setModal(True)
            dialog.setFixedSize(500, 400)
            
            layout = QVBoxLayout(dialog)
            
            text_area = QTextEdit()
            text_area.setPlainText(debug_info)
            text_area.setReadOnly(True)
            layout.addWidget(text_area)
            
            close_btn = QPushButton("Close")
            close_btn.clicked.connect(dialog.close)
            layout.addWidget(close_btn)
            
            dialog.exec_()
                
        except Exception as e:
            logger.error(f"Error showing debug info: {e}")
            QMessageBox.critical(self, "Error", f"Failed to show debug info: {e}")
    
    def calculate_deal_price_from_discount(self):
        """Calculate deal price based on discount percentage"""
        try:
            original_price = self.original_price_input.value()
            discount_percent = self.discount_percentage_input.value()
            
            if original_price > 0:
                discount_amount = (original_price * discount_percent) / 100
                deal_price = original_price - discount_amount
                
                self.deal_price_input.setValue(deal_price)
                self.update_savings_display()
                
        except Exception as e:
            logger.error(f"Error calculating deal price from discount: {e}")
    
    def calculate_discount_from_deal_price(self):
        """Calculate discount percentage based on deal price"""
        try:
            original_price = self.original_price_input.value()
            deal_price = self.deal_price_input.value()
            
            if original_price > 0 and deal_price > 0 and deal_price < original_price:
                discount_percent = ((original_price - deal_price) / original_price) * 100
                self.discount_percentage_input.setValue(discount_percent)
            else:
                self.discount_percentage_input.setValue(0.0)

            self.update_savings_display()
                
        except Exception as e:
            logger.error(f"Error calculating discount from deal price: {e}")
    
    def update_savings_display(self):
        """Update the savings display"""
        try:
            original_price = self.original_price_input.value()
            deal_price = self.deal_price_input.value()
            
            if original_price > 0:
                savings = original_price - deal_price
                self.savings_label.setText(f"Rs. {savings:.2f}")
            else:
                self.savings_label.setText("Rs. 0.00")
                
        except Exception as e:
            logger.error(f"Error updating savings display: {e}")
    
    def add_item_to_deal(self):
        """Add an item to the current deal"""
        try:
            current_item = self.item_combo.currentData()
            if not current_item:
                QMessageBox.warning(self, "Warning", "Please select a menu item!")
                return
                
            current_size = self.size_combo.currentData()
            size_name = current_size.size_name if current_size else "Standard"
            quantity = self.item_qty_spin.value()
            
            # Get unit price based on size
            if current_size:
                unit_price = current_size.base_price
            else:
                unit_price = current_item.base_price if current_item.base_price > 0 else 0.0
                
            total_price = unit_price * quantity
            
            # Add to table
            row = self.deal_items_table.rowCount()
            self.deal_items_table.insertRow(row)
            
            self.deal_items_table.setItem(row, 0, QTableWidgetItem(current_item.name))
            self.deal_items_table.setItem(row, 1, QTableWidgetItem(size_name))
            self.deal_items_table.setItem(row, 2, QTableWidgetItem(str(quantity)))
            self.deal_items_table.setItem(row, 3, QTableWidgetItem(f"Rs. {unit_price:.2f}"))
            self.deal_items_table.setItem(row, 4, QTableWidgetItem(f"Rs. {total_price:.2f}"))
            
            # Actions
            actions_widget = QWidget()
            actions_layout = QHBoxLayout()
            
            remove_btn = QPushButton("🗑️")
            remove_btn.setToolTip("Remove Item")
            remove_btn.clicked.connect(lambda checked, r=row: self.remove_item_from_deal(r))
            remove_btn.setStyleSheet("background-color: #E74C3C; color: white; border: none; border-radius: 3px;")
            
            actions_layout.addWidget(remove_btn)
            actions_layout.setContentsMargins(0, 0, 0, 0)
            actions_widget.setLayout(actions_layout)
            
            self.deal_items_table.setCellWidget(row, 5, actions_widget)
            
            # Update original price total
            self.update_original_price_total()
            
        except Exception as e:
            logger.error(f"Error adding item to deal: {e}")
            QMessageBox.critical(self, "Error", f"Failed to add item: {e}")
    
    def remove_item_from_deal(self, row):
        """Remove an item from the deal"""
        try:
            # Remove from table
            self.deal_items_table.removeRow(row)
            
            # Update original price total
            self.update_original_price_total()
            
        except Exception as e:
            logger.error(f"Error removing item from deal: {e}")
    
    def update_original_price_total(self):
        """Update the original price total based on all items in the deal"""
        try:
            total = 0.0
            
            for row in range(self.deal_items_table.rowCount()):
                total_price_text = self.deal_items_table.item(row, 4).text()
                price = float(total_price_text.replace("Rs. ", ""))
                total += price
                
            self.original_price_input.setValue(total)
            
            # Original price changed => recompute discount % from the currently typed deal price
            self.calculate_discount_from_deal_price()
                
        except Exception as e:
            logger.error(f"Error updating original price total: {e}")
    
    def upload_deal_image(self):
        """Upload an image for the deal"""
        from PyQt5.QtWidgets import QFileDialog
        from PyQt5.QtGui import QPixmap
        import os
        
        # Open file dialog for image selection
        file_path, _ = QFileDialog.getOpenFileName(
            self, 
            "Select Deal Image", 
            "", 
            "Image Files (*.png *.jpg *.jpeg *.bmp *.gif);;All Files (*)"
        )
        
        if file_path:
            # Validate file size (max 5MB)
            file_size = os.path.getsize(file_path) / (1024 * 1024)  # Convert to MB
            if file_size > 5:
                QMessageBox.warning(self, "File Too Large", "Image file size must be less than 5MB!")
                return
            
            # Load and display the image
            pixmap = QPixmap(file_path)
            if pixmap.isNull():
                QMessageBox.warning(self, "Invalid Image", "Selected file is not a valid image!")
                return
            
            # Store the file path for later use
            self.selected_image_path = file_path
            self.load_deal_image(file_path)
    
    def load_deal_image(self, image_path):
        """Load and display a deal image"""
        from PyQt5.QtGui import QPixmap
        
        pixmap = QPixmap(image_path)
        if not pixmap.isNull():
            # Scale image to fit the label while maintaining aspect ratio
            scaled_pixmap = pixmap.scaled(
                150, 100, 
                Qt.KeepAspectRatio, 
                Qt.SmoothTransformation
            )
            self.image_label.setPixmap(scaled_pixmap)
            self.image_label.setStyleSheet("border: 2px solid #27AE60; border-radius: 8px; background-color: white;")
            self.remove_image_btn.setEnabled(True)
        else:
            self.image_label.setText("Failed to load image")
            self.remove_image_btn.setEnabled(False)
    
    def remove_deal_image(self):
        """Remove the current deal image"""
        self.image_label.setText("📷 No Image")
        self.image_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #BDC3C7;
                border-radius: 8px;
                background-color: #F8F9FA;
                color: #7F8C8D;
                font-size: 12px;
                text-align: center;
                padding: 10px;
            }
        """)
        self.remove_image_btn.setEnabled(False)
        self.selected_image_path = None
    
    def save_changes(self):
        """Save the edited deal"""
        try:
            # Validate inputs
            name = self.deal_name_input.text().strip()
            if not name:
                QMessageBox.warning(self, "Warning", "Please enter a deal name!")
                return
                
            if self.deal_items_table.rowCount() == 0:
                QMessageBox.warning(self, "Warning", "Please add at least one item to the deal!")
                return
                
            original_price = self.original_price_input.value()
            deal_price = self.deal_price_input.value()

            if deal_price <= 0:
                QMessageBox.warning(self, "Warning", "Please enter a valid deal price!")
                return

            if deal_price >= original_price:
                QMessageBox.warning(self, "Warning", "Deal price must be less than original price!")
                return
                
            # Calculate discount percentage
            discount_percentage = ((original_price - deal_price) / original_price) * 100
            
            # Update deal basic information
            self.deal.name = name
            self.deal.description = self.deal_description_input.toPlainText().strip()
            self.deal.original_price = original_price
            self.deal.deal_price = deal_price
            self.deal.discount_percentage = discount_percentage
            
            # Handle image upload if selected
            if hasattr(self, 'selected_image_path') and self.selected_image_path:
                try:
                    import os
                    import shutil
                    from datetime import datetime
                    
                    # Create deals images directory if it doesn't exist
                    deals_images_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'images', 'deals')
                    if not os.path.exists(deals_images_dir):
                        os.makedirs(deals_images_dir)
                    
                    # Generate filename
                    file_extension = os.path.splitext(self.selected_image_path)[1]
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    filename = f"deal_{self.deal.id}_{timestamp}{file_extension}"
                    new_image_path = os.path.join(deals_images_dir, filename)
                    
                    # Copy image to deals directory
                    shutil.copy2(self.selected_image_path, new_image_path)
                    
                    # Create thumbnail
                    from PyQt5.QtGui import QPixmap
                    pixmap = QPixmap(new_image_path)
                    if not pixmap.isNull():
                        thumbnail = pixmap.scaled(200, 150, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                        thumbnail_filename = f"thumb_{filename}"
                        thumbnail_path = os.path.join(deals_images_dir, thumbnail_filename)
                        thumbnail.save(thumbnail_path)
                        
                        # Update deal with image paths
                        self.deal.image_path = new_image_path
                        self.deal.thumbnail_path = thumbnail_path
                    
                except Exception as e:
                    logger.error(f"Error saving deal image: {e}")
                    # Continue without image if there's an error
            
            # Clear existing deal items
            existing_items = self.session.query(FastFoodDealItem).filter_by(deal_id=self.deal.id).all()
            for item in existing_items:
                self.session.delete(item)
            
            # Create new deal items from table
            for row in range(self.deal_items_table.rowCount()):
                item_name = self.deal_items_table.item(row, 0).text()
                size_name = self.deal_items_table.item(row, 1).text()
                quantity = int(self.deal_items_table.item(row, 2).text())
                
                # Find the menu item
                menu_item = self.session.query(FastFoodMenuItem).filter_by(name=item_name).first()
                if menu_item:
                    deal_item = FastFoodDealItem(
                        deal_id=self.deal.id,
                        fast_food_menu_item_id=menu_item.id,
                        item_type="menu_item",
                        quantity=quantity,
                        size=size_name
                    )
                    self.session.add(deal_item)
            
            self.session.commit()
            self.accept()
            
        except Exception as e:
            logger.error(f"Error saving deal changes: {e}")
            QMessageBox.critical(self, "Error", f"Failed to save deal changes: {e}")
            self.session.rollback()



