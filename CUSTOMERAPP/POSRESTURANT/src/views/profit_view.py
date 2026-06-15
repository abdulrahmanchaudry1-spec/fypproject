from PyQt5.QtCore import QDate
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QAbstractItemView,
    QPushButton, QLabel, QLineEdit, QFormLayout, QGroupBox, QDateEdit, QMessageBox,QHeaderView
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from sqlalchemy.orm import sessionmaker
from models import TransactionHistorysss  # Import the Transaction model

class TransactionViewsss(QWidget):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.init_ui()

    def init_ui(self):
        """Initialize the Transaction UI."""
        self.setWindowTitle("Transaction View")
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
            QLineEdit, QDateEdit {
                padding: 8px;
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
                font-size: 14px;
                border: 1px solid #ccc;
            }
            QHeaderView::section {
                background-color: #343a40;
                color: white;
                padding: 8px;
                font-size: 14px;
            }
        """)

        layout = QVBoxLayout(self)

        # Header Section
        header_layout = QVBoxLayout()
        transaction_label = QLabel("Add Purchase, Sale, and Profit")
        transaction_label.setFont(QFont("Arial", 20, QFont.Bold))
        transaction_label.setAlignment(Qt.AlignLeft)
        header_layout.addWidget(transaction_label)
        layout.addLayout(header_layout)

        # Transaction Form
        form_group = QGroupBox("Transaction Details")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        # Input fields for purchase amount, sale amount, description, and date
        self.purchase_amount_input = QLineEdit()
        self.sale_amount_input = QLineEdit()
        self.profit_label = QLabel("Profit: RS 0.00")
        self.description_input = QLineEdit()
        self.transaction_date_input = QDateEdit()

        # Set the default date to today
        self.transaction_date_input.setDate(QDate.currentDate())

        form_layout.addRow(QLabel("Purchase Amount:"), self.purchase_amount_input)
        form_layout.addRow(QLabel("Sale Amount:"), self.sale_amount_input)
        form_layout.addRow(self.profit_label)
        form_layout.addRow(QLabel("Description:"), self.description_input)
        form_layout.addRow(QLabel("Transaction Date:"), self.transaction_date_input)

        layout.addWidget(form_group)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("Save Transaction")
        btn_save.clicked.connect(self.save_transaction)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.clear_inputs)

        btn_layout.addStretch()
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_cancel)

        layout.addLayout(btn_layout)

        # Filter Section for Date Range
        filter_group = QGroupBox("Filter Transactions by Date")
        filter_layout = QHBoxLayout(filter_group)

        self.start_date_input = QDateEdit()
        self.start_date_input.setCalendarPopup(True)
        self.start_date_input.setDate(QDate.currentDate().addDays(-30))  # Default: 30 days ago

        self.end_date_input = QDateEdit()
        self.end_date_input.setCalendarPopup(True)
        self.end_date_input.setDate(QDate.currentDate())  # Default: Today

        filter_button = QPushButton("Apply Filter")
        filter_button.clicked.connect(self.load_transactions)

        filter_layout.addWidget(QLabel("Start Date:"))
        filter_layout.addWidget(self.start_date_input)
        filter_layout.addWidget(QLabel("End Date:"))
        filter_layout.addWidget(self.end_date_input)
        filter_layout.addWidget(filter_button)

        layout.addWidget(filter_group)

        # Transactions Table
        self.transaction_table = QTableWidget()
        self.transaction_table.setColumnCount(5)
        self.transaction_table.setHorizontalHeaderLabels(['Purchase Amount', 'Sale Amount', 'Profit', 'Description', 'Date'])
        self.transaction_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.transaction_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.transaction_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.transaction_table)

        # Total Profit Label
        self.total_profit_label = QLabel("Total Profit: RS 0.00")
        self.total_profit_label.setFont(QFont("Arial", 14, QFont.Bold))
        layout.addWidget(self.total_profit_label)

        # Load transactions into the table
        self.load_transactions()

        # Set up key events for Enter press functionality
        self.purchase_amount_input.returnPressed.connect(self.focus_sale_amount)
        self.sale_amount_input.returnPressed.connect(self.calculate_profit_and_focus_description)
        self.description_input.returnPressed.connect(self.save_transaction)

    def focus_sale_amount(self):
        """Focus on Sale Amount input when Enter is pressed in Purchase Amount."""
        self.sale_amount_input.setFocus()

    def calculate_profit_and_focus_description(self):
        """Calculate profit when Enter is pressed in Sale Amount and move focus to Description."""
        self.calculate_profit()
        self.description_input.setFocus()

    def calculate_profit(self):
        """Calculate profit based on purchase and sale amounts."""
        try:
            purchase_amount = float(self.purchase_amount_input.text().strip())
            sale_amount = float(self.sale_amount_input.text().strip())
            profit = sale_amount - purchase_amount
            self.profit_label.setText(f"Profit: RS {profit:.2f}")
        except ValueError:
            self.profit_label.setText("Profit: RS 0.00")

    def save_transaction(self):
        """Save the transaction to the database."""
        try:
            purchase_amount = float(self.purchase_amount_input.text().strip())
            sale_amount = float(self.sale_amount_input.text().strip())
            profit_text = self.profit_label.text().split(":")[1].strip().replace("RS ", "")
            profit = float(profit_text)

            description = self.description_input.text().strip()
            transaction_date = self.transaction_date_input.date().toPyDate()

            if purchase_amount <= 0 or sale_amount <= 0:
                raise ValueError("Purchase and Sale amounts must be positive.")

            # Save the transaction in the database
            new_transaction = TransactionHistorysss(
                purchase_amount=purchase_amount,
                sale_amount=sale_amount,
                profit=profit,
                description=description,
                transaction_date=transaction_date
            )

            self.session.add(new_transaction)
            self.session.commit()

            QMessageBox.information(self, "Success", "Transaction saved successfully.")
            self.load_transactions()
            self.clear_inputs()

        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An error occurred: {e}")

    def clear_inputs(self):
        """Clear the input fields."""
        self.purchase_amount_input.clear()
        self.sale_amount_input.clear()
        self.profit_label.setText("Profit: RS 0.00")
        self.description_input.clear()
        self.transaction_date_input.setDate(QDate.currentDate())

    def load_transactions(self):
        """Load the transactions from the database based on selected date range."""
        try:
            start_date = self.start_date_input.date().toPyDate()
            end_date = self.end_date_input.date().toPyDate()

            transactions = self.session.query(TransactionHistorysss).filter(
                TransactionHistorysss.transaction_date.between(start_date, end_date)
            ).order_by(TransactionHistorysss.transaction_date.desc()).all()

            self.transaction_table.setRowCount(0)
            total_profit = 0.0

            for txn in transactions:
                row = self.transaction_table.rowCount()
                self.transaction_table.insertRow(row)
                self.transaction_table.setItem(row, 0, QTableWidgetItem(f"RS {txn.purchase_amount:.2f}"))
                self.transaction_table.setItem(row, 1, QTableWidgetItem(f"RS {txn.sale_amount:.2f}"))
                self.transaction_table.setItem(row, 2, QTableWidgetItem(f"RS {txn.profit:.2f}"))
                self.transaction_table.setItem(row, 3, QTableWidgetItem(txn.description if txn.description else ''))
                self.transaction_table.setItem(row, 4, QTableWidgetItem(str(txn.transaction_date)))

                total_profit += txn.profit

            self.total_profit_label.setText(f"Total Profit: RS {total_profit:.2f}")

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load transactions: {e}")


