from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import os
import logging
from logging.handlers import RotatingFileHandler
from math import ceil
from datetime import datetime
import smtplib
from sqlite3 import IntegrityError
import threading
from googletrans import Translator
from PyQt5.QtGui import (
     QKeySequence, QIcon, QColor, QDoubleValidator, QFont, QTextDocument,QFontMetrics
)
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QComboBox, QFileDialog, QTableWidget, QTableWidgetItem, QMessageBox, QTextEdit,
    QLineEdit, QHeaderView, QInputDialog, QGroupBox, QGridLayout, QSizePolicy,QFormLayout,QDialog,
    QScrollArea, QCheckBox, QCompleter, QShortcut, QDialogButtonBox, QMessageBox, QRadioButton, QHBoxLayout
)
from PyQt5.QtPrintSupport import QPrinterInfo, QPrinter
from PyQt5.QtCore import QSizeF, Qt, QTimer, pyqtSignal, QThread, QEvent,QObject

from requests import Session
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import SQLAlchemyError

# Import your SQLAlchemy models
from models import (
    Bank, BankTransaction, Product, RegisterSession, RegisterSessionStatus, Sale, SaleItem, Customer,
    CreditTransaction, CompanyDetails, UnitTypeEnum, User, Base, Category
)
from .register_view import RegisterView

# Configure Logging
LOG_DIR = 'logs'
LOG_FILE = os.path.join(LOG_DIR, 'sales_view.log')
os.makedirs(LOG_DIR, exist_ok=True)

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = RotatingFileHandler(LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=2)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

  # Replace with your actual printer name
STATUS_TYPES = {
    "error": """
        QLabel#status_label {
            background-color: #f8d7da;
            color: #721c24;
            border: 1px solid #f5c6cb;
            padding: 6px;
            border-radius: 4px;
        }
    """,
    "success": """
        QLabel#status_label {
            background-color: #d4edda;
            color: #155724;
            border: 1px solid #c3e6cb;
            padding: 8px;
            border-radius: 4px;
        }
    """,
    "confirmation": """
        QLabel#status_label {
            background-color: #cce5ff;
            color: #004085;
            border: 1px solid #b8daff;
            padding: 8px;
            border-radius: 4px;
        }
    """,
    "info": """
        QLabel#status_label {
            background-color: #fff3cd;
            color: #856404;
            border: 1px solid #ffeeba;
            padding: 8px;
            border-radius: 4px;
        }
    """
}




class CustomLineEditF(QLineEdit):
    def keyPressEvent(self, event):
        parent_table = self.parentWidget()  # Get the parent table widget
        if event.key() in (Qt.Key_Left, Qt.Key_Right):
            # Intercept the left and right arrow keys
            if isinstance(parent_table, CustomCartTable):
                parent_table.keyPressEvent(event)  # Delegate the event to the parent table
        else:
            # For other keys, retain the default behavior
            super().keyPressEvent(event)

from PyQt5.QtWidgets import QTableWidget, QTableWidgetItem
from PyQt5.QtCore import Qt

class NoScrollComboBox(QComboBox):
    def wheelEvent(self, event):
        # Ignore the wheel event to disable scrolling behavior
        event.ignore()
class ArrowKeyEventFilter(QObject):
    def __init__(self, table_widget):
        super().__init__()
        self.table_widget = table_widget

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Left:
                self.table_widget.navigate_left()
                return True  # Event handled
            elif event.key() == Qt.Key_Right:
                self.table_widget.navigate_right()
                return True  # Event handled
        return False  # Pass the event to the widget

class CustomLineEditWithDropdown(QLineEdit):
    def __init__(self, options=None, simple_options=None, parent=None, mode="Name"):
        super().__init__(parent)
        self.setPlaceholderText("Type or select an option")
        
        self.options = options if options else []
        self.simple_options = simple_options if simple_options else []
        self.mode = mode  # Mode to control whether "Name" or "Formula" comes first
        completer = QCompleter(self.options)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        completer.setCompletionMode(QCompleter.PopupCompletion)
        list_view = completer.popup()
        list_view.setFont(QFont("Arial", 12))  # Set font size for the dropdown
        list_view.setStyleSheet("QListView { min-width: 600px; max-width: 800px; }")  # Adjust dropdown size
        self.setCompleter(completer)
        

        

    def filter_dropdown(self):
        filter_text = self.text().lower()  # Convert to lowercase for case-insensitive search
        filtered_options = []

        for option in self.options:
            parts = option.split(' - ')
            if len(parts) == 2:
                formulation, product = parts
            else:
                formulation, product = "", parts[0]

            if self.mode == "Name":
                if filter_text in product.lower():
                    filtered_options.append(option)
            else:
                if filter_text in formulation.lower() or filter_text in product.lower():
                    filtered_options.append(option)


    def focusInEvent(self, event):
        super().focusInEvent(event)
        if self.text() == "":
            self.clear()

    def set_selected_product(self, display_text):
        if display_text in self.options:
            index = self.options.index(display_text)
            self.setText(self.simple_options[index])  # Display only the product name
        else:
            self.setText(display_text)  # Display only the product name



class CustomCartTable(QTableWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setColumnCount(7)  # Number of columns in your table
        self.setHorizontalHeaderLabels([
            "Product", "Quantity", "Discount (%)", "Unit Type", 
            "Sale Price", "Total Price", "Actions"
        ])
        
        # Initialize the event filter
        self.arrow_key_filter = ArrowKeyEventFilter(self)

    def navigate_left(self):
        current_row = self.currentRow()
        current_column = self.currentColumn()
        editable_columns = [0, 1, 2, 3]  # Editable columns

        target_column = current_column - 1
        while target_column >= 0 and target_column not in editable_columns:
            target_column -= 1

        if target_column >= 0:
            self.setCurrentCell(current_row, target_column)
            self.focus_widget(current_row, target_column)

    def navigate_right(self):
        current_row = self.currentRow()
        current_column = self.currentColumn()
        editable_columns = [0, 1, 2, 3]  # Editable columns

        target_column = current_column + 1
        while target_column < self.columnCount() and target_column not in editable_columns:
            target_column += 1

        if target_column < self.columnCount():
            self.setCurrentCell(current_row, target_column)
            self.focus_widget(current_row, target_column)
        

    def focus_widget(self, row, column):
        """Focus on the widget in the specified cell, if any."""
        widget = self.cellWidget(row, column)
        if widget:
            widget.setFocus()
            if isinstance(widget, QComboBox):
                widget.showPopup()  # Show the combo box dropdown
            elif isinstance(widget, QLineEdit):
                widget.selectAll()  # Select all text in the line edit

    def keyPressEvent(self, event):
        # Handle Up and Down arrow keys for row navigation
        if event.key() in (Qt.Key_Up, Qt.Key_Down):
            current_row = self.currentRow()
            current_column = self.currentColumn()
            next_row = current_row - 1 if event.key() == Qt.Key_Up else current_row + 1
            if 0 <= next_row < self.rowCount():
                self.setCurrentCell(next_row, current_column)
                self.focus_widget(next_row, current_column)
            return  # Event handled
        else:
            super().keyPressEvent(event)

class CustomLineEditF(QLineEdit):
    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right):
            self.parentWidget().keyPressEvent(event)
        else:
            super().keyPressEvent(event)

class CustomComboBox(QComboBox):
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Up:
            current_index = self.currentIndex()
            if current_index > 0:
                self.setCurrentIndex(current_index - 1)
                self.activated.emit(current_index - 1)
        elif event.key() == Qt.Key_Down:
            current_index = self.currentIndex()
            if current_index < self.count() - 1:
                self.setCurrentIndex(current_index + 1)
                self.activated.emit(current_index + 1)
        elif event.key() in (Qt.Key_Left, Qt.Key_Right):
            parent_table = self.parentWidget()
            if isinstance(parent_table, CustomCartTable):
                parent_table.keyPressEvent(event)
        else:
            super().keyPressEvent(event)
from PyQt5.QtCore import pyqtSignal, QObject

class PaymentViaBankDialog(QDialog):
    # Define a signal to send the payment amount back

    def __init__(self, session: Session, customer=None,total_payables=None,parent=None):
        super().__init__(parent)
        self.session = session
        self.total_payables=total_payables
        self.customer = customer  # Store the customer
        self.ammmount = 0.0
        self.bank_ids=0
        self.setWindowTitle("Bank Payments")
        self.setMinimumSize(400, 300)

        self.init_ui()

    def init_ui(self):
        """Initialize the UI for payment dialog."""
        layout = QVBoxLayout(self)
        self.setStyleSheet("""
            QDialog {
                background-color: #f9f9f9;
                border-radius: 8px;
            }
            QLabel {
                color: #34495e;
                font-size: 12px;
            }
            QLineEdit, QComboBox {
                background-color: #ffffff;
                border: 1px solid #dcdcdc;
                padding: 8px;
                font-size: 14px;
                border-radius: 4px;
            }
            QDialogButtonBox QPushButton {
                background-color: #3498db;
                color: white;
                padding: 8px 16px;
                font-size: 14px;
                border-radius: 4px;
            }
            QDialogButtonBox QPushButton:hover {
                background-color: #2980b9;
            }
        """)

        # Title
        title_label = QLabel("Banks Payments")
        title_label.setFont(QFont("Arial", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        # Form Layout
        form_layout = QFormLayout()
        
        self.payment_methods_combo = QComboBox()
        self.payment_methods_combo.addItems(["Bank"])
        self.payment_methods_combo.setEditable(False)
        #self.payment_methods_combo.currentIndexChanged.connect(self.update_method_selection)
        form_layout.addRow("Method:", self.payment_methods_combo)
        
        # Bank Selection ComboBox
        self.bank_combo = QComboBox()
        self.populate_banks()
        form_layout.addRow("Select Bank:", self.bank_combo)

        # Amount Input
        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("Enter Bank Transfer Payment Amount")
        form_layout.addRow("Amount to Pay:", self.amount_input)

        # Cash Amount (Hidden by default)
        #self.cash_input = QLineEdit()
        #self.cash_input.setPlaceholderText("Enter Cash Payment Amount")
        #self.cash_input.setVisible(False)
        #form_layout.addRow("Cash Amount:", self.cash_input)

        

        # Description Input (Optional)
        self.description_input = QLineEdit()
        self.description_input.setPlaceholderText("Optional payment details")
        form_layout.addRow("Description:", self.description_input)

        layout.addLayout(form_layout)

        # Dialog Buttons
        button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        button_box.accepted.connect(self.process_payment)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def populate_banks(self):
        """Populate the bank combo box with available banks."""
        banks = self.session.query(Bank).all()
        for bank in banks:
            self.bank_combo.addItem(f"{bank.name} (Balance: {bank.current_balance:.2f})", userData=bank)

    #def update_method_selection(self):
      #S  """Update the UI based on the selected payment method."""
      #  method = self.payment_methods_combo.currentText()

       # if method == "Bank + Cash":
        #    self.cash_input.setVisible(True)
            
        #elif method == "Bank + Credit":
         #   self.cash_input.setVisible(False)
           
        #else:
          #  self.cash_input.setVisible(False)
            

    def process_payment(self):
        """Process the payment via bank."""
        try:
            amount = float(self.amount_input.text())
           
            
            if amount <= 0:
                raise ValueError("Amount must be greater than 0.")

           

            description = self.description_input.text()
            selected_bank = self.bank_combo.currentData()

            if not selected_bank:
                QMessageBox.warning(self, "No Bank Selected", "Please select a bank for the transaction.")
                return
            #if self.payment_methods_combo.currentText() == "Bank + Credit":
               # if not self.customer :
                #    QMessageBox.warning(self, "Invalid Customer", "This payment method requires a valid customer.")
                #    return
                #credit_amount = self.total_payables-amount
                #self.customer.current_credit += credit_amount
                #QMessageBox.information(self, "Credit Successful", f"Credit of {credit_amount:.2f} for customer {self.customer.name}.")
            current_balance = selected_bank.current_balance
            selected_bank.current_balance += amount 
           
            
                
           
            
            # Check if "Bank + Credit" method is selected and ensure the customer is valid
            
            # Create a bank transaction record
            open_register = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            bank_transaction = BankTransaction(
                bank_id=selected_bank.id,
                register_id=open_register.id,
                via="sale",
                amount=amount,
                description=description or "Payment for sales",
                current_balance=current_balance,
                remaining_balance=selected_bank.current_balance
            )
            self.session.add(bank_transaction)
            self.bank_ids=selected_bank.id
            self.ammmount = amount  
            #self.cammmount=cash_amount
            #self.crammmount=credit_amount
            # Commit changes to the database
            self.session.commit()

            QMessageBox.information(self, "Payment Successful", f"Payment of {self.ammmount:.2f} made via {selected_bank.name}.")
            
            self.accept()

        except ValueError as ve:
            QMessageBox.warning(self, "Invalid Amount", str(ve))
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An error occurred during the payment process: {str(e)}")

    def get_payment_amount(self):
        """Return the processed payment amount."""
        return self.ammmount
    def get_bank_id(self):
        """Return the processed payment amount."""
        return self.bank_ids
    #def get_crpayment_amount(self):
        """Return the processed payment amount."""
      #  return self.crammmount




class SalesFormView(QWidget):
    data_changed = pyqtSignal()

    def __init__(self, session, main_window, user, register_view: RegisterView, sale: Sale = None, parent=None):
        super().__init__(parent)
        self.session = session
        self.main_window = main_window
        self.user = user
        self.register_view = register_view
        self.sale = sale
        self.original_credit=0.0
        self.cart = []
        self.previous_sale_data=None
        self.new_salle_date=[]
        self.bank_ids=None
        self.original_amount=0.0
        self.sale_ids=0
        self.logger = logger
        self.low_stock_threshold = 5
        self.last_sale_id = None
        self.open_sales_windows = []
        self.total_sales_profit = 0.0
        self.setWindowState(Qt.WindowMaximized) 
        self.setWindowIcon(QIcon('src/views/pics/ur.ico'))
        self.setWindowTitle("Professional POS Sales Panel")
        screen_geometry = QApplication.primaryScreen().availableGeometry()
        self.screen_width = screen_geometry.width()
        self.screen_height = screen_geometry.height()
        self.scale_factor = 1.0  # <--- Zoom factor starts at 1.0 (100%)

        # Load product data (always "Name - (Formulation or N/A)")
        self.initialize_product_data()
        self.installEventFilter(self)
        self.init_ui()
        self.setup_customer_combobox()
        
        if self.sale:
            self.load_existing_sale(self.sale)
        else:
            self.sale_id_input.setText("Auto-generated")

        self.setup_shortcuts()
        self.update_totals()
        
    def eventFilter(self, source, event):
        if event.type() == QEvent.KeyPress and source != self.cart_table:
            if event.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right):
                self.cart_table.setFocus()
                QApplication.sendEvent(self.cart_table, event)
                return True
        return super().eventFilter(source, event)

    def payment_method_changed(self):
        payment_method = self.payment_method_combo.currentText()
        if payment_method == "Credit":
            self.received_amount_input.setPlaceholderText("0")
        else:
            self.received_amount_input.setPlaceholderText("0")
       # self.logger.debug(f"Payment method changed to {payment_method}.")

    def load_sale_dialog(self):
        """Prompt the user to enter a Sale ID manually, then load it if valid."""
        try:
            # 1) Ask user for sale ID in a text input dialog
            sale_id_str, ok = QInputDialog.getText(self, "Load Sale", "Enter Sale ID:")

            # 2) If user pressed OK and typed something...
            if ok and sale_id_str:
                # Put it in the UI field (optional if you want to reflect it)
                self.sale_id_input.setText(sale_id_str)
                # Now attempt to search & load
                self.search_sale_by_id()

            else:
                # If user canceled or typed nothing, just do nothing (or show a message)
               # self.logger.info("User cancelled Sale ID input dialog.")
                return

        except Exception as e:
           # self.logger.exception(f"Error loading sale: {e}")
            QMessageBox.critical(self, "Error", f"Error loading sale: {e}")
            self.display_status("Failed to load the sale.", "error")
    
    
    def refresh_data(self):
        try:
            # Refresh the completer and product list
            self.setup_completer()

            for row in range(self.cart_table.rowCount()):
                product_input = self.cart_table.cellWidget(row, 0)  # Column 0 is Product
                if isinstance(product_input, CustomLineEditWithDropdown):
                    current_text = product_input.text()  # Use text() instead of currentText()
                    product_input.blockSignals(True)
                    product_input.options = self.product_list
                    product_input.simple_options = self.simple_product_list
                    
                    product_input.blockSignals(False)
                    product_input.setText(current_text)  # Restore the current text

            self.setup_customer_combobox()
            
            self.display_status("Data refreshed successfully.", "success")
           # self.logger.info("Product and Customer data refreshed.")
        except Exception as e:
           # self.logger.exception("Failed to refresh data.")
            QMessageBox.critical(self, "Error", f"Error refreshing data: {e}")
            self.display_status("Failed to refresh data.", "error")


    def setup_shortcuts(self):
        shortcuts = {
            "Alt+A": self.focus_product_selection_combo,
            "Alt+N": self.open_new_sale_window,
            "Alt+L": self.load_sale_dialog,
            "F5": self.rrefresh_data,
            "Alt+X": self.change_payment_method,
            "Alt+R": self.focus_cash_received_box,
            "Alt+C": self.focus_customer_selection_box,
            "Alt+S": self.process_payment,
            "Alt+D": self.remove_current_cart_row,
            "Alt+V": self.add_customer_directly,
            "Alt+P":self.check_uncheck_print
        }
        for key, func in shortcuts.items():
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(func)
    
    def remove_current_cart_row(self):
        current_row = self.cart_table.currentRow()
        if current_row != -1:  # Ensure a valid row is selected
            self.remove_cart_item(current_row)
    def focus_cash_received_box(self):
        self.received_amount_input.setFocus()
        self.received_amount_input.selectAll()
    def focus_cash_received_box_remarks(self):
        self.phone_number_input.setFocus()
        self.phone_number_input.selectAll()
       # self.logger.debug("Focus shifted to Received Amount input.")

    def focus_customer_selection_box(self):
        self.customer_search_bar.setFocus()
        self.customer_search_bar.lineEdit().selectAll()
       # self.logger.debug("Focus shifted to Customer selection ComboBox.")

    def change_payment_method(self):
        idx = (self.payment_method_combo.currentIndex() + 1) % self.payment_method_combo.count()
        self.payment_method_combo.setCurrentIndex(idx)
        self.display_status(f"Payment method changed to {self.payment_method_combo.currentText()}.", "confirmation")
       # self.logger.info(f"Payment method changed to {self.payment_method_combo.currentText()} via shortcut.")

        if self.payment_method_combo.currentText() == "Cash":
            self.received_amount_input.setPlaceholderText("Optional (Auto=Total)")
        elif self.payment_method_combo.currentText() in ("Credit", "Return"):
            self.received_amount_input.setPlaceholderText("Optional (Partial Cash)")

    def focus_product_selection_combo(self):
    # Ensure the cart has at least one row
        if self.cart_table.rowCount() == 0:
            self.add_cart_row()

        # Focus on the product combo in the first row
        product_combo = self.cart_table.cellWidget(0, 0)
        if product_combo:
            product_combo.setFocus()
           
                    #product_combo.clear()
       # self.logger.debug("Focus shifted to Product selection ComboBox.")

    def open_new_sale_window(self):
        try:
            # Check if the main window has a tab widget
            if not hasattr(self.main_window, 'tab_widget'):
                QMessageBox.critical(self, "Error", "Main window does not have a tab widget.")
               # self.logger.error("Failed to add new sale tab: Tab widget not found in main window.")
                return

            # Get the current number of tabs in the tab widget
            current_tab_count = self.main_window.tab_widget.count()

            # Check if the maximum limit of 10 tabs has been reached
            if current_tab_count >= 20:
                QMessageBox.warning(self, "Limit Reached", "You can open a maximum of 10 Sale Panels at a time.")
               # self.logger.warning("Attempted to open a new tab when the limit of 10 tabs was reached.")
                return

            # Create a new SalesFormView instance
            new_sale_tab = SalesFormView(self.session, self.main_window, self.user, self.register_view)

            # Add the new tab to the tab widget
            self.main_window.tab_widget.addTab(new_sale_tab, f"Sale Panel {current_tab_count + 1}")
            self.main_window.tab_widget.setCurrentWidget(new_sale_tab)
            self.main_window.status_bar.showMessage(f"New Sale Panel {current_tab_count + 1} opened.", 5000)
           # self.logger.info(f"Opened new sale tab: Sale Panel {current_tab_count + 1}.")
        except Exception as e:
           # self.logger.exception(f"Failed to open new sales tab: {e}")
            QMessageBox.critical(self, "Error", f"Error opening new sales tab: {e}")

    def initialize_product_data(self):
        """ 
        Load all products but store them as "Product Name" for display purposes.
        Only the product name will be shown when selected.
        """
        # Get selected category
        selected_category_id = self.category_combo.currentData() if hasattr(self, 'category_combo') else None
        
        # Build query based on category selection
        query = self.session.query(Product).join(Product.formulation, isouter=True)
        if selected_category_id:
            query = query.filter(Product.category_id == selected_category_id)
        
        self.products = query.all()
        self.product_dict = {}
        self.product_list = []  # Only product name display
        self.simple_product_list = []  # Simple product names
        
        for product in self.products:
            company_name= ", ".join([s.name for s in product.suppliers]) if product.suppliers else "N/A"
            
            
            display_text = f"{product.name} - {company_name}"  # Only product name for Name mode
            self.product_dict[display_text] = product
            self.product_list.append(display_text)
            self.simple_product_list.append(product.name)
        
       # self.logger.debug("Product data initialized with only Name.")

    def initialize_product_dataf(self):
        """ 
        Load all products but store them as "Formula - Product Name" for display purposes.
        """
        # Get selected category
        selected_category_id = self.category_combo.currentData() if hasattr(self, 'category_combo') else None
        
        # Build query based on category selection
        query = self.session.query(Product).join(Product.formulation, isouter=True)
        if selected_category_id:
            query = query.filter(Product.category_id == selected_category_id)
        
        self.products = query.all()
        self.product_dict = {}
        self.product_list = []  # For the formula - product name display
        self.simple_product_list = []  # Simple product names
        
        for product in self.products:
            if product.translated_name :
                company_name= ", ".join([s.name for s in product.suppliers]) if product.suppliers else "N/A"
                display_text = f"{product.translated_name} - {product.name} -{company_name}"
            else:
                company_name= ", ".join([s.name for s in product.suppliers]) if product.suppliers else "N/A"
                display_text = f"{product.name} - {company_name}"
            self.product_dict[display_text] = product
            self.product_list.append(display_text)
            self.simple_product_list.append(product.name)
        
       # self.logger.debug("Product data initialized with Formula + Name or Name only.")
    
    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setSpacing(int(self.screen_height * 0.005))  # 1% of screen height for spacing
        main_layout.setContentsMargins(
            int(self.screen_width * 0),  # 2% of screen width
            int(self.screen_height * 0),  # 2% of screen height
            int(self.screen_width * 0),
            int(self.screen_height * 0)
        )

        self.setLayout(main_layout)
        self.setStyleSheet("""
            QWidget { 
                font-family: 'Segoe UI', Arial; 
                font-size: 12px; 
                background-color: #f7f9fc; 
            }
            QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit {
                padding: 6px;
                border: 1px solid #c3c5c7;
                border-radius: 4px;
                background-color: #fff;
                color:rgb(1, 1, 1);
                font-size: 16px;
            }
            QPushButton {
                background-color: #4A637B;  
                color: white;
                padding: 8px 16px;
                border: none;
                border-radius: 4px;
                font-size: 12px;  
            }
            QComboBox::drop-down {
                border: 0px;
                width: 0px;
            }
            QPushButton:hover {
                background-color: #0056b3;  
            }
            QLabel {
                font-weight: bold;
                color: #333;  
            }
            QTableWidget {
                border: 1px solid #dee2e6;
                gridline-color: #dee2e6;
                background-color: #fff;
                alternate-background-color: #f8f9fa;
                font-size: 14px;
            }
            QTableWidget QHeaderView::section {
                background-color: #343a40;  
                color: white;
                font-size: 12px;
                font-weight: bold;
                padding: 8px;
                border: none;
            }
            QTableWidget::item:selected {
                background-color: #d0e7ff;
                color: black;
            }
            QGroupBox {
                font-weight: bold;
                border: 1px solid #ced4da;
                border-radius: 5px;
                margin-top: 7px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 7px;
                top: -7px;
                padding: 0 5px;
                background-color: #f7f9fc;
            }
        """)

        # ---- Remove any "Search Mode" UI or references ----

        # Sale ID Row
        self.search_mode_combo = QComboBox()
        self.search_mode_combo.addItems(["Name", "code"])
        self.search_mode_combo.currentIndexChanged.connect(self.setup_completer)
        sale_id_layout = QHBoxLayout()
        sale_id_label = QLabel("Sale ID:")
        self.sale_id_input = QLineEdit()
        self.sale_id_input.setPlaceholderText("Auto-generated")
        self.sale_id_input.setReadOnly(True)
        self.sale_id_input.setText("Auto-generated")
        self.sale_id_input.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        

        btn_customer = QPushButton("Add Customer")
        btn_customer.clicked.connect(self.add_customer_directly)
        
        btn_refresh = QPushButton("Refresh")
        btn_refresh.clicked.connect(self.rrefresh_data)

        btn_load_sale = QPushButton("Load Sale")
        btn_load_sale.clicked.connect(self.load_sale_dialog)

        btn_open_new_sale = QPushButton("Open New Sale")
        btn_open_new_sale.setMinimumHeight(int(self.screen_height * 0.01))  # Button height = 5% of screen height

        btn_open_new_sale.clicked.connect(self.open_new_sale_window)
        
        sale_id_layout.addWidget(self.search_mode_combo)
        sale_id_layout.addWidget(sale_id_label)
        sale_id_layout.addWidget(self.sale_id_input)
        sale_id_layout.addWidget(btn_refresh)
        sale_id_layout.addWidget(btn_load_sale)
        sale_id_layout.addWidget(btn_open_new_sale)
        sale_id_layout.addWidget(btn_customer)
        
        btn_zoom_in = QPushButton("+")
        #btn_zoom_in.setFixedSize(30, 30)
        btn_zoom_in.setToolTip("Zoom In")
        btn_zoom_in.clicked.connect(self.zoom_in)

        btn_zoom_out = QPushButton("-")
        #btn_zoom_out.setFixedSize(30, 30)
        btn_zoom_out.setToolTip("Zoom Out")
        btn_zoom_out.clicked.connect(self.zoom_out)

        sale_id_layout.addWidget(btn_zoom_in)
        sale_id_layout.addWidget(btn_zoom_out)

        main_layout.addLayout(sale_id_layout)
        row_height = int(self.screen_height * 0.05)  # Each row is 5% of screen height
            # Header Section with Customer Selection
        # Header Section with Customer Selection
        header_layout = QHBoxLayout()

        customer_label = QLabel("Customer:")
        self.customer_search_bar = QComboBox()
        self.customer_search_bar.setEditable(True)
        self.customer_search_bar.setInsertPolicy(QComboBox.NoInsert)
        self.customer_search_bar.setPlaceholderText("Select or type to search customer")

        # Populate the combo box with customer names in "Name / Phone / Address" format
        try:
            customers = self.session.query(Customer).all()
            self.customer_names = ["Walk-in Customer"]  # Initialize with default option

            # Store a dictionary to map display format back to customer name
            self.customer_map = {}

            # Format: Name / Phone / Address
            for customer in customers:
                name = customer.name or "N/A"
                phone = customer.phone or "N/A"
                address = customer.address or "N/A"
                formatted_display = f"{name} / {phone} / {address}"
                self.customer_names.append(formatted_display)
                self.customer_map[formatted_display] = name  # Map full format to name

            # Populate the combo box
            self.customer_search_bar.addItems(self.customer_names)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to fetch customer data: {e}")
            self.customer_names = ["Walk-in Customer"]

        # Set up a custom QCompleter
        completer = QCompleter(self.customer_names, self.customer_search_bar)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        completer.setCompletionMode(QCompleter.PopupCompletion)
        self.customer_search_bar.setCompleter(completer)

        # Connect signals
        self.customer_search_bar.lineEdit().editingFinished.connect(self.update_customer_name)
        self.customer_search_bar.currentIndexChanged.connect(self.handle_selection)
                    
        self.customer_search_bar.lineEdit().returnPressed.connect(self.update_to_name_and_populate_details)
        self.customer_search_bar.currentIndexChanged.connect(self.update_to_name_and_populate_details)
        btn_add_customer = QPushButton("Add Customer")
        btn_add_customer.clicked.connect(self.add_customer_directly)

        header_layout.addWidget(customer_label)
        header_layout.addWidget(self.customer_search_bar, stretch=2)
        phone_number_label = QLabel("Remark")
        self.phone_number_input = QLineEdit()
        self.phone_number_input.setPlaceholderText("Enter information here")
        self.phone_number_input.returnPressed.connect( self.focus_product_selection_combo)
        self.phone_number_input.setMaxLength(100)
        header_layout.addWidget(phone_number_label)
        header_layout.addWidget(self.phone_number_input)
        self.phone_number_input.setMinimumWidth(700)  # Set minimum width to 400 pixels


        main_layout.addLayout(header_layout)
        
        # Category Selection Section
        category_layout = QHBoxLayout()
        category_label = QLabel("Category:")
        self.category_combo = QComboBox()
        self.category_combo.addItem("All Categories", None)
        
        # Populate categories
        try:
            categories = self.session.query(Category).order_by(Category.name).all()
            for category in categories:
                self.category_combo.addItem(category.name, category.id)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to fetch category data: {e}")
        
        # Connect category change to refresh products
        self.category_combo.currentIndexChanged.connect(self.on_category_changed)
        
        category_layout.addWidget(category_label)
        category_layout.addWidget(self.category_combo)
        category_layout.addStretch()  # Add stretch to push category selection to the left
        
        main_layout.addLayout(category_layout)
        # Customer Details Box
        self.customer_details_group = QGroupBox()
        self.customer_details_group.setStyleSheet("font-size: 12px; font-weight: bold;")
        customer_details_layout = QGridLayout()

        self.customer_name_label = QLabel("Name: N/A")
        self.customer_phone_label = QLabel("Phone: N/A")
        
        self.customer_address_label = QLabel("Address: N/A")
        self.customer_credit_label = QLabel("Current Credit: RS 0.00")

        customer_details_layout.addWidget(self.customer_name_label, 0, 0)
        customer_details_layout.addWidget(self.customer_phone_label, 0, 1)
        customer_details_layout.addWidget(self.customer_address_label, 1, 0)
        customer_details_layout.addWidget(self.customer_credit_label, 1, 1)

        self.customer_details_group.setLayout(customer_details_layout)
        main_layout.addWidget(self.customer_details_group)

                # Add back and front arrow buttons
        btn_back = QPushButton("<←")  # Back Arrow
        btn_back.setToolTip("Load Previous Sale")
        btn_back.clicked.connect(self.load_previous_sale_id)

        btn_next = QPushButton("→>")  # Front Arrow
        btn_next.setToolTip("Load Next Sale")
        btn_next.clicked.connect(self.load_next_sale_id)

        # Add these buttons along with the "Add Customer" button
        header_layout.addWidget(btn_back)  # Add Back Arrow Button
        header_layout.addWidget(btn_next)  # Add Front Arrow Button
        #header_layout.addWidget(btn_add_customer)  # Existing Add Customer Button


        ''''
        # Pricing and Tax Section
        price_tax_group = QGroupBox()
        price_tax_group.setMaximumHeight(int(self.screen_height * 0.1))  # 5% of the screen height

        price_tax_layout = QHBoxLayout()  # Change to QHBoxLayout for single-line layout
        price_tax_layout.setSpacing(0)
        


        tax_label = QLabel("Global Tax:")
        self.global_tax_input = QLineEdit()
        self.global_tax_input.setValidator(QDoubleValidator(0.0, 1000000.0, 2))
        self.global_tax_input.setText("0.00")
        self.global_tax_input.setMaximumWidth(100)
        self.global_tax_input.returnPressed.connect(self.update_totals)

        self.tax_type_combo = QComboBox()
        self.tax_type_combo.addItems(["Percentage", "Fixed Amount"])
        self.tax_type_combo.currentIndexChanged.connect(self.update_totals)

        overall_discount_label = QLabel("Overall Discount:")
        self.overall_discount_input = QLineEdit()
        self.overall_discount_input.setValidator(QDoubleValidator(0.0, 100.0, 2))
        self.overall_discount_input.setText("0.00")
        self.overall_discount_input.setMaximumWidth(100)

        self.discount_type_combo = QComboBox()
        self.discount_type_combo.addItems(["Percentage", "Fixed Amount"])
        self.discount_type_combo.currentIndexChanged.connect(self.update_totals)

        self.btn_update_discount = QPushButton("Update")
        self.btn_update_discount.clicked.connect(self.apply_global_discount)

        # Add widgets to the single-line layout
        price_tax_layout.addWidget(tax_label)
        price_tax_layout.addWidget(self.global_tax_input)
        price_tax_layout.addWidget(self.tax_type_combo)
        price_tax_layout.addWidget(overall_discount_label)
        price_tax_layout.addWidget(self.overall_discount_input)
        price_tax_layout.addWidget(self.discount_type_combo)
        price_tax_layout.addWidget(self.btn_update_discount)

        price_tax_group.setLayout(price_tax_layout)
        main_layout.addWidget(price_tax_group)'''

        # Cart and Product Details Section
        cart_product_layout = QHBoxLayout()

        cart_group = QGroupBox()
       # cart_group.setMaximumHeight(int(self.screen_height * 0.6))
        cart_layout = QVBoxLayout()

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)

        self.cart_table = CustomCartTable()
        self.setup_cart_table()
        self.cart_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        scroll_area.setWidget(self.cart_table)
        self.cart_table.setColumnWidth(0, 250)
        self.cart_table.verticalHeader().setDefaultSectionSize(row_height)

       # self.cart_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        
        cart_layout.addWidget(scroll_area)
        cart_group.setLayout(cart_layout)
        cart_product_layout.addWidget(cart_group, 3)

        product_details_group = QGroupBox()
        product_details_layout = QVBoxLayout()
       # product_details_group.setMaximumHeight(int(self.screen_height * 0.6)) 
        self.product_details_table = QTableWidget()
        self.product_details_table.setRowCount(13)
        self.product_details_table.setColumnCount(2)
        self.product_details_table.setHorizontalHeaderLabels(["Field", "Value"])
        self.product_details_table.verticalHeader().setVisible(False)
        self.product_details_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.product_details_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.product_details_table.setSelectionMode(QTableWidget.NoSelection)
        self.product_details_table.setFocusPolicy(Qt.NoFocus)

        fields = [
            "Code", "Name", "Category" ,"Shelf","Company", "Pack Size",
            "Purchase Price (Pack)", "Sale Price (Pack)",
            "Purchase Price (Single)", "Sale Price (Single)",
            "Stock (Pack)", "Stock (Single)","Total Stock"
        ]
        
        for i, field in enumerate(fields):
            self.product_details_table.setItem(i, 0, QTableWidgetItem(field))
            self.product_details_table.setItem(i, 1, QTableWidgetItem("N/A"))
        product_details_layout.addWidget(self.product_details_table)
        product_details_group.setLayout(product_details_layout)
        cart_product_layout.addWidget(product_details_group, 1)

        main_layout.addLayout(cart_product_layout)
        # Payment and Totals Section
        payment_sections_layout = QHBoxLayout()
        payment_group = QGroupBox()
        payment_group.setMaximumHeight(int(self.screen_height * 0.2)) 
        payment_layout = QGridLayout()
        payment_layout.setSpacing(0)

        received_amount_label = QLabel("Received Amount:")
        self.received_amount_input = QLineEdit()
        self.received_amount_input.setText("0")
        self.received_amount_input.setValidator(QDoubleValidator(0.0, 1000000000.0, 2))
      
        self.received_amount_input.returnPressed.connect(self.process_payment)
        self.received_amount_input.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

        payment_method_label = QLabel("Payment Method:")
        self.payment_method_combo = QComboBox()
        self.payment_method_combo.addItems(["Cash", "Credit", "Online","Return"])
        self.payment_method_combo.currentIndexChanged.connect(self.payment_method_changed)
        self.payment_method_combo.setEditable(False)

        btn_process_payment = QPushButton("Process Payment")
        btn_process_payment.clicked.connect(self.process_payment)

        payment_layout.addWidget(received_amount_label, 0, 0)
        payment_layout.addWidget(self.received_amount_input, 0, 1)
        payment_layout.addWidget(payment_method_label, 1, 0)
        payment_layout.addWidget(self.payment_method_combo, 1, 1)
        payment_layout.addWidget(btn_process_payment, 2, 0, 1, 2)
        payment_group.setLayout(payment_layout)
        payment_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        payment_sections_layout.addWidget(payment_group, stretch=2)

        totals_group = QGroupBox()
        totals_group.setMaximumHeight(int(self.screen_height * 0.2)) 
        totals_layout = QVBoxLayout()
        totals_font = QFont("Segoe UI", 14, QFont.Bold)  # Adjust font size for better scaling

        self.total_before_discount_label = QLabel("Total Before Discount: RS 0.00")
        self.total_before_discount_label.setFont(totals_font)

        self.total_discount_label = QLabel("Total Discount: RS 0.00")
        self.total_discount_label.setFont(totals_font)

      #  self.total_tax_label = QLabel("Total Tax: RS 0.00")
       # self.total_tax_label.setFont(totals_font)

        totals_layout.addWidget(self.total_before_discount_label)
        totals_layout.addWidget(self.total_discount_label)
      #  totals_layout.addWidget(self.total_tax_label)
        totals_group.setLayout(totals_layout)
        totals_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        payment_sections_layout.addWidget(totals_group, stretch=2)

        total_payable_group = QGroupBox()
        total_payable_group.setMaximumHeight(int(self.screen_height * 0.2)) 
        total_payable_layout = QVBoxLayout()

        self.total_payable_label = QLabel("RS 0.00")  # Reduce font size for smaller screens
        self.total_payable_label.setFont(QFont("Segoe UI", int(self.screen_height * 0.05), QFont.Bold))  # Font size = 5% of height
        self.total_payable_label.setFixedHeight(int(self.screen_height * 0.08))  # Height = 8% of screen height

        self.total_payable_label.setAlignment(Qt.AlignCenter)
        self.total_payable_label.setFixedHeight(int(self.height() * 0.1))  # Cast to int # Reduced height
        self.total_payable_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.total_payable_label.setStyleSheet("""
            background-color: rgb(0, 0, 0);
            color: white;
            padding: 7px;
            border-radius: 7px;
            font-size: 36px;
        """)

        total_payable_layout.addWidget(self.total_payable_label, alignment=Qt.AlignCenter)
        total_payable_group.setLayout(total_payable_layout)
        total_payable_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        payment_sections_layout.addWidget(total_payable_group, stretch=3)

        receipt_options_group = QGroupBox()
        receipt_options_group.setMaximumHeight(int(self.screen_height * 0.2)) 
        receipt_options_layout = QGridLayout()
        receipt_options_layout.setSpacing(0)

        self.print_receipt_checkbox = QCheckBox("Print Receipt")
        self.print_receipt_checkbox.setChecked(False)

        self.save_receipt_checkbox = QCheckBox("Save Receipt as PDF")
        self.save_receipt_checkbox.setChecked(False)
        # Add this in the `receipt_options_group` section in your `init_ui` function
        #self.whatsapp_receipt_checkbox = QCheckBox("Send Receipt via WhatsApp")
        #self.whatsapp_receipt_checkbox.setChecked(False)

        # Add it under the receipt options
        #receipt_options_layout.addWidget(self.whatsapp_receipt_checkbox, 1, 0)
        self.deatils_checkbox = QCheckBox("Magic")
        self.deatils_checkbox.setChecked(False)
        self.wholesale_checkbox = QCheckBox("Whole salers")
        self.wholesale_checkbox.setChecked(False)


        receipt_options_layout.addWidget(self.print_receipt_checkbox, 0, 0)
        receipt_options_layout.addWidget(self.save_receipt_checkbox, 0, 1)
        receipt_options_layout.addWidget(self.deatils_checkbox, 1, 0)
        receipt_options_layout.addWidget(self.wholesale_checkbox, 1, 1)
        
       # receipt_options_layout.addWidget(customer_label, 2, 0)
       # receipt_options_layout.addWidget(self.customer_search_bar, 2, 1)
      #  receipt_options_layout.addWidget(self.current_credit_label, 3, 0, 1, 2)
        receipt_options_group.setLayout(receipt_options_layout)
        receipt_options_group.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        payment_sections_layout.addWidget(receipt_options_group, stretch=3)
        
        payment_sections_layout.addStretch()
        main_layout.addLayout(payment_sections_layout)

        self.status_label = QLabel("")
        self.status_label.setObjectName("status_label")
        self.status_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.status_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        main_layout.addWidget(self.status_label)
        self.setMinimumSize(int(self.screen_width * 0.8), int(self.screen_height * 0.8))  # Minimum 80% of screen
        self.resize(self.screen_width, self.screen_height)  # Start at full screen
        footer_layout = QHBoxLayout()

        
        
        # Initially add one empty row
        self.add_cart_row()
        QTimer.singleShot(100, self.focus_first_product_entry)
    
    def update_customer_name(self):
        """
        Update the QComboBox display to show only the customer name after selection.
        """
        display_text = self.customer_search_bar.currentText().strip()

        # Check if "Walk-in Customer" is selected
        if display_text == "Walk-in Customer":
            self.customer_search_bar.setEditText("Walk-in Customer")
            self.payment_method_combo.setCurrentText("Cash")  # Set to Cash for walk-in
            self.populate_customer_details()
            return

        # Get the customer name from the map and update the display
        customer_name = self.customer_map.get(display_text, display_text)
        self.customer_search_bar.setEditText(customer_name)  # Set QComboBox text to Name only

        # Populate customer details
        self.populate_customer_details()

    def load_previous_sale_id(self):
        """Load the previous Sale ID using the existing search_sale_by_id method."""
        try:
            # Check if a Sale ID is loaded
            current_sale_id = self.sale_id_input.text().strip()

            if current_sale_id == "Auto-generated" or not current_sale_id.isdigit():
                # If "Auto-generated", fetch the most recent Sale ID
                previous_sale = (
                    self.session.query(Sale)
                    .order_by(Sale.id.desc())
                    .first()
                )
                if previous_sale:
                    self.sale_id_input.setText(str(previous_sale.id))
                    self.search_sale_by_id()
                else:
                    QMessageBox.information(self, "No Sales Found", "No sales are available in the system.")
                return

            # Convert current Sale ID to integer and find the previous Sale
            current_sale_id = int(current_sale_id)
            previous_sale = (
                self.session.query(Sale)
                .filter(Sale.id < current_sale_id)
                .order_by(Sale.id.desc())
                .first()
            )

            if previous_sale:
                self.sale_id_input.setText(str(previous_sale.id))
                self.search_sale_by_id()
            else:
                QMessageBox.information(self, "No More Sales", "This is the first Sale ID.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error loading previous Sale ID: {e}")
    def update_product_details_table(self, product):
        try:
            code = product.translated_name if product.translated_name else "N/A"
            name = product.name if product.name else "N/A"
            category = product.category.name if product.category else "N/A"
            if product.formulation and product.formulation.name:
                formulation = product.formulation.name
                formulation_usage = product.formulation.description

            else:
                formulation = "N/A"
                formulation_usage = "N/A"
           
            supplier_name = "N/A"
            if product.suppliers:
               supplier_name = product.suppliers[0].name
            
            shelf = product.shelf.location_code if product.shelf else "N/A"
            pack_size = str(product.pack_size) if product.pack_size else "N/A"
            purchase_price_pack = f"{product.purchase_price_pack:.2f}" if product.purchase_price_pack else "N/A"
            sale_price_pack = f"{product.sale_price_pack:.2f}" if product.sale_price_pack else "N/A"
            purchase_price_single = f"{product.purchase_price_single:.2f}" if product.purchase_price_single else "N/A"
            sale_price_single = f"{product.sale_price_single:.2f}" if product.sale_price_single else "N/A"
            stock_pack = str(product.stock_pack) if product.stock_pack is not None else "0"
            stock_single = str(product.stock_single) if product.stock_single is not None else "0"
            expirary=str(product.expiry_date)  if product.expiry_date else "N/A"
            total_units=str(float(stock_pack)*float(pack_size) +float(stock_single))
            if self.deatils_checkbox.isChecked() :
                purchase_price_pack="N/A"
                purchase_price_single="N/A"
                
                
            details = [
                code, name,category, shelf,supplier_name, pack_size,
                purchase_price_pack, sale_price_pack,
                purchase_price_single, sale_price_single,
                stock_pack, stock_single,total_units
            ]
            for i, val in enumerate(details):
                self.product_details_table.setItem(i, 1, QTableWidgetItem(val))
           
            #usage_row_index = 14  # Index for "Usage" row
           # usage_item = self.product_details_table.item(usage_row_index, 1)  # Column 1 for "Value"
           # if usage_item:
            #    text = usage_item.text()  # Get the text content

                # Use QFontMetrics to calculate text height
            #    font_metrics = QFontMetrics(usage_item.font())
            #    cell_width = self.product_details_table.columnWidth(1)  # Width of the "Value" column
             #   text_height = font_metrics.boundingRect(0, 0, cell_width, 0, Qt.TextWordWrap, text).height()

                # Adjust the row height based on the calculated text height
                #self.product_details_table.setRowHeight(usage_row_index, int(text_height + 10))
        except Exception as e:
           # self.logger.exception(f"Error updating product details: {e}")
            QMessageBox.warning(self, "Error", f"Failed to update product details: {e}")

    def handle_selection(self):
        """
        Handle customer selection from the dropdown.
        """
        display_text = self.customer_search_bar.currentText().strip()

        if display_text == "Walk-in Customer":
            self.customer_name_label.setText("Name: N/A")
            self.customer_phone_label.setText("Phone: N/A")
            self.customer_address_label.setText("Address: N/A")
            self.customer_credit_label.setText("Current Credit: RS 0.00")
            self.payment_method_combo.setCurrentText("Cash")
        else:
            # Fetch customer details
            customer_name = self.customer_map.get(display_text, display_text)
            customer = self.session.query(Customer).filter(Customer.name.ilike(customer_name)).first()

            if customer:
                self.customer_name_label.setText(f"Name: {customer.name}")
                self.customer_phone_label.setText(f"Phone: {customer.phone or 'N/A'}")
                self.customer_address_label.setText(f"Address: {customer.address or 'N/A'}")
                self.customer_credit_label.setText(f"Current Credit: RS {customer.current_credit:.2f}")
                self.payment_method_combo.setCurrentText("Credit")
    def update_customer_name(self):
        """
        Update the QComboBox display to show only the customer name after selection.
        """
        display_text = self.customer_search_bar.currentText().strip()

        if display_text == "Walk-in Customer":
            self.customer_search_bar.setEditText("Walk-in Customer")
            self.populate_customer_details()
            return

        # Map full format back to the customer name
        customer_name = self.customer_map.get(display_text, display_text)
        self.customer_search_bar.setEditText(customer_name)  # Update text to show only the name

        # Populate customer details
        self.populate_customer_details()

    def update_to_name_and_populate_details(self):
        """
        Update ComboBox to show only the name, populate customer details,
        and shift focus to the product selection field.
        """
        try:
            # Extract the current text
            display_text = self.customer_search_bar.currentText().strip()

            # Extract only the Name part (before the first "/")
            customer_name = display_text.split('/')[0].strip()

            # Temporarily block signals to prevent infinite loops
            self.customer_search_bar.blockSignals(True)

            # Update the ComboBox to show only the extracted name
            self.customer_search_bar.setEditText(customer_name)

            # Unblock signals after editing
            self.customer_search_bar.blockSignals(False)

            # Call populate_customer_details to update the fields
            self.populate_customer_details()

            # Shift focus to the product selection field
            QTimer.singleShot(0, self.focus_cash_received_box_remarks)

        except Exception as e:
            # Handle any exceptions for debugging purposes
            QMessageBox.critical(self, "Error", f"Failed to update and populate: {e}")
            print(f"Error in update_to_name_and_populate_details: {e}")

    def populate_customer_details(self):
        """
        Fetch and display customer details based on the selected customer.
        """
        display_text = self.customer_search_bar.currentText().strip()

        if display_text == "Walk-in Customer":
            # Reset customer details if "Walk-in Customer" is selected
            self.customer_name_label.setText("Name: N/A")
            self.customer_phone_label.setText("Phone: N/A")
            self.customer_address_label.setText("Address: N/A")
            self.customer_credit_label.setText("Current Credit: RS 0.00")
            self.payment_method_combo.setCurrentText("Cash")  # Automatically set to "Cash" for walk-in customers
            return

        # Fetch the customer details based on the name
        customer = self.session.query(Customer).filter(Customer.name.ilike(display_text)).first()

        if customer:
            self.customer_name_label.setText(f"Name: {customer.name}")
            self.customer_phone_label.setText(f"Phone: {customer.phone or 'N/A'}")
            self.customer_address_label.setText(f"Address: {customer.address or 'N/A'}")
            self.customer_credit_label.setText(f"Current Credit: RS {customer.current_credit:.2f}")
            self.payment_method_combo.setCurrentText("Credit")  # Automatically set to "Credit" for selected customers


    def add_customer_directly(self):
        """Use the add_customer function from CustomerView."""
       
        self.setup_customer_combobox()  # Refresh customer combobox after adding a new customer

    def load_next_sale_id(self):
        """Load the next Sale ID using the existing search_sale_by_id method."""
        try:
            # Check if a Sale ID is loaded
            current_sale_id = self.sale_id_input.text().strip()

            if current_sale_id == "Auto-generated" or not current_sale_id.isdigit():
                # If "Auto-generated", fetch the first Sale ID
                next_sale = (
                    self.session.query(Sale)
                    .order_by(Sale.id.asc())
                    .first()
                )
                if next_sale:
                    self.sale_id_input.setText(str(next_sale.id))
                    self.search_sale_by_id()
                else:
                    QMessageBox.information(self, "No Sales Found", "No sales are available in the system.")
                return

            # Convert current Sale ID to integer and find the next Sale
            current_sale_id = int(current_sale_id)
            next_sale = (
                self.session.query(Sale)
                .filter(Sale.id > current_sale_id)
                .order_by(Sale.id.asc())
                .first()
            )

            if next_sale:
                self.sale_id_input.setText(str(next_sale.id))
                self.search_sale_by_id()
            else:
                # Current Sale ID is the last Sale ID
                QMessageBox.information(self, "End of Sales", "This is the last Sale ID. No more sales to load.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error loading next Sale ID: {e}")

    def apply_zoom(self):
        """
        Apply the current scale factor to the UI dynamically, maintaining the same stylesheet style.
        """
        # 1. Calculate the dynamic scale values
        font_size = self.scale_factor * 12  # Base font size is 12px
        input_font_size = self.scale_factor * 16  # Input fields' font size is 16px
        padding = self.scale_factor * 6  # Padding scales with zoom
        border_radius = self.scale_factor * 4  # Border radius scales with zoom

        # 2. Update the stylesheet with the scaled values
        self.setStyleSheet(f"""
            QWidget {{
                font-family: 'Segoe UI', Arial;
                font-size: {font_size}px;
                background-color: #f7f9fc; 
            }}
            QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit {{
                padding: {padding}px;
                border: 1px solid #c3c5c7;
                border-radius: {border_radius}px;
                background-color: #fff;
                color: rgb(1, 1, 1);
                font-size: {input_font_size}px;
            }}
            QPushButton {{
                background-color: #4A637B;  
                color: white;
                padding: {padding + 2}px {padding * 2}px;
                border: none;
                border-radius: {border_radius}px;
                font-size: {font_size}px;  
            }}
            QPushButton:hover {{
                background-color: #0056b3;  
            }}
            QLabel {{
                font-weight: bold;
                color: #333;
                font-size: {font_size}px;  
            }}
            QTableWidget {{
                border: 1px solid #dee2e6;
                gridline-color: #dee2e6;
                background-color: #fff;
                alternate-background-color: #f8f9fa;
                font-size: {font_size + 2}px;
            }}
            QTableWidget QHeaderView::section {{
                background-color: #343a40;  
                color: white;
                font-size: {font_size}px;
                font-weight: bold;
                padding: {padding + 2}px;
                border: none;
            }}
            QTableWidget::item:selected {{
                background-color: #d0e7ff;
                color: black;
            }}
            QGroupBox {{
                font-weight: bold;
                border: 1px solid #ced4da;
                border-radius: {border_radius}px;
                margin-top: 7px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: {padding}px;
                top: -{padding}px;
                padding: 0 {padding / 2}px;
                background-color: #f7f9fc;
            }}
        """)

        # 3. Adjust the cart table columns after zoom
        self.adjust_table_columns()

    def zoom_in(self):
        if self.scale_factor < 2.0:  # Example max zoom
            self.scale_factor += 0.1
            self.apply_zoom()

    def zoom_out(self):
        if self.scale_factor > 0.5:  # Example min zoom
            self.scale_factor -= 0.1
            self.apply_zoom()

    def adjust_table_columns(self):
        """
        Ensure cart table columns are always stretched.
        """
        if not hasattr(self, 'cart_table'):
            return

        header = self.cart_table.horizontalHeader()

        # Ensure columns stretch to fit the full width
        header.setSectionResizeMode(QHeaderView.Stretch)

    def setup_zoom_shortcuts(self):
        zoom_in_shortcut = QShortcut(QKeySequence("Ctrl++"), self)
        zoom_in_shortcut.activated.connect(self.zoom_in)

        zoom_out_shortcut = QShortcut(QKeySequence("Ctrl+-"), self)
        zoom_out_shortcut.activated.connect(self.zoom_out)

    def rrefresh_data(self):
        self.reset_form()
        self.refresh_data()

    def check_uncheck_print(self):
        """
        Toggle the state of the Print Receipt checkbox.
        If it's checked, uncheck it. If it's unchecked, check it.
        """
        if self.print_receipt_checkbox.isChecked():
            self.print_receipt_checkbox.setChecked(False)
        else:
            self.print_receipt_checkbox.setChecked(True)
    def setup_cart_table(self):
        # Updated column count and headers as per requirement
        self.cart_table.setColumnCount(7)
        self.cart_table.setHorizontalHeaderLabels([
            "Product", "Quantity", "Discount (%)", "Unit Type", "Sale Price", "Total Price", "Actions"
        ])

        self.cart_table.verticalHeader().setDefaultSectionSize(50)
        header = self.cart_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch) 
        header.setSectionResizeMode(0, QHeaderView.Fixed) # Product column
        self.cart_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.cart_table.setSelectionMode(QTableWidget.SingleSelection)
        self.cart_table.setWordWrap(True)
        self.cart_table.setEditTriggers(QTableWidget.NoEditTriggers)
       # self.logger.debug("Cart table setup completed with updated columns.")
    
    def focus_first_product_entry(self):
        if self.cart_table.rowCount() > 0:
            product_combo = self.cart_table.cellWidget(0, 0)
            if product_combo:
                product_combo.setFocus()
            #    product_combo.clear()
               # self.logger.debug("Focus set to the first product entry.")
        else:
            self.add_cart_row()
            product_combo = self.cart_table.cellWidget(0, 0)
            if product_combo:
                product_combo.setFocus()
             #   product_combo.clear()
               # self.logger.debug("No rows in cart, added a row and set focus.")

    def setup_customer_combobox(self):
        try:
            self.customer_search_bar.clear()
            customers = self.session.query(Customer).all()
            self.customer_dict = {"Walk-in Customer": None}
            customer_list = ["Walk-in Customer"]

            for customer in customers:
                self.customer_dict[customer.name] = customer.id
                customer_list.append(customer.name)

            self.customer_search_bar.addItems(customer_list)
            completer = QCompleter(customer_list)
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            completer.setCompletionMode(QCompleter.PopupCompletion)
            self.customer_search_bar.setCompleter(completer)
           # self.logger.debug("Customer ComboBox populated.")
        except Exception as e:
           # self.logger.exception(f"Failed to setup customer combobox: {e}")
            QMessageBox.warning(self, "Error", "Failed to load customer suggestions.")

    def _override_key_press_events(self, dialog):
        """Override key press events for Enter key navigation."""
        for widget in dialog.findChildren((QLineEdit, QTextEdit)):
            original_event = widget.keyPressEvent

            def key_press_event(event, w=widget, oe=original_event):
                if event.key() == Qt.Key_Return or event.key() == Qt.Key_Enter:
                    dialog.focusNextChild()
                    if w is self.notes_input:  # Last widget in the form
                        self.save_new_customer(dialog)
                else:
                    oe(event)  # Call the original event

            widget.keyPressEvent = key_press_event

    def add_customer_directly(self):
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
        self.name_input = QLineEdit()
        self.contact_person_input = QLineEdit()
        self.phone_input = QLineEdit()
        self.whatsapp_input = QLineEdit()
        self.opening_balance_input = QLineEdit()
        self.address_input = QTextEdit()
        self.credit_limit_input = QLineEdit()
        self.notes_input = QTextEdit()

        # Add fields to the form layout
        form_layout.addRow(QLabel("Name:"), self.name_input)
        form_layout.addRow(QLabel("Opening Balance (RS):"), self.opening_balance_input)
        form_layout.addRow(QLabel("Contact Person:"), self.contact_person_input)
        form_layout.addRow(QLabel("Phone:"), self.phone_input)
        form_layout.addRow(QLabel("WhatsApp Number:"), self.whatsapp_input)
        form_layout.addRow(QLabel("Address:"), self.address_input)
        form_layout.addRow(QLabel("Credit Limit (RS):"), self.credit_limit_input)
        form_layout.addRow(QLabel("Notes:"), self.notes_input)
        self.category_input = QComboBox()  # Add a combo box for category selection
        self.category_input.addItems(['Customer','Dealer', 'Employ','other'])
         # Example categories
        form_layout.addRow(QLabel("Category:"), self.category_input)
        layout.addWidget(form_group)

        # Define focus order
        QWidget.setTabOrder(self.name_input, self.opening_balance_input)
        QWidget.setTabOrder(self.opening_balance_input, self.contact_person_input)
        QWidget.setTabOrder(self.contact_person_input, self.phone_input)
        QWidget.setTabOrder(self.phone_input, self.whatsapp_input)
        QWidget.setTabOrder(self.whatsapp_input, self.address_input)
        QWidget.setTabOrder(self.address_input, self.credit_limit_input)
        QWidget.setTabOrder(self.credit_limit_input, self.notes_input)
        QWidget.setTabOrder(self.notes_input,self.category_input)
        # Buttons
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("Save")
        btn_save.clicked.connect(lambda: self.save_new_customer(dialog))
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(dialog.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_cancel)
        layout.addLayout(btn_layout)

        # Override key press events for Enter key navigation
        self._override_key_press_events(dialog)

        dialog.exec_()


    def _override_key_press_events(self, dialog):
        """Override key press events for Enter key navigation."""
        for widget in dialog.findChildren((QLineEdit, QTextEdit)):
            original_event = widget.keyPressEvent

            def key_press_event(event, w=widget, oe=original_event):
                if event.key() == Qt.Key_Return or event.key() == Qt.Key_Enter:
                    dialog.focusNextChild()
                    if w is self.notes_input:  # Last widget in the form
                        self.save_new_customer(dialog)
                else:
                    oe(event)  # Call the original event

            widget.keyPressEvent = key_press_event


    def save_new_customer(self, dialog):
        """Save the new customer to the database."""
        try:
            name = self.name_input.text().strip()
            contact_person = self.contact_person_input.text().strip()
            phone = self.phone_input.text().strip()
     #       email = self.email_input.text().strip()
            address = self.address_input.toPlainText().strip()
            credit_limit_str = self.credit_limit_input.text().strip()
            notes = self.notes_input.toPlainText().strip()

            if not name:
                raise ValueError("Customer name is required.")

            credit_limit = float(credit_limit_str) if credit_limit_str else 0.0

            whatsapp_number = self.whatsapp_input.text().strip()
            opening_balance_str = self.opening_balance_input.text().strip()
            category = self.category_input.currentText()
            opening_balance = float(opening_balance_str) if opening_balance_str else 0.0

            new_customer = Customer(
                name=name,
                contact_person=contact_person,
                phone=phone,
                whatsapp_number=whatsapp_number,
            #    email=email,
                address=address,
                credit_limit=credit_limit,
                current_credit=opening_balance,
                opening_balance=opening_balance,    # Set current_credit to opening_balance
                notes=notes,
                category=category
            )


            self.session.add(new_customer)
            self.session.commit()

            QMessageBox.information(self, "Success", "Customer added successfully.")
            logger.info(f"Added new customer: {name}")
            self.setup_customer_combobox()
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



    def update_current_credit(self):
        customer_name = self.customer_search_bar.currentText().strip()
        customer_id = self.customer_dict.get(customer_name)
        if customer_id:
          
                customer = self.session.query(Customer).get(customer_id)
                phone_number = customer.phone if customer.phone else ""
                if customer:
                    
                    self.phone_number_input.setText(phone_number)
                   # self.logger.debug(f"Updated current credit for customer {customer.name}: RS {customer.current_credit:.2f}")
                

                   # self.logger.debug("Customer not found. Set Current Credit to RS 0.00.")
            
               # self.logger.exception(f"Failed to load customer credit: {e}")
       
    def on_category_changed(self):
        """Handle category selection change and refresh product list."""
        try:
            # Refresh the completer with new category-filtered products
            self.setup_completer()
            
            # Only clear the last row if it's empty, and update options ONLY for empty rows
            # Keep existing product selections and their options completely untouched
            for row in range(self.cart_table.rowCount()):
                product_input = self.cart_table.cellWidget(row, 0)
                if isinstance(product_input, CustomLineEditWithDropdown):
                    # Check if this row has a product selected
                    current_text = product_input.text().strip()
                    
                    # If this is the last row and it's empty, clear it
                    if row == self.cart_table.rowCount() - 1 and (not current_text or current_text == ""):
                        product_input.clear()
                        product_input.setText("")
                        # Update options for the empty last row
                        product_input.options = self.product_list
                        product_input.simple_options = self.simple_product_list
                    # If the row has a product, DON'T touch its options - keep everything as is
                    elif current_text and current_text != "":
                        # DO NOT update options for rows with products - keep original options
                        # This ensures previous rows remain exactly the same
                        pass
                    # For empty rows that are not the last row, update options
                    else:
                        # Update the options only for empty rows
                        product_input.options = self.product_list
                        product_input.simple_options = self.simple_product_list
            
            # Update status
            selected_category = self.category_combo.currentText()
            if selected_category == "All Categories":
                self.display_status("Showing all products.", "info")
            else:
                self.display_status(f"Showing products from category: {selected_category}", "info")
                
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to update products for selected category: {e}")
            logger.error(f"Failed to update products for selected category: {e}")
       
    def setup_completer(self):
        try:
            if self.search_mode_combo.currentText() == "Name":
                # Display product name first
                self.initialize_product_data()
            else:
                # Display formula first if available
                self.initialize_product_dataf()
            
            # Only update product options for empty rows when called from category change
            # For other calls (like refresh), update all rows normally
            current_mode = self.search_mode_combo.currentText()
            for row in range(self.cart_table.rowCount()):
                product_input = self.cart_table.cellWidget(row, 0)
                if isinstance(product_input, CustomLineEditWithDropdown):
                    # Check if this is being called from category change or normal refresh
                    # If called from on_category_changed, the options update is handled there
                    # Only update mode for all rows
                    product_input.mode = current_mode
                    
                    # Only update options if the row is empty (no product selected)
                    current_text = product_input.text().strip()
                    if not current_text or current_text == "":
                        product_input.options = self.product_list
                        product_input.simple_options = self.simple_product_list
                  
           # self.logger.debug(f"Completer setup completed with mode: {current_mode}")
        except Exception as e:
            QMessageBox.critical(self, "Database Error", "Failed to load products for search suggestions.")
            logger.error("Failed to load products for search suggestions.")

    
    def add_cart_row(self):
        row_position = self.cart_table.rowCount()
        self.cart_table.insertRow(row_position)

        # Column 0: Product Input
        current_mode = self.search_mode_combo.currentText()

        # Column 0: Product Input
       # self.logger.debug(f"Adding row {row_position}: Product List: {self.product_list}")
       # self.logger.debug(f"Simple Product List: {self.simple_product_list}")

        product_input = CustomLineEditWithDropdown(
            options=self.product_list, 
            simple_options=self.simple_product_list,
            mode=current_mode
        )
        product_input.returnPressed.connect(lambda r=row_position: [
            self.on_product_selected(r, product_input.text()),
            self.focus_next_widget(r, 0)
        ])
        self.cart_table.setCellWidget(row_position, 0, product_input)
        product_input.installEventFilter(self.cart_table.arrow_key_filter)

        # Column 1: Quantity Input
        qty_input = CustomLineEditF()
        qty_input.setValidator(QDoubleValidator(0.001, 1000000.0, 3))
        qty_input.setText("1.00")
        qty_input.returnPressed.connect(lambda r=row_position: [
            self.on_cart_quantity_changed(r),
            self.focus_next_widget(r, 1)
        ])
        self.cart_table.setCellWidget(row_position, 1, qty_input)
        qty_input.installEventFilter(self.cart_table.arrow_key_filter)

        # Column 2: Discount Input
        discount_input = CustomLineEditF()
        discount_input.setValidator(QDoubleValidator(0.0, 100.0, 2))
        discount_input.setText("0.00")
        discount_input.returnPressed.connect(lambda r=row_position: [
            self.on_cart_discount_changed(r),
            self.focus_next_widget(r, 2)
        ])
        self.cart_table.setCellWidget(row_position, 2, discount_input)
        discount_input.installEventFilter(self.cart_table.arrow_key_filter)

        # Column 3: Unit Type Input
        unit_type_input = CustomLineEditWithDropdown(["Single", "Pack"])
        unit_type_input.returnPressed.connect(lambda r=row_position: [
            self.on_cart_unit_type_changed(r),
            self.focus_next_widget(r, 3)
        ])
        self.cart_table.setCellWidget(row_position, 3, unit_type_input)
        unit_type_input.installEventFilter(self.cart_table.arrow_key_filter)

        # Column 4: Sale Price Display (Read-Only)
        sale_price_input = QLineEdit()
        sale_price_input.setValidator(QDoubleValidator(0.0, 1000000.0, 2))
        sale_price_input.setText("0.00")
        #sale_price_input.setReadOnly(True)
        sale_price_input.returnPressed.connect(lambda r=row_position: [
            self.on_cart_sale_price_changed(r),
            self.focus_next_widget(r, 4)
        ])
        self.cart_table.setCellWidget(row_position, 4, sale_price_input)
        sale_price_input.installEventFilter(self.cart_table.arrow_key_filter)

        # Column 5: Total Price (Read-Only)
        total_price_item = QTableWidgetItem("RS 0.00")
        total_price_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
        total_price_item.setTextAlignment(Qt.AlignCenter)
        self.cart_table.setItem(row_position, 5, total_price_item)

        # Column 6: Actions (Remove Button)
        remove_button = QPushButton("Remove")
        remove_button.setStyleSheet("background-color: #dc3545; color: white; border-radius: 4px;")
        remove_button.clicked.connect(self.remove_cart_item_by_sender)
        self.cart_table.setCellWidget(row_position, 6, remove_button)

        # Append to cart if necessary
        if row_position >= len(self.cart):
            self.cart.append({
                'product': None,
                'unit_type': '',
                'sale_price': 0.0,
                'quantity': 1.0,
                'discount_percentage': 0.0,
                'is_return': False,
                'total_price': 0.0
            })

        # Set focus to the first editable field in the new row (Column 0)
        self.cart_table.setCurrentCell(row_position, 0)
        self.cart_table.focus_widget(row_position, 0)


    def on_cart_sale_price_changed(self, row):
        sale_price_input = self.cart_table.cellWidget(row, 4)
        try:
            # Get the new sale price entered by the user
            new_sale_price = float(sale_price_input.text())

            # Get the product and its purchase price
            item = self.cart[row]
            product = item['product']
            if not product:
                QMessageBox.warning(self, "Input Error", "No product selected for this row.")
                sale_price_input.setText(f"{item['sale_price']:.2f}")
                return

            purchase_price = product.purchase_price_pack if item['unit_type'] == "Pack" else product.purchase_price_single

            # Validate the new sale price
            if new_sale_price < purchase_price:
                QMessageBox.warning(
                    self,
                    "Invalid Sale Price",
                    f"The sale price ({new_sale_price:.2f}) cannot be less than the purchase price ({purchase_price:.2f})."
                )
                sale_price_input.setText(f"{item['sale_price']:.2f}")  # Reset to the previous value
                return

            # Update the cart with the new sale price
            self.cart[row]['sale_price'] = new_sale_price
            self.recalculate_cart_item(row)  # Update the total price for the row
            self.update_totals()  # Recalculate the overall totals
        except ValueError:
            QMessageBox.warning(self, "Input Error", "Please enter a valid sale price.")
            sale_price_input.setText(f"{self.cart[row]['sale_price']:.2f}")  # Reset to the previous value
    def focus_next_widget(self, row, column, direction="right"):
        """
        Handle focus shifting between widgets in the cart table based on direction.
        """
        if direction == "right":
            if column == 0:  # From Product to Quantity
                qty_input = self.cart_table.cellWidget(row, 1)
                if qty_input:
                    qty_input.setFocus()
                    qty_input.selectAll()
            elif column == 1:  # From Quantity to Discount
                discount_input = self.cart_table.cellWidget(row, 2)
                if discount_input:
                    discount_input.setFocus()
                    discount_input.selectAll()
            elif column == 2:  # From Discount to Unit Type
                unit_type_input = self.cart_table.cellWidget(row, 3)
                if unit_type_input:
                    unit_type_input.setFocus()
                    unit_type_input.selectAll()
            elif column == 3:  # From Unit Type to Sale Price
                sale_price_input = self.cart_table.cellWidget(row, 4)
                if sale_price_input:
                    sale_price_input.setFocus()
                    sale_price_input.selectAll()
            elif column == 4:  # From Sale Price to the next row
                self.focus_next_row(row)
        elif direction == "left":
            if column == 3:  # From Unit Type to Discount
                discount_input = self.cart_table.cellWidget(row, 2)
                if discount_input:
                    discount_input.setFocus()
                    discount_input.selectAll()
            elif column == 2:  # From Discount to Quantity
                qty_input = self.cart_table.cellWidget(row, 1)
                if qty_input:
                    qty_input.setFocus()
                    qty_input.selectAll()
            elif column == 1:  # From Quantity to Product
                product_input = self.cart_table.cellWidget(row, 0)
                if product_input:
                    product_input.setFocus()
                    product_input.selectAll()



    def focus_next_row(self, row):
        next_row = row + 1
        if next_row < self.cart_table.rowCount():
            product_combo = self.cart_table.cellWidget(next_row, 0)
            if product_combo:
                product_combo.setFocus()
              #  product_combo.clear()
        else:
            self.add_cart_row()
            product_combo = self.cart_table.cellWidget(next_row, 0)
            if product_combo:
                product_combo.setFocus()
              #  product_combo.clear()
       # self.logger.debug(f"Focus shifted to product entry of row {next_row}.")

    def remove_cart_item_by_sender(self):
        try:
            remove_button = self.sender()
            if not remove_button:
               # self.logger.warning("Remove button sender not found.")
                return
            for row in range(self.cart_table.rowCount()):
                widget = self.cart_table.cellWidget(row, 6)
                if widget == remove_button:
                    self.remove_cart_item(row)
                    break
        except Exception as e:
           # self.logger.exception(f"Error removing cart item: {e}")
            QMessageBox.critical(self, "Error", f"Failed to remove item from the cart: {e}")
            self.display_status("Failed to remove item from the cart.", "error")

    def remove_cart_item(self, row):
        try:
            # Check if the row is valid and within the range
            if row < len(self.cart):
                removed_item = self.cart.pop(row)
                product_name = removed_item['product'].name if removed_item['product'] else 'N/A'
               # self.logger.info(f"Removed item: {product_name} from row {row}.")

            # Remove the corresponding row from the table
            self.cart_table.removeRow(row)

            # Check if the last row is blank (no product selected) and remove it
            last_row = self.cart_table.rowCount() - 1
            product_input = self.cart_table.cellWidget(last_row, 0)  # Product input is in column 0
            if product_input and product_input.text().strip() == '':
                self.cart_table.removeRow(last_row)

            # Recalculate totals and update display
            self.update_totals()
            self.display_status("Item removed from the cart.", "success")
            self.refresh_data()
            self.add_cart_row()

            # Rebuild the indices to ensure focus is set to the next row correctly
            

        except Exception as e:
           # self.logger.exception(f"Error removing cart item at row {row}: {e}")
            QMessageBox.critical(self, "Error", f"Failed to remove item from the cart: {e}")
            self.display_status("Failed to remove item from the cart.", "error")

    
    def on_product_selected(self, row, text):
        try:
            # Trim the input text
            product_key = text.strip()

            # Find the product object from the dictionary using the formatted display name
            product = self.product_dict.get(product_key)

            if not product:
                # If the product does not exist, reset the row and clear the product input field
                self.reset_cart_row(row)
               # self.logger.warning(f"Product '{product_key}' not found in inventory.")
                self.focus_product_input(row)
                return

            # Calculate the total available stock
            total_stock = product.stock_single + (product.stock_pack * product.pack_size)
            payment_method = self.payment_method_combo.currentText()
            company_details = self.session.query(CompanyDetails).first()
            if total_stock < 1 and payment_method != "Return" and company_details.allow_negative_stock!=1:
                # If total stock is less than 1, show error, reset the row, and clear the product input field
                QMessageBox.critical(
                    self,
                    "Stock Unavailable",
                    f"The selected product '{product.name}' is out of stock."
                )
               # self.logger.warning(f"Product '{product.name}' selected but out of stock (Total Stock: {total_stock}).")
                self.reset_cart_row(row, clear_product_input=True)
                self.focus_product_input(row)
                return
            if product.category and product.category.name.lower() == "narcotics":
                reply = QMessageBox.question(
                    self,
                    "Narcotics Category",
                    "This product belongs to the narcotics category. Do you want to add it?",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.Yes  # Default button is Yes
                )
                

                if reply == QMessageBox.No:
                    # User chose not to add the narcotics product
                    logging.info(f"User declined to add narcotics product '{product.name}' in row {row}.")
                    self.reset_cart_row(row, clear_product_input=True)
                    self.focus_product_input(row)
                    return

            # Update the input field with the product name (no formula)
            product_input = self.cart_table.cellWidget(row, 0)
            if isinstance(product_input, CustomLineEditWithDropdown):
                product_input.set_selected_product(product.name)  # Only show product name

            # Handle the rest of the product details (e.g., price, unit type)
            unit_type_input = self.cart_table.cellWidget(row, 3)
            sale_price_display = self.cart_table.cellWidget(row, 4)
            qty_input = self.cart_table.cellWidget(row, 1)
            discount_input = self.cart_table.cellWidget(row, 2)

            # Determine unit type; default to "Single" if not set or invalid
            unit_type = unit_type_input.text().strip() if unit_type_input else "Single"
            if unit_type not in ["Single", "Pack"]:
                unit_type = "Single"
                unit_type_input.setText(unit_type)
            # Determine the base sale price based on unit type
            if self.wholesale_checkbox.isChecked() :
                base_sale_price = product.wholesale_price_pack if unit_type == "Pack" else product.wholesale_price_single
            else:
                base_sale_price = product.sale_price_pack if unit_type == "Pack" else product.sale_price_single
            if sale_price_display:
                sale_price_display.setText(f"{base_sale_price:.2f}")

            # Update the cart with selected product and other details
            self.cart[row]['product'] = product
            self.cart[row]['unit_type'] = unit_type
            self.cart[row]['sale_price'] = base_sale_price

            # Ensure quantity is at least 1
            current_qty = float(qty_input.text()) if qty_input.text().strip() else 1.0
            if current_qty < 1.0:
                QMessageBox.warning(
                    self,
                    "Invalid Quantity",
                    "Quantity must be at least 1.00."
                )
               # self.logger.warning(f"Quantity {current_qty} is less than 1 for product '{product.name}' in row {row}.")
                qty_input.setText("1.00")
                self.cart[row]['quantity'] = 1.0
            else:
                self.cart[row]['quantity'] = current_qty

            # Update discount percentage
            self.cart[row]['discount_percentage'] = float(discount_input.text()) if discount_input.text().strip() else 0.0
            self.cart[row]['is_return'] = False

            # Recalculate and update totals
            self.recalculate_cart_item(row)
            self.update_totals()
            self.update_product_details_table(product)

        except Exception as e:
           # self.logger.exception(f"Error in on_product_selected: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred while selecting the product: {e}")

    def reset_cart_row(self, row, clear_product_input=False):
        """
        Reset the cart row to its default state.
        
        Parameters:
        - row (int): The row index to reset.
        - clear_product_input (bool): If True, clears the product input field's text.
        """
        self.cart[row]['product'] = None
        self.cart[row]['sale_price'] = 0.0
        self.cart[row]['quantity'] = 1.0
        self.cart[row]['discount_percentage'] = 0.0
        self.cart[row]['is_return'] = False
        self.cart[row]['total_price'] = 0.0

        # Reset Sale Price Display
        sale_price_display = self.cart_table.cellWidget(row, 4)
        if sale_price_display:
            sale_price_display.setText("0.00")

        # Reset Total Price Item
        total_price_item = self.cart_table.item(row, 5)
        if total_price_item:
            total_price_item.setText("RS 0.00")

        # Reset Unit Type to default "Single"
        unit_type_input = self.cart_table.cellWidget(row, 3)
        if unit_type_input and isinstance(unit_type_input, CustomLineEditWithDropdown):
            unit_type_input.setText("Single")
            self.cart[row]['unit_type'] = "Single"

        # Reset Quantity to default "1.00"
        qty_input = self.cart_table.cellWidget(row, 1)
        if qty_input and isinstance(qty_input, QLineEdit):
            qty_input.setText("1.00")
            self.cart[row]['quantity'] = 1.0

        # Reset Discount to default "0.00"
        discount_input = self.cart_table.cellWidget(row, 2)
        if discount_input and isinstance(discount_input, QLineEdit):
            discount_input.setText("0.00")
            self.cart[row]['discount_percentage'] = 0.0

        # Optionally clear the Product Input field
        if clear_product_input:
            product_input = self.cart_table.cellWidget(row, 0)
            if isinstance(product_input, CustomLineEditWithDropdown):
                product_input.setText("")  # Clear the product input field

        # Update the cart totals
        self.update_totals()

        # Clear product details if applicable
        self.clear_product_details()

    def focus_product_input(self, row):
        """
        Select and focus the product input field in the specified row.
        """
        product_widget = self.cart_table.cellWidget(row, 0)
        if isinstance(product_widget, QLineEdit):
            product_widget.selectAll()
            product_widget.setFocus()

    
    def on_cart_unit_type_changed(self, row):
        try:
            unit_type_input = self.cart_table.cellWidget(row, 3)
            if not unit_type_input:
                return

            unit_type = unit_type_input.text().strip()
            if unit_type not in ["Single", "Pack"]:
                unit_type = "Single"
                unit_type_input.setText(unit_type)

            item = self.cart[row]
            product = item['product']
            if not product:
                return

            # Calculate the base sale price
            if self.wholesale_checkbox.isChecked() :
                base_sale_price = product.wholesale_price_pack if unit_type == "Pack" else product.wholesale_price_single
            else:
                base_sale_price = product.sale_price_pack if unit_type == "Pack" else product.sale_price_single

            # Handle None values for base_sale_price
            if base_sale_price is None:
                base_sale_price = 0.0

            # Update the sale price display
            sale_price_display = self.cart_table.cellWidget(row, 4)
            if sale_price_display:
                sale_price_display.setText(f"{base_sale_price:.2f}")

            # Update the cart
            self.cart[row]['unit_type'] = unit_type
            self.cart[row]['sale_price'] = base_sale_price

            # Recalculate and update totals
            self.recalculate_cart_item(row)
            self.update_totals()
            self.verify_stock(row)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An error occurred while changing unit type: {e}")
    def verify_stock(self, row):
        """Check if the stock is sufficient based on the unit type and quantity."""
        item = self.cart[row]
        product = item['product']
        if not product:
            return

        # Get the quantity and unit type
        unit_type = item['unit_type']
        quantity = item['quantity']

        # Default available stock calculation
        available_stock = 0

        # If a sale exists, adjust based on previously sold quantities
        if self.sale:  # If a sale exists, get the existing sale item's quantity
            existing_items = self.session.query(SaleItem).filter_by(sale_id=self.sale.id, product_id=product.id).all()
            product_quantity_sold = 0
            product_quantity_solds = 0

            # Sum quantities sold based on unit_type
            for ei in existing_items:
                if ei.unit_type == "Pack":
                    product_quantity_sold += ei.quantity  # This is in packs
                else:
                    product_quantity_solds += ei.quantity * product.pack_size  # Convert to equivalent packs if sold in single units

            product_quantity_soldss = product_quantity_solds + product_quantity_sold * product.pack_size

            # Available stock calculation based on unit type
            if unit_type == "Pack":
                available_stock = product.stock_pack + product_quantity_sold  # Only packs available
            else:
                available_stock = product.stock_single + (product.stock_pack * product.pack_size) + product_quantity_soldss  # Single units + packs

        # If no sale exists (new sale), use stock as is
        else:
            if unit_type == "Pack":
                available_stock = product.stock_pack  # Packs only
            else:
                available_stock = product.stock_single + (product.stock_pack * product.pack_size)  # Single units + packs

        # If stock is insufficient, show a warning and reset the quantity
        company_details = self.session.query(CompanyDetails).first()
        if quantity > available_stock and company_details.allow_negative_stock!=1:
            QMessageBox.warning(self, "Stock Error", f"Not enough stock available. Available: {available_stock:.2f}")
            item['quantity'] = min(quantity, available_stock)  # Limit quantity to available stock
            self.cart_table.cellWidget(row, 1).setText(f"{item['quantity']:.2f}")  # Update the quantity display
            self.recalculate_cart_item(row)
            self.update_totals()
    def focus_cash_received_box_with_delay(self):
        # Focus on the cash received box after a 1-second delay
        self.focus_cash_received_box()

    
    def on_cart_quantity_changed(self, row):
        if row >= len(self.cart):
            return
        qty_input = self.cart_table.cellWidget(row, 1)
        new_qty_str = qty_input.text().strip()
        
        try:
            new_qty = float(new_qty_str)
            payment_method = self.payment_method_combo.currentText()
            if new_qty <= 0 :
                raise ValueError

            item = self.cart[row]
            product = item['product']
            if not product:
               
                QTimer.singleShot(0, self.focus_cash_received_box_with_delay)
               # self.logger.warning("Quantity change attempted with no product selected.")
                return
            available_stock = 0
            product_quantity_soldss=0
            product_quantity_sold = 0
            product_quantity_solds=0
            if self.sale:  # If a sale exists, get the existing sale item's quantity
                existing_items = self.session.query(SaleItem).filter_by(sale_id=self.sale.id, product_id=product.id).all()
                
               
                # Sum quantities sold based on unit_type
                for ei in existing_items:
                    if ei.unit_type == "Pack":
                        product_quantity_sold += ei.quantity  # This is in packs
                    else:
                        product_quantity_solds += ei.quantity * product.pack_size  # Convert to equivalent packs if sold in single units
                product_quantity_soldss=product_quantity_solds + product_quantity_sold * product.pack_size
                # Available stock calculation based on unit type
            if item['unit_type'] == "Pack":
                    available_stock = product.stock_pack + product_quantity_sold # Only packs available
            else:
                    available_stock = product.stock_single + (product.stock_pack * product.pack_size)  + product_quantity_soldss# Single units + packs
            
            company_details = self.session.query(CompanyDetails).first()
            if new_qty > available_stock and payment_method != "Return" and company_details.allow_negative_stock != 1:
                QMessageBox.warning(self, "Stock Error", f"Not enough stock available. Available: {available_stock:.2f}")
               # self.logger.warning(f"Insufficient stock for product {product.name}. Requested: {new_qty}, Available: {available_stock}")
                qty_input.setText(f"{item['quantity']:.2f}")
                return

            self.cart[row]['quantity'] = new_qty
            self.recalculate_cart_item(row)
            self.update_totals()
           # self.logger.debug(f"Quantity updated to {new_qty} for row {row}.")
        except ValueError:
            QMessageBox.warning(self, "Input Error", "Quantity must be a positive number.")
           # self.logger.warning(f"Invalid quantity entered: {new_qty_str} for row {row}.")
            qty_input.setText("1.00")
            self.cart[row]['quantity'] = 1.0
            self.recalculate_cart_item(row)
            self.update_totals()

    def on_cart_discount_changed(self, row):
        if row >= len(self.cart):
            return
        
        discount_input = self.cart_table.cellWidget(row, 2)
        new_discount_str = discount_input.text().strip()
        try:
            new_discount = float(new_discount_str)
            if not (0.0 <= new_discount <= 100.0):
                raise ValueError
            
            self.cart[row]['discount_percentage'] = new_discount
            self.cart[row]['is_return'] = False
            self.recalculate_cart_item(row)
            self.update_totals()
           # self.logger.debug(f"Discount updated to {new_discount}% for row {row}.")
        except ValueError:
            QMessageBox.warning(self, "Input Error", "Discount must be between 0 and 100%.")
           # self.logger.warning(f"Invalid discount entered: {new_discount_str} for row {row}.")
            discount_input.setText(f"{self.cart[row]['discount_percentage']:.2f}")

    def recalculate_cart_item(self, row):
        item = self.cart[row]
        if not item['product']:
            self.cart[row]['total_price'] = 0.0
            total_price_item = self.cart_table.item(row, 5)
            if not total_price_item:
                total_price_item = QTableWidgetItem("RS 0.00")
                self.cart_table.setItem(row, 5, total_price_item)
            total_price_item.setText("RS 0.00")
            return

        subtotal = item['sale_price'] * item['quantity']
        discount_amount = subtotal * (item['discount_percentage'] / 100)
        total_price = subtotal - discount_amount
        item['total_price'] = total_price

        total_price_item = self.cart_table.item(row, 5)
        if not total_price_item:
            total_price_item = QTableWidgetItem()
            self.cart_table.setItem(row, 5, total_price_item)
        total_price_item.setText(f"RS {total_price:.2f}")

        purchase_price = item['product'].purchase_price_pack if item['unit_type'] == "Pack" else item['product'].purchase_price_single
        if total_price < purchase_price * item['quantity']:
            for col in range(self.cart_table.columnCount()):
                cell = self.cart_table.item(row, col)
                if not cell:
                    cell = QTableWidgetItem()
                    self.cart_table.setItem(row, col, cell)
                cell.setBackground(QColor("#FFFF00"))
        else:
            for col in range(self.cart_table.columnCount()):
                cell = self.cart_table.item(row, col)
                if cell:
                    cell.setBackground(QColor("#FFFFFF"))

    
    def clear_product_details(self):
        try:
            row_count = self.product_details_table.rowCount()
            for i in range(row_count):
                self.product_details_table.setItem(i, 1, QTableWidgetItem("N/A"))
           # self.logger.debug("Product details table cleared.")
        except Exception as e:
            return None
           # self.logger.exception(f"Error clearing product details table: {e}")
    
    def process_payment(self):
        if not self.cart or all(item['product'] is None for item in self.cart):
            QMessageBox.warning(self, "Cart Empty", "No items in the cart.")
            return

        bank_ids = None
        payment_method = self.payment_method_combo.currentText()
        received_amount_str = self.received_amount_input.text().strip()

        try:
            received_amount = float(received_amount_str)
        except ValueError:
            QMessageBox.warning(self, "Input Error", "Invalid received amount.")
            return

        # **Handling Returns**
        if payment_method == "Return":
            total_return_str = self.total_payable_label.text().split('RS')[1].strip()
            try:
                total_return_value = float(total_return_str)
            except ValueError:
                QMessageBox.warning(self, "Calculation Error", "Failed to calculate total return amount.")
                return

            confirm_msg = f"Are you sure you want to process the return for RS {total_return_value:.2f}?"
            confirm = QMessageBox.question(self, "Confirm Return", confirm_msg, QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if confirm == QMessageBox.Yes:
                self.process_return()
            return

        # **Stock Validation**
        cart_items = {}
        for citem in self.cart:
            product = citem['product']
            if not product:
                continue

            unit_type = citem['unit_type'].strip().lower()
            quantity = citem['quantity']

            if product.id not in cart_items:
                cart_items[product.id] = {'pack': 0, 'single': 0}

            if unit_type == 'pack':
                cart_items[product.id]['pack'] += quantity
            elif unit_type == 'single':
                cart_items[product.id]['single'] += quantity
            else:
                QMessageBox.warning(self, "Invalid Unit Type", f"Unknown unit type '{unit_type}' for product {product.name}.")
                return

        # **Check stock availability**
        for product_id, quantities in cart_items.items():
            product = self.get_product_by_id(product_id)
            if not product:
                continue

            required_packs = quantities['pack']
            required_singles = quantities['single']
            total_required_singles = required_singles + (required_packs * product.pack_size)
            total_available_singles = product.stock_single + (product.stock_pack * product.pack_size)

            company_details = self.session.query(CompanyDetails).first()
           # if total_available_singles < total_required_singles and company_details.allow_negative_stock != 1:
                #QMessageBox.warning(self, "Insufficient Stock", f"Not enough stock for {product.name}. Required: {total_required_singles}, Available: {total_available_singles}.")
                #return

        # **Handling Payment Calculation**
        if received_amount == 0 and payment_method not in ["Credit", "Online"]:
            total_payable_str = self.total_payable_label.text().split('RS')[1].strip()
            try:
                received_amount = float(total_payable_str)
                self.received_amount_input.setText(f"{received_amount:.2f}")
            except ValueError:
                QMessageBox.warning(self, "Calculation Error", "Failed to calculate received amount.")
                return

        elif received_amount == 0 and payment_method == "Online":
            customer_name = self.customer_search_bar.currentText().strip()
            customer_id = self.customer_dict.get(customer_name)
            customer = self.session.query(Customer).get(customer_id) if customer_id else None
            total_payable = float(self.total_payable_label.text().split("RS")[1].strip())

            payment_dialog = PaymentViaBankDialog(session=self.session, customer=customer, total_payables=total_payable)
            if payment_dialog.exec_() == QDialog.Accepted:
                payment_amount_bank = payment_dialog.get_payment_amount()
                bank_ids = payment_dialog.get_bank_id()
                received_amount = payment_amount_bank
                self.received_amount_input.setText(f"{received_amount:.2f}")
                self.register_view.update_bank_transfer_sales()
            else:
                return

        # **Validating Payment Amount**
        try:
            total_payable = float(self.total_payable_label.text().split("RS")[1].strip())
        except (IndexError, ValueError):
            QMessageBox.warning(self, "Calculation Error", "Failed to calculate total payable.")
            return

        customer_name = self.customer_search_bar.currentText().strip()
        customer_id = self.customer_dict.get(customer_name)
        customer = self.session.query(Customer).get(customer_id) if customer_id else None

        credit_amount = 0.0
        change_amount = received_amount - total_payable

        # **Handling Credit Payment**
        if payment_method == "Credit":
            if not customer_id:
                QMessageBox.warning(self, "Customer Required", "Select a valid customer for credit.")
                return

            credit_amount = total_payable - received_amount
            if credit_amount < 0:
                credit_amount=0.0
                

            confirm_msg = (
                f"Total: RS {total_payable:.2f}\nReceived: RS {received_amount:.2f}\nCredit: RS {credit_amount:.2f}\nProceed?"
            )

        # **Handling Cash / Online Payment**
        else:
            if change_amount < 0:
                QMessageBox.warning(self, "Insufficient Amount", f"Need RS {abs(change_amount):.2f} more.")
                return

            confirm_msg = (
                f"Total: RS {total_payable:.2f}\nReceived: RS {received_amount:.2f}\nChange: RS {change_amount:.2f}\nProceed?"
            )

        # **Prompt to Deduct Change from Customer's Credit**
        deducted_from_credit = 0.0
        if change_amount > 0 and payment_method == "Credit" and customer:
            confirm_msg = (
                f"Total: RS {total_payable:.2f}\n"
                f"Received: RS {received_amount:.2f}\n"
                f"Change: RS {change_amount:.2f}\n\n"
                f"Would you like to deduct the change from the customer's credit balance?"
            )
            confirm_deduction = QMessageBox.question(self, "Confirm Payment", confirm_msg, 
                                                    QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)

            if confirm_deduction == QMessageBox.Yes:
                deducted_from_credit = change_amount
                change_amount = 0.0

        # **Final Confirmation Before Processing Sale**
        confirm = QMessageBox.question(self, "Confirm Payment", "Process Payments",QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if confirm == QMessageBox.Yes:
            self.complete_sale(received_amount, credit_amount, bank_ids, deducted_from_credit)
            self.register_view.update_cash_sales()

            if payment_method == "Credit":
                self.register_view.update_credit_sales()

            if self.print_receipt_checkbox.isChecked() and self.last_sale_id:
                self.print_receipt_directly(self.last_sale_id, '75mm')
            if self.save_receipt_checkbox.isChecked() and self.last_sale_id:
                self.save_receipt_as_pdf(self.last_sale_id)
            self.register_view.update_bank_credit_customer()
            self.register_view.update_bank_credit()
            self.register_view.update_hard_cash_received()
            self.display_status("Payment processed.", "success")
            self.focus_customer_selection_box()
            QMessageBox.information(self, "Payment Processed", "Payment processed successfully.")
        else:
            QMessageBox.information(self, "Payment Cancelled", "Payment cancelled.")

    
    def get_product_by_id(self, product_id):
        # Query the product based on its ID
        product = self.session.query(Product).filter_by(id=product_id).first()
        return product

    def process_return(self):
        try:
            total_return_value = 0.0
            return_sale = Sale(
                customer_id=None,
                total_amount=0.0,
                received_amount=0.0,
                payment_method="Return",
                change=0.0,
                cashier_id=self.user.id,
                is_return=True,
                sale_date=datetime.utcnow()
            )
            self.session.add(return_sale)
            self.session.commit()
            sale_id = return_sale.id

            for item in self.cart:
                product = item['product']
                if not product:
                    continue
                unit_type = item['unit_type']
                quantity = item['quantity']
                total_price = abs(item['total_price'])

                self.restore_inventory(product, unit_type, quantity)
                sale_item = SaleItem(
                    sale_id=sale_id,
                    product_id=product.id,
                    quantity=-quantity,
                    unit_price=item['sale_price'],
                    discount=(item['sale_price'] * item['quantity']) * (item['discount_percentage'] / 100),
                    total_price=(product.purchase_price_pack if item['unit_type'].lower() == 'pack' else product.purchase_price_single),
                    unit_type=UnitTypeEnum.pack if item['unit_type'].lower() == 'pack' else UnitTypeEnum.single,
                    is_return=True
                )
                self.session.add(sale_item)
                total_return_value += total_price

            return_sale.total_amount = -total_return_value
            self.session.commit()

            current_return_amount = self.register_view.get_return_amount()
            new_return_amount = current_return_amount + total_return_value
            self.register_view.update_return_amount(new_return_amount)

            self.clear_cart()
            self.display_status(f"Return processed successfully. Amount: RS {total_return_value:.2f}.", "success")
           # self.logger.info(f"Return processed successfully. New Return Sale ID: {sale_id}, Total returned: RS {total_return_value:.2f}")
        except Exception as e:
           # self.logger.exception(f"Error processing return: {e}")
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An error occurred while processing the return: {e}")
            self.display_status("Failed to process the return.", "error")
    
    
    def print_receipt_directly(self, sale_id: int, receipt_size: str = '80mm'):
        try:
            sale = self.session.query(Sale).get(sale_id)
            if not sale:
                QMessageBox.warning(self, "Error", "Sale record not found.")
                return

            sale_items = self.session.query(SaleItem).filter_by(sale_id=sale_id).all()
            company_details = self.session.query(CompanyDetails).first()
            html = self.generate_receipt_html_builtin(sale, sale_items, company_details)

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
            QMessageBox.warning(self, "Generating Receipt Error", f"An error occurred while generating or printing the receipt: {e}")
    def save_previous_sale_data(self,sale):
        previous_data = []
        existing_items = self.session.query(SaleItem).filter_by(sale_id=sale).all()
        for item in existing_items:
            previous_data.append({
                'product_id': item.product.id,
                'product_name': item.product.name,
                'previous_quantity': item.quantity,
                'previous_price': item.unit_price,
                'previous_discount': item.discount
            })
        return previous_data

    def get_new_sale_data(self,sale):
        new_data = []
        existing_items = self.session.query(SaleItem).filter_by(sale_id=sale).all()
        for item in existing_items:
            new_data.append({
                'product_id': item.product.id,
                'product_name': item.product.name,
                'new_quantity': item.quantity,
                'new_price': item.unit_price,
                'new_discount': item.discount
            })
        return new_data

    def send_sale_update_email(self, previous_data, new_data): 
        # Define the function that sends the email
        def send_email(previous_data, new_data):
            # Exit the function if no changes are detected
            smtp_server = "smtp.hostinger.com"
            self.email_sender = "pos@ursoftsolutions.com"  # Replace with your email
            self.email_password = "Usman677!@#$"
            company_details = self.session.query(CompanyDetails).first()
            cashier = self.user.username if self.user else 'Admin'
            smtp_port = 465  # SSL port
            msg = MIMEMultipart()
            msg['From'] = "pos@ursoftsolutions.com"  # Sender's email
            msg['To'] = company_details.email # Recipient's email
            msg['Subject'] = f"Sale Updated: Previous and New Data for id {self.sale.id}" 

            # Format the previous_data to display it in a tabular form
            previous_data_str = """
            <table border="1" cellpadding="5" cellspacing="0">
                <tr>
                    <th>Product ID</th>
                    <th>Product Name</th>
                    <th>Previous Quantity</th>
                    <th>Previous Price</th>
                    <th>Previous Discount</th>
                    <th>Total</th>
                </tr>
            """
            for item in previous_data:
                previous_data_str += f"""
                <tr>
                    <td>{item['product_id']}</td>
                    <td>{item['product_name']}</td>
                    <td>{item['previous_quantity']}</td>
                    <td>{item['previous_price']}</td>
                    <td>{item['previous_discount']}</td>
                    <td>{item['previous_quantity']*item['previous_price']}</td>
                </tr>
                """
            previous_data_str += "</table>"

            # Format the new_data to display it in a tabular form
            new_data_str = """
            <table border="1" cellpadding="5" cellspacing="0">
                <tr>
                    <th>Product ID</th>
                    <th>Product Name</th>
                    <th>New Quantity</th>
                    <th>New Price</th>
                    <th>New Discount</th>
                    <th>Total</th>
                </tr>
            """
            for item in new_data:
                new_data_str += f"""
                <tr>
                    <td>{item['product_id']}</td>
                    <td>{item['product_name']}</td>
                    <td>{item['new_quantity']}</td>
                    <td>{item['new_price']}</td>
                    <td>{item['new_discount']}</td>
                    <td>{item['new_quantity']*item['new_price']}</td>
                </tr>
                """
            new_data_str += "</table>"
            body = f"""
            <h2>Sale has been updated by {cashier}</h2>

            <h3>Previous Sale Data:</h3>
            {previous_data_str}

            <h3>New Sale Data:</h3>
            {new_data_str}
            """

            msg.attach(MIMEText(body, 'html'))

            try:
                with smtplib.SMTP_SSL(smtp_server, smtp_port) as server:
                    server.login(self.email_sender, self.email_password)
                    server.send_message(msg)
                print("Email sent successfully.")
            except Exception as e:
                print(f"Failed to send email: {str(e)}")

        # Create a thread to run the email function asynchronously
        email_thread = threading.Thread(target=send_email, args=(previous_data, new_data))
        email_thread.start()
    
    def complete_sale(self, received_amount: float, credit_amount: float, bank_ids, change_deducted_from_credit: float = 0.0):
        try:
            open_register = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            self.original_payment_method = self.payment_method_combo.currentText()
            phone_number_input_s=self.phone_number_input.text() if self.phone_number_input.text() else "N/A"

            # Retrieve customer details
            customer_name = self.customer_search_bar.currentText().strip()
            customer_id = self.customer_dict.get(customer_name)
            customer = self.session.query(Customer).filter_by(id=customer_id).first() if customer_id else None

            payment_method = self.payment_method_combo.currentText()

            # Parse total payable amount
            try:
                total_payable_str = self.total_payable_label.text().split("RS")[1].strip()
                total_payable = float(total_payable_str)
            except (IndexError, ValueError):
                QMessageBox.warning(self, "Calculation Error", "Failed to calculate total payable.")
                return

            # Handle **Reverting Previous Credit Transactions** (if sale is being updated)
            if self.sale and self.original_payment_method == "Credit" and self.original_credit > 0:
                transaction_date = self.sale.sale_date
                credit_transaction = CreditTransaction(
                    customer_id=customer_id,
                    register_id=open_register.id,
                    transaction_date=transaction_date,
                    amount=-self.original_credit,
                    description=f"Reverted credit for Sale ID {self.sale.id}",
                    via="sale",
                    current_credit=customer.current_credit,
                    remaining_credit=customer.current_credit - self.original_credit,
                    bank=None
                )
                self.session.add(credit_transaction)
                customer.current_credit -= self.original_credit

            # Handle **Reverting Bank Transactions** (if sale is being updated)
            if self.sale and self.original_payment_method == "Online" and self.bank_ids is not None:
                banks = self.session.query(Bank).get(self.bank_ids)
                current_balance = banks.current_balance
                banks.current_balance -= self.original_amount

                bank_transaction = BankTransaction(
                    bank_id=self.bank_ids,
                    register_id=open_register.id,
                    via="sale",
                    amount=(-self.original_amount),
                    description="Reverted online payment due to sale update",
                    current_balance=current_balance,
                    remaining_balance=banks.current_balance
                )
                self.session.add(bank_transaction)
                self.register_view.update_bank_transfer_sales()

            # **Creating or Updating Sale**
            
            if self.sale:
                  # Store previous data before updating
                existing_items = self.session.query(SaleItem).filter_by(sale_id=self.sale.id).all()
                for item in existing_items:
                    product = item.product
                    if product:
                        
                        if item.unit_type == UnitTypeEnum.pack:
                            product.stock_pack += (item.quantity )
                        else:
                            product.stock_single += abs(item.quantity)

                # Delete existing sale items (they will be replaced)
                self.session.query(SaleItem).filter_by(sale_id=self.sale.id).delete()
                
                
                # Update sale record
                self.sale.customer_id = customer_id
                self.sale.total_amount = total_payable
                self.sale.received_amount = received_amount
                self.sale.payment_method = payment_method
                self.sale.phone_number=phone_number_input_s
                self.sale.change = 0.0 if payment_method.lower() == "credit" else (received_amount - total_payable)
                self.session.commit()
                
                
                final_sale_id = self.sale.id

            else:
                # Create new sale
                sale = Sale(
                    customer_id=customer_id,
                    total_amount=total_payable,
                    register_id=open_register.id,
                    bank_ids=bank_ids,
                    phone_number=phone_number_input_s,
                    received_amount=received_amount,
                    change=0.0 if payment_method.lower() == "credit" else (received_amount - total_payable),
                    payment_method=payment_method,
                    cashier_id=self.user.id,
                )
                self.session.add(sale)
                self.session.commit()
                final_sale_id = sale.id
                self.last_sale_id = final_sale_id
                self.sale_id_input.setText(str(final_sale_id))

            # **Processing Each Cart Item**
            for citem in self.cart:
                product = citem['product']
                if not product:
                    continue

                unit_type_str = citem['unit_type'].strip().lower()
                quantity = citem['quantity']
                unit_type = UnitTypeEnum.pack if unit_type_str == "pack" else UnitTypeEnum.single

                # Stock adjustment
                if unit_type == UnitTypeEnum.pack:
                    if product.stock_pack < quantity:
                        raise Exception(f"Not enough stock for {product.name} in packs.")
                    product.stock_pack -= quantity
                else:
                    total_required_singles = quantity
                    while product.stock_single < total_required_singles:
                        product.stock_pack -= 1
                        product.stock_single += product.pack_size
                    product.stock_single -= total_required_singles

                # **Adding Sale Items**
                sale_item = SaleItem(
                    sale_id=final_sale_id,
                    register_id=open_register.id,
                    product_id=product.id,
                    quantity=quantity,
                    unit_price=citem['sale_price'],
                    discount=(citem['sale_price'] * quantity) * (citem.get('discount_percentage', 0) / 100),
                    total_price=product.purchase_price_pack if citem['unit_type'].lower() == 'pack' else product.purchase_price_single,
                    unit_type=unit_type,
                    is_return=False
                )
                self.session.add(sale_item)

            # **Handling Credit Transactions**
            if payment_method.lower() == "credit" and credit_amount > 0 and customer_id:
                transaction_date = self.sale.sale_date if self.sale else sale.sale_date
                credit_transaction = CreditTransaction(
                    customer_id=customer_id,
                    register_id=open_register.id,
                    transaction_date=transaction_date,
                    amount=credit_amount,
                    sale_id=final_sale_id,
                    description=f"Sale ID {final_sale_id}",
                    via="sale",
                    current_credit=customer.current_credit,
                    remaining_credit=customer.current_credit + credit_amount,
                    bank=None
                )
                self.session.add(credit_transaction)
                customer.current_credit += credit_amount
            if bank_ids:
                viass="bankss"
            else:
                viass="hard"
            # **Handling Change Deduction from Customer Credit**
            if change_deducted_from_credit > 0 and customer:
                credit_deduction = CreditTransaction(
                    customer_id=customer_id,
                    register_id=open_register.id,
                    transaction_date=sale.sale_date,
                    amount=-change_deducted_from_credit,  # Deduction from credit
                    description=f"Change deducted from Sale ID {final_sale_id}",
                    via=viass,
                    current_credit=customer.current_credit,
                    remaining_credit=customer.current_credit - change_deducted_from_credit,
                    bank=None
                )
                self.session.add(credit_deduction)
                customer.current_credit -= change_deducted_from_credit

            # **Committing All Changes**
            self.session.commit()
            self.last_sale_id = final_sale_id

            new_sale_data =self.get_new_sale_data(final_sale_id)
            if self.sale_ids==final_sale_id and self.sale_ids!=0:
                if self.previous_sale_data:
                        # If there's a difference, send an email with both the previous and new data
                        self.send_sale_update_email(self.previous_sale_data, new_sale_data)
            self.reset_form()

        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An error occurred while completing the sale: {e}")

    def get_required_singles(self, product, unit_type, quantity):
        if unit_type == "Pack":
            return quantity * product.pack_size
        else:
            return quantity

    def save_receipt_as_pdf(self, sale_id: int):
        if sale_id is None:
            QMessageBox.warning(self, "Invalid Sale ID", "The Sale ID provided is invalid.")
           # self.logger.warning("Attempted to save receipt without a valid Sale ID.")
            return
        try:
            sale = self.session.query(Sale).get(sale_id)
            if not sale:
                QMessageBox.warning(self, "Receipt Error", f"No sale found with Sale ID {sale_id}.")
               # self.logger.warning(f"Attempted to save receipt for non-existent Sale ID: {sale_id}")
                return

            sale_items = self.session.query(SaleItem).filter_by(sale_id=sale_id).all()
            company_details = self.session.query(CompanyDetails).first()
            html = self.generate_receipt_html_builtin(sale, sale_items, company_details)

            if not html:
                QMessageBox.warning(self, "Receipt Error", "Failed to generate receipt HTML.")
               # self.logger.error(f"Failed to generate receipt HTML for Sale ID: {sale_id}")
                return

            options = QFileDialog.Options()
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                "Save Receipt",
                os.path.expanduser("~"),
                "PDF Files (*.pdf);;All Files (*)",
                options=options
            )

            if file_path:
                if not file_path.lower().endswith(".pdf"):
                    file_path += ".pdf"
                printer = QPrinter(QPrinter.HighResolution)
                printer.setOutputFormat(QPrinter.PdfFormat)
                printer.setOutputFileName(file_path)
                self.setup_80mm_printer(printer)

                doc = QTextEdit()
                doc.setHtml(html)
                doc.print_(printer)

                self.display_status(f"Receipt saved to {file_path}.", "success")
                QMessageBox.information(self, "Receipt Saved", f"Receipt has been saved to {file_path}.")
               # self.logger.info(f"Receipt for Sale ID {sale_id} saved to {file_path}.")
        except Exception as e:
           # self.logger.exception(f"Error saving receipt as PDF: {e}")
            QMessageBox.warning(self, "Saving Receipt Error", f"An error occurred while saving the receipt: {e}")

    def setup_80mm_printer(self, printer: QPrinter):
        try:
            width_mm = 80  # 80mm thermal printer width for receipts
            height_mm = 300  # 300mm height for adequate content 
            width_pt = width_mm / 25.4 * 72
            height_pt = height_mm / 25.4 * 72
            printer.setPageSize(QPrinter.Custom)
            printer.setPaperSize(QSizeF(width_pt, height_pt), QPrinter.Point)
            printer.setPageMargins(0, 0, 0, 0, QPrinter.Point)
            printer.setFullPage(True)
           # self.logger.debug(f"Configured printer for {width_mm}mm width and {height_mm}mm height.")
        except Exception as e:
           # self.logger.exception(f"Error setting up 80mm printer: {e}")
            return None
    def display_status(self, message: str, status_type: str = "info"):
        style = STATUS_TYPES.get(status_type, STATUS_TYPES["info"])
        self.status_label.setStyleSheet(style)
        self.status_label.setText(message)
       # self.logger.debug(f"Status updated: {message} with status_type: {status_type}")

    def reset_form(self):
        self.cart = []
        self.cart_table.setRowCount(0)
        self.add_cart_row()
        self.update_totals()
        self.received_amount_input.setText("0")
        self.payment_method_combo.setCurrentIndex(0)
        self.customer_search_bar.setCurrentIndex(-1)
        self.customer_search_bar.lineEdit().clear()
       # self.current_credit_label.setText("Current Credit: RS 0.00")
        #self.global_tax_input.setText("0.00")
        self.phone_number_input.setText("")
       # self.overall_discount_input.setText("0.00")
        #self.tax_type_combo.setCurrentIndex(0)
        #self.discount_type_combo.setCurrentIndex(0)
       # self.btn_update_discount.setEnabled(True)
        self.sale_id_input.setReadOnly(True)
        self.sale_id_input.setText("Auto-generated")
        self.sale = None
        self.previous_sale_data=None
        
        # Reset category selection to "All Categories"
        if hasattr(self, 'category_combo'):
            self.category_combo.setCurrentIndex(0)
        
        self.display_status("Sales form has been reset.", "success")
       # self.logger.info("Sales form has been reset.")
        self.clear_product_details()

    def load_existing_sale(self, sale: Sale):
        try:
            self.sale = sale
            self.sale_id_input.setText(str(sale.id))
            self.sale_id_input.setReadOnly(True)
           
            self.sale_ids=self.sale.id
            self.original_credit = sale.total_amount - sale.received_amount if sale.payment_method == "Credit" else 0.0
            self.bank_ids=sale.bank_ids  if sale.payment_method=="Online" else None
            self.original_payment_method = sale.payment_method
            self.original_amount=sale.received_amount
            if sale.customer:
                customer_name = sale.customer.name
                idx = self.customer_search_bar.findText(customer_name)
                if idx >= 0:
                    self.customer_search_bar.setCurrentIndex(idx)
                else:
                    self.customer_search_bar.addItem(customer_name)
                    self.customer_search_bar.setCurrentIndex(self.customer_search_bar.count() - 1)
                self.update_current_credit()
            else:
                self.customer_search_bar.setCurrentIndex(-1)
                self.customer_search_bar.lineEdit().setText('Walk-in Customer')
                

            if sale.payment_method:
                idx = self.payment_method_combo.findText(sale.payment_method)
                if idx >= 0:
                    self.payment_method_combo.setCurrentIndex(idx)
                else:
                    self.payment_method_combo.setCurrentIndex(0)
            else:
                self.payment_method_combo.setCurrentIndex(0)

            self.received_amount_input.setText(str(sale.received_amount))
            self.cart = []
            self.cart_table.setRowCount(0)

            sale_items = self.session.query(SaleItem).filter_by(sale_id=sale.id).all()
            self.previous_sale_data = self.save_previous_sale_data(sale.id)
            
            for si in sale_items:
                product = si.product
                # If formula doesn't exist, "Name - (N/A)" was used, but let's just find product in the dict by matching the actual product object
                unit_type = "Pack" if (si.unit_type == UnitTypeEnum.pack)  else "Single"
                quantity = si.quantity  
                discount_percentage = 0.0
                if (si.unit_price * quantity) != 0:
                    discount_percentage = (si.discount / (si.unit_price * quantity)) * 100

                item = {
                    'product': product,
                    'unit_type': unit_type,
                    'sale_price': si.unit_price,
                    'quantity': quantity,
                    'discount_percentage': discount_percentage,
                    'is_return': si.is_return,
                    'total_price': si.total_price
                }
                self.cart.append(item)

            for i, citem in enumerate(self.cart):
                self.add_cart_row()
                product_input = self.cart_table.cellWidget(i, 0)

                # Re-find display text by reversed lookup
                for disp_text, prod_obj in self.product_dict.items():
                    if prod_obj == citem['product']:
                        product_input.setText(disp_text)
                        break

                qty_input = self.cart_table.cellWidget(i, 1)
                qty_input.setText(f"{citem['quantity']:.2f}")

                discount_input = self.cart_table.cellWidget(i, 2)
                discount_input.setText(f"{citem['discount_percentage']:.2f}")

                unit_type_combo = self.cart_table.cellWidget(i, 3)
                unit_type_combo.setText(citem['unit_type'])

                sale_price_display = self.cart_table.cellWidget(i, 4)
                sale_price_display.setText(f"{citem['sale_price']:.2f}")

                total_price_item = self.cart_table.item(i, 5)
                discount=((citem['sale_price']*citem['quantity'])*citem['discount_percentage'])/100
                total_price_item.setText(f"RS {citem['sale_price']*citem['quantity'] -discount:.2f}")

            self.update_totals()
            self.display_status(f"Loaded Sale ID {sale.id} for editing.", "confirmation")
           # self.logger.info(f"Loaded Sale ID {sale.id} for editing.")
        except Exception as e:
           # self.logger.exception("Failed to load existing sale.")
            QMessageBox.critical(self, "Error", f"Error loading sale: {e}")
            self.display_status("Failed to load the sale.", "error")

    def update_totals(self):
        total_before_discount = sum(item['sale_price'] * item['quantity'] for item in self.cart if item['product'])
        total_item_discount = sum(
            (item['sale_price'] * item['quantity']) * (item['discount_percentage'] / 100)
            for item in self.cart if item['product']
        )
        subtotal_after_item_discount = total_before_discount - total_item_discount

        #try:
         #   overall_discount_value = float(self.overall_discount_input.text())
        #except ValueError:
         #   overall_discount_value = 0.0
          #  self.overall_discount_input.setText("0.00")

        #if self.discount_type_combo.currentText() == "Percentage":
        overall_discount_amount = subtotal_after_item_discount# * (overall_discount_value / 100)
        #else:
         #   overall_discount_amount = min(overall_discount_value, subtotal_after_item_discount)

        subtotal_after_overall_discount = subtotal_after_item_discount 

      #  try:
       #     tax_value = float(self.global_tax_input.text())
      #  except ValueError:
       #     tax_value = 0.0
       #     self.global_tax_input.setText("0.00")

        #if self.tax_type_combo.currentText() == "Percentage":
        #    total_tax = subtotal_after_overall_discount * (tax_value / 100)
        #    tax_display_str = f"Total Tax ({tax_value:.2f}%): RS {total_tax:.2f}"
      #  else:
       #     total_tax = min(tax_value, subtotal_after_overall_discount)
       #     tax_display_str = f"Total Tax: RS {total_tax:.2f}"

        total_payable = subtotal_after_overall_discount 
        self.total_before_discount_label.setText(f"Total Before Discount: RS {total_before_discount:.2f}")
        self.total_discount_label.setText(f"Total Discount: RS {total_item_discount :.2f}")
       # self.total_tax_label.setText(tax_display_str)
        self.total_payable_label.setText(f"RS {total_payable:.2f}")
        #self.logger.debug(f"Totals updated: Before Discount={total_before_discount}, "
         #               f"Discount={total_item_discount + overall_discount_amount}, "
          #              f"Tax={total_tax}, Payable={total_payable}")

    def clear_cart(self):
        self.cart = []
        self.cart_table.setRowCount(0)
        self.add_cart_row()
        self.update_totals()
        self.display_status("Cart cleared.", "success")
       # self.logger.info("Cart cleared.")

    ''' 
    def apply_global_discount(self):
        try:
            global_discount = float(self.overall_discount_input.text())
            if not (0.0 <= global_discount <= 100.0):
                raise ValueError

            for row, item in enumerate(self.cart):
                if item['discount_percentage'] == 0 and item['product']:
                    item['discount_percentage'] = global_discount
                    discount_input = self.cart_table.cellWidget(row, 2)
                    if discount_input:
                        discount_input.setText(f"{global_discount:.2f}")
                   # self.logger.debug(f"Applied global discount {global_discount}% to {item['product'].name}.")

            for i in range(len(self.cart)):
                self.recalculate_cart_item(i)
            self.update_totals()
            self.display_status("Global discount applied to eligible items.", "success")
           # self.logger.info(f"Global discount set to {global_discount}%.")
        except ValueError:
            QMessageBox.warning(self, "Input Error", "Global discount must be between 0 and 100%.")
           # self.logger.warning(f"Invalid global discount entered: {self.overall_discount_input.text()}")
            self.overall_discount_input.setText("0.00")
        '''
    
    def restore_inventory(self, product: Product, unit_type: str, quantity: float):
        if unit_type == "Single":
            product.stock_single += quantity
           # self.logger.debug(f"Restored {quantity} Singles for {product.name}. New stock_single: {product.stock_single}")
        else:
            product.stock_pack += quantity
           # self.logger.debug(f"Restored {quantity} Packs for {product.name}. New stock_pack: {product.stock_pack}")
        self.session.commit()

    
    def generate_receipt_html_builtin(self, sale, sale_items, company_details):
        try:
            company_details = self.session.query(CompanyDetails).first()
            company_name = company_details.name or 'Your Store'
            company_address = company_details.address or '1234 Street, City, Country'
            company_phone = company_details.phone or '123-456-7890'
            website = company_details.website or 'Write your footer Note'
            sale_id = sale.id
            sale_date = sale.sale_date.strftime('%Y-%m-%d %H:%M:%S')
            cashier = self.user.username if self.user else 'Admin'
            customer = sale.customer.name if sale.customer else 'Walk-in Customer'
            total_amount = float(sale.total_amount)
            total_discount = float(sum(item.discount for item in sale_items))
            logo_path = company_details.logo_path or ''
            phone_number = sale.phone_number if sale.phone_number else "N/A"
            subtotalss =float(sum(item.unit_price * item.quantity for item in sale_items))

            try:
                total_tax_str = self.total_tax_label.text().split('RS')[1].strip()
                total_tax = (float(total_tax_str))
                global_tax_rate = float(self.total_tax_label.text().split('(')[1].split('%')[0]) if '(' in self.total_tax_label.text() else 0.0
            except:
                total_tax = 0
                global_tax_rate = 0.0

            total_payable_str = subtotalss -total_discount
            total_payable = (float(total_payable_str))
            received_amount = float(sale.received_amount)
            change = int(sale.change)

            # Beautiful receipt HTML
            html = f"""
            <!DOCTYPE html>
            <html lang="en">
            <head>
                <meta charset="UTF-8">
                <title>Receipt</title>
                <style>
                    * {{
                        margin: 0 !important;
                        padding: 0 !important;
                        box-sizing: border-box !important;
                    }}
                    body {{
                        font-family: 'Courier New', monospace;
                        background-color: white;
                        font-size: 14px;
                        margin: 0 !important;
                        padding: 0 !important;
                    }}
                    .receipt-container {{
                        width: 80mm !important;
                        max-width: 80mm !important;
                        min-width: 80mm !important;
                        background: white;
                        padding: 0 !important;
                        margin: 0 !important;
                        
                        box-sizing: border-box;
                    }}
                    .header {{
                        text-align: center;
                        border-bottom: 2px solid #000;
                        padding-bottom: 4px;
                        margin: 2px 0;
                    }}
                    .header h2 {{
                        font-size: 18px;
                        margin-bottom: 6px;
                        color: #000;
                    }}
                    .header p {{
                        font-size: 14px;
                        margin: 3px 0;
                        color: #555;
                    }}
                    .info, .totals {{
                        font-size: 14px;
                        margin: 4px 0;
                       
                    }}
                    .info-row {{
                        display: block;
                        margin: 4px 0;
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
                        margin: 4px 0;
                    }}
                    .info strong, .totals strong {{
                        color: #000;
                    }}
                    table {{
                        width: 100%;
                        border-collapse: collapse;
                        margin-top: 2px;
                        table-layout: fixed;  /* Ensures fixed column widths */
                        border: 1px solid #000; /* Complete table border */
                        font-size: 13px;
                    }}
                    th {{
                        font-size: 14px;
                        padding: 6px;
                        text-align: center;
                        border: 1px solid #000; /* Complete border for header cells */
                        background: #f0f0f0;
                        font-weight: bold;
                    }}
                     td {{
                        font-size: 13px;
                        padding: 4px;
                        text-align: center;
                        border: 1px solid #000; /* Complete border for all cells */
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
                    /* Ensure proper column width distribution */
                    th.product {{ width: 40%; }}  
                    th.price, th.qty, th.total {{ width: 20%; }}  

                    .footer {{
                        text-align: center;
                        font-size: 12px;
                        margin-top: 2px;
                        border-top: 2px solid #000;
                        padding-top: 4px;
                    }}
                    .footer .policy-item {{
                        text-align: left; /* Ensure left alignment for policy items */
                        margin-left: 0; /* Reset margin to start from the left edge */
                    }}
                    .website-text {{
                        font-style: italic;
                        color: #555;
                        text-decoration: underline;
                    }}
                    .footer p {{
                        margin: 4px 0;
                    }}
                </style>
            </head>
            <body>
                <div class="receipt-container">
                    <div class="header">
                       
                        <h2>{company_name}</h2>
                        <p>{company_address}</p>
                        <p>Phone:{company_phone}</p>
                    </div>
                    <div class="info">
                        <table style="width: 100%; border: none;">
                            <tr style="border: none;">
                                <td style="border: none; text-align: left;"><strong>Bill No:</strong> {sale_id}</td>
                                <td style="border: none; text-align: right;"><strong>Date:</strong> {sale_date}</td>
                            </tr>
                            <tr style="border: none;">
                                <td style="border: none; text-align: left;"><strong>Customer:</strong> {customer}</td>
                                <td style="border: none; text-align: right;"><strong>Sale Man:</strong> {phone_number}</td>
                            </tr>
                            <tr style="border: none;">
                                <td style="border: none; text-align: left;"><strong>Cashier:</strong> {cashier}</td>
                                <td style="border: none;"></td>
                            </tr>
                        </table>
                    </div>

                    <table>
                        <thead>
                            <tr>
                                <th class="sn">SN</th>
                                <th class="product">Product Description</th>
                                <th class="qty">Qty</th>
                                <th class="price">Price</th> 
                                <th class="total">Total  </th>
                            </tr>
                        </thead>
                        <tbody>
            """
            valuesss=0
            quantitis=0
            presentcredit=sale.customer.current_credit if sale.customer else 0.0
            receivedammount=sale.received_amount if sale.received_amount else 0.0
            creditamount= total_payable - sale.received_amount if sale.received_amount<=total_payable else 0.0
            previousbalamce=presentcredit-creditamount
            sn = 1  # Initialize serial number counter
            for item in sale_items:
                product_name = item.product.name
                unit_price = item.unit_price
                quantity = int(item.quantity)
                valuesss = valuesss + 1
                subtotal = abs(unit_price * quantity)
                quantitis=quantitis+quantity

                if item.product.formulation and item.product.formulation.name.lower() == "weighted":
                    quantity_display = f"{quantity} kg" if item.unit_type == "Pack" else f"{quantity} g"
                else:
                    quantity_display = f"{quantity}"

                html += f"""
                    <tr>
                         <td>{sn}</td>
                        <td>{product_name}</td>
                        <td>{quantity_display}</td>
                        <td>{unit_price:.1f}</td>
                        <td>{subtotal:.1f}  </td>
                    </tr>
                """
                sn += 1  # Increment serial number for next item
            html += f"""
                    <tr>
                        <td></td>
                        <td>Totals Quantity Product </td>
                        <td>{quantitis}</td>
                        <td>Gross Total</td>
                        <td>{subtotalss:.2f} </td>
                    </tr>
                """
            html += f"""
                    <tr>
                        <td></td>
                        <td>Products</td>
                        <td>{valuesss}</td>
                        <td>Discount </td>
                        <td>{total_discount:.2f} </td>
                    </tr>
                """
            html += f"""
                    <tr>
                        <td></td>
                        <th>This Bill</th>
                        <th>Previous Balance</th>
                        <th>Total Balance</th>
                        <td></td>
                       
                    </tr>
                """
            html += f"""
                    <tr>
                        <td></td>
                        <td>{creditamount:.2f}</td>
                        <td>{previousbalamce:.2f}</td>
                        <td>{presentcredit:.2f}</td>
                        <td></td>
                    </tr>
                """


            html += f"""
                        </tbody>
                    </table>
                    
                    <div class="totals">
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Received Amount:&nbsp;&nbsp; {received_amount:.2f}</strong></p>

                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Net Total:&nbsp;&nbsp; {total_payable:.2f}</strong></p>
                    </div>
                <hr>
                    <div class="footer">
               """
            print(f"Split website lines: {website.replace('\r\n', '\n').split('\n')}")

            # Split the website text into lines, handling both \n and \r\n
            policy_lines = website.replace('\r\n', '\n').split('\n')
            for line in policy_lines:
                if line.strip():  # Avoid empty lines
                    html += f'<p class="policy-item">{line.strip()}</p>'

            html += f"""
                    <p>Developed by: UR SOFT</p>
                            
                        </div>
                    </div>
                </body>
                </html>
                """

            return html
        except Exception as e:
            return ""



    def start_receipt_printing_thread(self, sale_id, receipt_size):
        pass

    # ... [Other methods remain unchanged] ...

    # Make sure to update all methods that reference column indices
    # according to the new column order. For example, update `recalculate_cart_item` method.

    def recalculate_cart_item(self, row):
        item = self.cart[row]
        if not item['product']:
            self.cart[row]['total_price'] = 0.0
            total_price_item = self.cart_table.item(row, 5)
            if not total_price_item:
                total_price_item = QTableWidgetItem("RS 0.00")
                self.cart_table.setItem(row, 5, total_price_item)
            total_price_item.setText("RS 0.00")
            return

        subtotal = item['sale_price'] * item['quantity']
        discount_amount = subtotal * (item['discount_percentage'] / 100)
        total_price = subtotal - discount_amount
        item['total_price'] = total_price

        total_price_item = self.cart_table.item(row, 5)
        if not total_price_item:
            total_price_item = QTableWidgetItem()
        total_price_item.setText(f"RS {total_price:.2f}")

        purchase_price = item['product'].purchase_price_pack if item['unit_type'] == "Pack" else item['product'].purchase_price_single
        if total_price < purchase_price * item['quantity']:
            for col in range(self.cart_table.columnCount()):
                cell = self.cart_table.item(row, col)
                if not cell:
                    cell = QTableWidgetItem()
                    self.cart_table.setItem(row, col, cell)
                cell.setBackground(QColor("#FFFF00"))
        else:
            for col in range(self.cart_table.columnCount()):
                cell = self.cart_table.item(row, col)
                if cell:
                    cell.setBackground(QColor("#FFFFFF"))

    def search_sale_by_id(self):
        sale_id_str = self.sale_id_input.text().strip()

        # 1) Ensure the user typed something
        if not sale_id_str or sale_id_str.lower() == "auto-generated":
            QMessageBox.warning(self, "Input Error", "Please enter a valid Sale ID.")
           # self.logger.warning("No valid Sale ID entered for searching.")
            return

        # 2) Ensure it's an integer
        try:
            sale_id = int(sale_id_str)
        except ValueError:
            QMessageBox.warning(self, "Input Error", "Sale ID must be an integer.")
           # self.logger.warning(f"Non-integer Sale ID entered: {sale_id_str}")
            return

        # 3) Check if the sale ID actually exists in DB
        sale = self.session.query(Sale).filter_by(id=sale_id).first()
        if not sale:
            QMessageBox.warning(self, "Not Found", f"No sale found with ID {sale_id}. Please try again.")
           # self.logger.warning(f"No sale found with ID: {sale_id}")
            return

        # 4) If it exists, load it
        self.load_existing_sale(sale)
        self.display_status(f"Loaded Sale ID {sale_id} for editing.", "confirmation")
       # self.logger.info(f"Loaded Sale ID {sale_id} for editing.")

    # ... [Ensure all other methods use the correct column indices as per the new order] ...



