from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QLineEdit, QFormLayout, QGroupBox, QComboBox,
    QDateEdit, QMessageBox, QDialog, QSpacerItem, QSizePolicy, QStyledItemDelegate,
    QScrollArea
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon
from sqlalchemy.exc import IntegrityError
from models import SessionLocal, BankTransaction, CreditTransaction, Customer, Bank, get_local_time
from datetime import datetime
import logging

from views.register_view import RegisterView

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.FileHandler('payments_view.log')
handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

class PaymentExpenseView(QWidget):
    def __init__(self, register_view: RegisterView,session=None, main_window=None, parent=None):
        super().__init__(parent)
        self.session = session if session else SessionLocal()
        self.main_window = main_window
        self.register_view = register_view
        self.init_ui()

    def init_ui(self):
        """Initialize the Payments UI with advanced styling and layout."""
        self.setWindowTitle("Payments Management")
        self.setMinimumWidth(1000)
        self.setStyleSheet(""" 
            QWidget {
                background-color: #f7f9fc;
                font-family: Arial, sans-serif;
                color: #333;
            }
            QLabel {
                color: #444;
                font-size: 16px;
            }
            QLineEdit, QTextEdit, QComboBox, QDateEdit {
                padding: 10px;
                border: 1px solid #ccc;
                border-radius: 8px;
                background-color: #fff;
                font-size: 14px;
            }
            QTableWidget {
                background-color: #ffffff;
                gridline-color: #dee2e6;
                font-size: 14px;
                border: 1px solid #ccc;
            }
            QHeaderView::section {
                background-color: #2C3E50;
                color: white;
                padding: 8px;
                font-size: 14px;
                border: 1px solid #ddd;
            }
            QTableWidget::item:selected {
                background-color: #d1ecf1;
                color: #0c5460;
            }
            QPushButton {
                padding: 10px 20px;
                border-radius: 8px;
                background-color: #4CAF50;
                color: white;
                font-size: 16px;
            }
            QPushButton:hover {
                background-color: #45A049;
            }
            QGroupBox {
                border: 1px solid #ccc;
                border-radius: 12px;
                padding: 20px;
                background-color: #fafafa;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 0 10px;
                font-size: 18px;
                font-weight: bold;
                color: #1F2937;
            }
            QScrollArea {
                background-color: transparent;
            }
        """)

        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        # Header Layout with Title and Refresh Button
        header_layout = QHBoxLayout()
        title_label = QLabel("Payment Management")
        title_label.setFont(QFont("Arial", 24, QFont.Bold))
        title_label.setAlignment(Qt.AlignLeft)

        refresh_button = QPushButton("Refresh")
        refresh_button.setIcon(QIcon.fromTheme("view-refresh"))
    

        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(refresh_button)
        main_layout.addLayout(header_layout)

        # Add the new "Bank Payment / Add Balance" Button
        bank_payment_button = QPushButton("Bank Payment / Add Balance")
        bank_payment_button.clicked.connect(self.open_bank_payment_dialog)
        main_layout.addWidget(bank_payment_button)
        bank_payments_button = QPushButton("Customer / Add Balance")
        bank_payments_button.clicked.connect(self.open_customer_payment_dialog)
        main_layout.addWidget(bank_payments_button)

       
       
      
      
        
      
      

        

    

    def open_bank_payment_dialog(self):
        """Open the Bank Payment / Add Balance dialog."""
        dialog = BankPaymentDialog(self.session, self)
        dialog.exec_()
        self.register_view.update_bank_manually()
        self.register_view.update_bank_manually_pau()
    def open_customer_payment_dialog(self):
        """Open the Bank Payment / Add Balance dialog."""
        dialog = CustomerPaymentDialog(self.session, self)
        dialog.exec_()
        self.register_view.update_hard_cash_received()
        self.register_view.update_received_credit_from_customer()
        self.register_view.update_bank_credit_customer()

   
    
from PyQt5.QtWidgets import QDialog, QComboBox, QLineEdit, QLabel, QVBoxLayout, QFormLayout, QDialogButtonBox, QMessageBox, QPushButton, QGroupBox
from PyQt5.QtCore import Qt
from models import BankTransaction, Bank
from datetime import datetime

class BankPaymentDialog(QDialog):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.bank = None  # Will be set after selecting the bank
        self.setWindowTitle("Transaction for Bank")
        self.setMinimumSize(400, 300)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)

        # Form Group for Bank Selection
        form_group = QGroupBox("Select Bank")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        # Bank Selection ComboBox
        self.bank_combo = QComboBox()
        self.populate_banks()  # Populate ComboBox with banks
        self.bank_combo.currentIndexChanged.connect(self.on_bank_selected)  # Connect index change to handler
        form_layout.addRow(QLabel("Select Bank:"), self.bank_combo)

        layout.addWidget(form_group)

        # Form Group for Transaction Details
        form_group = QGroupBox("Payment Details")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        # Amount Input
        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("Enter amount (RS)")
        form_layout.addRow(QLabel("Amount (RS):"), self.amount_input)

        # Payment Action ComboBox
        self.payment_action_combo = QComboBox()
        self.payment_action_combo.addItem("Pay Payment")
        self.payment_action_combo.addItem("Add Payment")
        form_layout.addRow(QLabel("Payment Action:"), self.payment_action_combo)

        # Description Input
        self.description_input = QLineEdit()
        self.description_input.setPlaceholderText("Enter payment description")
        form_layout.addRow(QLabel("Description:"), self.description_input)

        layout.addWidget(form_group)

        # Buttons
        btn_layout = QHBoxLayout()
        self.btn_save = QPushButton("Save Payment")
        self.btn_save.setIcon(QIcon.fromTheme("money"))
        self.btn_save.clicked.connect(self.save_payment)
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setIcon(QIcon.fromTheme("process-stop"))
        self.btn_cancel.clicked.connect(self.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_save)
        btn_layout.addWidget(self.btn_cancel)

        layout.addLayout(btn_layout)

    def populate_banks(self):
        """Populate the bank combo box with available banks."""
        self.bank_combo.clear()  # Clear existing items to avoid duplication
        self.bank_combo.addItem("Select Bank", None)  # Add a placeholder option at the start
        
        # Populate the combo box with the available banks
        banks = self.session.query(Bank).all()
        for bank in banks:
            self.bank_combo.addItem(bank.name, bank.id)  # Set the bank ID as userData for each item

    def on_bank_selected(self):
        """Update the selected bank when a bank is selected."""
        bank_id = self.bank_combo.itemData(self.bank_combo.currentIndex())  # Fetch bank ID from ComboBox
        if bank_id:
            self.bank = self.session.query(Bank).get(bank_id)
            print(f"Selected Bank: {self.bank.name}")  # Debugging output
        else:
            self.bank = None
            print("No bank selected")  # Debugging output

    def save_payment(self):
        """Save the payment or balance addition to the bank."""
        try:
            # Ensure that a bank is selected
            if not self.bank:
                raise ValueError("Please select a bank before proceeding with the transaction.")

            # Get the amount entered by the user
            amount_str = self.amount_input.text().strip()
            amount = float(amount_str)

            if amount <= 0:
                raise ValueError("Amount must be greater than 0.")
            
            # Get the selected action (Pay or Add)
            action = self.payment_action_combo.currentText()
            description = self.description_input.text().strip()
            if action == "Pay Payment":
                vias="receive"
            else:
                vias="add"
            # If action is 'Pay Payment', reduce the bank's balance
            if action == "Pay Payment":
                
                amount = -amount  # Negative value to subtract from the balance

            # Update the bank's current balance
            previous_balance = self.bank.current_balance
            self.bank.current_balance += amount
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            # Create the bank transaction record
            bank_transaction = BankTransaction(
                bank_id=self.bank.id,
                transaction_date=datetime.utcnow(),
                register_id=current_register_id,
                via=vias,
                amount=amount,
                current_balance=previous_balance,
                remaining_balance=self.bank.current_balance,
                description=description
            )

            # Add the transaction to the session and commit it
            self.session.add(bank_transaction)
            self.session.commit()

            # Show success message
            QMessageBox.information(self, "Success", f"Transaction successful. New balance: RS {self.bank.current_balance:.2f}")
            logger.info(f"Transaction completed: {action} RS {amount:.2f} for {self.bank.name}. New balance: RS {self.bank.current_balance:.2f}")
            
            self.accept()

        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
            logger.warning(f"Input error during payment: {ve}")
        except Exception as e:
            self.session.rollback()
            # Ensure that self.bank is not None before logging the exception
            if self.bank:
                logger.exception(f"Unexpected error during payment for {self.bank.name}.")
            else:
                logger.exception("Unexpected error during payment. No bank selected.")
            QMessageBox.critical(self, "Error", f"An error occurred: {e}")

from PyQt5.QtWidgets import QDialog, QComboBox, QLineEdit,QCompleter, QLabel, QVBoxLayout, QFormLayout, QDialogButtonBox, QMessageBox, QPushButton, QGroupBox, QHBoxLayout
from PyQt5.QtCore import Qt
from models import CreditTransaction, Customer, RegisterSession, RegisterSessionStatus
from datetime import datetime

class CustomerPaymentDialog(QDialog):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.customer = None  # This will be set when the customer is selected
        self.setWindowTitle("Transaction for Customer")
        self.setModal(True)
        self.setFixedSize(400, 500)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)

        # Form Group for Customer Selection
        form_group = QGroupBox("Select Customer")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        # Customer Selection ComboBox
        self.customer_combo = QComboBox()
          # Populate ComboBox with customers
        self.customer_combo.currentIndexChanged.connect(self.on_customer_selected) 
        self.customer_combo.setEditable(True) # Connect index change to handler
        form_layout.addRow(QLabel("Select Customer:"), self.customer_combo)
        self.populate_customers()
        layout.addWidget(form_group)

        # Form Group for Transaction Details
        form_group = QGroupBox("Transaction Details")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        # Transaction Type ComboBox
        transaction_type_combo = QComboBox()
        transaction_type_combo.addItem("Receive Payment")
        transaction_type_combo.addItem("Add Credit")

        amount_input = QLineEdit()
        amount_input.setPlaceholderText("Enter amount (RS)")

        description_input = QLineEdit()
        description_input.setPlaceholderText("Enter transaction description")

        payment_method_combo = QComboBox()
        payment_method_combo.addItem("Cash")
        payment_method_combo.addItem("Bank")

        bank_combo = QComboBox()
        bank_combo.setEnabled(False)  # Initially disabled

        # Load available banks
        banks = self.session.query(Bank).all()
        for bank in banks:
            bank_combo.addItem(bank.name, bank.id)

        # Enable/disable bank selection based on payment method
        def update_bank_selection():
            bank_combo.setEnabled(payment_method_combo.currentText() == "Bank")

        payment_method_combo.currentTextChanged.connect(update_bank_selection)

        # Enable/disable payment method and bank combo based on transaction type
        def update_transaction_type():
            is_payment = transaction_type_combo.currentText() == "Receive Payment"
            payment_method_combo.setEnabled(is_payment)
            bank_combo.setEnabled(is_payment and payment_method_combo.currentText() == "Bank")

        transaction_type_combo.currentTextChanged.connect(update_transaction_type)

        form_layout.addRow(QLabel("Transaction Type:"), transaction_type_combo)
        form_layout.addRow(QLabel("Amount (RS):"), amount_input)
        form_layout.addRow(QLabel("Payment Method:"), payment_method_combo)
        form_layout.addRow(QLabel("Bank:"), bank_combo)
        form_layout.addRow(QLabel("Description:"), description_input)

        layout.addWidget(form_group)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("Save Transaction")
        btn_save.setIcon(QIcon.fromTheme("money"))
        btn_save.clicked.connect(lambda: self.save_transaction(
            transaction_type_combo.currentText(),
            amount_input.text(), 
            description_input.text(),
            payment_method_combo.currentText(), 
            bank_combo.currentData()
        ))
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setIcon(QIcon.fromTheme("process-stop"))
        btn_cancel.clicked.connect(self.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_cancel)

        layout.addLayout(btn_layout)

        

    def populate_customers(self):
        """Populate the customer combo box with available customers."""
        self.customer_combo.clear()  # Clear existing items to avoid duplication
        self.customer_combo.addItem("", None)  # Add a placeholder option at the start

        # List to store customer information to be displayed in the combo box
        customer_data = []
        customers = self.session.query(Customer).all()

        # Populate the combo box with customers' names, addresses, and phones
        for customer in customers:
            # Format customer data to display name, address, and phone in the dropdown
            display_text = f"{customer.name} - {customer.address} - {customer.phone}"
            self.customer_combo.addItem(display_text, customer.id)  # Store customer ID in item data
            customer_data.append(display_text)

        # Create a completer model with the customer data
        
        
        # Create a QCompleter for filtering the customers in the combo box
        completer = QCompleter(customer_data, self)
        completer.setCaseSensitivity(Qt.CaseInsensitive)  # Allow case-insensitive search
        completer.popup().setFixedWidth(500)  # Match based on any part of the string (name, address, or phone)

        # Set the completer on the combo box
        self.customer_combo.setCompleter(completer)

       

    def on_customer_selected(self):
        """Update the selected customer when a customer is selected."""
        customer_id = self.customer_combo.itemData(self.customer_combo.currentIndex())  # Fetch customer ID from ComboBox

        if customer_id:  # Only proceed if a valid customer is selected
            self.customer = self.session.query(Customer).get(customer_id)
            print(f"Selected Customer: {self.customer.name}")  # Debugging output
        else:
            self.customer = None
            print("No customer selected")  # Debugging output

    def save_transaction(self, transaction_type, amount_str, description, payment_method, bank_id):
        """Save the transaction (payment or credit) for the customer."""
        try:
            if not self.customer:
                raise ValueError("Please select a customer before proceeding with the transaction.")
          
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError("Amount must be positive.")
            bank = self.session.query(Bank).get(bank_id) if payment_method == "Bank" else None
            if payment_method == "Bank" and bank:
                    transaction_description = f"Payment received via Bank: {bank.name}"
               
                   
           
      
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id = open_registers.id
            via="hard"
            if payment_method=="Bank" and bank:
                    via="bank"
            else:
                    via="hard"
            # If transaction type is "Receive Payment", deduct from customer credit
            if transaction_type == "Receive Payment":
                # Ensure the customer has enough credit for the payment
                if self.customer.current_credit < amount:
                    raise ValueError("Insufficient credit for this payment.")
                
                self.customer.current_credit -= amount
                transaction_description = (
                    description.strip() or f"Payment received via {payment_method}"
                )
                # Add credit transaction for receiving payment
                transaction = CreditTransaction(
                    customer_id=self.customer.id,
                    register_id=current_register_id,
                    via=via,
                    transaction_date=datetime.utcnow(),
                    amount=-amount,  # Negative amount for payment
                    description=transaction_description,
                    current_credit=self.customer.current_credit + amount,
                    remaining_credit=self.customer.current_credit
                )

                self.session.add(transaction)

                # Register ID for transaction
                open_register = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
                current_register_id = open_register.id if open_register else None

                # Check if it's a bank transaction
                bank = self.session.query(Bank).get(bank_id) if payment_method == "Bank" else None

                if bank:
                    # Add bank transaction for the payment
                    bank.current_balance += amount
                    bank_transaction = BankTransaction(
                        bank_id=bank.id,
                        transaction_date=datetime.utcnow(),
                        amount=amount,
                        via="customer",
                        register_id=current_register_id,
                        description=f"Payment received from {self.customer.name}",
                        current_balance=bank.current_balance,
                        remaining_balance=bank.current_balance
                    )
                    self.session.add(bank_transaction)

            elif transaction_type == "Add Credit":
                # Update customer credit
                self.customer.current_credit += amount
                # Add credit transaction
                open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
                current_register_id=open_registers.id
                transaction_description = description.strip() or "Credit added manually"
                transaction = CreditTransaction(
                    customer_id=self.customer.id,
                    register_id=current_register_id,
                    via="customer",
                    transaction_date=datetime.utcnow(),
                    amount=amount,  # Positive amount indicates added credit
                    description=transaction_description,
                    current_credit=self.customer.current_credit - amount,
                    remaining_credit=self.customer.current_credit
                )

                self.session.add(transaction)

            self.session.commit()
            QMessageBox.information(self, "Success", f"Transaction recorded successfully for {self.customer.name}.")
            
            self.accept()
        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An error occurred while saving the transaction: {e}")


