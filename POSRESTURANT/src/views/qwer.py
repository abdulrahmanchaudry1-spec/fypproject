# Fast Food Order View
# Complete order system with receipt printing and kitchen display

from datetime import datetime, timedelta
import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QStyle,
    QLineEdit, QTableWidget, QTableWidgetItem, QMessageBox, QComboBox,
    QSpinBox, QDoubleSpinBox, QHeaderView, QCompleter, QDialog,
    QDialogButtonBox, QFileDialog, QScrollArea, QFrame, QGroupBox, QGridLayout, QInputDialog,
    QTabWidget, QTextEdit, QCheckBox, QSplitter, QListWidget, QListWidgetItem, QFormLayout,
    QSizePolicy
)
from PyQt5.QtPrintSupport import QPrinter, QPrintDialog, QPrinterInfo
from PyQt5.QtCore import Qt, pyqtSignal, QObject, QEvent, QTimer, QSizeF, QSize, QThread
from PyQt5.QtGui import QIcon, QColor, QDoubleValidator, QFont, QPixmap, QTextDocument
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import sessionmaker, selectinload, joinedload
from sqlalchemy import or_, func

# Import models
from models import (
    CompanyDetails, FastFoodMenuItem, FastFoodCategory, FastFoodSize, FastFoodDeal, FastFoodDealItem,
    Customer, SessionLocal, Base, engine, FastFoodOrder, FastFoodOrderItem,
    Sale, SaleItem, User, CreditTransaction, RestaurantTable, FastFoodIngredient, Ingredient
)

# Configure logger
logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(
        filename='fast_food_order_view.log',
        level=logging.DEBUG,
        format='%(asctime)s %(levelname)s:%(name)s:%(message)s'
    )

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
            'total_price': (self.selected_size.base_price if self.selected_size else self.menu_item.base_price) * self.quantity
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
                customer_name = order.customer.name if order.customer else "Walk-in"
                self.orders_table.setItem(row, 2, QTableWidgetItem(customer_name))
                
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
                    
                    cancel_btn = QPushButton("❌ Cancel")
                    cancel_btn.clicked.connect(lambda checked, o=order: self.cancel_order(o))
                    cancel_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold;")
                    actions_layout.addWidget(cancel_btn)
                
                if order.order_status == 'ready' and order.payment_status == 'pending':
                    payment_btn = QPushButton("💳 Mark Paid")
                    payment_btn.clicked.connect(lambda checked, o=order: self.mark_order_paid(o))
                    payment_btn.setStyleSheet("background-color: #9B59B6; color: white; font-weight: bold;")
                    actions_layout.addWidget(payment_btn)
                    
                    cancel_btn = QPushButton("❌ Cancel")
                    cancel_btn.clicked.connect(lambda checked, o=order: self.cancel_order(o))
                    cancel_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold;")
                    actions_layout.addWidget(cancel_btn)
                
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
                # Deduct stock when kitchen starts
                try:
                    if hasattr(self.parent(), "_apply_stock_change_for_order"):
                        self.parent()._apply_stock_change_for_order(order, -1)
                except Exception:
                    pass
            elif new_status in ('completed', 'cancelled'):
                # Free the table when order is completed or cancelled
                if order.table_id:
                    table = self.session.query(RestaurantTable).filter_by(id=order.table_id).first()
                    if table and table.status == 'occupied':
                        table.status = 'available'
                        table.current_order_id = None
                        table.occupied_since = None
                if new_status == "completed":
                    # Ensure deducted at least once
                    try:
                        if hasattr(self.parent(), "_apply_stock_change_for_order"):
                            self.parent()._apply_stock_change_for_order(order, -1)
                    except Exception:
                        pass
            
            self.session.commit()
            self.refresh_orders()
            
            QMessageBox.information(self, "Success", f"Order #{order.order_number} status updated to {new_status}")
            
        except Exception as e:
            logger.error(f"Error updating order status: {e}")
            QMessageBox.critical(self, "Error", f"Failed to update order status: {e}")

    def cancel_order(self, order):
        """Cancel from kitchen screen (restore stock if already deducted)."""
        try:
            if order.order_status not in ("pending", "preparing", "ready"):
                QMessageBox.information(self, "Not Allowed", "This order cannot be cancelled.")
                return
            if order.order_status == "ready" and order.payment_status != "pending":
                QMessageBox.information(self, "Not Allowed", "Paid orders cannot be cancelled.")
                return

            reply = QMessageBox.question(
                self, "Confirm Cancel", f"Cancel order #{order.order_number}?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return

            # Determine cancellation type for cost handling
            cancel_before_ready = order.order_status in ("pending", "preparing")
            cancel_after_ready = order.order_status == "ready" and order.payment_status == "pending"

            # Preserve cost as loss ONLY if it reached READY; otherwise cost becomes 0
            try:
                if hasattr(order, "cost_amount"):
                    if cancel_before_ready:
                        order.cost_amount = 0.0
                    elif cancel_after_ready:
                        if float(getattr(order, "cost_amount") or 0.0) <= 0:
                            # compute while still 'ready'
                            if hasattr(self.parent(), "_calculate_order_cost"):
                                order.cost_amount = float(self.parent()._calculate_order_cost(order) or 0.0)
            except Exception:
                pass

            # Restore stock (if deducted)
            try:
                if hasattr(self.parent(), "_apply_stock_change_for_order"):
                    self.parent()._apply_stock_change_for_order(order, +1)
            except Exception:
                pass

            # Cancel + zero totals
            order.order_status = "cancelled"
            order.subtotal = 0.0
            order.tax_amount = 0.0
            order.discount_percentage = 0.0
            order.discount_amount = 0.0
            order.delivery_fee = 0.0
            order.additional_charges = 0.0
            order.total_amount = 0.0

            # Update linked Sale so reports reflect cancellation
            try:
                sales = (
                    self.session.query(Sale)
                    .filter(Sale.fast_food_order_number == getattr(order, "order_number", None))
                    .all()
                )
                for sale in sales:
                    original_total = float(getattr(sale, "total_amount", 0.0) or 0.0)
                    sale.total_amount = 0.0
                    sale.received_amount = 0.0
                    sale.change = 0.0
                    sale.discount = 0.0
                    sale.delivery_fee = 0.0
                    sale.additional_charges = 0.0
                    sale.tax_amount = 0.0
                    if cancel_before_ready:
                        sale.cost_amount = 0.0

                    # Reverse customer credit if this was a credit sale
                    if getattr(sale, "payment_method", None) == "credit" and getattr(sale, "customer_id", None) and original_total > 0:
                        customer = self.session.query(Customer).filter_by(id=sale.customer_id).first()
                        if customer:
                            existing_rev = (
                                self.session.query(CreditTransaction)
                                .filter(CreditTransaction.customer_id == customer.id)
                                .filter(CreditTransaction.description == f"Cancelled Fast Food Order #{order.order_number}")
                                .first()
                            )
                            if not existing_rev:
                                ct = CreditTransaction(
                                    customer_id=customer.id,
                                    register_id=getattr(sale, "register_id", None),
                                    transaction_date=datetime.now(),
                                    amount=float(-original_total),
                                    description=f"Cancelled Fast Food Order #{order.order_number}",
                                    via="sale",
                                    current_credit=float(getattr(customer, "current_credit", 0.0) or 0.0),
                                    remaining_credit=float((getattr(customer, "current_credit", 0.0) or 0.0) - original_total),
                                    bank=None
                                )
                                self.session.add(ct)
                                customer.current_credit = float((getattr(customer, "current_credit", 0.0) or 0.0) - original_total)
                                self.session.add(customer)
                    self.session.add(sale)
            except Exception:
                pass

            self.session.commit()
            self.refresh_orders()
            QMessageBox.information(self, "Cancelled", f"Order #{order.order_number} cancelled.")
        except Exception as e:
            logger.error(f"Error cancelling order: {e}")
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"Failed to cancel order: {e}")


class FastFoodOrderView(QWidget):
    """Fast Food Order View - Complete order system with receipt printing and kitchen display"""
    
    data_changed = pyqtSignal()
    
    def __init__(self, session, main_window):
        super().__init__()
        self.session = session
        self.main_window = main_window
        self.current_order_items = []  # List to store current order items
        self.order_number = 1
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
        self.init_ui()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        
        # Header with Kitchen Display Button
        header_layout = QHBoxLayout()
        
        header = QLabel("🍔 Fast Food Order System")
        header.setStyleSheet("font-size: 24px; font-weight: bold; color: #2C3E50; margin: 10px;")
        header_layout.addWidget(header)
        
        header_layout.addStretch()
        
        # Refresh Button
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self.refresh_menu)
        refresh_btn.setStyleSheet("background-color: #3498DB; color: white; font-weight: bold; padding: 10px; border-radius: 6px;")
        header_layout.addWidget(refresh_btn)
        
        # Add Customer Button
        add_customer_btn = QPushButton("👤 Add Customer")
        add_customer_btn.clicked.connect(self.add_customer)
        add_customer_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 10px; border-radius: 6px;")
        header_layout.addWidget(add_customer_btn)
        
        # Order Status Check Button
        status_check_btn = QPushButton("🔍 Check Order Status")
        status_check_btn.clicked.connect(self.check_order_status)
        status_check_btn.setStyleSheet("background-color: #3498DB; color: white; font-weight: bold; padding: 10px; border-radius: 6px;")
        header_layout.addWidget(status_check_btn)
        
        # Order History Button
        history_btn = QPushButton("📋 Order History")
        history_btn.clicked.connect(self.show_order_history)
        history_btn.setStyleSheet("background-color: #9B59B6; color: white; font-weight: bold; padding: 10px; border-radius: 6px;")
        header_layout.addWidget(history_btn)
        
        # Manage Deals Button
        manage_deals_btn = QPushButton("🎯 Manage Deals")
        manage_deals_btn.clicked.connect(self.show_deal_management)
        manage_deals_btn.setStyleSheet("background-color: #E67E22; color: white; font-weight: bold; padding: 10px; border-radius: 6px;")
        header_layout.addWidget(manage_deals_btn)
        
        # Manage Tables Button
        tables_btn = QPushButton("🪑 Tables")
        tables_btn.clicked.connect(self.show_table_management)
        tables_btn.setStyleSheet("background-color: #16A085; color: white; font-weight: bold; padding: 10px; border-radius: 6px;")
        header_layout.addWidget(tables_btn)
        
        # New Waiter Order Notification Button
        self.waiter_notification_btn = QPushButton("🔔 New Orders (0)")
        self.waiter_notification_btn.clicked.connect(self.show_waiter_orders)
        self.waiter_notification_btn.setStyleSheet("""
            QPushButton {
                background-color: #2C3E50;
                color: white;
                font-weight: bold;
                padding: 10px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background-color: #34495E;
            }
        """)
        self.waiter_notification_btn.setVisible(False)
        header_layout.addWidget(self.waiter_notification_btn)
        
        # Timer to check for new waiter orders
        self.waiter_order_check_timer = QTimer()
        self.waiter_order_check_timer.timeout.connect(self.check_waiter_orders)
        self.waiter_order_check_timer.start(10000)  # Check every 10 seconds
        self.last_waiter_order_count = 0
        
        # Toggle Images Button
        self.toggle_images_btn = QPushButton("🖼️ Show Images")
        self.toggle_images_btn.setCheckable(True)
        self.toggle_images_btn.setChecked(self.show_images)
        self.toggle_images_btn.clicked.connect(self.toggle_images_display)
        self.toggle_images_btn.setStyleSheet("""
            QPushButton {
                background-color: #16A085;
                color: white;
                font-weight: bold;
                padding: 10px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background-color: #138D75;
            }
            QPushButton:checked {
                background-color: #E74C3C;
            }
            QPushButton:checked:hover {
                background-color: #C0392B;
            }
        """)
        self.update_toggle_images_button_text()
        header_layout.addWidget(self.toggle_images_btn)
        
        layout.addLayout(header_layout)
        
        # Main splitter
        main_splitter = QSplitter(Qt.Horizontal)
        
        # Left side: Menu and Order
        left_widget = self.create_left_panel()
        main_splitter.addWidget(left_widget)
        
        # Right side: Order Summary and Checkout (compact ~25-30%)
        right_widget = self.create_right_panel()
        right_widget.setMinimumWidth(320)
        right_widget.setMaximumWidth(480)
        main_splitter.addWidget(right_widget)
        
        # Set splitter proportions – left much wider (70-75%)
        main_splitter.setStretchFactor(0, 7)   # left stretches 7
        main_splitter.setStretchFactor(1, 3)   # right stretches 3
        main_splitter.setSizes([900, 380])
        
        layout.addWidget(main_splitter)
        self.setLayout(layout)
        
    def create_left_panel(self):
        """Create the left panel with menu and order building"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Tab widget for different sections
        self.left_tab_widget = QTabWidget()
        
        # Tab 1: Fast Food Menu
        self.menu_tab = self.create_menu_tab()
        self.left_tab_widget.addTab(self.menu_tab, "🍔 Fast Food Menu")
        
        # Tab 2: Deals & Combos
        self.deals_tab = self.create_deals_tab()
        self.left_tab_widget.addTab(self.deals_tab, "🎯 Deals & Combos")
        
        # Tab 3: Custom Order
        self.custom_tab = self.create_custom_tab()
        self.left_tab_widget.addTab(self.custom_tab, "⚙️ Custom Order")
        
        layout.addWidget(self.left_tab_widget)
        widget.setLayout(layout)
        return widget
        
    def create_right_panel(self):
        """Create the right panel with order summary and checkout"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Order Summary - Ultra Compact
        summary_group = QGroupBox("📋 Order Summary")
        summary_layout = QGridLayout()
        summary_layout.setSpacing(3)  # Minimal spacing for maximum space efficiency
        summary_layout.setContentsMargins(5, 5, 5, 5)  # Minimal margins
        
        # Customer Selection with Search
        summary_layout.addWidget(QLabel("Customer:"), 0, 0)
        
        # Customer search combo box
        self.customer_combo = QComboBox()
        self.customer_combo.setEditable(True)
        self.customer_combo.setInsertPolicy(QComboBox.NoInsert)
        self.customer_combo.addItem("Walk-in Customer", None)
        self.load_customers()
        self.setup_customer_search()
        
        # Flag to prevent recursive signal calls
        self._customer_selection_in_progress = False
        
        # Add Customer button - Compact
        add_customer_btn = QPushButton("➕")
        add_customer_btn.setMaximumWidth(30)
        add_customer_btn.setMaximumHeight(25)
        add_customer_btn.clicked.connect(self.add_customer)
        add_customer_btn.setStyleSheet("""
            QPushButton {
                background-color: #27AE60;
                color: white;
                border: none;
                padding: 2px;
                border-radius: 3px;
                font-weight: bold;
                font-size: 10px;
            }
            QPushButton:hover {
                background-color: #229954;
            }
        """)
        
        # Customer layout
        customer_layout = QHBoxLayout()
        customer_layout.addWidget(self.customer_combo)
        customer_layout.addWidget(add_customer_btn)
        customer_layout.setSpacing(5)
        
        summary_layout.addLayout(customer_layout, 0, 1)
        
        # Order Type Selection
        summary_layout.addWidget(QLabel("Order Type:"), 1, 0)
        self.order_type_combo = QComboBox()
        self.order_type_combo.addItem("🍽️ Dine In", "dine_in")
        self.order_type_combo.addItem("🚚 Delivery", "delivery")
        self.order_type_combo.addItem("Take away", "Take away")
        self.order_type_combo.setCurrentText("🍽️ Dine In")  # Default to dine in
        self.order_type_combo.currentTextChanged.connect(self.on_order_type_changed)
        summary_layout.addWidget(self.order_type_combo, 1, 1)
        
        # Table Selection (for Dine In)
        self.table_label = QLabel("Table:")
        summary_layout.addWidget(self.table_label, 2, 0)
        
        self.table_combo = QComboBox()
        self.table_combo.setEditable(False)
        self.table_combo.addItem("No Table (Walk-in)", None)
        self.load_tables()
        summary_layout.addWidget(self.table_combo, 2, 1)
        
        # Delivery Fee (initially hidden)
        self.delivery_fee_label = QLabel("Delivery Fee:")
        self.delivery_fee_label.setVisible(False)
        summary_layout.addWidget(self.delivery_fee_label, 3, 0)
        
        self.delivery_fee_input = QDoubleSpinBox()
        self.delivery_fee_input.setMaximum(1000.0)
        self.delivery_fee_input.setSuffix(" Rs.")
        self.delivery_fee_input.setValue(0.0)  # Default delivery fee
        self.delivery_fee_input.setVisible(False)
        self.delivery_fee_input.valueChanged.connect(self.update_order_summary)
        summary_layout.addWidget(self.delivery_fee_input, 3, 1)
        
        # Payment Method Selection
        summary_layout.addWidget(QLabel("Payment:"), 4, 0)
        self.payment_method_combo = QComboBox()
        self.payment_method_combo.addItem("💵 Cash", "cash")
        self.payment_method_combo.addItem("💳 Credit", "credit")
        self.payment_method_combo.setCurrentText("💵 Cash")  # Default to cash
        summary_layout.addWidget(self.payment_method_combo, 4, 1)
        
        # Order Items Table
        summary_layout.addWidget(QLabel("Order Items:"), 5, 0, 1, 2)
        
        # Create scrollable area for order table - Ultra Compact
        order_table_scroll = QScrollArea()
        order_table_scroll.setWidgetResizable(True)
        order_table_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        order_table_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        order_table_scroll.setMaximumHeight(150)  # Increased height for more items since table is more concise
        order_table_scroll.setStyleSheet("""
            QScrollArea {
                border: 1px solid #BDC3C7;
                border-radius: 5px;
                background-color: white;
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
        
        self.order_table = QTableWidget()
        self.order_table.setColumnCount(4)
        self.order_table.setHorizontalHeaderLabels([
            "Item", "Qty", "Price", "Actions"
        ])
        
        # Set table properties
        header = self.order_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)  # Item
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Qty
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # Price
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Actions
        
        # Style the table
        self.order_table.setStyleSheet("""
            QTableWidget {
                background-color: white;
                border: none;
                gridline-color: #ECF0F1;
                selection-background-color: #3498DB;
                selection-color: white;
            }
            QTableWidget::item {
                padding: 2px;
                border-bottom: 1px solid #ECF0F1;
            }
            QTableWidget::item:selected {
                background-color: #3498DB;
                color: white;
            }
            QHeaderView::section {
                background-color: #F8F9FA;
                padding: 8px;
                border: none;
                border-bottom: 2px solid #BDC3C7;
                font-weight: bold;
                color: #2C3E50;
            }
        """)
        
        # Make rows more compact
        vertical_header = self.order_table.verticalHeader()
        vertical_header.setDefaultSectionSize(25)  # Compact row height
        vertical_header.setVisible(False)  # Hide row numbers
        
        order_table_scroll.setWidget(self.order_table)
        summary_layout.addWidget(order_table_scroll, 5, 0, 1, 2)
        
        # Enhanced Financial Summary - Better Sizes
        financial_frame = QFrame()
        financial_frame.setStyleSheet("""
            QFrame {
                background-color: #F8F9FA;
                border: 1px solid #E1E8ED;
                border-radius: 5px;
                padding: 8px;
            }
        """)
        financial_layout = QGridLayout(financial_frame)
        financial_layout.setSpacing(4)
        financial_layout.setContentsMargins(6, 6, 6, 6)
        
        # Row 1: Subtotal and Tax in one line
        financial_layout.addWidget(QLabel("Subtotal:", styleSheet="font-size: 12px; font-weight: bold;"), 0, 0)
        self.subtotal_label = QLabel("Rs. 0.00")
        self.subtotal_label.setStyleSheet("font-weight: bold; font-size: 12px; color: #2C3E50;")
        financial_layout.addWidget(self.subtotal_label, 0, 1)
        
        financial_layout.addWidget(QLabel("Tax:", styleSheet="font-size: 12px; font-weight: bold;"), 0, 2)
        self.tax_label = QLabel("Rs. 0.00")
        self.tax_label.setStyleSheet("font-weight: bold; font-size: 12px; color: #2C3E50;")
        financial_layout.addWidget(self.tax_label, 0, 3)
        
        # Row 2: Discount Controls - Enhanced Sizes
        discount_frame = QFrame()
        discount_frame.setStyleSheet("background-color: white; border: 1px solid #E1E8ED; border-radius: 4px; padding: 4px;")
        discount_layout = QHBoxLayout(discount_frame)
        discount_layout.setSpacing(6)
        discount_layout.setContentsMargins(4, 4, 4, 4)
        
        discount_layout.addWidget(QLabel("Discount:", styleSheet="font-size: 11px; font-weight: bold;"))
        self.discount_percentage_input = QDoubleSpinBox()
        self.discount_percentage_input.setMaximum(100.0)
        self.discount_percentage_input.setSuffix("%")
        self.discount_percentage_input.setValue(0.0)
        self.discount_percentage_input.setMaximumWidth(70)
        self.discount_percentage_input.setMaximumHeight(25)
        self.discount_percentage_input.setStyleSheet("font-size: 11px; padding: 2px;")
        self.discount_percentage_input.valueChanged.connect(self.update_order_summary)
        discount_layout.addWidget(self.discount_percentage_input)
        
        self.fixed_discount_input = QDoubleSpinBox()
        self.fixed_discount_input.setMaximum(99999.99)
        self.fixed_discount_input.setPrefix("Rs.")
        self.fixed_discount_input.setValue(0.0)
        self.fixed_discount_input.setDecimals(2)
        self.fixed_discount_input.setMaximumWidth(80)
        self.fixed_discount_input.setMaximumHeight(25)
        self.fixed_discount_input.setStyleSheet("font-size: 11px; padding: 2px;")
        self.fixed_discount_input.valueChanged.connect(self.update_order_summary)
        discount_layout.addWidget(self.fixed_discount_input)
        
        apply_discount_btn = QPushButton("Apply")
        apply_discount_btn.clicked.connect(self.apply_percentage_discount)
        apply_discount_btn.setStyleSheet("background-color: #9B59B6; color: white; font-weight: bold; padding: 4px 8px; border-radius: 3px; font-size: 10px;")
        apply_discount_btn.setMaximumWidth(50)
        apply_discount_btn.setMaximumHeight(25)
        discount_layout.addWidget(apply_discount_btn)
        
        financial_layout.addWidget(discount_frame, 1, 0, 1, 4)
        
        # Row 3: Additional Charges - Enhanced Sizes
        charges_frame = QFrame()
        charges_frame.setStyleSheet("background-color: white; border: 1px solid #E1E8ED; border-radius: 4px; padding: 4px;")
        charges_layout = QHBoxLayout(charges_frame)
        charges_layout.setSpacing(6)
        charges_layout.setContentsMargins(4, 4, 4, 4)
        
        charges_layout.addWidget(QLabel("Extra Charges:", styleSheet="font-size: 11px; font-weight: bold;"))
        self.additional_charges_input = QDoubleSpinBox()
        self.additional_charges_input.setMaximum(99999.99)
        self.additional_charges_input.setPrefix("Rs.")
        self.additional_charges_input.setValue(0.0)
        self.additional_charges_input.setDecimals(2)
        self.additional_charges_input.setMaximumWidth(80)
        self.additional_charges_input.setMaximumHeight(25)
        self.additional_charges_input.setStyleSheet("font-size: 11px; padding: 2px;")
        self.additional_charges_input.valueChanged.connect(self.update_order_summary)
        charges_layout.addWidget(self.additional_charges_input)
        
        apply_charges_btn = QPushButton("Apply")
        apply_charges_btn.clicked.connect(self.apply_additional_charges)
        apply_charges_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 4px 8px; border-radius: 3px; font-size: 10px;")
        apply_charges_btn.setMaximumWidth(50)
        apply_charges_btn.setMaximumHeight(25)
        charges_layout.addWidget(apply_charges_btn)
        
        financial_layout.addWidget(charges_frame, 2, 0, 1, 4)
        
        # Row 4: Totals - Enhanced Sizes
        discount_total_label = QLabel("Discount Total:", styleSheet="font-size: 11px; font-weight: bold;")
        discount_total_label.hide()  # Hide discount total label
        financial_layout.addWidget(discount_total_label, 3, 0)
        self.discount_label = QLabel("Rs. 0.00")
        self.discount_label.setStyleSheet("font-weight: bold; color: #27AE60; font-size: 11px;")
        self.discount_label.hide()  # Hide discount amount label
        financial_layout.addWidget(self.discount_label, 3, 1)
        
        deal_price_title_label = QLabel("Deal Price:", styleSheet="font-size: 11px; font-weight: bold;")
        deal_price_title_label.hide()  # Hide deal price title label
        financial_layout.addWidget(deal_price_title_label, 3, 2)
        self.deal_price_label = QLabel("Rs. 0.00")
        self.deal_price_label.setStyleSheet("font-weight: bold; color: #3498DB; font-size: 11px;")
        self.deal_price_label.hide()  # Hide deal price amount label
        financial_layout.addWidget(self.deal_price_label, 3, 3)
        
        # Row 5: Final Total - Prominent
        financial_layout.addWidget(QLabel("TOTAL:", styleSheet="font-weight: bold; font-size: 14px; color: #E74C3C;"), 4, 0)
        self.total_label = QLabel("Rs. 0.00")
        self.total_label.setStyleSheet("font-weight: bold; font-size: 16px; color: #E74C3C;")
        financial_layout.addWidget(self.total_label, 4, 1, 1, 3)
        
        summary_layout.addWidget(financial_frame, 6, 0, 1, 2)
        
        summary_group.setLayout(summary_layout)
        layout.addWidget(summary_group)
        
        # Enhanced Footer - Better Sizes
        footer_frame = QFrame()
        footer_frame.setStyleSheet("""
            QFrame {
                background-color: #F8F9FA;
                border: 1px solid #E1E8ED;
                border-radius: 5px;
                padding: 6px;
            }
        """)
        footer_layout = QHBoxLayout(footer_frame)
        footer_layout.setSpacing(8)
        footer_layout.setContentsMargins(6, 4, 6, 4)
        
        # Enhanced printer info
        printer_label = QLabel("🍳 Auto-print (75mm)", styleSheet="font-size: 11px; color: #7F8C8D; font-weight: bold;")
        footer_layout.addWidget(printer_label)
        
        footer_layout.addStretch()
        
        # Enhanced checkboxes
        self.kitchen_receipt_checkbox = QCheckBox("🍳 Kitchen Receipt")
        self.kitchen_receipt_checkbox.setChecked(True)
        self.kitchen_receipt_checkbox.setStyleSheet("font-size: 11px; font-weight: bold; color: #2C3E50;")
        footer_layout.addWidget(self.kitchen_receipt_checkbox)
        
        self.payment_receipt_checkbox = QCheckBox("💳 Payment Receipt")
        self.payment_receipt_checkbox.setChecked(True)
        self.payment_receipt_checkbox.setStyleSheet("font-size: 11px; font-weight: bold; color: #2C3E50;")
        footer_layout.addWidget(self.payment_receipt_checkbox)
        
        self.tax_checkbox = QCheckBox("💰 Apply Tax (15%)")
        self.tax_checkbox.setChecked(False)
        self.tax_checkbox.setStyleSheet("font-size: 11px; font-weight: bold; color: #2C3E50;")
        self.tax_checkbox.toggled.connect(self.update_order_summary)
        footer_layout.addWidget(self.tax_checkbox)
        
        # Enhanced buttons
        clear_btn = QPushButton("🗑️ Clear Order")
        clear_btn.clicked.connect(self.clear_order)
        clear_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 6px 12px; border-radius: 4px; font-size: 11px;")
        clear_btn.setMaximumHeight(28)
        footer_layout.addWidget(clear_btn)
        
        checkout_btn = QPushButton("💳 Process Order")
        checkout_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 8px 16px; border-radius: 4px; font-size: 12px;")
        checkout_btn.clicked.connect(self.process_order)
        checkout_btn.setMaximumHeight(32)
        footer_layout.addWidget(checkout_btn)
        
        layout.addWidget(footer_frame)
        
        widget.setLayout(layout)
        return widget
        
    def create_menu_tab(self):
        """Create the fast food menu tab with professional scrollable menu"""
        widget = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)
        
        # Professional Header Section
        header_frame = QFrame()
        header_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #3498DB, stop:1 #2980B9);
                border-radius: 8px;
                padding: 10px;
            }
        """)
        header_layout = QHBoxLayout(header_frame)
        
        # Title with icon
        title_label = QLabel("🍔 Fast Food Menu")
        title_label.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 18px;
                font-weight: bold;
                padding: 5px;
            }
        """)
        header_layout.addWidget(title_label)
        
        header_layout.addStretch()
        
        # Quick stats
        stats_label = QLabel("Fresh • Fast • Delicious")
        stats_label.setStyleSheet("""
            QLabel {
                color: rgba(255, 255, 255, 0.8);
                font-size: 12px;
                font-style: italic;
            }
        """)
        header_layout.addWidget(stats_label)
        
        layout.addWidget(header_frame)
        
        # Enhanced Search and Filter Section
        filter_frame = QFrame()
        filter_frame.setStyleSheet("""
            QFrame {
                background-color: white;
                border: 1px solid #E1E8ED;
                border-radius: 8px;
                padding: 10px;
            }
        """)
        filter_layout = QHBoxLayout(filter_frame)
        filter_layout.setSpacing(15)
        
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
        self.menu_search.setPlaceholderText("Search menu items... (min 2 characters)")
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
        self.menu_grid.setSpacing(12)  # Reduced spacing for more space efficiency
        self.menu_grid.setContentsMargins(12, 12, 12, 12)  # Reduced margins for more space
        
        # Set grid properties for 4 columns instead of 3
        self.menu_grid.setColumnStretch(0, 1)
        self.menu_grid.setColumnStretch(1, 1)
        self.menu_grid.setColumnStretch(2, 1)
        self.menu_grid.setColumnStretch(3, 1)
        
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
        """Load customers into combo box with phone numbers"""
        try:
            customers = self.session.query(Customer).all()
            for customer in customers:
                # Display format: "Name - Phone" or just "Name" if no phone
                if customer.phone:
                    display_text = f"{customer.name} - {customer.phone}"
                else:
                    display_text = customer.name
                self.customer_combo.addItem(display_text, customer.id)
        except Exception as e:
            logger.error(f"Error loading customers: {e}")
            
    def setup_customer_search(self):
        """Setup customer search with autocomplete functionality"""
        try:
            # Get all customers for search suggestions
            customers = self.session.query(Customer).all()
            
            # Create search suggestions list
            search_suggestions = []
            for customer in customers:
                # Add multiple search variations for each customer
                search_suggestions.append(customer.name)  # Name only
                if customer.phone:
                    search_suggestions.append(customer.phone)  # Phone only
                    search_suggestions.append(f"{customer.name} - {customer.phone}")  # Name - Phone
                if customer.contact_person:
                    search_suggestions.append(customer.contact_person)  # Contact person
                    search_suggestions.append(f"{customer.name} ({customer.contact_person})")  # Name (Contact)
            
            # Create completer with suggestions
            completer = QCompleter(search_suggestions)
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            completer.setFilterMode(Qt.MatchContains)  # Match any part of the text
            completer.setCompletionMode(QCompleter.PopupCompletion)
            
            # Set completer on the combo box
            self.customer_combo.setCompleter(completer)
            
            # Connect signals for search functionality - REMOVED textChanged to prevent crashes
            self.customer_combo.currentTextChanged.connect(self.on_customer_selected)
            
        except Exception as e:
            logger.error(f"Error setting up customer search: {e}")
            
    def filter_customers(self, search_text):
        """Filter customers based on search text - SIMPLIFIED to prevent crashes"""
        try:
            # This method is now simplified to prevent crashes
            # The QCompleter handles the filtering automatically
            pass
        except Exception as e:
            logger.error(f"Error filtering customers: {e}")
            
    def on_customer_selected(self, text):
        """Handle customer selection"""
        try:
            # Prevent recursive calls
            if self._customer_selection_in_progress:
                return
                
            self._customer_selection_in_progress = True
            
            # Handle Walk-in Customer
            if text == "Walk-in Customer":
                logger.info("Selected: Walk-in Customer")
                self._customer_selection_in_progress = False
                return
                
            # Find the customer by display text or name
            customers = self.session.query(Customer).all()
            selected_customer = None
            
            for customer in customers:
                # Check exact display text match
                if customer.phone:
                    display_text = f"{customer.name} - {customer.phone}"
                else:
                    display_text = customer.name
                    
                if display_text == text:
                    selected_customer = customer
                    break
                    
                # Also check if just the name matches (for completer suggestions)
                if customer.name == text:
                    selected_customer = customer
                    break
                    
                # Check phone number match
                if customer.phone and customer.phone == text:
                    selected_customer = customer
                    break
            
            if selected_customer:
                logger.info(f"Selected customer: {selected_customer.name} (ID: {selected_customer.id})")
                # Update the combo box to show the full display text
                if selected_customer.phone:
                    full_display = f"{selected_customer.name} - {selected_customer.phone}"
                else:
                    full_display = selected_customer.name
                    
                # Update the text without triggering the signal again
                self.customer_combo.setCurrentText(full_display)
                
            self._customer_selection_in_progress = False
                
        except Exception as e:
            logger.error(f"Error handling customer selection: {e}")
            self._customer_selection_in_progress = False
            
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
            max_cols = 4  # Increased from 3 to 4 columns
            
            for fast_food in fast_foods:
                fast_food_card = self.create_fast_food_card(fast_food)
                
                # Set size policies to ensure consistent card sizes
                fast_food_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
                fast_food_card.setMinimumSize(170, 260)  # More compact for better space usage
                fast_food_card.setMaximumSize(200, 320)  # Optimized for 4 columns
                
                self.menu_grid.addWidget(fast_food_card, row, col)
                
                col += 1
                if col >= max_cols:
                    col = 0
                    row += 1
            
            # Set grid properties for 4 columns
            self.menu_grid.setColumnStretch(0, 1)
            self.menu_grid.setColumnStretch(1, 1)
            self.menu_grid.setColumnStretch(2, 1)
            self.menu_grid.setColumnStretch(3, 1)
                    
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
            
            # Add products to grid
            row = 0
            col = 0
            max_cols = 4
            
            for product_data in products_data:
                try:
                    fast_food_card = self.create_fast_food_card_optimized(product_data)
                    
                    # Check if card was created successfully
                    if fast_food_card is not None:
                        # Set size policies to ensure consistent card sizes
                        fast_food_card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
                        fast_food_card.setMinimumSize(170, 260)
                        fast_food_card.setMaximumSize(200, 320)
                        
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
            
            # Set grid properties for 4 columns
            self.menu_grid.setColumnStretch(0, 1)
            self.menu_grid.setColumnStretch(1, 1)
            self.menu_grid.setColumnStretch(2, 1)
            self.menu_grid.setColumnStretch(3, 1)
            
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

    def _on_search_clicked(self):
        """Handler for explicit search actions (search button click or Enter key).
        Performs the search immediately instead of relying on debounced live-search.
        Requires minimum 2 characters or resets if empty.
        """
        try:
            # Stop any running debounce timer to avoid duplicate calls
            if hasattr(self, 'search_timer'):
                self.search_timer.stop()

            search_text = self.menu_search.text().strip()
            selected_category = self.category_filter.currentData()
            
            # If search is empty, reset to show all items
            if not search_text:
                self.current_search_text = ""
                self.current_page = 1
                self.load_fast_food_menu_async("", selected_category, page=1)
                return
            
            # Only perform search if at least 2 characters
            if len(search_text) >= 2:
                # Reset to page 1 when searching
                self.current_page = 1
                self.current_search_text = search_text
            # Load items asynchronously using existing helper
                self.load_fast_food_menu_async(search_text, selected_category, page=1)
            else:
                # If less than 2 characters, show message or reset
                # Reset to show all items if less than 2 characters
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
                'total_price': unit_price * 1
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
            'size': size,
            'quantity': quantity,
            'special_instructions': instructions,
            'unit_price': unit_price,
            'total_price': unit_price * quantity
        }
        
        self.add_item_to_order(order_data)
        
    def add_item_to_order(self, order_data):
        """Add an item to the current order"""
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
            
            # Reset customer selection to "Walk-in Customer" and payment method to "Cash"
            self.customer_combo.setCurrentIndex(0)  # Walk-in Customer
            self.payment_method_combo.setCurrentText("💵 Cash")  # Reset to cash
            self.order_type_combo.setCurrentText("🍽️ Dine In")  # Reset to dine in
            
            self.update_order_table()
            self.update_order_summary()
            QMessageBox.information(self, "Success", "Order cleared successfully!")

    def _calculate_cost_for_items(self, items) -> float:
        """Calculate ingredient cost (COGS) for a list of staged order items.
        Supports both normal items and deals.
        """
        try:
            ingredient_cache = {}
            total_cost = 0.0
            for item_data in items or []:
                qty = float(item_data.get("quantity") or 0)
                if qty <= 0:
                    continue

                # Deal item
                if item_data.get("is_deal", False):
                    deal_id = item_data.get("deal_id")
                    if not deal_id:
                        continue
                    deal_items = self.session.query(FastFoodDealItem).filter_by(deal_id=int(deal_id)).all()
                    deal_base_cost = 0.0

                    for di in deal_items:
                        # Menu item component
                        if di.fast_food_menu_item_id:
                            size_id = None
                            try:
                                if di.size:
                                    size = (
                                        self.session.query(FastFoodSize)
                                        .filter(
                                            FastFoodSize.fast_food_menu_item_id == di.fast_food_menu_item_id,
                                            FastFoodSize.size_name.ilike(di.size.strip())
                                        )
                                        .first()
                                    )
                                    if size:
                                        size_id = size.id
                            except Exception:
                                size_id = None

                            q = self.session.query(FastFoodIngredient).filter(
                                FastFoodIngredient.fast_food_menu_item_id == di.fast_food_menu_item_id
                            )
                            if size_id:
                                mappings = q.filter(
                                    (FastFoodIngredient.fast_food_size_id == size_id) |
                                    (FastFoodIngredient.fast_food_size_id == None)
                                ).all()
                            else:
                                mappings = q.filter(FastFoodIngredient.fast_food_size_id == None).all()

                            # Cost = sum(mapping.quantity * ingredient.purchase_price_per_unit)
                            one_item_cost = 0.0
                            for m in mappings:
                                ing_id = int(m.ingredient_id)
                                if ing_id not in ingredient_cache:
                                    ingredient_cache[ing_id] = self.session.query(Ingredient).filter_by(id=ing_id).first()
                                ing = ingredient_cache.get(ing_id)
                                price = float(getattr(ing, "purchase_price_per_unit", 0.0) or 0.0) if ing else 0.0
                                one_item_cost += float(getattr(m, "quantity", 0.0) or 0.0) * price
                            deal_base_cost += one_item_cost * float(di.quantity or 1)

                        # Raw ingredient component
                        elif di.ingredient_id:
                            ing = self.session.query(Ingredient).filter_by(id=di.ingredient_id).first()
                            price = float(getattr(ing, "purchase_price_per_unit", 0.0) or 0.0) if ing else 0.0
                            deal_base_cost += price * float(di.quantity or 1)

                    total_cost += deal_base_cost * qty
                    continue

                # Normal menu item
                menu_item_id = item_data.get("menu_item_id")
                if not menu_item_id:
                    continue

                size_id = None
                try:
                    size_name = (item_data.get("size") or "").strip()
                    if size_name:
                        size = (
                            self.session.query(FastFoodSize)
                            .filter(
                                FastFoodSize.fast_food_menu_item_id == int(menu_item_id),
                                FastFoodSize.size_name.ilike(size_name)
                            )
                            .first()
                        )
                        if size:
                            size_id = size.id
                except Exception:
                    size_id = None

                q = self.session.query(FastFoodIngredient).filter(
                    FastFoodIngredient.fast_food_menu_item_id == int(menu_item_id)
                )
                if size_id:
                    mappings = q.filter(
                        (FastFoodIngredient.fast_food_size_id == size_id) |
                        (FastFoodIngredient.fast_food_size_id == None)
                    ).all()
                else:
                    mappings = q.filter(FastFoodIngredient.fast_food_size_id == None).all()

                base_cost = 0.0
                for m in mappings:
                    ing_id = int(m.ingredient_id)
                    if ing_id not in ingredient_cache:
                        ingredient_cache[ing_id] = self.session.query(Ingredient).filter_by(id=ing_id).first()
                    ing = ingredient_cache.get(ing_id)
                    price = float(getattr(ing, "purchase_price_per_unit", 0.0) or 0.0) if ing else 0.0
                    base_cost += float(getattr(m, "quantity", 0.0) or 0.0) * price
                total_cost += base_cost * qty

            return float(total_cost or 0.0)
        except Exception as e:
            logger.error(f"Failed to calculate COGS: {e}")
            return 0.0

    def _get_recipe_mappings_for_item(self, menu_item_id: int, size_name: str | None):
        """Return FastFoodIngredient mappings for a menu item, preferring per-size mappings if present."""
        size_id = None
        try:
            if size_name:
                s = (
                    self.session.query(FastFoodSize)
                    .filter(
                        FastFoodSize.fast_food_menu_item_id == int(menu_item_id),
                        FastFoodSize.size_name.ilike(size_name.strip())
                    )
                    .first()
                )
                if s:
                    size_id = s.id
        except Exception:
            size_id = None

        q = self.session.query(FastFoodIngredient).filter(
            FastFoodIngredient.fast_food_menu_item_id == int(menu_item_id)
        )

        if size_id:
            size_specific = q.filter(FastFoodIngredient.fast_food_size_id == size_id).all()
            if size_specific:
                return size_specific

        return q.filter(FastFoodIngredient.fast_food_size_id == None).all()

    def _calculate_ingredient_usage_for_order(self, order) -> dict[int, float]:
        """Compute ingredient usage for an order: {ingredient_id: qty_used}."""
        usage: dict[int, float] = {}
        if not order or not getattr(order, "order_items", None):
            return usage

        for oi in order.order_items:
            oi_qty = float(getattr(oi, "quantity", 0) or 0)
            if oi_qty <= 0:
                continue

            # Deal order item
            if not oi.fast_food_menu_item_id:
                deal_id = None
                try:
                    if oi.custom_instructions and "DEAL_ID:" in oi.custom_instructions:
                        import re
                        m = re.search(r"DEAL_ID:(\d+)", oi.custom_instructions)
                        if m:
                            deal_id = int(m.group(1))
                except Exception:
                    deal_id = None

                if not deal_id:
                    continue

                deal_items = self.session.query(FastFoodDealItem).filter_by(deal_id=deal_id).all()
                for di in deal_items:
                    di_qty = float(getattr(di, "quantity", 1) or 1)
                    # Menu item component
                    if di.fast_food_menu_item_id:
                        mappings = self._get_recipe_mappings_for_item(di.fast_food_menu_item_id, getattr(di, "size", None))
                        for m in mappings:
                            ing_id = int(m.ingredient_id)
                            per_item_qty = float(getattr(m, "quantity", 0.0) or 0.0)
                            usage[ing_id] = usage.get(ing_id, 0.0) + (per_item_qty * di_qty * oi_qty)
                    # Raw ingredient component
                    elif di.ingredient_id:
                        ing_id = int(di.ingredient_id)
                        usage[ing_id] = usage.get(ing_id, 0.0) + (di_qty * oi_qty)

                continue

            # Normal order item
            mappings = self._get_recipe_mappings_for_item(oi.fast_food_menu_item_id, getattr(oi, "size", None))
            for m in mappings:
                ing_id = int(m.ingredient_id)
                per_item_qty = float(getattr(m, "quantity", 0.0) or 0.0)
                usage[ing_id] = usage.get(ing_id, 0.0) + (per_item_qty * oi_qty)

        return usage

    def _apply_stock_change_for_order(self, order, direction: int):
        """Apply ingredient stock changes for an order.
        direction = -1 to deduct stock, +1 to restore stock.
        Uses FastFoodOrder.stock_deducted to prevent double-deduction.
        """
        if not order:
            return

        if direction not in (-1, 1):
            raise ValueError("direction must be -1 or +1")

        # Deduct only once
        if direction == -1 and getattr(order, "stock_deducted", False):
            return
        if direction == 1 and not getattr(order, "stock_deducted", False):
            return

        usage = self._calculate_ingredient_usage_for_order(order)
        if not usage:
            # still mark as deducted to avoid repeated work (optional)
            if direction == -1:
                order.stock_deducted = True
            if direction == 1:
                order.stock_deducted = False
            return

        for ing_id, qty_used in usage.items():
            ing = self.session.query(Ingredient).filter_by(id=ing_id).first()
            if not ing:
                continue
            current = float(getattr(ing, "current_stock", 0.0) or 0.0)
            new_val = current + (direction * qty_used)
            # Prevent negative stock display; allow tiny negatives due to float
            if new_val < 0 and new_val > -0.0001:
                new_val = 0.0
            ing.current_stock = new_val

        # Update flag
        if direction == -1:
            order.stock_deducted = True
        else:
            order.stock_deducted = False
            
    def process_order(self):
        """Process the order and print kitchen receipt"""
        if not self.current_order_items:
            QMessageBox.warning(self, "Warning", "Please add items to the order first!")
            return
            
        try:
            # Create order in database
            customer_id = self.customer_combo.currentData()
            
            # Generate order number
            order_number = f"FF{datetime.now().strftime('%Y%m%d%H%M%S')}"
            
            subtotal = sum(item['total_price'] for item in self.current_order_items)
            tax_amount = subtotal * 0.15 if self.tax_checkbox.isChecked() else 0.0
            
            # Get percentage discount (applied to subtotal which already includes deal discounts)
            discount_percentage = self.discount_percentage_input.value()
            percentage_discount_amount = (subtotal * discount_percentage) / 100
            
            # Get fixed discount amount
            fixed_discount_amount = self.fixed_discount_input.value()
            
            # Apply the greater of percentage discount or fixed discount (deal discount already applied to subtotal)
            discount_amount = max(percentage_discount_amount, fixed_discount_amount)
            
            # Get selected order type and delivery fee
            order_type = self.order_type_combo.currentData()
            delivery_fee = 0.0
            if order_type == "delivery":
                delivery_fee = self.delivery_fee_input.value()
            
            # Get selected payment method
            payment_method = self.payment_method_combo.currentData()
            
            # Validate credit sales require a customer
            if payment_method == 'credit' and not customer_id:
                QMessageBox.warning(self, "Customer Required", "Credit sales require a customer to be selected. Please select a customer or choose cash payment.")
                return
            
            # Get additional charges
            additional_charges = self.additional_charges_input.value()
            
            # Calculate total including delivery fee and additional charges
            total_amount = subtotal + tax_amount - discount_amount + delivery_fee + additional_charges
            
            # Get selected table (for dine-in)
            table_id = None
            if order_type == "dine_in":
                table_id = self.table_combo.currentData()
            
            order = FastFoodOrder(
                order_number=order_number,
                customer_id=customer_id,
                order_status='pending',
                order_type=order_type,
                table_id=table_id,
                waiter_name='POS Counter',
                subtotal=subtotal,
                tax_amount=tax_amount,
                discount_percentage=discount_percentage,
                discount_amount=discount_amount,
                additional_charges=additional_charges,
                delivery_fee=delivery_fee,
                cost_amount=0.0,
                total_amount=total_amount,
                total_cost=0.0,
                profit_amount=0.0,
                inventory_applied=False,
                payment_method=payment_method,
                payment_status='pending',
                stock_deducted=False,
                created_at=datetime.now()
            )
            
            self.session.add(order)
            self.session.flush()  # Get the order ID
            
            # Create order items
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
            
            # Update table status to occupied if table was selected
            if table_id:
                table = self.session.query(RestaurantTable).filter_by(id=table_id).first()
                if table:
                    table.status = 'occupied'
                    table.current_order_id = order.id
                    table.occupied_since = datetime.now()

            # Store cost (COGS) in DB for reporting
            order.cost_amount = self._calculate_cost_for_items(self.current_order_items)
            
            self.session.commit()
            
            # Refresh the table combo to show updated statuses
            self.load_tables()
            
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
            
            # Reset customer selection to "Walk-in Customer" and payment method to "Cash"
            self.customer_combo.setCurrentIndex(0)  # Walk-in Customer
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
            
        except Exception as e:
            logger.error(f"Error creating order: {e}")
            QMessageBox.critical(self, "Error", f"Failed to create order: {e}")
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
            
            sale = Sale(
                customer_id=fast_food_order.customer_id,
                total_amount=fast_food_order.total_amount,
                discount=fast_food_order.discount_amount,
                delivery_fee=fast_food_order.delivery_fee,  # Store delivery fee in sales
                tax_amount=fast_food_order.tax_amount,
                cost_amount=float(getattr(fast_food_order, "cost_amount", 0.0) or 0.0),
                fast_food_order_number=getattr(fast_food_order, "order_number", None),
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
            # Create a new session for sales integration
            sales_session = SessionLocal()
            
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
            
            sale = Sale(
                customer_id=fast_food_order.customer_id,
                total_amount=fast_food_order.total_amount,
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
        tax = subtotal * 0.15 if self.tax_checkbox.isChecked() else 0.0
        
        # Get percentage discount
        discount_percentage = self.discount_percentage_input.value()
        percentage_discount_amount = (subtotal * discount_percentage) / 100
        
        # Get fixed discount amount
        fixed_discount = self.fixed_discount_input.value()
        
        # Calculate deal price and discount (deals are already discounted in subtotal)
        deal_discount = 0.0
        
        # Apply the greater of percentage discount or fixed discount (deal discount already applied to subtotal)
        discount = max(percentage_discount_amount, fixed_discount)
        
        # Get additional charges
        additional_charges = self.additional_charges_input.value()
        
        total = subtotal + tax - discount + additional_charges
        return total
        
    def update_order_summary(self):
        """Update the order summary calculations"""
        subtotal = sum(item['total_price'] for item in self.current_order_items)
        tax = subtotal * 0.15 if self.tax_checkbox.isChecked() else 0.0
        
        # Get percentage discount
        discount_percentage = self.discount_percentage_input.value()
        
        # Calculate percentage discount amount
        percentage_discount_amount = (subtotal * discount_percentage) / 100
        
        # Get fixed discount amount
        fixed_discount_amount = self.fixed_discount_input.value()
        
        # Calculate deal discount for display (deals already discounted in subtotal)
        deal_discount = 0.0
        deal_price = 0.0  # Not calculating deal price anymore
        
        # Apply the greater of percentage discount or fixed discount (deal discount already applied)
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
        """Handle order type change (dine-in vs delivery)"""
        order_type = self.order_type_combo.currentData()
        
        if order_type == "delivery":
            # Show delivery fee fields
            self.delivery_fee_label.setVisible(True)
            self.delivery_fee_input.setVisible(True)
            # Hide table selector for delivery
            self.table_label.setVisible(False)
            self.table_combo.setVisible(False)
        elif order_type == "dine_in":
            # Hide delivery fee fields
            self.delivery_fee_label.setVisible(False)
            self.delivery_fee_input.setVisible(False)
            # Show table selector for dine-in
            self.table_label.setVisible(True)
            self.table_combo.setVisible(True)
            self.load_tables()  # Refresh tables
        else:
            # Takeaway: hide both
            self.delivery_fee_label.setVisible(False)
            self.delivery_fee_input.setVisible(False)
            self.table_label.setVisible(False)
            self.table_combo.setVisible(False)
        
        # Update order summary to include/exclude delivery fee
        self.update_order_summary()

    def load_tables(self):
        """Load restaurant tables into the table combo box"""
        try:
            current_data = self.table_combo.currentData()
            self.table_combo.clear()
            self.table_combo.addItem("No Table (Walk-in)", None)
            
            tables = self.session.query(RestaurantTable).filter_by(
                is_active=True
            ).order_by(RestaurantTable.table_number).all()
            
            for table in tables:
                status_icon = "🟢" if table.status == "available" else "🔴" if table.status == "occupied" else "🟡" if table.status == "reserved" else "🔵"
                display_text = f"{status_icon} {table.table_number} - {table.table_name or 'Table'} ({table.capacity} seats)"
                
                if table.status == "available" or table.status == "reserved":
                    self.table_combo.addItem(display_text, table.id)
                else:
                    # Show occupied/cleaning tables but disabled style
                    idx = self.table_combo.count()
                    self.table_combo.addItem(f"{display_text} [{table.status.upper()}]", table.id)
                    # We can't truly disable items in QComboBox easily, so just mark them
            
            # Restore previous selection
            if current_data:
                for i in range(self.table_combo.count()):
                    if self.table_combo.itemData(i) == current_data:
                        self.table_combo.setCurrentIndex(i)
                        break
                        
        except Exception as e:
            logger.error(f"Error loading tables: {e}")
    
    def show_table_management(self):
        """Open table management dialog"""
        dialog = TableManagementDialog(self.session, self)
        dialog.exec_()
        # Refresh tables after management
        self.load_tables()
    
    def check_waiter_orders(self):
        """Check for new orders from waiter tablets"""
        try:
            # Expire cached objects to pick up external changes from waiter app
            self.session.expire_all()
            
            today = datetime.now().date()
            tomorrow = today + timedelta(days=1)
            
            # Count today's pending waiter orders (orders with waiter_name != 'POS Counter')
            waiter_orders_count = self.session.query(FastFoodOrder).filter(
                FastFoodOrder.created_at >= today,
                FastFoodOrder.created_at < tomorrow,
                FastFoodOrder.waiter_name != 'POS Counter',
                FastFoodOrder.waiter_name != None,
                FastFoodOrder.order_status.in_(['pending', 'preparing'])
            ).count()
            
            if waiter_orders_count > 0:
                self.waiter_notification_btn.setVisible(True)
                self.waiter_notification_btn.setText(f"🔔 Waiter Orders ({waiter_orders_count})")
                
                # Flash notification if new orders arrived
                if waiter_orders_count > self.last_waiter_order_count:
                    self.waiter_notification_btn.setStyleSheet("""
                        QPushButton {
                            background-color: #E74C3C;
                            color: white;
                            font-weight: bold;
                            padding: 10px;
                            border-radius: 6px;
                            animation: pulse 1s infinite;
                        }
                        QPushButton:hover {
                            background-color: #C0392B;
                        }
                    """)
                    # Show popup notification for new waiter orders
                    new_count = waiter_orders_count - self.last_waiter_order_count
                    self.show_new_order_toast(new_count)
            else:
                self.waiter_notification_btn.setVisible(False)
                self.waiter_notification_btn.setStyleSheet("""
                    QPushButton {
                        background-color: #2C3E50;
                        color: white;
                        font-weight: bold;
                        padding: 10px;
                        border-radius: 6px;
                    }
                """)
            
            self.last_waiter_order_count = waiter_orders_count
            
            # Also refresh table statuses in case waiter app changed them
            if hasattr(self, 'table_combo') and self.table_combo.isVisible():
                self.load_tables()
            
        except Exception as e:
            logger.error(f"Error checking waiter orders: {e}")
    
    def show_new_order_toast(self, count):
        """Show a brief toast notification for new waiter orders"""
        try:
            from PyQt5.QtWidgets import QToolTip
            from PyQt5.QtCore import QPoint
            msg = f"🔔 {count} new order{'s' if count > 1 else ''} from Waiter App!"
            # Position tooltip near the notification button
            pos = self.waiter_notification_btn.mapToGlobal(QPoint(0, self.waiter_notification_btn.height()))
            QToolTip.showText(pos, msg, self.waiter_notification_btn, self.waiter_notification_btn.rect(), 5000)
        except Exception as e:
            logger.error(f"Error showing toast: {e}")
    
    def show_waiter_orders(self):
        """Open order history filtered to waiter orders"""
        # Reset button style
        self.waiter_notification_btn.setStyleSheet("""
            QPushButton {
                background-color: #2C3E50;
                color: white;
                font-weight: bold;
                padding: 10px;
                border-radius: 6px;
            }
        """)
        dialog = OrderHistoryDialog(self.session, self)
        # Pre-filter to show only waiter orders
        dialog.source_filter.setCurrentText("Waiter App")
        dialog.exec_()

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
            history_widget = OrderHistoryDialog(self.session, self.main_window)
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

            # Set up the printer
            printer = QPrinter(QPrinter.HighResolution)
            printer_info = QPrinterInfo()

            # Get the system's default printer
            default_printer_name = printer_info.defaultPrinterName()

            # If no default printer is found, prompt the user to select one
            if not default_printer_name:
                available_printers = [p.printerName() for p in printer_info.availablePrinters()]
                if not available_printers:
                    QMessageBox.critical(self, "Printer Error", "No printers available.")
                    return

                selected_printer, ok = QInputDialog.getItem(
                    self, "Select Printer", "Choose a printer:", available_printers, 0, False
                )
                if not ok:
                    return
                printer.setPrinterName(selected_printer)
            else:
                printer.setPrinterName(default_printer_name)

            # Use 80mm thermal printer size for receipts
            # Set custom size for 80mm thermal printer (80mm = 3.15 inches = 226.8 points)
            width_pt = 80 * 72 / 25.4  # Convert mm to points
            height_pt = 300 * 72 / 25.4  # 300mm height for adequate content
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
                        
                        <p style="text-align:left;">11 Wala Morr Mohsin Wall, Mian Channu</p>
                        <p><strong>Phone: +92306-1222291| +92310-1222291&nbsp;&nbsp;&nbsp;</strong></p>
                         <hr>
                    </div>
                    <div class="info" style="margin: 0px; padding: 0px;">
                        <p style="margin: 0px; padding: 0px;">Order #:</strong> {order.order_number}</p>
                        <p style="margin: 0px; padding: 0px;">Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}</p>
                        <p style="margin: 0px; padding: 0px;">Customer:</strong> {order.customer.name if order.customer else 'Walk-in Customer'}</p>
                        <p style="margin: 0px; padding: 0px;">Address:</strong> {order.customer.address if order.customer else 'N/A'}</p>
                        <p style="margin: 0px; padding: 0px;">Phone no:</strong> {order.customer.phone if order.customer else 'N/A'}</p>
                        <p style="margin: 0px; padding: 0px;">Status:</strong> {order.order_status.upper()}</p>
                        <p style="margin: 0px; padding: 0px;">Type:</strong> {order.order_type.upper()}</p>
                        {'<p style="margin: 0px; padding: 0px;"><strong>Table:</strong> ' + str(getattr(order, '_table_display', '') or (order.table.table_number if hasattr(order, 'table') and order.table else '')) + '</p>' if order.table_id else ''}
                        {'<p style="margin: 0px; padding: 0px;"><strong>Waiter:</strong> ' + str(order.waiter_name) + '</p>' if order.waiter_name and order.waiter_name != 'POS Counter' else ''}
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
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Sub Total:&nbsp;&nbsp; {order.subtotal:.2f}</strong></p>

                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Discount:&nbsp;&nbsp; {discount:.2f}</strong></p>
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total Tax:&nbsp;&nbsp; {total_tax:.2f}</strong></p>
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Delivery Fee:&nbsp;&nbsp; {delivery_fee:.2f}</strong></p>
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Additional Charges:&nbsp;&nbsp; {additional_chargess:.2f}</strong></p>
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total:&nbsp;&nbsp; {total_amount:.2f}</strong></p>
                    </div>
               
               """
            
           
            html += f"""
             <hr>
                    <div class="footer">
                        <p>Thank you for your order!</p>
                        <p>Please keep this receipt.</p>
                        <p class="website-text">🍕 Fresh Food, Fast Service, Great Taste! 🍔</p>
                        
                        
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
                <strong>Order #:</strong> {order.order_number}<br>
                <strong>Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}<br>
                <strong>Customer:</strong> {order.customer.name if order.customer else 'Walk-in Customer'}<br>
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
                    <strong>Order #:</strong> {order.order_number}<br>
                    <strong>Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}<br>
                    <strong>Customer:</strong> {order.customer.name if order.customer else 'Walk-in Customer'}<br>
                    <strong>Status:</strong> {order.order_status.upper()}<br>
                    <strong>Type:</strong> {order.order_type.upper()}<br>
                    {'<strong>🪑 Table:</strong> ' + str(order.table.table_number if hasattr(order, "table") and order.table else "N/A") + '<br>' if order.table_id else ''}
                    {'<strong>Waiter:</strong> ' + str(order.waiter_name) + '<br>' if order.waiter_name and order.waiter_name != 'POS Counter' else ''}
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
            <div style="font-family: 'Courier New', monospace; width: 75mm; max-width: 75mm; margin: 0; font-size: 12px; line-height: 1.0; letter-spacing: 0px; word-spacing: 0px;">
                <div style="text-align: left; border-bottom: 1px solid #000; padding-bottom: 8px; margin-bottom: 15px;">
                    <div style="font-size: 16px; font-weight: bold; margin-bottom: 5px;">🍳 KITCHEN RECEIPT</div>
                    <div style="font-size: 10px; margin: 2px 0;">Order #{order.order_number}</div>
                    <div style="font-size: 10px; margin: 2px 0;">{order.created_at.strftime('%Y-%m-%d %H:%M')}</div>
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
Order #: {order.order_number}
Date: {order.created_at.strftime('%Y-%m-%d %H:%M')}
Customer: {order.customer.name if order.customer else 'Walk-in Customer'}
{f'Phone: {order.customer.phone}' if order.customer and order.customer.phone else ''}
{f'Address: {order.customer.address}' if order.customer and order.customer.address else ''}
Status: {order.order_status.upper()}
Type: {order.order_type.upper()}
{f'Table: {order.table.table_number}' if order.table_id and hasattr(order, 'table') and order.table else ''}
{f'Waiter: {order.waiter_name}' if order.waiter_name and order.waiter_name != 'POS Counter' else ''}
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

            # Get table and waiter info for receipt
            table_display = ""
            if order.table_id:
                try:
                    tbl = order.table if hasattr(order, 'table') and order.table else self.session.query(RestaurantTable).filter_by(id=order.table_id).first()
                    table_display = tbl.table_number if tbl else f"#{order.table_id}"
                except Exception:
                    table_display = f"#{order.table_id}"
            waiter_display = order.waiter_name if order.waiter_name and order.waiter_name != 'POS Counter' else ""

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
                        <p style="margin: 0px; padding: 0px;"><strong>Order #:</strong> {order.order_number}</p>
                        <p style="margin: 0px; padding: 0px;"><strong>Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}</p>
                        <p style="margin: 0px; padding: 0px;"><strong>Type:</strong> {order.order_type.upper()}</p>
                        {'<p style="margin: 0px; padding: 0px;"><strong>🪑 Table: ' + table_display + '</strong></p>' if table_display else ''}
                        {'<p style="margin: 0px; padding: 0px;"><strong>Waiter:</strong> ' + waiter_display + '</p>' if waiter_display else ''}
                        <hr>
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
            if not html:
                QMessageBox.warning(self, "Receipt Generation Error", "Failed to generate receipt HTML.")
                return

            doc = QTextDocument()
            doc.setHtml(html)

            # Set up the printer
            printer = QPrinter(QPrinter.HighResolution)
            printer_info = QPrinterInfo()

            # Get the system's default printer
            default_printer_name = printer_info.defaultPrinterName()

            # If no default printer is found, prompt the user to select one
            if not default_printer_name:
                available_printers = [p.printerName() for p in printer_info.availablePrinters()]
                if not available_printers:
                    QMessageBox.critical(self, "Printer Error", "No printers available.")
                    return

                selected_printer, ok = QInputDialog.getItem(
                    self, "Select Printer", "Choose a printer:", available_printers, 0, False
                )
                if not ok:
                    return
                printer.setPrinterName(selected_printer)
            else:
                printer.setPrinterName(default_printer_name)

            # Use 80mm thermal printer size for receipts
            # Set custom size for 80mm thermal printer (80mm = 3.15 inches = 226.8 points)
            width_pt = 80 * 72 / 25.4  # Convert mm to points
            height_pt = 300 * 72 / 25.4  # 300mm height for adequate content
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
            
                
       




class TableManagementDialog(QDialog):
    """Dialog for managing restaurant tables from POS"""
    
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.setWindowTitle("🪑 Table Management")
        self.setModal(True)
        self.setMinimumWidth(900)
        self.setMinimumHeight(600)
        self.init_ui()
    
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        
        # Header
        header_layout = QHBoxLayout()
        header = QLabel("🪑 Restaurant Table Management")
        header.setStyleSheet("font-size: 20px; font-weight: bold; color: #2C3E50; margin: 10px;")
        header_layout.addWidget(header)
        
        header_layout.addStretch()
        
        # Add Table Button
        add_btn = QPushButton("➕ Add Table")
        add_btn.clicked.connect(self.add_table)
        add_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 10px; border-radius: 6px;")
        header_layout.addWidget(add_btn)
        
        # Refresh Button
        refresh_btn = QPushButton("🔄 Refresh")
        refresh_btn.clicked.connect(self.load_tables)
        refresh_btn.setStyleSheet("background-color: #3498DB; color: white; font-weight: bold; padding: 10px; border-radius: 6px;")
        header_layout.addWidget(refresh_btn)
        
        layout.addLayout(header_layout)
        
        # Legend
        legend_layout = QHBoxLayout()
        legend_layout.addWidget(QLabel("🟢 Available"))
        legend_layout.addWidget(QLabel("🔴 Occupied"))
        legend_layout.addWidget(QLabel("🟡 Reserved"))
        legend_layout.addWidget(QLabel("🔵 Cleaning"))
        legend_layout.addStretch()
        layout.addLayout(legend_layout)
        
        # Tables Table
        self.tables_table = QTableWidget()
        self.tables_table.setColumnCount(8)
        self.tables_table.setHorizontalHeaderLabels([
            "Table #", "Name", "Capacity", "Section", "Status", "Current Order", "Occupied Since", "Actions"
        ])
        
        header = self.tables_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeToContents)
        
        layout.addWidget(self.tables_table)
        
        # Close Button
        close_btn = QPushButton("❌ Close")
        close_btn.clicked.connect(self.close)
        close_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 10px;")
        layout.addWidget(close_btn)
        
        self.setLayout(layout)
        self.load_tables()
    
    def load_tables(self):
        """Load all tables"""
        try:
            tables = self.session.query(RestaurantTable).filter_by(
                is_active=True
            ).order_by(RestaurantTable.table_number).all()
            
            self.tables_table.setRowCount(len(tables))
            
            for row, table in enumerate(tables):
                # Table Number
                self.tables_table.setItem(row, 0, QTableWidgetItem(table.table_number))
                
                # Name
                self.tables_table.setItem(row, 1, QTableWidgetItem(table.table_name or ''))
                
                # Capacity
                self.tables_table.setItem(row, 2, QTableWidgetItem(str(table.capacity)))
                
                # Section
                self.tables_table.setItem(row, 3, QTableWidgetItem(table.section or 'Main'))
                
                # Status
                status_colors = {
                    'available': QColor(200, 255, 200),
                    'occupied': QColor(255, 200, 200),
                    'reserved': QColor(255, 255, 200),
                    'cleaning': QColor(200, 200, 255)
                }
                status_item = QTableWidgetItem(table.status.upper())
                status_item.setBackground(status_colors.get(table.status, QColor(255, 255, 255)))
                self.tables_table.setItem(row, 4, status_item)
                
                # Current Order
                order_text = ""
                if table.current_order_id:
                    order = self.session.query(FastFoodOrder).filter_by(id=table.current_order_id).first()
                    if order:
                        order_text = f"#{order.order_number} ({order.order_status})"
                self.tables_table.setItem(row, 5, QTableWidgetItem(order_text))
                
                # Occupied Since
                time_text = ""
                if table.occupied_since:
                    time_text = table.occupied_since.strftime("%H:%M")
                self.tables_table.setItem(row, 6, QTableWidgetItem(time_text))
                
                # Actions
                actions_widget = QWidget()
                actions_layout = QHBoxLayout()
                actions_layout.setContentsMargins(2, 2, 2, 2)
                
                if table.status == 'available':
                    reserve_btn = QPushButton("📋 Reserve")
                    reserve_btn.clicked.connect(lambda checked, t=table: self.set_table_status(t, 'reserved'))
                    reserve_btn.setStyleSheet("background-color: #F39C12; color: white; font-weight: bold; font-size: 10px; padding: 4px;")
                    actions_layout.addWidget(reserve_btn)
                elif table.status == 'occupied':
                    free_btn = QPushButton("✅ Free Table")
                    free_btn.clicked.connect(lambda checked, t=table: self.set_table_status(t, 'cleaning'))
                    free_btn.setStyleSheet("background-color: #3498DB; color: white; font-weight: bold; font-size: 10px; padding: 4px;")
                    actions_layout.addWidget(free_btn)
                elif table.status == 'reserved':
                    cancel_btn = QPushButton("❌ Cancel")
                    cancel_btn.clicked.connect(lambda checked, t=table: self.set_table_status(t, 'available'))
                    cancel_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; font-size: 10px; padding: 4px;")
                    actions_layout.addWidget(cancel_btn)
                elif table.status == 'cleaning':
                    done_btn = QPushButton("🟢 Available")
                    done_btn.clicked.connect(lambda checked, t=table: self.set_table_status(t, 'available'))
                    done_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; font-size: 10px; padding: 4px;")
                    actions_layout.addWidget(done_btn)
                
                # Delete button
                del_btn = QPushButton("🗑️")
                del_btn.clicked.connect(lambda checked, t=table: self.delete_table(t))
                del_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; font-size: 10px; padding: 4px;")
                del_btn.setMaximumWidth(30)
                actions_layout.addWidget(del_btn)
                
                actions_widget.setLayout(actions_layout)
                self.tables_table.setCellWidget(row, 7, actions_widget)
                
        except Exception as e:
            logger.error(f"Error loading tables: {e}")
            QMessageBox.warning(self, "Error", f"Failed to load tables: {e}")
    
    def set_table_status(self, table, status):
        """Set table status"""
        try:
            table.status = status
            if status == 'available':
                table.current_order_id = None
                table.occupied_since = None
            elif status == 'occupied' and not table.occupied_since:
                table.occupied_since = datetime.now()
            
            self.session.commit()
            self.load_tables()
            QMessageBox.information(self, "Success", f"Table {table.table_number} set to {status}")
        except Exception as e:
            logger.error(f"Error updating table: {e}")
            self.session.rollback()
    
    def add_table(self):
        """Add a new table"""
        table_number, ok = QInputDialog.getText(self, "Add Table", "Table Number (e.g., T11):")
        if not ok or not table_number.strip():
            return
        
        table_name, ok = QInputDialog.getText(self, "Add Table", "Table Name (optional):")
        if not ok:
            table_name = table_number
        
        capacity, ok = QInputDialog.getInt(self, "Add Table", "Capacity (seats):", 4, 1, 20)
        if not ok:
            return
        
        sections = ["Main Hall", "Family Section", "VIP", "Outdoor", "Rooftop"]
        section, ok = QInputDialog.getItem(self, "Add Table", "Section:", sections, 0, False)
        if not ok:
            return
        
        try:
            new_table = RestaurantTable(
                table_number=table_number.strip(),
                table_name=table_name.strip() if table_name else table_number.strip(),
                capacity=capacity,
                section=section,
                status='available',
                is_active=True
            )
            self.session.add(new_table)
            self.session.commit()
            self.load_tables()
            QMessageBox.information(self, "Success", f"Table {table_number} added!")
        except IntegrityError:
            self.session.rollback()
            QMessageBox.warning(self, "Error", f"Table {table_number} already exists!")
        except Exception as e:
            self.session.rollback()
            QMessageBox.warning(self, "Error", f"Failed to add table: {e}")
    
    def delete_table(self, table):
        """Deactivate a table"""
        reply = QMessageBox.question(self, "Confirm", f"Remove table {table.table_number}?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply == QMessageBox.Yes:
            try:
                table.is_active = False
                self.session.commit()
                self.load_tables()
            except Exception as e:
                self.session.rollback()
                QMessageBox.warning(self, "Error", f"Failed to delete table: {e}")


class OrderHistoryDialog(QDialog):
    """Dialog for viewing order history and managing orders"""
    
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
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
        
        self.init_ui()

    # ──────────────────────────────────────────────────────────────
    # Stock helpers (kept INSIDE OrderHistoryDialog so it works as a tab)
    # ──────────────────────────────────────────────────────────────
    def _get_recipe_mappings_for_item(self, menu_item_id: int, size_name):
        """Return FastFoodIngredient mappings for a menu item, preferring per-size mappings if present."""
        size_id = None
        try:
            if size_name:
                s = (
                    self.session.query(FastFoodSize)
                    .filter(
                        FastFoodSize.fast_food_menu_item_id == int(menu_item_id),
                        FastFoodSize.size_name.ilike(str(size_name).strip())
                    )
                    .first()
                )
                if s:
                    size_id = s.id
        except Exception:
            size_id = None

        q = self.session.query(FastFoodIngredient).filter(
            FastFoodIngredient.fast_food_menu_item_id == int(menu_item_id)
        )

        if size_id:
            size_specific = q.filter(FastFoodIngredient.fast_food_size_id == size_id).all()
            if size_specific:
                return size_specific

        return q.filter(FastFoodIngredient.fast_food_size_id == None).all()

    def _calculate_ingredient_usage_for_order(self, order):
        """Compute ingredient usage for an order: {ingredient_id: qty_used}."""
        usage = {}
        if not order or not getattr(order, "order_items", None):
            return usage

        for oi in order.order_items:
            oi_qty = float(getattr(oi, "quantity", 0) or 0)
            if oi_qty <= 0:
                continue

            # Deal order item
            if not oi.fast_food_menu_item_id:
                deal_id = None
                try:
                    if oi.custom_instructions and "DEAL_ID:" in oi.custom_instructions:
                        import re
                        m = re.search(r"DEAL_ID:(\d+)", oi.custom_instructions)
                        if m:
                            deal_id = int(m.group(1))
                except Exception:
                    deal_id = None

                if not deal_id:
                    continue

                deal_items = self.session.query(FastFoodDealItem).filter_by(deal_id=deal_id).all()
                for di in deal_items:
                    di_qty = float(getattr(di, "quantity", 1) or 1)
                    # Menu item component
                    if di.fast_food_menu_item_id:
                        mappings = self._get_recipe_mappings_for_item(di.fast_food_menu_item_id, getattr(di, "size", None))
                        for m in mappings:
                            ing_id = int(m.ingredient_id)
                            per_item_qty = float(getattr(m, "quantity", 0.0) or 0.0)
                            usage[ing_id] = usage.get(ing_id, 0.0) + (per_item_qty * di_qty * oi_qty)
                    # Raw ingredient component
                    elif di.ingredient_id:
                        ing_id = int(di.ingredient_id)
                        usage[ing_id] = usage.get(ing_id, 0.0) + (di_qty * oi_qty)
                continue

            # Normal order item
            mappings = self._get_recipe_mappings_for_item(oi.fast_food_menu_item_id, getattr(oi, "size", None))
            for m in mappings:
                ing_id = int(m.ingredient_id)
                per_item_qty = float(getattr(m, "quantity", 0.0) or 0.0)
                usage[ing_id] = usage.get(ing_id, 0.0) + (per_item_qty * oi_qty)

        return usage

    def _apply_stock_change_for_order(self, order, direction: int):
        """direction = -1 deduct, +1 restore. Uses order.stock_deducted to avoid double applying."""
        if not order:
            return
        if direction not in (-1, 1):
            raise ValueError("direction must be -1 or +1")

        if direction == -1 and getattr(order, "stock_deducted", False):
            return
        if direction == 1 and not getattr(order, "stock_deducted", False):
            return

        usage = self._calculate_ingredient_usage_for_order(order)
        for ing_id, qty_used in (usage or {}).items():
            ing = self.session.query(Ingredient).filter_by(id=int(ing_id)).first()
            if not ing:
                continue
            current = float(getattr(ing, "current_stock", 0.0) or 0.0)
            new_val = current + (direction * float(qty_used or 0.0))
            if new_val < 0 and new_val > -0.0001:
                new_val = 0.0
            ing.current_stock = new_val

        order.stock_deducted = True if direction == -1 else False
        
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
        self.payment_filter.addItems(["All", "pending", "paid"])
        self.payment_filter.currentTextChanged.connect(self.filter_orders)
        filter_layout.addWidget(self.payment_filter)
        
        # Date Filter
        filter_layout.addWidget(QLabel("Date:"))
        self.date_filter = QComboBox()
        self.date_filter.addItems(["Today", "Yesterday", "This Week", "This Month", "All"])
        # Default to "All" so waiter orders from other devices are visible immediately
        self.date_filter.setCurrentText("All")
        self.date_filter.currentTextChanged.connect(self.filter_orders)
        filter_layout.addWidget(self.date_filter)
        
        # Source Filter (POS vs Waiter) - grouped with other filters
        filter_layout.addWidget(QLabel("Source:"))
        self.source_filter = QComboBox()
        self.source_filter.addItems(["All", "POS Counter", "Waiter App"])
        self.source_filter.currentTextChanged.connect(self.filter_orders)
        filter_layout.addWidget(self.source_filter)
        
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
        self.orders_table.setColumnCount(12)
        self.orders_table.setHorizontalHeaderLabels([
            "Order #", "Date/Time", "Source", "Table", "Customer", "Items", "Status", "Payment", "Cost", "Total", "Actions", "Receipt"
        ])
        
        # Set table properties
        header = self.orders_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # Order #
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Date/Time
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # Source
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Table
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Customer
        header.setSectionResizeMode(5, QHeaderView.Stretch)  # Items
        header.setSectionResizeMode(6, QHeaderView.ResizeToContents)  # Status
        header.setSectionResizeMode(7, QHeaderView.ResizeToContents)  # Payment
        header.setSectionResizeMode(8, QHeaderView.ResizeToContents)  # Cost
        header.setSectionResizeMode(9, QHeaderView.ResizeToContents)  # Total
        header.setSectionResizeMode(10, QHeaderView.ResizeToContents)  # Actions
        header.setSectionResizeMode(11, QHeaderView.ResizeToContents)  # Receipt
        
        layout.addWidget(self.orders_table)
        
        # Close Button
        close_btn = QPushButton("❌ Close")
        close_btn.clicked.connect(self.close)
        close_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; padding: 10px;")
        layout.addWidget(close_btn)
        
        self.setLayout(layout)
        
        # Load initial data with today's filter
        self.filter_orders()

        # Auto refresh so POS sees waiter orders without reopening
        self.auto_refresh_timer = QTimer(self)
        self.auto_refresh_timer.timeout.connect(self.refresh_orders_safely)
        self.auto_refresh_timer.start(5000)  # every 5 seconds

    def refresh_orders_safely(self):
        """Auto refresh hook"""
        try:
            self.filter_orders()
        except Exception as e:
            logger.error(f"Auto refresh failed: {e}")
        
    def load_orders(self):
        """Load orders from database - deprecated, use filter_orders instead"""
        # Redirect to filter_orders for consistency
        self.filter_orders()
            
    def filter_orders(self):
        """Filter orders based on selected criteria with pagination"""
        try:
            # Expire cached ORM objects so we pick up orders created by waiter tablets
            self.session.expire_all()

            # Reset to first page when filtering
            self.current_page = 1
            
            status_filter = self.status_filter.currentText()
            payment_filter = self.payment_filter.currentText()
            date_filter = self.date_filter.currentText()
            source_filter = self.source_filter.currentText()
            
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
            
            # Apply source filter
            if source_filter == "POS Counter":
                query = query.filter(
                    (FastFoodOrder.waiter_name == 'POS Counter') | 
                    (FastFoodOrder.waiter_name == None)
                )
            elif source_filter == "Waiter App":
                query = query.filter(
                    FastFoodOrder.waiter_name != 'POS Counter',
                    FastFoodOrder.waiter_name != None
                )
                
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
            
        except Exception as e:
            logger.error(f"Error filtering orders: {e}")
            QMessageBox.warning(self, "Filter Error", f"Failed to filter orders: {e}")

    def _calculate_order_cost(self, order) -> float:
        """Estimate cost from recipe (FastFoodIngredient.cost_per_item) * item quantity.
        If order is cancelled BEFORE it was ready, treat cost as 0.
        If order is cancelled AFTER it was ready, show cost as loss (paid/total can be 0).
        """
        try:
            if getattr(order, "order_status", "") == "cancelled":
                # Only count cost as loss if it reached READY (preparation_end_time set when marked ready)
                if not getattr(order, "preparation_end_time", None):
                    return 0.0

            # Prefer stored cost if present
            if hasattr(order, "cost_amount"):
                try:
                    stored = float(getattr(order, "cost_amount") or 0.0)
                    if stored > 0:
                        return stored
                except Exception:
                    pass
            if not order.order_items:
                return 0.0

            ingredient_cache = {}
            total_cost = 0.0
            for oi in order.order_items:
                # Deal item (fast_food_menu_item_id is NULL) - compute cost from deal components
                if not oi.fast_food_menu_item_id:
                    deal_id = None
                    try:
                        deal_id = None
                        if oi.custom_instructions and "DEAL_ID:" in oi.custom_instructions:
                            import re
                            m = re.search(r"DEAL_ID:(\d+)", oi.custom_instructions)
                            if m:
                                deal_id = int(m.group(1))
                    except Exception:
                        deal_id = None

                    if deal_id:
                        deal_items = self.session.query(FastFoodDealItem).filter_by(deal_id=deal_id).all()
                        deal_base_cost = 0.0

                        for di in deal_items:
                            # If the deal item is a menu item, compute ingredient cost using its recipe
                            if di.fast_food_menu_item_id:
                                # determine size_id (deal item may include size label)
                                size_id = None
                                try:
                                    if di.size:
                                        size = (
                                            self.session.query(FastFoodSize)
                                            .filter(
                                                FastFoodSize.fast_food_menu_item_id == di.fast_food_menu_item_id,
                                                FastFoodSize.size_name.ilike(di.size.strip())
                                            )
                                            .first()
                                        )
                                        if size:
                                            size_id = size.id
                                except Exception:
                                    size_id = None

                                q = self.session.query(FastFoodIngredient).filter(
                                    FastFoodIngredient.fast_food_menu_item_id == di.fast_food_menu_item_id
                                )
                                if size_id:
                                    mappings = q.filter(
                                        (FastFoodIngredient.fast_food_size_id == size_id) |
                                        (FastFoodIngredient.fast_food_size_id == None)
                                    ).all()
                                else:
                                    mappings = q.filter(FastFoodIngredient.fast_food_size_id == None).all()

                                one_item_cost = 0.0
                                for m in mappings:
                                    ing_id = int(m.ingredient_id)
                                    if ing_id not in ingredient_cache:
                                        ingredient_cache[ing_id] = self.session.query(Ingredient).filter_by(id=ing_id).first()
                                    ing = ingredient_cache.get(ing_id)
                                    price = float(getattr(ing, "purchase_price_per_unit", 0.0) or 0.0) if ing else 0.0
                                    one_item_cost += float(getattr(m, "quantity", 0.0) or 0.0) * price
                                deal_base_cost += one_item_cost * float(di.quantity or 1)

                            # If the deal item is a raw ingredient, use purchase price as its cost proxy
                            elif di.ingredient_id:
                                ing = self.session.query(Ingredient).filter_by(id=di.ingredient_id).first()
                                price = float(getattr(ing, "purchase_price_per_unit", 0.0) or 0.0) if ing else 0.0
                                deal_base_cost += price * float(di.quantity or 1)

                        total_cost += deal_base_cost * float(getattr(oi, "quantity", 1) or 1)
                    continue

                # Resolve size_id if possible (per-size recipe)
                size_id = None
                try:
                    size_name = (oi.size or "").strip()
                    if size_name:
                        size = (
                            self.session.query(FastFoodSize)
                            .filter(
                                FastFoodSize.fast_food_menu_item_id == oi.fast_food_menu_item_id,
                                FastFoodSize.size_name.ilike(size_name)
                            )
                            .first()
                        )
                        if size:
                            size_id = size.id
                except Exception:
                    size_id = None

                # Prefer per-size mappings; fallback to generic (NULL size)
                q = self.session.query(FastFoodIngredient).filter(
                    FastFoodIngredient.fast_food_menu_item_id == oi.fast_food_menu_item_id
                )
                if size_id:
                    mappings = q.filter(
                        (FastFoodIngredient.fast_food_size_id == size_id) |
                        (FastFoodIngredient.fast_food_size_id == None)
                    ).all()
                else:
                    mappings = q.filter(FastFoodIngredient.fast_food_size_id == None).all()

                base_cost = 0.0
                for m in mappings:
                    ing_id = int(m.ingredient_id)
                    if ing_id not in ingredient_cache:
                        ingredient_cache[ing_id] = self.session.query(Ingredient).filter_by(id=ing_id).first()
                    ing = ingredient_cache.get(ing_id)
                    price = float(getattr(ing, "purchase_price_per_unit", 0.0) or 0.0) if ing else 0.0
                    base_cost += float(getattr(m, "quantity", 0.0) or 0.0) * price
                qty = float(getattr(oi, "quantity", 0) or 0)
                total_cost += base_cost * qty

            return float(total_cost or 0.0)
        except Exception as e:
            logger.error(f"Cost calc failed for order {getattr(order,'id',None)}: {e}")
            return 0.0
    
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
                
                # Source (POS / Waiter)
                source_text = order.waiter_name or "POS"
                is_waiter = source_text not in ['POS Counter', 'POS', None, '']
                source_item = QTableWidgetItem(f"🍽️ {source_text}" if is_waiter else "🖥️ POS Counter")
                if is_waiter:
                    source_item.setBackground(QColor(219, 234, 254))  # Light blue for waiter
                self.orders_table.setItem(row, 2, source_item)
                
                # Table
                table_text = ""
                if order.table_id:
                    try:
                        table = self.session.query(RestaurantTable).filter_by(id=order.table_id).first()
                        if table:
                            table_text = f"🪑 {table.table_number}"
                    except Exception:
                        table_text = f"Table #{order.table_id}"
                table_item = QTableWidgetItem(table_text or "—")
                self.orders_table.setItem(row, 3, table_item)
                
                # Customer
                customer_name = order.customer.name if order.customer else "Walk-in"
                self.orders_table.setItem(row, 4, QTableWidgetItem(customer_name))
                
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
                self.orders_table.setItem(row, 5, items_item)
                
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
                self.orders_table.setItem(row, 6, status_item)
                
                # Payment Status
                payment_item = QTableWidgetItem(order.payment_status.title())
                if order.payment_status == 'paid':
                    payment_item.setBackground(QColor(200, 255, 200))
                else:
                    payment_item.setBackground(QColor(255, 200, 200))
                self.orders_table.setItem(row, 7, payment_item)
                
                # Cost + Total
                cost_amount = self._calculate_order_cost(order)
                cost_item = QTableWidgetItem(f"Rs. {cost_amount:.2f}")
                self.orders_table.setItem(row, 8, cost_item)

                total_amount = float(getattr(order, "total_amount", 0.0) or 0.0)
                if order.order_status == "cancelled":
                    total_amount = 0.0
                total_item = QTableWidgetItem(f"Rs. {total_amount:.2f}")
                self.orders_table.setItem(row, 9, total_item)
                
                # Actions
                actions_widget = self.create_actions_widget(order, row)
                self.orders_table.setCellWidget(row, 10, actions_widget)
                
                # Receipt
                receipt_widget = self.create_receipt_widget(order, row)
                self.orders_table.setCellWidget(row, 11, receipt_widget)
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
            
            # Update Status (col 6)
            status_item = QTableWidgetItem(order.order_status.title())
            if order.order_status == 'pending':
                status_item.setBackground(QColor(255, 200, 200))
            elif order.order_status == 'preparing':
                status_item.setBackground(QColor(255, 255, 200))
            elif order.order_status == 'ready':
                status_item.setBackground(QColor(200, 255, 200))
            elif order.order_status == 'completed':
                status_item.setBackground(QColor(200, 255, 200))
            self.orders_table.setItem(row, 6, status_item)
            
            # Update Payment Status (col 7)
            payment_item = QTableWidgetItem(order.payment_status.title())
            if order.payment_status == 'paid':
                payment_item.setBackground(QColor(200, 255, 200))
            else:
                payment_item.setBackground(QColor(255, 200, 200))
            self.orders_table.setItem(row, 7, payment_item)
            
            # Update cost (col 8) and total (col 9)
            cost_amount = self._calculate_order_cost(order)
            self.orders_table.setItem(row, 8, QTableWidgetItem(f"Rs. {cost_amount:.2f}"))

            total_amount = float(getattr(order, "total_amount", 0.0) or 0.0)
            if order.order_status == "cancelled":
                total_amount = 0.0
            self.orders_table.setItem(row, 9, QTableWidgetItem(f"Rs. {total_amount:.2f}"))
            
            # Update Actions widget (col 10)
            actions_widget = self.create_actions_widget(order, row)
            self.orders_table.setCellWidget(row, 10, actions_widget)
            
            # Update Receipt widget (col 11)
            receipt_widget = self.create_receipt_widget(order, row)
            self.orders_table.setCellWidget(row, 11, receipt_widget)
            
        except Exception as e:
            logger.error(f"Error updating order row: {e}")
            # Fallback to full refresh if update fails
            self.filter_orders()
            
    def create_actions_widget(self, order, row=None):
        """Create actions widget for order management"""
        widget = QWidget()
        layout = QHBoxLayout()
        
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

            cancel_btn = QPushButton("❌ Cancel")
            cancel_btn.clicked.connect(lambda checked, o=order, r=row: self.cancel_order(o, r))
            cancel_btn.setStyleSheet("background-color: #E74C3C; color: white; font-weight: bold; font-size: 10px;")
            layout.addWidget(cancel_btn)
            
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

    def cancel_order(self, order, row=None):
        """Cancel an order.
        Allowed states:
          - pending / preparing
          - ready (ONLY if unpaid) → cost shows as loss, paid/total stays 0
        """
        try:
            if order.order_status not in ("pending", "preparing", "ready"):
                QMessageBox.information(self, "Not Allowed", "This order cannot be cancelled.")
                return
            if order.order_status == "ready" and order.payment_status != "pending":
                QMessageBox.information(self, "Not Allowed", "Paid orders cannot be cancelled.")
                return

            reply = QMessageBox.question(
                self,
                "Confirm Cancel",
                f"Cancel order #{order.order_number}?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            if reply != QMessageBox.Yes:
                return
            
            cancel_before_ready = order.order_status in ("pending", "preparing")
            cancel_after_ready = order.order_status == "ready" and order.payment_status == "pending"

            # Preserve cost as loss ONLY if it reached READY; otherwise cost becomes 0
            try:
                if hasattr(order, "cost_amount"):
                    if cancel_before_ready:
                        order.cost_amount = 0.0
                    elif cancel_after_ready:
                        # Ensure cost exists for loss reporting
                        if float(getattr(order, "cost_amount") or 0.0) <= 0:
                            # compute while still 'ready'
                            order.cost_amount = float(self._calculate_order_cost(order) or 0.0)
            except Exception:
                pass

            # Restore stock only if it was already deducted
            try:
                self._apply_stock_change_for_order(order, +1)
            except Exception:
                pass

            order.order_status = "cancelled"
            # keep payment_status as pending (so filters still work), but zero out totals
            order.subtotal = 0.0
            order.tax_amount = 0.0
            order.discount_percentage = 0.0
            order.discount_amount = 0.0
            order.delivery_fee = 0.0
            order.additional_charges = 0.0
            order.total_amount = 0.0

            # Free table if occupied
            if order.table_id:
                table = self.session.query(RestaurantTable).filter_by(id=order.table_id).first()
                if table and table.status == "occupied":
                    table.status = "available"
                    table.current_order_id = None
                    table.occupied_since = None

            # Update linked Sale so reports reflect cancellation
            try:
                sales = (
                    self.session.query(Sale)
                    .filter(Sale.fast_food_order_number == getattr(order, "order_number", None))
                    .all()
                )
                for sale in sales:
                    original_total = float(getattr(sale, "total_amount", 0.0) or 0.0)
                    sale.total_amount = 0.0
                    sale.received_amount = 0.0
                    sale.change = 0.0
                    sale.discount = 0.0
                    sale.delivery_fee = 0.0
                    sale.additional_charges = 0.0
                    sale.tax_amount = 0.0
                    if cancel_before_ready:
                        sale.cost_amount = 0.0

                    # Reverse customer credit if this was a credit sale
                    if getattr(sale, "payment_method", None) == "credit" and getattr(sale, "customer_id", None) and original_total > 0:
                        customer = self.session.query(Customer).filter_by(id=sale.customer_id).first()
                        if customer:
                            existing_rev = (
                                self.session.query(CreditTransaction)
                                .filter(CreditTransaction.customer_id == customer.id)
                                .filter(CreditTransaction.description == f"Cancelled Fast Food Order #{order.order_number}")
                                .first()
                            )
                            if not existing_rev:
                                ct = CreditTransaction(
                                    customer_id=customer.id,
                                    register_id=getattr(sale, "register_id", None),
                                    transaction_date=datetime.now(),
                                    amount=float(-original_total),
                                    description=f"Cancelled Fast Food Order #{order.order_number}",
                                    via="sale",
                                    current_credit=float(getattr(customer, "current_credit", 0.0) or 0.0),
                                    remaining_credit=float((getattr(customer, "current_credit", 0.0) or 0.0) - original_total),
                                    bank=None
                                )
                                self.session.add(ct)
                                customer.current_credit = float((getattr(customer, "current_credit", 0.0) or 0.0) - original_total)
                                self.session.add(customer)
                    self.session.add(sale)
            except Exception:
                pass

            self.session.commit()
            self.update_single_order_row(order, row)
            QMessageBox.information(self, "Cancelled", f"Order #{order.order_number} cancelled.")
        except Exception as e:
            logger.error(f"Cancel order failed: {e}")
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"Failed to cancel order: {e}")
        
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
                # Deduct ingredient stock when kitchen starts preparing
                try:
                    self._apply_stock_change_for_order(order, -1)
                except Exception:
                    pass
            elif new_status in ('completed', 'cancelled'):
                # Free the table when order is completed or cancelled
                if order.table_id:
                    table = self.session.query(RestaurantTable).filter_by(id=order.table_id).first()
                    if table and table.status == 'occupied':
                        table.status = 'available'
                        table.current_order_id = None
                        table.occupied_since = None
                # If order completes without ever being started, ensure stock is deducted once
                if new_status == 'completed':
                    try:
                        self._apply_stock_change_for_order(order, -1)
                    except Exception:
                        pass
            
            self.session.commit()
            
            # Update only the affected row instead of reloading everything
            self.update_single_order_row(order, row)
            
            QMessageBox.information(self, "Success", f"Order #{order.order_number} status updated to {new_status}")
            
        except Exception as e:
            logger.error(f"Error updating order status: {e}")
            QMessageBox.critical(self, "Error", f"Failed to update order status: {e}")
            # Fallback to full refresh on error
            self.filter_orders()
            
    def mark_order_paid(self, order, row=None):
        """Mark order as paid efficiently - only update affected row"""
        try:
            order.payment_status = 'paid'
            order.order_status = 'completed'

            # Ensure stock deducted at least once before completing (e.g., if cashier skips Start)
            try:
                self._apply_stock_change_for_order(order, -1)
            except Exception:
                pass
            
            # Free the table if this is a dine-in order with a table assigned
            if order.table_id:
                table = self.session.query(RestaurantTable).filter_by(id=order.table_id).first()
                if table and table.status == 'occupied':
                    table.status = 'available'
                    table.current_order_id = None
                    table.occupied_since = None
            
            self.session.commit()
            
            # Update only the affected row instead of reloading everything
            self.update_single_order_row(order, row)
            
            table_msg = ""
            if order.table_id:
                table_msg = " Table has been freed."
            QMessageBox.information(self, "Success", f"Order #{order.order_number} marked as paid and completed!{table_msg}")
            
        except Exception as e:
            logger.error(f"Error marking order as paid: {e}")
            QMessageBox.critical(self, "Error", f"Failed to mark order as paid: {e}")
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
                        padding: 2px 4px;
                        margin: 0px;
                        text-align: left;
                        background: white;
                        border-bottom: 1px solid #000; /* Complete border for header cells */
                        line-height: 1.15;
                        vertical-align: top;
                    }}
                    td {{
                        font-size: 9px;
                        padding: 2px 4px;
                        margin: 0px;
                        text-align: left;
                        border-bottom: 1px solid #000; /* Complete border for all cells */
                        line-height: 1.15;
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
                    }}

                    /* Ensure proper column width distribution + clear separation */
                    th.product, td.product {{
                        width: 60%;
                        text-align: left;
                        padding-right: 8px;
                        border-right: 1px solid #000;
                        white-space: normal;         /* allow wrapping for long item names */
                        overflow-wrap: anywhere;
                        word-break: break-word;
                    }}
                    th.size, td.size {{
                        width: 25%;
                        text-align: center;
                        padding-left: 8px;
                        padding-right: 8px;
                        border-right: 1px solid #000;
                        white-space: nowrap;
                    }}
                    th.qty, td.qty {{
                        width: 15%;
                        text-align: center;
                        white-space: nowrap;
                    }}
                    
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
                        
                        <p style="text-align:left;">11 Wala Morr Mohsin Wall, Mian Channu</p>
                        <p><strong>Phone: +92306-1222291| +92310-1222291&nbsp;&nbsp;&nbsp;</strong></p>
                         <hr>
                    </div>
                    <div class="info" style="margin: 0px; padding: 0px;">
                        <p style="margin: 0px; padding: 0px;">Order #:</strong> {order.order_number}</p>
                        <p style="margin: 0px; padding: 0px;">Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}</p>
                        <p style="margin: 0px; padding: 0px;">Customer:</strong> {order.customer.name if order.customer else 'Walk-in Customer'}</p>
                        <p style="margin: 0px; padding: 0px;">Address:</strong> {order.customer.address if order.customer else 'N/A'}</p>
                        <p style="margin: 0px; padding: 0px;">Phone no:</strong> {order.customer.phone if order.customer else 'N/A'}</p>
                        <p style="margin: 0px; padding: 0px;">Status:</strong> {order.order_status.upper()}</p>
                        <p style="margin: 0px; padding: 0px;">Type:</strong> {order.order_type.upper()}</p>
                        {'<p style="margin: 0px; padding: 0px;"><strong>Table:</strong> ' + str(order.table.table_number if hasattr(order, "table") and order.table else "N/A") + '</p>' if order.table_id else ''}
                        {'<p style="margin: 0px; padding: 0px;"><strong>Waiter:</strong> ' + str(order.waiter_name) + '</p>' if order.waiter_name and order.waiter_name != 'POS Counter' else ''}
                    </div>

                    <table>
                        <thead>
                            <tr>
                                
                                <th class="product">Item</th>
                                <th class="size">Size</th>
                                <th class="qty">Qty</th> 
                                <th class="price">Price</th>
                               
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
            html += f"""
                         </tbody>
                    </table>
                     
                    <div class="totals">
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Sub Total:&nbsp;&nbsp; {order.subtotal:.2f}</strong></p>

                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Discount:&nbsp;&nbsp; {discount:.2f}</strong></p>
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total Tax:&nbsp;&nbsp; {total_tax:.2f}</strong></p>
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Delivery Fee:&nbsp;&nbsp; {delivery_fee:.2f}</strong></p>
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total:&nbsp;&nbsp; {total_amount:.2f}</strong></p>
                    </div>
               
               """
            
           
            html += f"""
             <hr>
                    <div class="footer">
                        <p>Thank you for your order!</p>
                        <p>Please keep this receipt.</p>
                        <p class="website-text">🍕 Fresh Food, Fast Service, Great Taste! 🍔</p>
                        
                        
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

            # Get table and waiter info for receipt
            table_display = ""
            if order.table_id:
                try:
                    tbl = order.table if hasattr(order, 'table') and order.table else self.session.query(RestaurantTable).filter_by(id=order.table_id).first()
                    table_display = tbl.table_number if tbl else f"#{order.table_id}"
                except Exception:
                    table_display = f"#{order.table_id}"
            waiter_display = order.waiter_name if order.waiter_name and order.waiter_name != 'POS Counter' else ""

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
                        <p style="margin: 0px; padding: 0px;"><strong>Order #:</strong> {order.order_number}</p>
                        <p style="margin: 0px; padding: 0px;"><strong>Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}</p>
                        <p style="margin: 0px; padding: 0px;"><strong>Type:</strong> {order.order_type.upper()}</p>
                        {'<p style="margin: 0px; padding: 0px;"><strong>🪑 Table: ' + table_display + '</strong></p>' if table_display else ''}
                        {'<p style="margin: 0px; padding: 0px;"><strong>Waiter:</strong> ' + waiter_display + '</p>' if waiter_display else ''}
                        <hr>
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

            # Set up the printer
            printer = QPrinter(QPrinter.HighResolution)
            printer_info = QPrinterInfo()

            # Get the system's default printer
            default_printer_name = printer_info.defaultPrinterName()

            # If no default printer is found, prompt the user to select one
            if not default_printer_name:
                available_printers = [p.printerName() for p in printer_info.availablePrinters()]
                if not available_printers:
                    QMessageBox.critical(self, "Printer Error", "No printers available.")
                    return

                selected_printer, ok = QInputDialog.getItem(
                    self, "Select Printer", "Choose a printer:", available_printers, 0, False
                )
                if not ok:
                    return
                printer.setPrinterName(selected_printer)
            else:
                printer.setPrinterName(default_printer_name)

            # Use 80mm thermal printer size for receipts
            # Set custom size for 80mm thermal printer (80mm = 3.15 inches = 226.8 points)
            width_pt = 80 * 72 / 25.4  # Convert mm to points
            height_pt = 300 * 72 / 25.4  # 300mm height for adequate content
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

            # Set up the printer
            printer = QPrinter(QPrinter.HighResolution)
            printer_info = QPrinterInfo()

            # Get the system's default printer
            default_printer_name = printer_info.defaultPrinterName()

            # If no default printer is found, prompt the user to select one
            if not default_printer_name:
                available_printers = [p.printerName() for p in printer_info.availablePrinters()]
                if not available_printers:
                    QMessageBox.critical(self, "Printer Error", "No printers available.")
                    return

                selected_printer, ok = QInputDialog.getItem(
                    self, "Select Printer", "Choose a printer:", available_printers, 0, False
                )
                if not ok:
                    return
                printer.setPrinterName(selected_printer)
            else:
                printer.setPrinterName(default_printer_name)

            # Use 80mm thermal printer size for receipts
            # Set custom size for 80mm thermal printer (80mm = 3.15 inches = 226.8 points)
            width_pt = 80 * 72 / 25.4  # Convert mm to points
            height_pt = 300 * 72 / 25.4  # 300mm height for adequate content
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
                    <strong>Order #:</strong> {order.order_number}<br>
                    <strong>Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}<br>
                    <strong>Customer:</strong> {order.customer.name if order.customer else 'Walk-in Customer'}<br>
                    <strong>Status:</strong> {order.order_status.upper()}<br>
                    <strong>Type:</strong> {order.order_type.upper()}<br>
                    {'<strong>🪑 Table:</strong> ' + str(order.table.table_number if hasattr(order, "table") and order.table else "N/A") + '<br>' if order.table_id else ''}
                    {'<strong>Waiter:</strong> ' + str(order.waiter_name) + '<br>' if order.waiter_name and order.waiter_name != 'POS Counter' else ''}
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
                    <div style="font-size: 9px; margin: 3px 0;">Order #{order.order_number}</div>
                    <div style="font-size: 9px; margin: 3px 0;">{order.created_at.strftime('%Y-%m-%d %H:%M')}</div>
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
        self.discount_percentage_input.valueChanged.connect(self.calculate_deal_price_from_discount)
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
            
            if original_price > 0 and deal_price <= original_price:
                discount_percent = ((original_price - deal_price) / original_price) * 100
                self.discount_percentage_input.setValue(discount_percent)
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
            
            # Recalculate deal price if discount is set
            if self.discount_percentage_input.value() > 0:
                self.calculate_deal_price_from_discount()
            else:
                self.update_savings_display()
                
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
        self.discount_percentage_input.valueChanged.connect(self.calculate_deal_price_from_discount)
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
            
            if original_price > 0 and deal_price <= original_price:
                discount_percent = ((original_price - deal_price) / original_price) * 100
                self.discount_percentage_input.setValue(discount_percent)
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
            
            # Recalculate deal price if discount is set
            if self.discount_percentage_input.value() > 0:
                self.calculate_deal_price_from_discount()
            else:
                self.update_savings_display()
                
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




