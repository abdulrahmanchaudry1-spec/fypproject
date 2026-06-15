from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QAbstractItemView,QHeaderView,
    QPushButton, QLabel, QLineEdit, QFormLayout, QGroupBox, QComboBox, QDialog, QMessageBox
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from sqlalchemy.orm import sessionmaker
from models import TransactionHistory  # Import your transaction model

class TransactionView(QWidget):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.init_ui()

    def init_ui(self):
        """Initialize the Transaction UI."""
        self.setWindowTitle("Add or Withdraw Transaction")
        self.setMinimumWidth(900)
        self.setStyleSheet("""
            QWidget {
                background-color: #f7f9fc;
                font-family: Arial, sans-serif;
                color: #333;
            }
            QLabel {
                color: #444;
                font-size: 14px;
            }
            QLineEdit, QTextEdit, QComboBox {
                padding: 10px;
                border: 1px solid #ccc;
                border-radius: 6px;
                background-color: #fff;
                font-size: 14px;
            }
            QPushButton {
                padding: 8px 16px;
                border-radius: 6px;
                background-color: #2C3E50;
                color: white;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #4682B4;
            }
            QTableWidget {
                background-color: #ffffff;
                gridline-color: #dee2e6;
                font-size: 14px;
                border: 1px solid #ccc;
            }
            QHeaderView::section {
                background-color: #343a40;
                color: white;
                padding: 8px;
                font-size: 14px;
                border: 1px solid #ddd;
            }
            QTableWidget::item:selected {
                background-color: #d1ecf1;
                color: #0c5460;
            }
            QGroupBox {
                border: 1px solid #ccc;
                border-radius: 10px;
                margin-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 0 5px;
                font-size: 16px;
                font-weight: bold;
            }
        """)

        layout = QVBoxLayout(self)

        # Header Section
        header_layout = QVBoxLayout()

        # Total Balance Section
        self.total_balance_label = QLabel("Total Balance: RS 0.00")
        self.total_balance_label.setFont(QFont("Arial", 14))
        self.total_balance_label.setAlignment(Qt.AlignLeft)
        header_layout.addWidget(self.total_balance_label)

        # Transaction Info Section
        transaction_label = QLabel("Add or Withdraw Transaction")
        transaction_label.setFont(QFont("Arial", 24, QFont.Bold))
        transaction_label.setAlignment(Qt.AlignLeft)
        header_layout.addWidget(transaction_label)

        layout.addLayout(header_layout)

        # Transaction Form
        form_group = QGroupBox("Transaction Details")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        self.transaction_type_input = QComboBox()
        self.transaction_type_input.addItems(["Add", "Withdraw"])

        self.amount_input = QLineEdit()
        self.description_input = QLineEdit()  # Changed to QLineEdit for a single-line description input

        form_layout.addRow(QLabel("Transaction Type:"), self.transaction_type_input)
        form_layout.addRow(QLabel("Amount:"), self.amount_input)
        form_layout.addRow(QLabel("Description:"), self.description_input)

        layout.addWidget(form_group)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("Save Transaction")
        btn_save.clicked.connect(self.save_transaction)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.cancel_transaction)

        btn_layout.addStretch()
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_cancel)

        layout.addLayout(btn_layout)

        # Transactions Table
        self.transaction_table = QTableWidget()
        self.transaction_table.setColumnCount(5)
        self.transaction_table.setHorizontalHeaderLabels(['Transaction Type', 'Amount', 'Description', 'Current Balance', 'New Balance'])
        self.transaction_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.transaction_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        self.transaction_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.transaction_table)

        # Load transactions into the table
        self.load_transactions()

    def save_transaction(self):
        """Save the transaction to the database."""
        try:
            transaction_type = self.transaction_type_input.currentText()
            amount = float(self.amount_input.text().strip())
            description = self.description_input.text().strip()  # Using text() for single-line input
           
            if amount <= 0:
                raise ValueError("Amount must be positive.")
            current_balance=0
            # Get the current balance from the database
            current_balance = self.get_current_balance()
            
            # Calculate the new balance
            if transaction_type == "Add":
                new_balance = current_balance + amount
            elif transaction_type == "Withdraw":
                new_balance = current_balance - amount
                amount=-amount
            else:
                raise ValueError("Invalid transaction type.")

            # Store the transaction in the database
            new_transaction = TransactionHistory(
                transaction_type=transaction_type,
                amount=amount,
                description=description,
                current_balance=current_balance,
                new_balance=new_balance,
                user_id=1  # Set the user ID, ideally this should come from the logged-in user
            )

            self.session.add(new_transaction)
            self.session.commit()

            QMessageBox.information(self, "Success", "Transaction saved successfully.")
            self.load_transactions() 
            self.load_transactionsss() 
            self.amount_input.clear() # Refresh the transaction table after saving
        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An error occurred: {e}")

    def cancel_transaction(self):
        """Cancel the current transaction."""
        self.amount_input.clear()
        self.description_input.clear()

    def load_transactions(self):
        """Load the transactions from the database and update the total balance."""
        try:
            # Query all transactions from the database
            transactions = self.session.query(TransactionHistory).order_by(TransactionHistory.created_at.desc()).all()

            self.transaction_table.setRowCount(0)  # Clear the table before loading

            # Populate the table with transaction data
            for txn in transactions:
                row = self.transaction_table.rowCount()
                self.transaction_table.insertRow(row)
                self.transaction_table.setItem(row, 0, QTableWidgetItem(txn.transaction_type))
                self.transaction_table.setItem(row, 1, QTableWidgetItem(f"RS {txn.amount:.2f}"))
                self.transaction_table.setItem(row, 2, QTableWidgetItem(txn.description if txn.description else ''))
                self.transaction_table.setItem(row, 3, QTableWidgetItem(f"RS {txn.current_balance:.2f}"))
                self.transaction_table.setItem(row, 4, QTableWidgetItem(f"RS {txn.new_balance:.2f}"))

               
            
           
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load transactions: {e}")
    def load_transactionsss(self):
        last_transaction = self.session.query(TransactionHistory).order_by(TransactionHistory.created_at.desc()).first()
        total_balance=0.0
        if last_transaction:
            total_balance= last_transaction.new_balance 
        self.total_balance_label.setText(f"Total Balance: RS {total_balance:.2f}")
    def get_current_balance(self):
        """Get the current balance (this is a placeholder for real data)."""
        # Fetch the latest transaction to get the last total balance
        last_transaction = self.session.query(TransactionHistory).order_by(TransactionHistory.created_at.desc()).first()
        if last_transaction:
            return last_transaction.new_balance if last_transaction.new_balance else 0.0  # Last recorded balance
        else:
            return 0.0


