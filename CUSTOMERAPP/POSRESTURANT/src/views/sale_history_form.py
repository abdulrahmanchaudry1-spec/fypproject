# sale_history_form.py

import os
import logging
from logging.handlers import RotatingFileHandler
from functools import partial

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QLineEdit,
    QTableWidget, QTableWidgetItem, QMessageBox, QDialog,QSpacerItem,
    QDialogButtonBox, QFormLayout, QHeaderView, QInputDialog, QComboBox,
    QGroupBox, QRadioButton, QButtonGroup, QCheckBox, QScrollArea, QSizePolicy,
    QSpinBox
)
from PyQt5.QtCore import Qt, QSizeF
from PyQt5.QtGui import QIcon, QFont, QPainter, QPixmap
from PyQt5.QtPrintSupport import QPrinter, QPrintPreviewDialog, QPrintDialog
from PyQt5.QtGui import QTextDocument

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy import func

from passlib.context import CryptContext

# Import your SQLAlchemy models and session
from models import (
    SessionLocal, Product, Sale, SaleItem, Customer,
    CreditTransaction, CompanyDetails, User, Base,
    FastFoodOrder, FastFoodOrderItem, FastFoodMenuItem
)

# Initialize Passlib's CryptContext
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Configure logging with RotatingFileHandler
LOG_DIR = 'logs'
LOG_FILE = os.path.join(LOG_DIR, 'sale_history_form.log')

# Ensure that the logs directory exists
os.makedirs(LOG_DIR, exist_ok=True)

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = RotatingFileHandler(LOG_FILE, maxBytes=5*1024*1024, backupCount=2)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


class SaleHistoryForm(QWidget):
    """
    The Sale History Form for viewing past sales and reprinting receipts.
    """

    def __init__(self, main_window, session, user: User, parent=None):
        """
        Initialize the SaleHistoryForm.

        :param main_window: Reference to the main application window.
        :param session: The SQLAlchemy database session.
        :param user: The currently logged-in user.
        :param parent: The parent QWidget.
        """
        super().__init__(parent)
        self.user = user
        self.session = session
        self.cart = []  # List to store cart items (if needed for further enhancements)
        self.logger = logger
        self.main_window = main_window

        # Pagination attributes
        self.current_page = 1
        self.page_size = 100
        self.total_pages = 1
        self.total_sales = 0

        self.init_ui()
        self.load_sales_history()

    def init_ui(self):
        """Initializes the UI components with enhanced styling and layout."""
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(main_layout)

        # Set stylesheet for Sale History Form (Removed 'cursor' property)
        self.setStyleSheet("""
            QWidget { 
                font-family: Arial; 
                font-size: 12px; 
                background-color: #f5f5f5; 
            }
            QPushButton {
                background-color: #4A637B;  
                color: white;
                padding: 8px 16px;
                border: none;
                border-radius: 4px;
                font-size: 12px;  
                
            }
            QPushButton:hover {
                background-color: #0056b3;  
            }
            QLabel {
                font-weight: bold;
                color: #333;  
            }
            QComboBox {
                padding: 5px;
                border: 1px solid #ccc;
                border-radius: 4px;
            }
            QLineEdit {
                padding: 5px;
                border: 1px solid #ccc;
                border-radius: 4px;
            }
            QTableWidget {
                border: 1px solid #ccc;
                gridline-color: #eee;
                background-color: #fff;
            }
            QTableWidget QHeaderView::section {
                background-color: #4A637B;  
                color: white;
                font-size: 12px;
                font-weight: bold;
                padding: 8px;
                border: none;
            }
            /* Style for alternating row colors */
            QTableWidget::item:selected {
                background-color: #d0e7ff;
                color :black;
            }
            /* Status Label */
            #status_label {
                padding: 8px;
                border: 1px solid #ccc;
                border-radius: 4px;
                background-color: #fff3cd; /* Light yellow */
                color: #856404; /* Dark yellow */
                font-size: 12px;
            }
            /* Error state */
            .error {
                background-color: #f8d7da;
                color: #721c24;
            }
            /* Success state */
            .success {
                background-color: #d4edda;
                color: #155724;
            }
            /* Confirmation state */
            .confirmation {
                background-color: #cce5ff;
                color: #004085;
            }
            QGroupBox {
                font-weight: bold;
                border: 1px solid #ced4da;
                border-radius: 5px;
                margin-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                top: -12px;
                padding: 0 5px;
                background-color: #f5f5f5;
            }
            /* Pagination Controls */
            QPushButton#btn_prev_page, QPushButton#btn_next_page, QPushButton#btn_jump_page, QPushButton#btn_go_to_page {
                padding: 5px 10px;
                border-radius: 4px;
                background-color: #4A637B;
                color: white;
                font-size: 12px;
            }
            QPushButton#btn_prev_page:hover, QPushButton#btn_next_page:hover, QPushButton#btn_jump_page:hover, QPushButton#btn_go_to_page:hover {
                background-color: #0056b3;
            }
        """)

        # Title
        title_label = QLabel("Sale History")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setFont(QFont("Arial", 24, QFont.Bold))
        main_layout.addWidget(title_label)

        # Receipt Options Group Box
        receipt_options_group = QGroupBox("Receipt Options")
        receipt_options_layout = QHBoxLayout()

        # Checkbox to choose whether to print receipt
        self.print_receipt_checkbox = QCheckBox("Print Receipt")
        self.print_receipt_checkbox.setChecked(True)  # Default to print

        # Checkbox to choose whether to save receipt
        self.save_receipt_checkbox = QCheckBox("Save Receipt")
        self.save_receipt_checkbox.setChecked(True)  # Default to save

        # Radio buttons to choose receipt size
        self.receipt_size_a4 = QRadioButton("A4")
        self.receipt_size_80mm = QRadioButton("80mm Thermal Receipt")
        self.receipt_size_80mm.setChecked(True)  # Default to 80mm

        # Group radio buttons
        self.receipt_size_group = QButtonGroup()
        self.receipt_size_group.addButton(self.receipt_size_a4)
        self.receipt_size_group.addButton(self.receipt_size_80mm)

        receipt_options_layout.addWidget(self.print_receipt_checkbox)
        receipt_options_layout.addWidget(self.save_receipt_checkbox)
        receipt_options_layout.addWidget(QLabel("Receipt Size:"))
        receipt_options_layout.addWidget(self.receipt_size_a4)
        receipt_options_layout.addWidget(self.receipt_size_80mm)
        receipt_options_layout.addStretch()

        receipt_options_group.setLayout(receipt_options_layout)
        main_layout.addWidget(receipt_options_group)

        # Search and Refresh Layout
        search_refresh_layout = QHBoxLayout()
        search_label = QLabel("Search:")
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Enter Sale ID or Customer Name")
        btn_search = QPushButton("Search")
        btn_search.setIcon(QIcon.fromTheme("system-search"))
     #   btn_search.setCursor(QCursor(Qt.PointingHandCursor))  # Set cursor programmatically

        btn_refresh = QPushButton("Refresh")
        btn_refresh.setIcon(QIcon.fromTheme("view-refresh"))
      #  btn_refresh.setCursor(QCursor(Qt.PointingHandCursor))  # Set cursor programmatically
        btn_refresh.clicked.connect(self.refresh_sales_history)

        search_refresh_layout.addWidget(search_label)
        search_refresh_layout.addWidget(self.search_input)
        search_refresh_layout.addWidget(btn_search)
        search_refresh_layout.addWidget(btn_refresh)
        main_layout.addLayout(search_refresh_layout)

        # Connect search button and return key
        btn_search.clicked.connect(self.search_sale)
        self.search_input.returnPressed.connect(self.search_sale)

        # Status Label for messages
        self.status_label = QLabel("")
        self.status_label.setObjectName("status_label")
        self.status_label.setAlignment(Qt.AlignLeft)
        main_layout.addWidget(self.status_label)

        # Sales history table
        self.sales_table = QTableWidget()
        self.setup_sales_table()
        main_layout.addWidget(self.sales_table)

        # Pagination Controls Layout
        pagination_layout = QHBoxLayout()
        pagination_layout.setSpacing(10)

        # Previous Page Button
        self.btn_prev_page = QPushButton("Previous")
        self.btn_prev_page.setObjectName("btn_prev_page")
        self.btn_prev_page.clicked.connect(self.prev_page)
        self.btn_prev_page.setEnabled(False)  # Initially disabled
        pagination_layout.addWidget(self.btn_prev_page)

        # Page Indicator Label
        self.lbl_page_indicator = QLabel("Page 1 of 1")
        self.lbl_page_indicator.setAlignment(Qt.AlignCenter)
        pagination_layout.addWidget(self.lbl_page_indicator)

        # Next Page Button
        self.btn_next_page = QPushButton("Next")
        self.btn_next_page.setObjectName("btn_next_page")
        self.btn_next_page.clicked.connect(self.next_page)
        self.btn_next_page.setEnabled(False)  # Initially disabled
        pagination_layout.addWidget(self.btn_next_page)

        # Jump to Page SpinBox
        self.jump_page_spinbox = QSpinBox()
        self.jump_page_spinbox.setRange(1, 1)  # Will be updated dynamically
        self.jump_page_spinbox.setFixedWidth(60)
        self.jump_page_spinbox.setToolTip("Enter page number to jump")
        pagination_layout.addWidget(QLabel("Jump to Page:"))
        pagination_layout.addWidget(self.jump_page_spinbox)

        # Go to Page Button
        self.btn_go_to_page = QPushButton("Go")
        self.btn_go_to_page.setObjectName("btn_go_to_page")
        self.btn_go_to_page.clicked.connect(self.jump_to_page)
        self.btn_go_to_page.setEnabled(False)  # Initially disabled
        pagination_layout.addWidget(self.btn_go_to_page)

        # Spacer
        spacer = QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum)
        pagination_layout.addItem(spacer)

        # Total Sales Label
        self.lbl_total_sales = QLabel("Total Sales: 0")
        pagination_layout.addWidget(self.lbl_total_sales)

        main_layout.addLayout(pagination_layout)

    def setup_sales_table(self):
        """Setup the sales history table."""
        self.sales_table.setColumnCount(9)
        self.sales_table.setHorizontalHeaderLabels(
            [
                "Transaction ID",
                "Type",
                "Customer",
                "Items",
                "Date",
                "Total Amount",
                "Discount",
                "Status",
                "Actions",
            ]
        )
        # Set different resize modes for different columns
        self.sales_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)  # Transaction ID
        self.sales_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Type
        self.sales_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)  # Customer
        self.sales_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)  # Items (wider)
        self.sales_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)  # Date
        self.sales_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)  # Total Amount
        self.sales_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeToContents)  # Discount
        self.sales_table.horizontalHeader().setMinimumSectionSize(85)  # Ensure Discount column stays visible
        self.sales_table.setColumnWidth(6, 95)  # Discount column min width for "Rs. 0.00"
        self.sales_table.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeToContents)  # Status
        self.sales_table.horizontalHeader().setSectionResizeMode(8, QHeaderView.ResizeToContents)  # Actions
        self.sales_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.sales_table.setSelectionMode(QTableWidget.SingleSelection)
        self.sales_table.setStyleSheet("alternate-background-color: #f9f9f9;")
        self.sales_table.setSizeAdjustPolicy(QTableWidget.AdjustToContents)
        self.sales_table.setWordWrap(True)

    def load_sales_history(self):
        """Load sales history with pagination (FAST FOOD only)."""
        try:
            # Calculate total number of transactions (fast food orders only)
            if self.search_input.text().strip():
                # If a search term is present, do not paginate search results
                self.total_sales = 0
                transactions = []
            else:
                # Count completed and ready transactions
                total_fast_food_orders = self.session.query(FastFoodOrder).filter(
                    FastFoodOrder.order_status.in_(['completed', 'ready'])
                ).count()
                self.total_sales = total_fast_food_orders
                
                self.total_pages = max(1, (self.total_sales + self.page_size - 1) // self.page_size)
                self.jump_page_spinbox.setRange(1, self.total_pages)
                self.jump_page_spinbox.setValue(self.current_page)
                self.btn_go_to_page.setEnabled(self.total_pages > 1)
                self.btn_prev_page.setEnabled(self.current_page > 1)
                self.btn_next_page.setEnabled(self.current_page < self.total_pages)
                self.lbl_page_indicator.setText(f"Page {self.current_page} of {self.total_pages}")
                self.lbl_total_sales.setText(f"Total Transactions: {self.total_sales}")

                # Fetch completed and ready transactions
                # Fetch completed and ready fast food orders
                fast_food_orders = self.session.query(FastFoodOrder).filter(
                    FastFoodOrder.order_status.in_(['completed', 'ready'])
                ).order_by(FastFoodOrder.created_at.desc()).all()
                
                # Combine and sort by date (most recent first)
                transactions = []
                for order in fast_food_orders:
                    transactions.append(('fast_food', order))
                # Already ordered by created_at desc; keep sorting for safety
                transactions.sort(key=lambda x: x[1].created_at, reverse=True)
                
                # Apply pagination to combined results
                offset = (self.current_page - 1) * self.page_size
                transactions = transactions[offset:offset + self.page_size]

            self.populate_sales_table(transactions)
        except Exception as e:
            self.logger.exception(f"Failed to load sales history: {e}")
            QMessageBox.warning(self, "Error", "Failed to load sales history.")
            self.display_status("Failed to load sales history.", "error")

    def populate_sales_table(self, transactions):
        """Populate the sales table with both traditional sales and fast food orders."""
        self.sales_table.setRowCount(0)

        for row_num, (transaction_type, transaction) in enumerate(transactions):
            self.sales_table.insertRow(row_num)

            # Transaction ID
            transaction_id_item = QTableWidgetItem(str(transaction.id))
            transaction_id_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
            self.sales_table.setItem(row_num, 0, transaction_id_item)

            # Transaction Type
            type_item = QTableWidgetItem("🍕 Fast Food" if transaction_type == 'fast_food' else "🛒 Sale")
            type_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
            self.sales_table.setItem(row_num, 1, type_item)

            # Customer Name - Match fast food history format with item count
            if transaction_type == 'fast_food':
                customer_name = transaction.customer.name if transaction.customer else "Walk-in Customer"
                items_count = len(transaction.order_items) if transaction.order_items else 0
                # Show customer name with item count and shopping bag icon (like fast food history)
                customer_text = f"{customer_name} 🛍️ {items_count} items"
            else:
                customer_name = transaction.customer.name if transaction.customer else "Walk-in Customer"
                # For traditional sales, show item count too
                try:
                    items_count = len(transaction.sale_items) if transaction.sale_items else 0
                except Exception as e:
                    items_count = 0
                customer_text = f"{customer_name} {items_count} items"
            
            customer_item = QTableWidgetItem(customer_text)
            customer_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
            self.sales_table.setItem(row_num, 2, customer_item)

            # Items Display - Empty column to match fast food history format
            items_item = QTableWidgetItem("")
            items_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
            self.sales_table.setItem(row_num, 3, items_item)

            # Date
            if transaction_type == 'fast_food':
                date_str = transaction.created_at.strftime('%Y-%m-%d %H:%M:%S')
            else:
                date_str = transaction.sale_date.strftime('%Y-%m-%d %H:%M:%S')
            
            date_item = QTableWidgetItem(date_str)
            date_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
            self.sales_table.setItem(row_num, 4, date_item)

            # Total Amount
            if transaction_type == 'fast_food':
                total_amount = transaction.total_amount
            else:
                total_amount = transaction.total_amount
            
            total_amount_item = QTableWidgetItem(f"Rs. {total_amount:.2f}")
            total_amount_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
            self.sales_table.setItem(row_num, 5, total_amount_item)

            # Discount - fast food: discount_amount; fallback to discount_percentage or compute from amounts
            try:
                if transaction_type == 'fast_food':
                    disc_amt = float(getattr(transaction, "discount_amount", 0.0) or 0.0)
                    if disc_amt == 0.0 and (getattr(transaction, "discount_percentage", 0) or 0):
                        subtotal = float(getattr(transaction, "subtotal", 0.0) or 0.0)
                        disc_amt = (subtotal * float(getattr(transaction, "discount_percentage", 0) or 0)) / 100.0
                    if disc_amt == 0.0:
                        # Fallback: compute from amounts (subtotal + tax - total + delivery + additional = discount)
                        subtotal = float(getattr(transaction, "subtotal", 0.0) or 0.0)
                        tax_amt = float(getattr(transaction, "tax_amount", 0.0) or 0.0)
                        total_amt = float(getattr(transaction, "total_amount", 0.0) or 0.0)
                        delivery = float(getattr(transaction, "delivery_fee", 0.0) or 0.0)
                        additional = float(getattr(transaction, "additional_charges", 0.0) or 0.0)
                        implied = (subtotal + tax_amt + delivery + additional) - total_amt
                        if implied > 0.01:  # small tolerance for rounding
                            disc_amt = implied
                else:
                    sale_d = float(getattr(transaction, "discount", 0.0) or 0.0)
                    item_d = float(sum((float(si.discount or 0.0) for si in (getattr(transaction, "sale_items", None) or []))))
                    disc_amt = sale_d if not getattr(transaction, "sale_items", None) else max(item_d, sale_d)
            except Exception:
                disc_amt = 0.0
            discount_text = f"Rs. {disc_amt:.2f}"
            discount_item = QTableWidgetItem(discount_text)
            discount_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
            self.sales_table.setItem(row_num, 6, discount_item)

            # Status - Match fast food history format
            if transaction_type == 'fast_food':
                # Show order status (ready, completed, etc.)
                if transaction.order_status == 'completed':
                    status = "Completed"
                elif transaction.order_status == 'ready':
                    status = "Ready"
                else:
                    status = transaction.order_status.title()
            else:
                # Traditional sales are always completed
                status = "Completed"
            
            status_item = QTableWidgetItem(status)
            status_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
            self.sales_table.setItem(row_num, 7, status_item)

            # Actions (View button only) - Match fast food history format
            actions_widget = QWidget()
            actions_layout = QHBoxLayout()
            actions_layout.setContentsMargins(0, 0, 0, 0)

            btn_view = QPushButton("View Details")
            btn_view.setStyleSheet("""
                QPushButton {
                    background-color: #3498DB;
                    color: white;
                    border: none;
                    border-radius: 4px;
                    padding: 5px 10px;
                    font-size: 11px;
                }
                QPushButton:hover {
                    background-color: #2980B9;
                }
            """)
            btn_view.clicked.connect(partial(self.view_transaction_details, transaction_type, transaction.id))

            actions_layout.addWidget(btn_view)
            actions_layout.addStretch()
            actions_widget.setLayout(actions_layout)
            self.sales_table.setCellWidget(row_num, 8, actions_widget)

    def search_sale(self):
        """Search for FAST FOOD transactions based on Order ID or Customer Name."""
        search_term = self.search_input.text().strip()
        if not search_term:
            # If search term is empty, reload sales history with pagination
            self.current_page = 1
            self.load_sales_history()
            return

        try:
            transactions = []
            
            # Determine if search_term is a Transaction ID or Customer Name
            if search_term.isdigit():
                transaction_id = int(search_term)
                
                # Search in completed and ready fast food orders
                fast_food_orders = self.session.query(FastFoodOrder).filter(
                    FastFoodOrder.id == transaction_id,
                    FastFoodOrder.order_status.in_(['completed', 'ready'])
                ).all()
                for order in fast_food_orders:
                    transactions.append(('fast_food', order))
                
                if transactions:
                    self.populate_sales_table(transactions)
                    self.lbl_page_indicator.setText("Search Results")
                    self.lbl_total_sales.setText(f"Total Transactions: {len(transactions)}")
                    self.btn_prev_page.setEnabled(False)
                    self.btn_next_page.setEnabled(False)
                    self.jump_page_spinbox.setEnabled(False)
                    self.btn_go_to_page.setEnabled(False)
                    self.display_status(f"Found Transaction ID {transaction_id}.", "success")
                else:
                    QMessageBox.information(self, "No Results", f"No transaction found with ID {transaction_id}.")
                    self.populate_sales_table([])
                    self.lbl_page_indicator.setText("No Results")
                    self.lbl_total_sales.setText("Total Transactions: 0")
                    self.btn_prev_page.setEnabled(False)
                    self.btn_next_page.setEnabled(False)
                    self.jump_page_spinbox.setEnabled(False)
                    self.btn_go_to_page.setEnabled(False)
                    self.display_status("No matching transaction found.", "info")
            else:
                # Search by Customer Name (case-insensitive) in fast food orders
                fast_food_orders = self.session.query(FastFoodOrder).join(Customer).filter(
                    Customer.name.ilike(f"%{search_term}%"),
                    FastFoodOrder.order_status.in_(['completed', 'ready'])
                ).all()
                for order in fast_food_orders:
                    transactions.append(('fast_food', order))
                
                if transactions:
                    # Sort by date (most recent first)
                    transactions.sort(key=lambda x: x[1].created_at, reverse=True)
                    
                    self.populate_sales_table(transactions)
                    self.lbl_page_indicator.setText("Search Results")
                    self.lbl_total_sales.setText(f"Total Transactions: {len(transactions)}")
                    self.btn_prev_page.setEnabled(False)
                    self.btn_next_page.setEnabled(False)
                    self.jump_page_spinbox.setEnabled(False)
                    self.btn_go_to_page.setEnabled(False)
                    self.display_status(f"Found {len(transactions)} transaction(s) for customer '{search_term}'.", "success")
                else:
                    QMessageBox.information(self, "No Results", f"No transactions found for customer '{search_term}'.")
                    self.populate_sales_table([])
                    self.lbl_page_indicator.setText("No Results")
                    self.lbl_total_sales.setText("Total Transactions: 0")
                    self.btn_prev_page.setEnabled(False)
                    self.btn_next_page.setEnabled(False)
                    self.jump_page_spinbox.setEnabled(False)
                    self.btn_go_to_page.setEnabled(False)
                    self.display_status("No matching transactions found.", "info")
        except Exception as e:
            self.logger.exception(f"Failed to search transactions: {e}")
            QMessageBox.warning(self, "Error", "An error occurred while searching transactions.")
            self.display_status("Failed to search transactions.", "error")

    def refresh_sales_history(self):
        """Refresh the sales history table by reloading data from the database."""
        try:
            self.current_page = 1
            self.search_input.clear()
            self.load_sales_history()
            self.display_status("Sales history refreshed successfully.", "success")
        except Exception as e:
            self.logger.exception(f"Failed to refresh sales history: {e}")
            QMessageBox.warning(self, "Error", "Failed to refresh sales history.")
            self.display_status("Failed to refresh sales history.", "error")

    def view_sale_details(self, sale_id=None):
        """
        View details of a selected sale.

        :param sale_id: The ID of the sale to view. If None, fetch the selected sale.
        """
        try:
            if sale_id is None:
                selected_row = self.sales_table.currentRow()
                if selected_row == -1:
                    QMessageBox.warning(self, "No Selection", "Please select a sale to view.")
                    return
                sale_id = int(self.sales_table.item(selected_row, 0).text())

            sale = self.session.query(Sale).options(selectinload(Sale.sale_items)).get(sale_id)
            if not sale:
                QMessageBox.warning(self, "Not Found", f"Sale ID {sale_id} not found.")
                return

            # Create a proper dialog instead of QMessageBox
            dialog = QDialog(self)
            dialog.setWindowTitle("Sale Details")
            dialog.setModal(True)
            dialog.setFixedSize(500, 400)
            
            layout = QVBoxLayout(dialog)
            layout.setSpacing(15)
            layout.setContentsMargins(20, 20, 20, 20)
            
            # Sale information
            info_layout = QVBoxLayout()
            info_layout.addWidget(QLabel(f"Sale ID: {sale.id}"))
            info_layout.addWidget(QLabel(f"Customer: {sale.customer.name if sale.customer else 'Walk-in Customer'}"))
            info_layout.addWidget(QLabel(f"Date: {sale.sale_date.strftime('%Y-%m-%d %H:%M:%S')}"))
            info_layout.addWidget(QLabel(f"Payment Method: {sale.payment_method}"))
            info_layout.addWidget(QLabel(f"Total Amount: RS {sale.total_amount:.2f}"))
            info_layout.addWidget(QLabel(f"Received Amount: RS {sale.received_amount:.2f}"))
            info_layout.addWidget(QLabel(f"Change: RS {sale.change:.2f}"))
            info_layout.addWidget(QLabel(f"Info: {sale.phone_number or 'None'}"))
            
            layout.addLayout(info_layout)
            
            # Items section
            items_label = QLabel("Items:")
            items_label.setStyleSheet("font-weight: bold; margin-top: 10px;")
            layout.addWidget(items_label)
            
            # Items table
            items_table = QTableWidget()
            items_table.setColumnCount(4)
            items_table.setHorizontalHeaderLabels(["Product Name", "Quantity", "Unit Price", "Total Price"])
            items_table.setRowCount(len(sale.sale_items))
            
            for row, item in enumerate(sale.sale_items):
                items_table.setItem(row, 0, QTableWidgetItem(item.product.name))
                items_table.setItem(row, 1, QTableWidgetItem(str(item.quantity)))
                items_table.setItem(row, 2, QTableWidgetItem(f"RS {item.unit_price:.2f}"))
                items_table.setItem(row, 3, QTableWidgetItem(f"RS {(item.unit_price * item.quantity):.2f}"))
            
            items_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            items_table.setMaximumHeight(150)
            layout.addWidget(items_table)
            
            # OK button
            ok_btn = QPushButton("OK")
            ok_btn.clicked.connect(dialog.accept)
            ok_btn.setStyleSheet("background-color: #2C3E50; color: white; font-weight: bold; padding: 8px;")
            layout.addWidget(ok_btn)
            
            dialog.exec_()
            
        except Exception as e:
            self.logger.exception(f"Failed to view sale details: {e}")
            QMessageBox.warning(self, "Error", "An error occurred while viewing sale details.")
            self.display_status("Failed to view sale details.", "error")

    def view_transaction_details(self, transaction_type, transaction_id):
        """
        View details of a selected transaction (sale or fast food order).

        :param transaction_type: 'sale' or 'fast_food'
        :param transaction_id: The ID of the transaction to view.
        """
        try:
            if transaction_type == 'fast_food':
                transaction = self.session.query(FastFoodOrder).filter_by(id=transaction_id).first()
                if transaction:
                    self.view_fast_food_order_details(transaction)
                else:
                    QMessageBox.warning(self, "Not Found", f"Fast Food Order with ID {transaction_id} not found.")
            else:
                transaction = self.session.query(Sale).filter_by(id=transaction_id).first()
                if transaction:
                    self.view_sale_details(transaction_id)
                else:
                    QMessageBox.warning(self, "Not Found", f"Sale with ID {transaction_id} not found.")
        except Exception as e:
            self.logger.exception(f"Failed to view transaction details: {e}")
            QMessageBox.warning(self, "Error", "Failed to view transaction details.")

    def view_fast_food_order_details(self, order):
        """View details of a fast food order."""
        try:
            dialog = QDialog(self)
            dialog.setWindowTitle(f"Fast Food Order Details - #{order.order_number}")
            dialog.setModal(True)
            dialog.setFixedSize(600, 500)
            
            layout = QVBoxLayout(dialog)
            layout.setSpacing(15)
            layout.setContentsMargins(20, 20, 20, 20)
            
            # Order header - single line with all key info
            header_layout = QHBoxLayout()
            header_layout.addWidget(QLabel(f"Order #{order.order_number}"))
            header_layout.addWidget(QLabel(f"Status: {order.order_status.title()}"))
            header_layout.addWidget(QLabel(f"Payment: {order.payment_status.title()}"))
            header_layout.addWidget(QLabel(f"Order Type: {order.order_type.replace('_', ' ').title()}"))
            header_layout.addWidget(QLabel(f"Customer: {order.customer.name if order.customer else 'Walk-in Customer'}"))
            header_layout.addWidget(QLabel(f"Date: {order.created_at.strftime('%Y-%m-%d %H:%M:%S')}"))
            layout.addLayout(header_layout)
            
            # Items table - simplified to match image structure
            items_label = QLabel("Order Items:")
            layout.addWidget(items_label)
            
            items_table = QTableWidget()
            items_table.setColumnCount(5)
            items_table.setHorizontalHeaderLabels(["Item", "Size", "Quantity", "Unit Price", "Total Price"])
            # Get items from the order
            order_items = order.order_items if order.order_items else []
            items_table.setRowCount(len(order_items))
            
            for row, item in enumerate(order_items):
                if item.fast_food_menu_item:
                    item_name = item.fast_food_menu_item.name
                else:
                    item_name = "Deal Package"
                
                items_table.setItem(row, 0, QTableWidgetItem(item_name))
                items_table.setItem(row, 1, QTableWidgetItem(item.size))
                items_table.setItem(row, 2, QTableWidgetItem(str(item.quantity)))
                items_table.setItem(row, 3, QTableWidgetItem(f"Rs. {item.unit_price:.2f}"))
                items_table.setItem(row, 4, QTableWidgetItem(f"Rs. {item.total_price:.2f}"))
            
            items_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            items_table.setMaximumHeight(200)  # Limit height to match image
            layout.addWidget(items_table)
            
            # Order Summary - simplified to match image
            summary_label = QLabel("Order Summary:")
            layout.addWidget(summary_label)
            
            summary_layout = QVBoxLayout()
            summary_layout.addWidget(QLabel(f"Subtotal: Rs. {order.subtotal:.2f}"))
            
            # Total with emphasis
            total_label = QLabel(f"TOTAL: Rs. {order.total_amount:.2f}")
            total_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #2c3e50; margin-top: 5px;")
            summary_layout.addWidget(total_label)
            
            layout.addLayout(summary_layout)
            
            # Close button
            close_btn = QPushButton("Close")
            close_btn.clicked.connect(dialog.accept)
            layout.addWidget(close_btn)
            
            dialog.exec_()
            
        except Exception as e:
            self.logger.exception(f"Failed to view fast food order details: {e}")
            QMessageBox.warning(self, "Error", "Failed to view order details.")

    def reprint_receipt(self, transaction_type, transaction_id):
        """
        Reprint receipt for a transaction (sale or fast food order).

        :param transaction_type: 'sale' or 'fast_food'
        :param transaction_id: The ID of the transaction to reprint.
        """
        try:
            if transaction_type == 'fast_food':
                order = self.session.query(FastFoodOrder).filter_by(id=transaction_id).first()
                if order:
                    self.reprint_fast_food_receipt(order)
                else:
                    QMessageBox.warning(self, "Not Found", f"Fast Food Order with ID {transaction_id} not found.")
            else:
                sale = self.session.query(Sale).filter_by(id=transaction_id).first()
                if sale:
                    self.reprint_sale_receipt(sale)
                else:
                    QMessageBox.warning(self, "Not Found", f"Sale with ID {transaction_id} not found.")
        except Exception as e:
            self.logger.exception(f"Failed to reprint receipt: {e}")
            QMessageBox.warning(self, "Error", "Failed to reprint receipt.")

    def reprint_fast_food_receipt(self, order):
        """Reprint receipt for a fast food order."""
        try:
            # Create printer for fast food receipts
            printer = QPrinter(QPrinter.HighResolution)
            # Use 75mm thermal printer size for receipts
            # Set custom size for 75mm thermal printer (75mm = 2.95 inches = 212.6 points)
            width_pt = 75 * 72 / 25.4  # Convert mm to points
            height_pt = 300 * 72 / 25.4  # 300mm height for adequate content
            custom_size = QSizeF(width_pt, height_pt)
            printer.setPageSize(QPrinter.Custom)
            printer.setPaperSize(custom_size, QPrinter.Point)
            
            # Show print dialog
            print_dialog = QPrintDialog(printer, self)
            if print_dialog.exec_() == QPrintDialog.Accepted:
                # Generate receipt content
                receipt_content = self.generate_fast_food_receipt_content(order)
                
                # Create document and print
                document = QTextDocument()
                document.setHtml(receipt_content)
                document.print_(printer)
                
                self.display_status(f"Receipt reprinted for Order #{order.order_number}", "success")
        except Exception as e:
            self.logger.exception(f"Failed to reprint fast food receipt: {e}")
            QMessageBox.warning(self, "Error", "Failed to reprint receipt.")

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

    def generate_fast_food_receipt_content(self, order):
        """Generate HTML content for fast food order receipt on A4 page."""
        try:
            content = f"""
            <div style="font-family: 'Courier New', monospace; width: 75mm; max-width: 75mm; margin: 0; margin-left: 20px; font-size: 12px; line-height: 1.0; letter-spacing: 0px; word-spacing: 0px;">
                <div style="text-align: center; border-bottom: 1px solid #000; padding-bottom: 8px; margin-bottom: 15px;">
                    <div style="font-size: 14px; font-weight: bold; margin-bottom: 5px;">🍕 FAST FOOD RECEIPT</div>
                    <div style="font-size: 9px; margin: 3px 0;">Order #{order.order_number}</div>
                    <div style="font-size: 9px; margin: 3px 0;">{order.created_at.strftime('%Y-%m-%d %H:%M')}</div>
                    <div style="font-size: 9px; margin: 3px 0;">Customer: {order.customer.name if order.customer else 'Walk-in Customer'}</div>
                    <div style="font-size: 9px; margin: 3px 0;">Status: {order.order_status}</div>
                </div>
                
                <div style="margin-bottom: 15px;">
                    <div style="font-size: 11px; font-weight: bold; margin-bottom: 8px; text-align: center;">📋 ORDER ITEMS:</div>
            """
            
            for item in order.order_items:
                if item.fast_food_menu_item:
                    item_name = item.fast_food_menu_item.name
                else:
                    # Deal item - get actual deal name
                    deal_name = self.get_deal_name_from_instructions(item.custom_instructions)
                    item_name = deal_name if deal_name else "Deal Package"
                
                content += f"""
                <div style="border-bottom: 1px solid #ccc; padding: 5px;">
                    <div style="font-weight: bold; font-size: 10px;">{item_name}</div>
                    <div style="font-size: 9px; margin: 2px 0;">
                        Size: {item.size} | Qty: {item.quantity} | Price: Rs. {item.unit_price:.2f}
                    </div>
                    <div style="font-size: 9px; margin: 2px 0; font-weight: bold;">
                        Total: Rs. {item.total_price:.2f}
                    </div>"""
                
                # Add custom instructions if any (cleaned of deal details)
                cleaned_instructions = self.clean_custom_instructions(item.custom_instructions)
                if cleaned_instructions:
                    content += f"""
                    <div style="font-size: 8px; margin: 2px 0; color: #666; font-style: italic;">
                        📝 {cleaned_instructions}
                    </div>"""
                
                content += "</div>"

            content += f"""
                        </div>
                
                <div style="border-top: 1px solid #000; padding-top: 10px; margin-top: 15px;">
                    <div style="font-size: 11px; margin: 5px 0;">Subtotal: Rs. {order.subtotal:.2f}</div>"""
            
            # Add discount if applicable
            if order.discount_amount > 0:
                content += f"""
                    <div style="font-size: 11px; margin: 5px 0;">Discount ({order.discount_percentage:.1f}%): -Rs. {order.discount_amount:.2f}</div>"""
            
            # Add delivery fee if applicable
            if order.delivery_fee > 0:
                content += f"""
                    <div style="font-size: 11px; margin: 5px 0;">Delivery Fee: Rs. {order.delivery_fee:.2f}</div>"""
            
            # Add tax if applicable
            if order.tax_amount > 0:
                content += f"""
                    <div style="font-size: 11px; margin: 5px 0;">Tax: Rs. {order.tax_amount:.2f}</div>"""
            
            content += f"""
                    <div style="font-size: 14px; font-weight: bold; margin: 10px 0; text-align: center; border-top: 1px solid #000; padding-top: 10px;">
                        TOTAL: Rs. {order.total_amount:.2f}
                    </div>
                </div>
                
                <div style="text-align: center; margin-top: 15px; font-size: 9px; color: #666;">
                    <div>Payment Method: {order.payment_method.title()}</div>
                    <div>Order Type: {order.order_type.replace('_', ' ').title()}</div>
                    <div style="margin-top: 10px;">Thank you for your order!</div>
                    <div>🍕 Fresh Food, Fast Service, Great Taste! 🍔</div>
                </div>
            </div>
            """
            
            return content
        except Exception as e:
            self.logger.exception(f"Failed to generate fast food receipt content: {e}")
            return f"<p>Error generating receipt: {e}</p>"

    def reprint_sale_receipt(self, sale):
        """Reprint receipt for a traditional sale."""
        try:
            # Create printer for sale receipts
            printer = QPrinter(QPrinter.HighResolution)
            # Use 75mm thermal printer size for receipts
            # Set custom size for 75mm thermal printer (75mm = 2.95 inches = 212.6 points)
            width_pt = 75 * 72 / 25.4  # Convert mm to points
            height_pt = 300 * 72 / 25.4  # 300mm height for adequate content
            custom_size = QSizeF(width_pt, height_pt)
            printer.setPageSize(QPrinter.Custom)
            printer.setPaperSize(custom_size, QPrinter.Point)
            
            # Show print dialog
            print_dialog = QPrintDialog(printer, self)
            if print_dialog.exec_() == QPrintDialog.Accepted:
                # Generate receipt content
                receipt_content = self.generate_sale_receipt_content(sale)
                
                # Create document and print
                document = QTextDocument()
                document.setHtml(receipt_content)
                document.print_(printer)
                
                self.display_status(f"Receipt reprinted for Sale ID {sale.id}", "success")
        except Exception as e:
            self.logger.exception(f"Failed to reprint sale receipt: {e}")
            QMessageBox.warning(self, "Error", "Failed to reprint receipt.")

    def generate_sale_receipt_content(self, sale):
        """Generate HTML content for traditional sale receipt on A4 page."""
        try:
            content = f"""
            <div style="font-family: 'Courier New', monospace; width: 75mm; max-width: 75mm; margin: 0; margin-left: 20px; font-size: 12px; line-height: 1.0; letter-spacing: 0px; word-spacing: 0px;">
                <div style="text-align: center; border-bottom: 1px solid #000; padding-bottom: 8px; margin-bottom: 15px;">
                    <div style="font-size: 14px; font-weight: bold; margin-bottom: 5px;">🛒 SALE RECEIPT</div>
                    <div style="font-size: 9px; margin: 3px 0;">Sale ID: {sale.id}</div>
                    <div style="font-size: 9px; margin: 3px 0;">{sale.sale_date.strftime('%Y-%m-%d %H:%M')}</div>
                    <div style="font-size: 9px; margin: 3px 0;">Customer: {sale.customer.name if sale.customer else 'Walk-in Customer'}</div>
                    <div style="font-size: 9px; margin: 3px 0;">Payment: {sale.payment_method}</div>
                </div>
                
                <div style="margin-bottom: 15px;">
                    <div style="font-size: 11px; font-weight: bold; margin-bottom: 8px; text-align: center;">📋 SALE ITEMS:</div>
            """
            
            # Get sale items
            sale_items = self.session.query(SaleItem).filter_by(sale_id=sale.id).all()
            for item in sale_items:
                content += f"""
                <div style="border-bottom: 1px solid #ccc; padding: 5px;">
                    <div style="font-weight: bold; font-size: 10px;">{item.product.name}</div>
                    <div style="font-size: 9px; margin: 2px 0;">
                        Qty: {item.quantity} × Rs. {item.unit_price:.2f} = Rs. {item.total_price:.2f}
                    </div>
                </div>
                """
            
            content += f"""
                </div>
                
                <div style="border-top: 1px solid #000; padding-top: 10px; margin-top: 15px;">
                    <div style="font-size: 11px; margin: 5px 0;">Total Amount: Rs. {sale.total_amount:.2f}</div>
                    <div style="font-size: 11px; margin: 5px 0;">Received Amount: Rs. {sale.received_amount:.2f}</div>
                    <div style="font-size: 11px; margin: 5px 0;">Change: Rs. {sale.change:.2f}</div>
                    </div>
                
                <div style="text-align: center; margin-top: 15px; font-size: 9px; color: #666;">
                    Thank you for your purchase!
                </div>
            </div>
            """
            
            return content
        except Exception as e:
            self.logger.exception(f"Failed to generate sale receipt content: {e}")
            return f"<p>Error generating receipt: {e}</p>"

    def display_status(self, message: str, status_type: str = "info"):
        """
        Display a message in the status_label with appropriate styling.

        :param message: The message to display.
        :param status_type: The type of message ('error', 'success', 'confirmation', 'info').
        """
        if status_type == "error":
            self.status_label.setStyleSheet("""
                QLabel#status_label {
                    background-color: #f8d7da;
                    color: #721c24;
                    border: 1px solid #f5c6cb;
                    padding: 10px;
                    border-radius: 4px;
                }
            """)
        elif status_type == "success":
            self.status_label.setStyleSheet("""
                QLabel#status_label {
                    background-color: #d4edda;
                    color: #155724;
                    border: 1px solid #c3e6cb;
                    padding: 10px;
                    border-radius: 4px;
                }
            """)
        elif status_type == "confirmation":
            self.status_label.setStyleSheet("""
                QLabel#status_label {
                    background-color: #cce5ff;
                    color: #004085;
                    border: 1px solid #b8daff;
                    padding: 10px;
                    border-radius: 4px;
                }
            """)
        else:
            # Default to 'info' styling
            self.status_label.setStyleSheet("""
                QLabel#status_label {
                    background-color: #fff3cd;
                    color: #856404;
                    border: 1px solid #ffeeba;
                    padding: 10px;
                    border-radius: 4px;
                }
            """)
        self.status_label.setText(message)


    def prev_page(self):
        """Navigate to the previous page."""
        if self.current_page > 1:
            self.current_page -= 1
            self.load_sales_history()

    def next_page(self):
        """Navigate to the next page."""
        if self.current_page < self.total_pages:
            self.current_page += 1
            self.load_sales_history()

    def jump_to_page(self):
        """Jump to a specific page entered by the user."""
        try:
            page = self.jump_page_spinbox.value()
            if 1 <= page <= self.total_pages:
                self.current_page = page
                self.load_sales_history()
            else:
                QMessageBox.warning(self, "Input Error", f"Enter a page number between 1 and {self.total_pages}.")
        except Exception as e:
            self.logger.exception("Failed to jump to the specified page.")
            QMessageBox.critical(self, "Error", f"Failed to jump to the specified page: {e}")



