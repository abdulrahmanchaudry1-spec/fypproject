# Pizza Order View
# This transforms the sales system into a pizza-specific ordering interface

from datetime import datetime
import logging
import os
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QStyle,
    QLineEdit, QTableWidget, QTableWidgetItem, QMessageBox, QComboBox,
    QSpinBox, QDoubleSpinBox, QHeaderView, QCompleter, QDialog,
    QDialogButtonBox, QFileDialog, QScrollArea, QFrame, QGroupBox, QGridLayout, QInputDialog,
    QTabWidget, QTextEdit, QCheckBox, QSplitter, QListWidget, QListWidgetItem
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject, QEvent
from PyQt5.QtGui import QIcon, QColor, QDoubleValidator, QFont, QPixmap
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import sessionmaker

# Import models
from models import (
    PizzaMenuItem, PizzaCategory, PizzaSize, PizzaDeal, PizzaDealItem,
    Customer, SessionLocal, Base, engine
)

# Configure logger
logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(
        filename='pizza_order_view.log',
        level=logging.DEBUG,
        format='%(asctime)s %(levelname)s:%(name)s:%(message)s'
    )

class PizzaOrderView(QWidget):
    """Pizza Order View - Transforms sales into pizza-specific ordering"""
    
    data_changed = pyqtSignal()
    
    def __init__(self, session, main_window):
        super().__init__()
        self.session = session
        self.main_window = main_window
        self.current_order_items = []  # List to store current order items
        self.init_ui()
        
    def init_ui(self):
        """Initialize the user interface"""
        layout = QVBoxLayout()
        
        # Header
        header = QLabel("🍕 Pizza Order System")
        header.setStyleSheet("font-size: 24px; font-weight: bold; color: #2C3E50; margin: 10px;")
        layout.addWidget(header)
        
        # Main splitter
        main_splitter = QSplitter(Qt.Horizontal)
        
        # Left side: Menu and Order
        left_widget = self.create_left_panel()
        main_splitter.addWidget(left_widget)
        
        # Right side: Order Summary and Checkout
        right_widget = self.create_right_panel()
        main_splitter.addWidget(right_widget)
        
        # Set splitter proportions
        main_splitter.setSizes([600, 400])
        
        layout.addWidget(main_splitter)
        self.setLayout(layout)
        
    def create_left_panel(self):
        """Create the left panel with menu and order building"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Tab widget for different sections
        self.left_tab_widget = QTabWidget()
        
        # Tab 1: Pizza Menu
        self.menu_tab = self.create_menu_tab()
        self.left_tab_widget.addTab(self.menu_tab, "🍕 Pizza Menu")
        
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
        
        # Order Summary Header
        summary_header = QLabel("📋 Order Summary")
        summary_header.setStyleSheet("font-size: 18px; font-weight: bold; color: #2C3E50; margin: 5px;")
        layout.addWidget(summary_header)
        
        # Customer Selection
        customer_layout = QHBoxLayout()
        customer_layout.addWidget(QLabel("Customer:"))
        
        self.customer_combo = QComboBox()
        self.customer_combo.addItem("Walk-in Customer", None)
        self.load_customers()
        customer_layout.addWidget(self.customer_combo)
        
        layout.addLayout(customer_layout)
        
        # Order Items Table
        self.order_table = QTableWidget()
        self.order_table.setColumnCount(6)
        self.order_table.setHorizontalHeaderLabels([
            "Item", "Size", "Qty", "Price", "Total", "Actions"
        ])
        
        # Set table properties
        header = self.order_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)  # Item
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Size
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # Qty
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Price
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Total
        header.setSectionResizeMode(5, QHeaderView.ResizeToContents)  # Actions
        
        layout.addWidget(self.order_table)
        
        # Order Summary
        summary_group = QGroupBox("Order Summary")
        summary_layout = QGridLayout()
        
        summary_layout.addWidget(QLabel("Subtotal:"), 0, 0)
        self.subtotal_label = QLabel("Rs. 0.00")
        self.subtotal_label.setStyleSheet("font-weight: bold; color: #2C3E50;")
        summary_layout.addWidget(self.subtotal_label, 0, 1)
        
        summary_layout.addWidget(QLabel("Tax:"), 1, 0)
        self.tax_label = QLabel("Rs. 0.00")
        summary_layout.addWidget(self.tax_label, 1, 1)
        
        summary_layout.addWidget(QLabel("Discount:"), 2, 0)
        self.discount_label = QLabel("Rs. 0.00")
        summary_layout.addWidget(self.discount_label, 2, 1)
        
        summary_layout.addWidget(QLabel("Total:"), 3, 0)
        self.total_label = QLabel("Rs. 0.00")
        self.total_label.setStyleSheet("font-size: 18px; font-weight: bold; color: #E74C3C;")
        summary_layout.addWidget(self.total_label, 3, 1)
        
        summary_group.setLayout(summary_layout)
        layout.addWidget(summary_group)
        
        # Action Buttons
        button_layout = QHBoxLayout()
        
        clear_btn = QPushButton("🗑️ Clear Order")
        clear_btn.clicked.connect(self.clear_order)
        button_layout.addWidget(clear_btn)
        
        button_layout.addStretch()
        
        checkout_btn = QPushButton("💳 Checkout")
        checkout_btn.setStyleSheet("background-color: #27AE60; color: white; font-weight: bold; padding: 10px;")
        checkout_btn.clicked.connect(self.checkout_order)
        button_layout.addWidget(checkout_btn)
        
        layout.addLayout(button_layout)
        
        widget.setLayout(layout)
        return widget
        
    def create_menu_tab(self):
        """Create the pizza menu tab"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Search and Filter
        filter_layout = QHBoxLayout()
        
        self.menu_search = QLineEdit()
        self.menu_search.setPlaceholderText("Search pizzas...")
        self.menu_search.textChanged.connect(self.filter_menu)
        filter_layout.addWidget(self.menu_search)
        
        self.category_filter = QComboBox()
        self.category_filter.addItem("All Categories", None)
        self.load_categories()
        self.category_filter.currentTextChanged.connect(self.filter_menu)
        filter_layout.addWidget(self.category_filter)
        
        layout.addLayout(filter_layout)
        
        # Pizza Menu Grid
        self.menu_grid = QGridLayout()
        self.menu_grid.setSpacing(10)
        
        # Load pizza menu items
        self.load_pizza_menu()
        
        layout.addLayout(self.menu_grid)
        layout.addStretch()
        
        widget.setLayout(layout)
        return widget
        
    def create_deals_tab(self):
        """Create the deals and combos tab"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Deals List
        self.deals_list = QListWidget()
        self.load_deals()
        layout.addWidget(self.deals_list)
        
        # Add Deal Button
        add_deal_btn = QPushButton("➕ Add Deal to Order")
        add_deal_btn.clicked.connect(self.add_deal_to_order)
        layout.addWidget(add_deal_btn)
        
        widget.setLayout(layout)
        return widget
        
    def create_custom_tab(self):
        """Create the custom order tab"""
        widget = QWidget()
        layout = QVBoxLayout()
        
        # Custom Order Form
        form_layout = QGridLayout()
        
        # Pizza Selection
        form_layout.addWidget(QLabel("Pizza:"), 0, 0)
        self.custom_pizza_combo = QComboBox()
        self.load_pizza_for_custom()
        form_layout.addWidget(self.custom_pizza_combo, 0, 1)
        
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
        
    def load_customers(self):
        """Load customers into combo box"""
        try:
            customers = self.session.query(Customer).all()
            for customer in customers:
                self.customer_combo.addItem(customer.name, customer.id)
        except Exception as e:
            logger.error(f"Error loading customers: {e}")
            
    def load_categories(self):
        """Load pizza categories into combo box"""
        try:
            categories = self.session.query(PizzaCategory).filter_by(is_active=True).all()
            for category in categories:
                self.category_filter.addItem(category.name, category.id)
        except Exception as e:
            logger.error(f"Error loading categories: {e}")
            
    def load_pizza_menu(self):
        """Load pizza menu items into grid"""
        try:
            # Clear existing grid
            for i in reversed(range(self.menu_grid.count())):
                self.menu_grid.itemAt(i).widget().setParent(None)
            
            # Load pizzas
            pizzas = self.session.query(PizzaMenuItem).filter_by(is_available=True).all()
            
            row = 0
            col = 0
            max_cols = 3
            
            for pizza in pizzas:
                pizza_card = self.create_pizza_card(pizza)
                self.menu_grid.addWidget(pizza_card, row, col)
                
                col += 1
                if col >= max_cols:
                    col = 0
                    row += 1
                    
        except Exception as e:
            logger.error(f"Error loading pizza menu: {e}")
            
    def create_pizza_card(self, pizza):
        """Create a pizza card widget"""
        card = QFrame()
        card.setFrameStyle(QFrame.Box)
        card.setStyleSheet("""
            QFrame {
                border: 2px solid #BDC3C7;
                border-radius: 8px;
                padding: 10px;
                background-color: white;
            }
            QFrame:hover {
                border-color: #3498DB;
                background-color: #F8F9FA;
            }
        """)
        
        layout = QVBoxLayout()
        
        # Pizza Name
        name_label = QLabel(pizza.name)
        name_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #2C3E50;")
        name_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(name_label)
        
        # Pizza Description
        if pizza.description:
            desc_label = QLabel(pizza.description)
            desc_label.setStyleSheet("font-size: 11px; color: #7F8C8D;")
            desc_label.setWordWrap(True)
            desc_label.setAlignment(Qt.AlignCenter)
            layout.addWidget(desc_label)
        
        # Pizza Image (placeholder)
        image_label = QLabel("🍕")
        image_label.setStyleSheet("font-size: 48px; text-align: center;")
        image_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(image_label)
        
        # Pricing
        price_layout = QGridLayout()
        price_layout.addWidget(QLabel("Small:"), 0, 0)
        price_layout.addWidget(QLabel(f"Rs. {pizza.base_price_small:.0f}"), 0, 1)
        
        price_layout.addWidget(QLabel("Medium:"), 1, 0)
        price_layout.addWidget(QLabel(f"Rs. {pizza.base_price_medium:.0f}"), 1, 1)
        
        price_layout.addWidget(QLabel("Large:"), 2, 0)
        price_layout.addWidget(QLabel(f"Rs. {pizza.base_price_large:.0f}"), 2, 1)
        
        price_layout.addWidget(QLabel("XL:"), 3, 0)
        price_layout.addWidget(QLabel(f"Rs. {pizza.base_price_xl:.0f}"), 3, 1)
        
        layout.addLayout(price_layout)
        
        # Add to Order Button
        add_btn = QPushButton("➕ Add to Order")
        add_btn.clicked.connect(lambda: self.add_pizza_to_order(pizza))
        add_btn.setStyleSheet("""
            QPushButton {
                background-color: #27AE60;
                color: white;
                border: none;
                padding: 8px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #229954;
            }
        """)
        layout.addWidget(add_btn)
        
        card.setLayout(layout)
        return card
        
    def load_deals(self):
        """Load deals into list"""
        try:
            deals = self.session.query(PizzaDeal).filter_by(is_active=True).all()
            for deal in deals:
                item = QListWidgetItem(f"{deal.name} - Rs. {deal.deal_price:.0f} (Save Rs. {deal.original_price - deal.deal_price:.0f})")
                item.setData(Qt.UserRole, deal)
                self.deals_list.addItem(item)
        except Exception as e:
            logger.error(f"Error loading deals: {e}")
            
    def load_pizza_for_custom(self):
        """Load pizzas for custom order"""
        try:
            pizzas = self.session.query(PizzaMenuItem).filter_by(is_available=True).all()
            for pizza in pizzas:
                self.custom_pizza_combo.addItem(pizza.name, pizza.id)
        except Exception as e:
            logger.error(f"Error loading pizzas for custom order: {e}")
            
    def add_pizza_to_order(self, pizza):
        """Add a pizza to the order"""
        # Placeholder - will implement dialog for size/quantity selection
        QMessageBox.information(self, "Info", f"Add '{pizza.name}' to order functionality will be implemented in the next step")
        
    def add_deal_to_order(self):
        """Add a deal to the order"""
        current_item = self.deals_list.currentItem()
        if current_item:
            deal = current_item.data(Qt.UserRole)
            QMessageBox.information(self, "Info", f"Add deal '{deal.name}' to order functionality will be implemented in the next step")
        else:
            QMessageBox.warning(self, "Warning", "Please select a deal first!")
            
    def add_custom_to_order(self):
        """Add custom order to the order"""
        QMessageBox.information(self, "Info", "Add custom order functionality will be implemented in the next step")
        
    def clear_order(self):
        """Clear the current order"""
        reply = QMessageBox.question(
            self, "Confirm Clear", 
            "Are you sure you want to clear the entire order?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.current_order_items.clear()
            self.order_table.setRowCount(0)
            self.update_order_summary()
            QMessageBox.information(self, "Success", "Order cleared successfully!")
            
    def checkout_order(self):
        """Process the order checkout"""
        if not self.current_order_items:
            QMessageBox.warning(self, "Warning", "Please add items to the order first!")
            return
            
        QMessageBox.information(self, "Info", "Checkout functionality will be implemented in the next step")
        
    def filter_menu(self):
        """Filter the pizza menu based on search and category"""
        search_text = self.menu_search.text().lower()
        selected_category = self.category_filter.currentData()
        
        # This will be implemented to filter the menu grid
        QMessageBox.information(self, "Info", "Menu filtering will be implemented in the next step")
        
    def update_order_summary(self):
        """Update the order summary calculations"""
        subtotal = sum(item.get('total', 0) for item in self.current_order_items)
        tax = subtotal * 0.15  # 15% tax
        discount = 0  # Will be calculated based on deals
        total = subtotal + tax - discount
        
        self.subtotal_label.setText(f"Rs. {subtotal:.2f}")
        self.tax_label.setText(f"Rs. {tax:.2f}")
        self.discount_label.setText(f"Rs. {discount:.2f}")
        self.total_label.setText(f"Rs. {total:.2f}")


