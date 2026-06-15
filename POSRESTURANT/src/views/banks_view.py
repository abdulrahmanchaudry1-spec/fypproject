# src/views/Bank_view.py
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import Table, TableStyle

import os
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QMessageBox, QDialog, QLabel, QLineEdit, QFormLayout,
    QHeaderView, QAbstractItemView, QGroupBox, QTextEdit, QSpacerItem,
    QSizePolicy, QComboBox, QDateEdit, QStyledItemDelegate, QScrollArea
)
from matplotlib import colors
from sqlalchemy.exc import IntegrityError
from PyQt5.QtCore import Qt, QSize, QDateTime, QTimer
from PyQt5.QtGui import QFont, QIcon, QColor, QPixmap
from models import CompanyDetails, RegisterSession, RegisterSessionStatus, SessionLocal, Bank, BankTransaction, Sale, SaleItem, Product
from datetime import datetime
import logging
import sys
from models import Bank

from PyQt5.QtWidgets import QApplication

from views.register_view import RegisterView

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.FileHandler('Bank_view.log')
handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QLineEdit, QGroupBox, QDateEdit, QMessageBox
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from datetime import datetime

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QLineEdit, QGroupBox, QDateEdit, QMessageBox, QFileDialog
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from datetime import datetime, timedelta


from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QLineEdit, QGroupBox, QDateEdit, QMessageBox, QFileDialog
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont, QColor
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


class BankTransactionHistoryWidgett(QWidget):
    def __init__(self, bank, session, parent=None):
        super().__init__(parent)
        self.bank = bank
        self.session = session
       
        self.init_ui()

    def init_ui(self):
        """Initialize the professional UI for credit history."""
        self.setStyleSheet("""
            QWidget {
                background-color: #f8fafc;
                font-family: 'Arial', sans-serif;
                color: #333;
            }
            QLabel {
                font-size: 15px;
                color: #2C3E50;
            }
            QLineEdit, QDateEdit {
                padding: 8px;
                border: 1px solid #d1d5db;
                border-radius: 5px;
                background-color: #ffffff;
                font-size: 13px;
            }
            QPushButton {
                padding: 10px 18px;
                border-radius: 5px;
                background-color: #4CAF50;
                color: white;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45A049;
            }
            QTableWidget {
                background-color: #ffffff;
                gridline-color: #e5e7eb;
                font-size: 13px;
                border: 1px solid #e5e7eb;
            }
            QHeaderView::section {
                background-color: #2c3e50;
                color: white;
                font-size: 13px;
                padding: 5px;
                border: 1px solid #d1d5db;
            }
            QTableWidget::item {
                padding: 5px;
            }
            QTableWidget::item:selected {
                background-color: #f0fdf4;
                color: #1E3A8A;
            }
            QGroupBox {
                border: 1px solid #d1d5db;
                border-radius: 8px;
                padding: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                font-size: 16px;
                font-weight: bold;
                color: #1F2937;
            }
        """)

        layout = QVBoxLayout(self)

        # Header Section
        header_layout = QVBoxLayout()

        # Bank Info Line 1: Opening Balance & Current Credit
        balance_label = QLabel(f"<b>Opening Balance:</b> RS {self.bank.opening_balance:.2f}  |  <b>Current Credit:</b> RS {self.bank.current_balance:.2f}")
        balance_label.setFont(QFont("Arial", 14))
        balance_label.setAlignment(Qt.AlignLeft)
        header_layout.addWidget(balance_label)

        # Bank Info Line 2: Address
        address_label = QLabel(f"<b>Address:</b> {self.bank.address or 'N/A'}")
        address_label.setFont(QFont("Arial", 13))
        address_label.setAlignment(Qt.AlignLeft)
        header_layout.addWidget(address_label)

        # Bank Info Line 3: Mobile & WhatsApp
        contact_label = QLabel(f"<b>Mobile:</b> {self.bank.phone or 'N/A'}  ")
        contact_label.setFont(QFont("Arial", 13))
        contact_label.setAlignment(Qt.AlignLeft)
        header_layout.addWidget(contact_label)

        layout.addLayout(header_layout)

        # Filters Section
        filter_group = QGroupBox("Filters")
        filter_layout = QHBoxLayout()

        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("yyyy-MM-dd")
        self.date_from.setDate(QDate.currentDate().addMonths(-1))  # Default to one month ago

        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("yyyy-MM-dd")
        self.date_to.setDate(QDate.currentDate())  # Default to current date

        self.amount_filter = QLineEdit()
        self.amount_filter.setPlaceholderText("Amount >= RS")  # Placeholder for the amount filter

        apply_filters_btn = QPushButton("Apply Filters")
        apply_filters_btn.clicked.connect(self.apply_filters)

        reset_filters_btn = QPushButton("Reset Filters")
        reset_filters_btn.clicked.connect(self.reset_filters)

        filter_layout.addWidget(QLabel("Date From:"))
        filter_layout.addWidget(self.date_from)
        filter_layout.addWidget(QLabel("Date To:"))
        filter_layout.addWidget(self.date_to)
        filter_layout.addWidget(QLabel("Min Amount:"))
        filter_layout.addWidget(self.amount_filter)
        filter_layout.addWidget(apply_filters_btn)
        filter_layout.addWidget(reset_filters_btn)

        filter_group.setLayout(filter_layout)
        layout.addWidget(filter_group)

        # Transactions Table
        self.transactions_table = QTableWidget()
        self.transactions_table.setColumnCount(6)
        self.transactions_table.setHorizontalHeaderLabels(['ID', 'Date','Present Credit', 'Amount','After', 'Description'])
        

        self.transactions_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.transactions_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.transactions_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.transactions_table)

        # Summary Section
        self.summary_label = QLabel("Total Credit: RS 0.00")
        self.summary_label.setFont(QFont("Arial", 14, QFont.Bold))
        self.summary_label.setAlignment(Qt.AlignRight)
        layout.addWidget(self.summary_label)

        # Export Button
        export_btn = QPushButton("Export to PDF")
        export_btn.clicked.connect(self.export_to_pdf)
        layout.addWidget(export_btn)

        # Load Transactions
        self.load_transactions()

    def load_transactions(self):
        """Load credit transactions from the database."""
        try:
            transactions = (
                self.session.query(BankTransaction)
                .filter_by(bank_id=self.bank.id)
                .order_by(BankTransaction.transaction_date.desc())
                .all()
            )
            self.populate_table(transactions)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load credit transactions: {e}")

    def populate_table(self, transactions):
        """Populate the table with filtered transactions and update summary."""
        self.transactions_table.setRowCount(0)
        total_amount = 0.0

        for txn in transactions:
            row = self.transactions_table.rowCount()
            self.transactions_table.insertRow(row)
            self.transactions_table.setItem(row, 0, QTableWidgetItem(str(txn.id)))
            self.transactions_table.setItem(row, 1, QTableWidgetItem(txn.transaction_date.strftime('%Y-%m-%d')))
            self.transactions_table.setItem(row,2,QTableWidgetItem(f"RS {txn.current_balance:.2f}"))
            self.transactions_table.setItem(row, 3, QTableWidgetItem(f"RS {txn.amount:.2f}"))
            self.transactions_table.setItem(row,4,QTableWidgetItem(f"RS {txn.remaining_balance:.2f}"))
            self.transactions_table.setItem(row, 5, QTableWidgetItem(txn.description or ''))
            total_amount += txn.amount

        self.summary_label.setText(f"Total Credit: RS {total_amount:.2f}")

    def apply_filters(self):
        """Apply filters and reload the table."""
        try:
            query = self.session.query(BankTransaction).filter_by(bank_id=self.bank.id)

            # Date filters
            if self.date_from.date().isValid():
                query = query.filter(BankTransaction.transaction_date >= self.date_from.date().toPyDate())
            if self.date_to.date().isValid():
                query = query.filter(BankTransaction.transaction_date <= self.date_to.date().toPyDate())

            # Amount filter
            amount_text = self.amount_filter.text().strip()
            if amount_text:
                min_amount = float(amount_text)
                query = query.filter(BankTransaction.amount >= min_amount)

            # Order by date descending
            query = query.order_by(BankTransaction.transaction_date.desc())
            transactions = query.all()

            self.populate_table(transactions)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to apply filters: {e}")

    def reset_filters(self):
        """Reset filters and reload all transactions."""
        self.date_from.setDate(QDate.currentDate().addMonths(-1))  # Reset to one month ago
        self.date_to.setDate(QDate.currentDate())  # Reset to current date
        self.amount_filter.clear()
        self.load_transactions()

    def export_to_pdf(self):
        """Export the filtered transactions to a well-formatted PDF report."""
        try:
            file_path, _ = QFileDialog.getSaveFileName(self, "Save PDF", "", "PDF Files (*.pdf)")
            if not file_path:
                return

            pdf = canvas.Canvas(file_path, pagesize=letter)
            pdf.setTitle("Credit Transactions Report")

            # Fetch company details
            company = self.session.query(CompanyDetails).first()
            company_name = company.name if company else "Your Company Name"
            company_address = company.address if company else "Company Address"
            company_phone = company.phone if company else "Phone: N/A"

            # Header Section
            pdf.setFont("Helvetica-Bold", 16)
            pdf.setFillColorRGB(0.1, 0.2, 0.6)  # Dark Blue
            pdf.drawString(200, 770, f"{company_name}")

            pdf.setFont("Helvetica", 10)
            pdf.setFillColorRGB(0, 0, 0)  # Black
            pdf.drawString(200, 755, f"{company_address}")
            pdf.drawString(200, 740, f"Phone: {company_phone}")

            # Line separator
            pdf.setStrokeColorRGB(0.2, 0.2, 0.2)  # Dark Grey
            pdf.setLineWidth(1)
            pdf.line(50, 730, 550, 730)

            # Report Title
            pdf.setFont("Helvetica-Bold", 12)
            pdf.setFillColorRGB(0.0, 0.5, 0.0)  # Dark Green
            pdf.drawString(50, 710, "Credit Transactions Report")

            pdf.setFont("Helvetica", 10)
            pdf.setFillColorRGB(0, 0, 0)  # Black
            pdf.drawString(50, 695, f"Opening Balance: RS {self.bank.opening_balance:.2f}")
            pdf.drawString(50, 680, f"Current Credit: RS {self.bank.current_balance:.2f}")
            pdf.drawString(50, 665, f"Address: {self.bank.address or 'N/A'}")
            pdf.drawString(50, 650, f"Mobile: {self.bank.phone or 'N/A'}")

            # Table Header
            pdf.setFillColorRGB(0.2, 0.3, 0.7)  # Blue Header Background
            pdf.rect(50, 620, 500, 20, fill=1)

            pdf.setFont("Helvetica-Bold", 10)
            pdf.setFillColorRGB(1, 1, 1)  # White Text
            pdf.drawString(55, 625, "ID")
            pdf.drawString(120, 625, "Date")
            pdf.drawString(250, 625, "Amount (RS)")
            pdf.drawString(400, 625, "Description")

            # Transactions Data
            pdf.setFont("Helvetica", 10)
            y = 600  # Start below header

            for row in range(self.transactions_table.rowCount()):
                if y < 50:
                    pdf.showPage()
                    pdf.setFont("Helvetica", 10)
                    y = 750  # Reset position for new page

                txn_id = self.transactions_table.item(row, 0).text()
                date = self.transactions_table.item(row, 1).text()
                
                amount = self.transactions_table.item(row, 2).text().replace("RS ", "").strip()
                description = self.transactions_table.item(row, 3).text()

                # Alternate Row Colors
                if row % 2 == 0:
                    pdf.setFillColorRGB(0.9, 0.9, 0.9)  # Light Grey Row
                else:
                    pdf.setFillColorRGB(1, 1, 1)  # White Row

                
                pdf.setFillColorRGB(0, 0, 0)  # Black Text

                pdf.drawString(55, y, txn_id)
                pdf.drawString(120, y, date)
                pdf.drawString(250, y, f"RS {float(amount):,.2f}")
                pdf.drawString(400, y, description)

                y -= 20  # Move down for next row

            # Total Transactions
            pdf.setFont("Helvetica-Bold", 10)
            pdf.drawString(50, y, f"Total Transactions: {self.transactions_table.rowCount()}")

            # Save PDF
            pdf.save()
            QMessageBox.information(self, "Success", "Transactions exported to PDF successfully.")

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to export transactions: {e}")



class BankView(QWidget):
    def __init__(self,register_view:RegisterView, session=None, main_window=None, parent=None):
        super().__init__()
        self.session = session if session else SessionLocal()
        self.main_window = main_window
        self.register_view=register_view
        self.init_ui()
        self.load_banks()

    def init_ui(self):
        """Initialize the Bank Management UI with enhanced styling and layout."""
        self.setWindowTitle("Bank Management")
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
            QLineEdit, QTextEdit, QComboBox, QDateEdit {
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
            /* Scroll Area Styling */
            QScrollArea {
                background-color: transparent;
            }
        """)

        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        # Header Layout with Title and Add Bank Button
        header_layout = QHBoxLayout()
        title_label = QLabel("Bank Management")
        title_label.setFont(QFont("Arial", 24, QFont.Bold))
        title_label.setAlignment(Qt.AlignLeft)

        add_Bank_button = QPushButton("Add Bank")
        add_Bank_button.setIcon(QIcon.fromTheme("list-add"))
        add_Bank_button.setToolTip("Add a new Bank to the system.")
        add_Bank_button.clicked.connect(self.add_Bank)
        
        add_resfrsh_button = QPushButton("Refresh")
        add_resfrsh_button.setIcon(QIcon.fromTheme("list-add"))
        add_resfrsh_button.setToolTip("Refresh List")
        add_resfrsh_button.clicked.connect(self.load_banks)

        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(add_Bank_button)
        header_layout.addWidget(add_resfrsh_button)
        main_layout.addLayout(header_layout)
        

        # Search and Filter Layout
        search_filter_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by name, phone, or email...")
        self.search_input.textChanged.connect(self.filter_banks)
        search_filter_layout.addWidget(QLabel("Search:"))
        search_filter_layout.addWidget(self.search_input)

        # Filter by Credit Status
        self.filter_combo = QComboBox()
        self.filter_combo.addItem("All", "all")
        self.filter_combo.addItem("In Credit", "in_credit")
        self.filter_combo.addItem("No Credit", "no_credit")
        self.filter_combo.currentIndexChanged.connect(self.filter_banks)
        search_filter_layout.addWidget(QLabel("Credit Status:"))
        search_filter_layout.addWidget(self.filter_combo)

        main_layout.addLayout(search_filter_layout)

        # Scroll Area for Table
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_area.setWidget(scroll_content)
        main_layout.addWidget(scroll_area)

        # banks Table
        self.banks_table = QTableWidget()
        self.banks_table.setColumnCount(6)  # Updated column count
        self.banks_table.setHorizontalHeaderLabels([
            'Name', 'Contact Person', 'Phone',  'Address',
            'Current Credit (RS)',  'Actions'
        ])
        self.banks_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        self.banks_table.horizontalHeader().setStretchLastSection(False)
        self.banks_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.banks_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.banks_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.banks_table.horizontalHeader().resizeSection(5, 250)
        self.banks_table.horizontalHeader().resizeSection(3, 250)

        self.banks_table.horizontalHeader().setMinimumSectionSize(150)  # Set global minimum width for all columns

        self.banks_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.banks_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.banks_table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_layout.addWidget(self.banks_table)
        

        

        # Status Label
        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("font-size: 14px;")
        main_layout.addWidget(self.status_label)

    def load_banks(self):
        """Load banks from the database into the table."""
        self.banks_table.setRowCount(0)
        try:
            banks = self.session.query(Bank).all()
            for bank in banks:
                self.add_Bank_to_table(bank)
            self.status_label.setText(f"Loaded {len(banks)} banks.")
            self.status_label.setStyleSheet("color: green;")
        except Exception as e:
            logger.exception("Failed to load banks from the database.")
            QMessageBox.critical(self, "Database Error", f"Failed to load banks: {e}")
            self.status_label.setText("Failed to load banks.")
            self.status_label.setStyleSheet("color: red;")

    def add_Bank_to_table(self, bank):
        """Add a single Bank to the table, excluding the ID column."""
        row = self.banks_table.rowCount()
        self.banks_table.insertRow(row)

        # Populate the table without the ID field
        self.banks_table.setItem(row, 0, QTableWidgetItem(bank.name))
        self.banks_table.setItem(row, 1, QTableWidgetItem(bank.contact_person or ''))
        self.banks_table.setItem(row, 2, QTableWidgetItem(bank.phone or ''))
       # self.banks_table.setItem(row, 4, QTableWidgetItem(Bank.email or ''))  # Hidden
        self.banks_table.setItem(row, 4, QTableWidgetItem(f"RS {bank.current_balance :.2f}"))
        
        
        self.banks_table.setItem(row, 3, QTableWidgetItem(bank.address or ''))  # Update for visible Address

                # Actions
        action_widget = QWidget()
        action_layout = QHBoxLayout(action_widget)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(5)

        btn_receive_payment = QPushButton("RP")
        #btn_receive_payment.setIcon(QIcon.fromTheme("money"))
        btn_receive_payment.setToolTip("Record a payment received from this Bank.")
        btn_receive_payment.clicked.connect(lambda _, c=bank: self.receive_payment(c))
        action_layout.addWidget(btn_receive_payment)

        btn_view_payment_history = QPushButton("VH")
        #btn_view_payment_history.setIcon(QIcon.fromTheme("view-history"))
        btn_view_payment_history.setToolTip("View credit transaction history for this Bank.")
        btn_view_payment_history.clicked.connect(lambda _, c=bank: self.view_payment_history(c))
        action_layout.addWidget(btn_view_payment_history)

       # btn_view_medicine_history = QPushButton("MH")
        #btn_view_medicine_history.setIcon(QIcon.fromTheme("applications-system"))
        #btn_view_medicine_history.setToolTip("View medicine purchase history for this Bank.")
        #btn_view_medicine_history.clicked.connect(lambda _, c=Bank: self.view_medicine_history(c))
        #action_layout.addWidget(btn_view_medicine_history)

        btn_edit_Bank = QPushButton("EDT")
       # btn_edit_Bank.setIcon(QIcon.fromTheme("document-edit"))
        btn_edit_Bank.setToolTip("Edit Bank details.")
        btn_edit_Bank.clicked.connect(lambda _, c=bank: self.edit_Bank(c))
        action_layout.addWidget(btn_edit_Bank)

        btn_delete_Bank = QPushButton("Dlt")
       # btn_delete_Bank.setIcon(QIcon.fromTheme("edit-delete"))
        btn_delete_Bank.setToolTip("Delete this Bank from the system.")
        btn_delete_Bank.clicked.connect(lambda _, c=bank: self.delete_Bank(c))
        action_layout.addWidget(btn_delete_Bank)

        action_layout.addStretch()
        self.banks_table.setCellWidget(row, 5, action_widget)

       
    def add_Bank(self):
        """Open the dialog to add a new Bank."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Add New Bank")
        dialog.setModal(True)
        dialog.setFixedSize(400, 600)
        layout = QVBoxLayout(dialog)

        # Form Group
        form_group = QGroupBox("Bank Details")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        self.name_input = QLineEdit()
        self.contact_person_input = QLineEdit()
        self.phone_input = QLineEdit()
        self.email_input = QLineEdit()
        self.address_input = QTextEdit()
        
        self.notes_input = QTextEdit()
                # Add WhatsApp Number and Opening Balance inputs
        

        self.opening_balance_input = QLineEdit()

        form_layout.addRow(QLabel("Name:"), self.name_input)
        form_layout.addRow(QLabel("Opening Balance (RS):"), self.opening_balance_input)
        form_layout.addRow(QLabel("Contact Person:"), self.contact_person_input)
        form_layout.addRow(QLabel("Phone:"), self.phone_input)
        
       # form_layout.addRow(QLabel("Email:"), self.email_input)
        form_layout.addRow(QLabel("Address:"), self.address_input)
        
        form_layout.addRow(QLabel("Notes:"), self.notes_input)

        layout.addWidget(form_group)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("Save")
        btn_save.setIcon(QIcon.fromTheme("document-save"))
        btn_save.clicked.connect(lambda: self.save_new_Bank(dialog))
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setIcon(QIcon.fromTheme("process-stop"))
        btn_cancel.clicked.connect(dialog.reject)
        
        btn_layout.addStretch()
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_cancel)

        layout.addLayout(btn_layout)

        dialog.exec_()

    def save_new_Bank(self, dialog):
        """Save the new Bank to the database."""
        try:
            name = self.name_input.text().strip()
            contact_person = self.contact_person_input.text().strip()
            phone = self.phone_input.text().strip()
            email = self.email_input.text().strip()
            address = self.address_input.toPlainText().strip()
            
            notes = self.notes_input.toPlainText().strip()

            if not name:
                raise ValueError("Bank name is required.")

            
            
            opening_balance_str = self.opening_balance_input.text().strip()

            opening_balance = float(opening_balance_str) if opening_balance_str else 0.0

            new_Bank = Bank(
                name=name,
                contact_person=contact_person,
                phone=phone,
                
                email=email,
                address=address,
              
                current_balance =opening_balance,
                opening_balance=opening_balance,    # Set current_credit to opening_balance
                notes=notes
            )


            self.session.add(new_Bank)
            self.session.commit()

            QMessageBox.information(self, "Success", "Bank added successfully.")
            logger.info(f"Added new Bank: {name}")
            self.load_banks()
            dialog.accept()
        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
            logger.warning(f"Input error while adding Bank: {ve}")
        except IntegrityError:
            self.session.rollback()
            QMessageBox.warning(self, "Database Error", "A Bank with this name already exists.")
            logger.warning("Attempted to add a duplicate Bank.")
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
            logger.exception("Unexpected error while adding Bank.")

    def edit_Bank(self,bank):
        """Open the dialog to edit an existing Bank."""
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Edit Bank - {bank.name}")
        dialog.setModal(True)
        dialog.setFixedSize(400, 600)
        layout = QVBoxLayout(dialog)

        # Form Group
        form_group = QGroupBox("Edit Bank Details")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        name_input = QLineEdit(bank.name)
        contact_person_input = QLineEdit(bank.contact_person or '')
        phone_input = QLineEdit(bank.phone or '')
        email_input = QLineEdit(bank.email or '')
        address_input = QTextEdit(bank.address or '')
        
        notes_input = QTextEdit(bank.notes or '')

        form_layout.addRow(QLabel("Name:"), name_input)
        form_layout.addRow(QLabel("Contact Person:"), contact_person_input)
        form_layout.addRow(QLabel("Phone:"), phone_input)
        form_layout.addRow(QLabel("Email:"), email_input)
        form_layout.addRow(QLabel("Address:"), address_input)
        
        form_layout.addRow(QLabel("Notes:"), notes_input)

        layout.addWidget(form_group)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("Save Changes")
        btn_save.setIcon(QIcon.fromTheme("document-save"))
        btn_save.clicked.connect(lambda: self.save_Bank_changes(
            dialog, bank,
            name_input.text(), contact_person_input.text(),
            phone_input.text(), email_input.text(),
            address_input.toPlainText(),
           
            notes_input.toPlainText()
        ))
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setIcon(QIcon.fromTheme("process-stop"))
        btn_cancel.clicked.connect(dialog.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_cancel)

        layout.addLayout(btn_layout)

        dialog.exec_()

    def save_Bank_changes(self, dialog, bank, name, contact_person, phone, email, address,  notes):
        """Save the edited Bank details to the database."""
        try:
            if not name.strip():
                raise ValueError("Bank name is required.")

           

            bank.name = name.strip()
            bank.contact_person = contact_person.strip()
            bank.phone = phone.strip()
            bank.email = email.strip()
            bank.address = address.strip()
            
            bank.notes = notes.strip()

            self.session.commit()

            QMessageBox.information(self, "Success", "Bank details updated successfully.")
            logger.info(f"Updated Bank: {bank.name}")
            self.load_banks()
            dialog.accept()
        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
            logger.warning(f"Input error while editing Bank: {ve}")
        except IntegrityError:
            self.session.rollback()
            QMessageBox.warning(self, "Database Error", "A Bank with this name already exists.")
            logger.warning("Attempted to update Bank with duplicate name.")
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
            logger.exception("Unexpected error while editing Bank.")

    def delete_Bank(self, bank):
        """Delete a Bank after confirmation."""
        confirm = QMessageBox.question(
            self,
            "Confirm Deletion",
            f"Are you sure you want to delete the Bank '{bank.name}'?\nThis action cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            try:
                self.session.delete(bank)
                self.session.commit()
                QMessageBox.information(self, "Success", "Bank deleted successfully.")
                logger.info(f"Deleted Bank: {bank.name}")
                self.load_banks()
            except Exception as e:
                self.session.rollback()
                QMessageBox.critical(self, "Error", f"An error occurred while deleting the Bank: {e}")
                logger.exception("Error while deleting Bank.")

    def receive_payment(self, bank):
        """Open the dialog to receive a payment from a Bank."""
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Pay Payment from {bank.name}")
        dialog.setModal(True)
        dialog.setFixedSize(400, 300)
        layout = QVBoxLayout(dialog)

        # Form Group
        form_group = QGroupBox("Payment Details")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        amount_input = QLineEdit()
        amount_input.setPlaceholderText("Enter amount received (RS)")
        payment_action_combo = QComboBox()
        payment_action_combo.addItem("Pay Payment")
        payment_action_combo.addItem("Add Payment")
        
        description_input = QLineEdit()
        description_input.setPlaceholderText("Enter payment description")

        form_layout.addRow(QLabel("Amount (RS):"), amount_input)
        form_layout.addRow(QLabel("Description:"), description_input)
        form_layout.addRow(QLabel("Payment Action:"), payment_action_combo)

        layout.addWidget(form_group)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("Save Payment")
        btn_save.setIcon(QIcon.fromTheme("money"))
        btn_save.clicked.connect(lambda: self.save_payment(dialog, bank, amount_input.text(), description_input.text(), payment_action_combo.currentText()))
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setIcon(QIcon.fromTheme("process-stop"))
        btn_cancel.clicked.connect(dialog.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_cancel)

        layout.addLayout(btn_layout)

        dialog.exec_()

    def save_payment(self, dialog, bank, amount_str, description, action):
        """Save the payment received from the Bank."""
        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError("Amount must be positive.")
            
            if action == "Pay Payment":
                vias="receive"
            else:
                vias="add"
            # Create BankTransaction with negative amount
            if action == "Pay Payment":
                # Logic for adding payment (credit)
                amount=-amount
            new_credit = bank.current_balance  + amount
            
              
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
                
            dasd=(bank.current_balance+amount)
            credit=bank.current_balance    
            bank.current_balance  += amount
            # Update Bank's current credit
            
            
            payment = BankTransaction(
                bank_id=bank.id,
                transaction_date=datetime.utcnow(),
                register_id=current_register_id,
                via=vias,
                amount=amount,
                current_balance =credit,
                remaining_balance=dasd,# Negative amount for payment
                description=description.strip()
            ) 
            
            self.session.add(payment)
            self.session.commit()

            QMessageBox.information(self, "Success", f"Received RS {amount:.2f} from {bank.name}.")
            logger.info(f"Received payment: RS {amount:.2f} from {bank.name}")
            self.load_banks()
            self.register_view.update_bank_manually()
            self.register_view.update_bank_manually_pau()
            dialog.accept()
            
        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
            logger.warning(f"Input error while receiving payment: {ve}")
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An error occurred while recording payment: {e}")
            logger.exception("Unexpected error while receiving payment.")


    def view_payment_history(self, bank):
        """Open the credit history in a new tab."""
        if hasattr(self.main_window, 'add_tab'):  # Ensure the main window has a tab management method
            credit_history_widget = BankTransactionHistoryWidgett(bank, self.session)
            self.main_window.add_tab(credit_history_widget, f"History - {bank.name}")
        else:
            QMessageBox.warning(self, "Error", "Main window does not support tabs.")

    def view_medicine_history(self, bank):
        """Open the dialog to view medicine purchase history of a Bank."""
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Product Purchase History for {bank.name}")
        dialog.setModal(True)
        dialog.setFixedSize(800, 600)
        layout = QVBoxLayout(dialog)

        # Title
        title_label = QLabel(f"Product Purchase History for {bank.name}")
        title_label.setFont(QFont("Arial", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        # Medicine History Table
        medicine_table = QTableWidget()
        # Option 1: Remove Quantity Column Entirely
        # Uncomment the following two lines and comment out Option 2 lines to remove the Quantity column
        # medicine_table.setColumnCount(4)
        # medicine_table.setHorizontalHeaderLabels(['Sale ID', 'Date', 'Medicine Name', 'Total Price (RS)'])

        # Option 2: Display Quantity Without Unit Type
        medicine_table.setColumnCount(5)
        medicine_table.setHorizontalHeaderLabels(['Sale ID', 'Date', 'Product Name', 'Quantity', 'Total Price (RS)'])
        medicine_table.horizontalHeader().setStretchLastSection(True)
        medicine_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        medicine_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        medicine_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        medicine_table.setStyleSheet("""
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
        """)
        layout.addWidget(medicine_table)

        # Load Medicine History
        try:
            # Fetch all sales for the Bank
            sales = self.session.query(Sale).filter_by(Bank_id=bank.id).order_by(Sale.sale_date.desc()).all()
            medicine_history = []
            for sale in sales:
                for item in sale.sale_items:
                    # Ensure unit_type is correctly accessed
                    unit_type = item.unit_type.value if item.unit_type else "Unknown"

                    # Log unit_type for debugging
                    logger.debug(f"Sale ID: {sale.id}, Product: {item.product.name}, Quantity: {item.quantity}, Unit Type: {unit_type}")

                    # Option 1: Remove Quantity Column Entirely
                    # Uncomment the following block and comment out Option 2 block if you choose to remove the Quantity column
                    # medicine_history.append({
                    #     'sale_id': sale.id,
                    #     'date': sale.sale_date.strftime('%Y-%m-%d %H:%M:%S'),
                    #     'medicine_name': item.product.name,
                    #     'total_price': f"RS {item.total_price:.2f}"
                    # })

                    # Option 2: Display Quantity Without Unit Type
                    medicine_history.append({
                        'sale_id': sale.id,
                        'date': sale.sale_date.strftime('%Y-%m-%d %H:%M:%S'),
                        'medicine_name': item.product.name,
                        'quantity': f"{item.quantity:.2f}",  # Removed unit type
                        'total_price': f"RS {item.total_price:.2f}"
                    })

            medicine_table.setRowCount(0)
            for record in medicine_history:
                row = medicine_table.rowCount()
                medicine_table.insertRow(row)
                medicine_table.setItem(row, 0, QTableWidgetItem(str(record['sale_id'])))
                medicine_table.setItem(row, 1, QTableWidgetItem(record['date']))
                medicine_table.setItem(row, 2, QTableWidgetItem(record['medicine_name']))

                # Option 1: Remove Quantity Column Entirely
                # Uncomment the following line and comment out Option 2 line if you remove the Quantity column
                # medicine_table.setItem(row, 3, QTableWidgetItem(record['total_price']))

                # Option 2: Display Quantity Without Unit Type
                medicine_table.setItem(row, 3, QTableWidgetItem(record['quantity']))
                medicine_table.setItem(row, 4, QTableWidgetItem(record['total_price']))

        except Exception as e:
            logger.exception("Failed to load medicine purchase history.")
            QMessageBox.critical(self, "Error", f"Failed to load medicine purchase history: {e}")

        # Close Button
        btn_close = QPushButton("Close")
        btn_close.setIcon(QIcon.fromTheme("process-stop"))
        btn_close.clicked.connect(dialog.accept)
        layout.addWidget(btn_close)

        dialog.exec_()

    def filter_banks(self):
        """Filter banks based on search input and credit status."""
        search_text = self.search_input.text().lower()
        credit_filter = self.filter_combo.currentData()

        for row in range(self.banks_table.rowCount()):
            match_search = False
            match_credit = False

            # Extract Bank data from the table
            name = self.banks_table.item(row, 0).text().lower()
            contact_person = self.banks_table.item(row, 1).text().lower()
            phone = self.banks_table.item(row, 2).text().lower()
            email = self.banks_table.item(row, 3).text().lower()  # Hidden
            address = self.banks_table.item(row, 4).text().lower()  # Hidden
            current_credit_text = self.banks_table.item(row, 5).text().replace("RS ", "").replace(",", "")
            try:
                current_credit = float(current_credit_text)
            except ValueError:
                current_credit = 0.0

            # Search Matching (excluding Email and Address)
            if (search_text in name) or (search_text in contact_person) or (search_text in phone):
                match_search = True
            elif not search_text:
                match_search = True

            # Credit Status Matching
            if credit_filter == "all":
                match_credit = True
            elif credit_filter == "in_credit" and current_credit > 0:
                match_credit = True
            elif credit_filter == "no_credit" and current_credit <= 0:
                match_credit = True

            # Show or Hide the row based on both filters
            if match_search and match_credit:
                self.banks_table.setRowHidden(row, False)
            else:
                self.banks_table.setRowHidden(row, True)

    def closeEvent(self, event):
        """Ensure the session is closed when the widget is closed."""
        self.session.close()
        event.accept()


# To test the updated BankView, you can create a simple main window.
# However, since the user already has a main application, integrating this view should be done accordingly.
# Below is a minimal example for standalone testing purposes.

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = BankView()
    window.show()
    sys.exit(app.exec_())


