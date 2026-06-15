# src/views/customer_view.py
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Image
from reportlab.lib.units import inch
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QMessageBox, QDialog, QLabel, QLineEdit, QFormLayout,QTabWidget,
    QHeaderView, QAbstractItemView, QGroupBox, QTextEdit, QSpacerItem,
    QSizePolicy, QComboBox, QDateEdit, QStyledItemDelegate, QScrollArea
)
from sqlalchemy.exc import IntegrityError
from PyQt5.QtCore import Qt, QSize, QDateTime, QTimer
from PyQt5.QtGui import QFont, QIcon, QColor, QPixmap
from models import Bank, BankTransaction, CompanyDetails, RegisterSession, RegisterSessionStatus, SessionLocal, Customer, CreditTransaction, Sale, SaleItem, Product, get_local_time
from datetime import datetime
import logging
import sys
from PyQt5.QtWidgets import QApplication

from .register_view import RegisterView

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.FileHandler('customer_view.log')
handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)
# src/views/customer_view.py

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QLineEdit, QGroupBox, QDateEdit, QMessageBox,
    QFileDialog
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont
from sqlalchemy.exc import IntegrityError
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Image
from reportlab.lib.units import inch
from models import (
    Bank, BankTransaction, CompanyDetails, RegisterSession, RegisterSessionStatus,
    SessionLocal, Customer, CreditTransaction, Sale, SaleItem, Product, get_local_time
)
from datetime import datetime
import logging
import os
import tempfile
import subprocess
import sys

# src/views/customer_view.py

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QLineEdit, QGroupBox, QDateEdit, QMessageBox,
    QFileDialog
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont
from sqlalchemy.exc import IntegrityError
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Image
from reportlab.lib.units import inch
from models import (
    Bank, BankTransaction, CompanyDetails, RegisterSession, RegisterSessionStatus,
    SessionLocal, Customer, CreditTransaction, Sale, SaleItem, Product, get_local_time
)
from datetime import datetime
import logging
import os
import tempfile
import subprocess
import sys

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.FileHandler('customer_view.log')
handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


class CreditHistoryWidget(QWidget):
    def __init__(self, customer, session, parent=None):
        super().__init__(parent)
        self.customer = customer
        self.session = session
        self.init_ui()

    def init_ui(self):
        """Initialize the professional UI for credit history with additional columns."""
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
                word-wrap: true;
                text-align: left;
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

        # Customer Info Line 1: Opening Balance & Current Credit
        balance_label = QLabel(
            f"<b>Opening Balance:</b> RS {self.customer.opening_balance:.2f}  |  <b>Current Credit:</b> RS {self.customer.current_credit:.2f}"
        )
        balance_label.setFont(QFont("Arial", 14))
        balance_label.setAlignment(Qt.AlignLeft)
        header_layout.addWidget(balance_label)

        # Customer Info Line 2: Address
        address_label = QLabel(f"<b>Address:</b> {self.customer.address or 'N/A'}")
        address_label.setFont(QFont("Arial", 13))
        address_label.setAlignment(Qt.AlignLeft)
        header_layout.addWidget(address_label)

        # Customer Info Line 3: Mobile & WhatsApp
        contact_label = QLabel(
            f"<b>Mobile:</b> {self.customer.phone or 'N/A'}  |  <b>WhatsApp:</b> {self.customer.whatsapp_number or 'N/A'}"
        )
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
        self.transactions_table.setColumnCount(8)  # Updated column count
        self.transactions_table.setHorizontalHeaderLabels([
            'ID', 'Date', 'Present Credit', 'Amount', 'After', 'Description',
            'Product Details', 'Remarks'  # New Columns
        ])
        self.transactions_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.transactions_table.setWordWrap(True)
        self.transactions_table.setTextElideMode(Qt.ElideNone)
        self.transactions_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.transactions_table.setSelectionBehavior(QTableWidget.SelectRows)
        layout.addWidget(self.transactions_table)

        # Summary Section
        self.summary_label = QLabel("Total Credit: RS 0.00")
        self.summary_label.setFont(QFont("Arial", 14, QFont.Bold))
        self.summary_label.setAlignment(Qt.AlignRight)
        layout.addWidget(self.summary_label)

        # Export Buttons Section
        export_buttons_layout = QHBoxLayout()

        export_pdf_btn = QPushButton("Export to PDF")
        export_pdf_btn.clicked.connect(self.export_to_pdf)
        export_buttons_layout.addWidget(export_pdf_btn)

        view_report_btn = QPushButton("View Report")
        view_report_btn.clicked.connect(self.view_report)
        export_buttons_layout.addWidget(view_report_btn)

        layout.addLayout(export_buttons_layout)

        # Load Transactions
        self.load_transactions()

    def load_transactions(self):
        """Load credit transactions from the database."""
        try:
            transactions = (
                self.session.query(CreditTransaction)
                .filter_by(customer_id=self.customer.id)
                .order_by(CreditTransaction.transaction_date.desc())
                .all()
            )
            self.populate_table(transactions)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load credit transactions: {e}")
            logger.exception("Failed to load credit transactions.")

    def populate_table(self, transactions):
        """Populate the table with credit transactions, including new columns."""
        self.transactions_table.setRowCount(0)  # Clear existing rows
        total_credit = 0.0

        for txn in transactions:
            row = self.transactions_table.rowCount()
            self.transactions_table.insertRow(row)

            # ID
            self.transactions_table.setItem(row, 0, QTableWidgetItem(str(txn.id)))

            # Date
            self.transactions_table.setItem(row, 1, QTableWidgetItem(txn.transaction_date.strftime('%Y-%m-%d %H:%M:%S')))

            # Present Credit
            self.transactions_table.setItem(row, 2, QTableWidgetItem(f"RS {txn.current_credit:.2f}"))

            # Amount
            self.transactions_table.setItem(row, 3, QTableWidgetItem(f"RS {txn.amount:.2f}"))

            # After
            self.transactions_table.setItem(row, 4, QTableWidgetItem(f"RS {txn.remaining_credit:.2f}"))

            # Description
            self.transactions_table.setItem(row, 5, QTableWidgetItem(txn.description or 'N/A'))

            # Payment Method
            #if txn.bank_id:
               # bank = self.session.query(Bank).filter_by(id=txn.bank_id).first()
              #  method = f"Bank: {bank.name}" if bank else "Bank"
           # else:
              #  method = "Cash"
            #self.transactions_table.setItem(row, 6, QTableWidgetItem(method))

            # Product Details (New Column)
            product_details = self.get_product_details(txn.sale_id)
            product_item = QTableWidgetItem(product_details)
            product_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            product_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
            self.transactions_table.setItem(row, 6, product_item)

            # Phone Number (New Column)
            sale = self.session.query(Sale).filter_by(id=txn.sale_id).first()
            phone_number = sale.phone_number if sale else 'N/A'
            self.transactions_table.setItem(row, 7, QTableWidgetItem(phone_number))

            # Accumulate total credit
            try:
                amount_value = float(txn.amount)
                total_credit += amount_value
            except ValueError:
                pass  # Ignore malformed amounts

            # Adjust row height based on content
            self.transactions_table.resizeRowToContents(row)

        self.update_summary(total_credit)

    def get_product_details(self, sale_id):
        """Retrieve and format product details for the given sale_id."""
        try:
            # Query the sale by its sale_id
            sale = self.session.query(Sale).filter_by(id=sale_id).first()

            if sale:
                # Initialize the product details string
                product_details = "Items:"
                
                # Loop through the sale's items and format the details
                for item in sale.sale_items:
                    product_name = item.product.name
                    quantity = item.quantity
                    price = item.unit_price
                    total_price = item.quantity * item.unit_price
                    product_details += f"\n {product_name} : Qty {quantity}, Total RS {total_price:.2f} "

                return product_details
            else:
                return "N/A"
        except Exception as e:
            logger.exception(f"Error retrieving product details for sale ID {sale_id}: {e}")
            return "Error"


    def update_summary(self, total_credit):
        """Update the summary label with total credit."""
        self.summary_label.setText(f"Total Credit: RS {total_credit:.2f}")

    def apply_filters(self):
        """Apply filters and reload the table."""
        try:
            query = self.session.query(CreditTransaction).filter_by(customer_id=self.customer.id)

            # Date filters
            if self.date_from.date().isValid():
                query = query.filter(CreditTransaction.transaction_date >= self.date_from.date().toPyDate())
            if self.date_to.date().isValid():
                query = query.filter(CreditTransaction.transaction_date <= self.date_to.date().toPyDate())

            # Amount filter
            amount_text = self.amount_filter.text().strip()
            if amount_text:
                try:
                    min_amount = float(amount_text)
                    query = query.filter(CreditTransaction.amount >= min_amount)
                except ValueError:
                    QMessageBox.warning(self, "Input Error", "Please enter a valid number for the amount filter.")
                    return

            # Order by date descending
            query = query.order_by(CreditTransaction.transaction_date.desc())
            transactions = query.all()

            self.populate_table(transactions)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to apply filters: {e}")
            logger.exception("Failed to apply filters.")

    def reset_filters(self):
        """Reset filters and reload all transactions."""
        self.date_from.setDate(QDate.currentDate().addMonths(-1))  # Reset to one month ago
        self.date_to.setDate(QDate.currentDate())  # Reset to current date
        self.amount_filter.clear()
        self.load_transactions()

    def export_to_pdf(self):
        """Export the filtered transactions to a professionally formatted PDF in landscape orientation."""
        try:
            # Open Save File Dialog to select file path for saving
            file_path, _ = QFileDialog.getSaveFileName(self, "Save PDF", "", "PDF Files (*.pdf)")
            if not file_path:
                QMessageBox.warning(self, "No File Selected", "Please select a valid file to save.")
                return

            # Prepare the PDF document in landscape
            doc = SimpleDocTemplate(file_path, pagesize=landscape(letter), title="Credit Transactions Report")
            elements = []

            # Fetch Company Details
            company = self.session.query(CompanyDetails).first()
            company_name = company.name if company else "Your Company Name"
            company_address = company.address if company else "Company Address"
            company_phone = company.phone if company else "Phone: N/A"
            company_logo_path = company.logo_path if company and company.logo_path else None

            # Header Section with company logo and details
            header_data = []
            if company_logo_path and os.path.exists(company_logo_path):
                header_data.append([Image(company_logo_path, width=1*inch, height=1*inch)])
            else:
                header_data.append([""])

            header_data[0].append(Paragraph(
                f"<font size=20><b>{company_name}</b></font><br/><font size=12>{company_address}<br/>{company_phone}</font>",
                getSampleStyleSheet()["Normal"]
            ))

            header_table = Table(header_data, colWidths=[1.5 * inch, 9 * inch])
            header_table.setStyle(TableStyle([
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ]))
            elements.append(header_table)

            # Title Section
            elements.append(Paragraph(
                f"<font size=14><b>Credit Transactions for {self.customer.name}</b></font>",
                getSampleStyleSheet()["Heading2"]
            ))
            elements.append(Paragraph(
                f"Opening Balance: RS {self.customer.opening_balance:.2f} | Current Credit: RS {self.customer.current_credit:.2f}",
                getSampleStyleSheet()["Normal"]
            ))
            elements.append(Paragraph(
                f"Mobile: {self.customer.phone or 'N/A'} | WhatsApp: {self.customer.whatsapp_number or 'N/A'}",
                getSampleStyleSheet()["Normal"]
            ))

            # Add some spacing
            elements.append(Paragraph("<br/><br/>", getSampleStyleSheet()["Normal"]))

            # Table Data
            table_data = [
                ["ID", "Date", "Present Credit", "Amount", "After", "Description", "Remarks", "Product Details"]
            ]

            total_credit = 0.0

            # Iterate through the rows in the table and populate the data
            for row in range(self.transactions_table.rowCount()):
                txn_id = self.transactions_table.item(row, 0)
                txn_id_text = txn_id.text() if txn_id else "N/A"
                
                date = self.transactions_table.item(row, 1)
                date_text = date.text() if date else "N/A"
                
                present_credit = self.transactions_table.item(row, 2)
                present_credit_text = present_credit.text() if present_credit else "N/A"
                
                amount = self.transactions_table.item(row, 3)
                amount_text = amount.text() if amount else "N/A"
                
                after = self.transactions_table.item(row, 4)
                after_text = after.text() if after else "N/A"
                
                description = self.transactions_table.item(row, 5)
                description_text = description.text() if description else "N/A"
                
                remarks = self.transactions_table.item(row, 6)
                remarks_text = remarks.text() if remarks else "N/A"
                
                product_details = self.transactions_table.item(row, 7)
                product_details_text = product_details.text() if product_details else "N/A"

                # Accumulate total credit
                try:
                    amount_value = float(amount_text.replace("RS", "").strip().replace(",", ""))
                    total_credit += amount_value
                except ValueError:
                    pass  # Ignore malformed amounts

                # Use Paragraph for better text handling in product details and description
                product_paragraph = Paragraph(product_details_text.replace('\n', '<br/>'), getSampleStyleSheet()['Normal'])
                description_paragraph = Paragraph(description_text.replace('\n', '<br/>'), getSampleStyleSheet()['Normal'])

                # Add data row to the table
                table_data.append([
                    txn_id_text, date_text, present_credit_text, amount_text, after_text,
                    description_paragraph, remarks_text, product_paragraph
                ])

            # Add totals row
            table_data.append([
                "TOTAL", "", "", f"RS {total_credit:.2f}", "", "", "", ""
            ])

            # Define column widths for landscape (total should be <= 11 inches)
            table = Table(table_data, colWidths=[
                0.4 * inch, 1.0 * inch, 1.0 * inch, 0.8 * inch, 0.8 * inch,
                1.8 * inch, 2.5 * inch, 1.0 * inch
            ])
            table_style = TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2C3E50")),  # Header background
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),  # Header text color
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#ECF0F1")),  # Data rows background
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("SPAN", (-9, -1), (-6, -1)),  # Merge first four columns for TOTAL
                ("ALIGN", (-9, -1), (-6, -1), "RIGHT"),
                ("FONTNAME", (-9, -1), (-6, -1), "Helvetica-Bold"),
            ])

            table.setStyle(table_style)
            elements.append(table)

            # Build the PDF
            doc.build(elements)

            # Open the PDF using the default PDF viewer
            if sys.platform == "win32":
                os.startfile(file_path)
            elif sys.platform == "darwin":
                subprocess.call(["open", file_path])
            else:
                subprocess.call(["xdg-open", file_path])

            QMessageBox.information(self, "Success", "Report generated and opened successfully.")
            logger.info(f"Generated and opened PDF report: {file_path}")

        except Exception as e:
            logger.error(f"Error generating PDF: {e}")
            QMessageBox.critical(self, "Error", f"Failed to generate the report: {e}")




    
    def view_report(self):
        """Generate the PDF report and open it in the default PDF viewer without saving."""
        try:
            # Generate PDF in a temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
                file_path = tmp_file.name

            # Prepare the PDF document in landscape
            doc = SimpleDocTemplate(file_path, pagesize=landscape(letter), title="Credit Transactions Report")
            elements = []

            # Fetch Company Details
            company = self.session.query(CompanyDetails).first()
            company_name = company.name if company else "Your Company Name"
            company_address = company.address if company else "Company Address"
            company_phone = company.phone if company else "Phone: N/A"
            company_logo_path = company.logo_path if company and company.logo_path else None

            # Header Section with company logo and details
            header_data = []
            if company_logo_path and os.path.exists(company_logo_path):
                header_data.append([Image(company_logo_path, width=1*inch, height=1*inch)])
            else:
                header_data.append([""])

            header_data[0].append(Paragraph(
                f"<font size=20><b>{company_name}</b></font><br/><font size=12>{company_address}<br/>{company_phone}</font>",
                getSampleStyleSheet()["Normal"]
            ))

            header_table = Table(header_data, colWidths=[1.5 * inch, 9 * inch])
            header_table.setStyle(TableStyle([
                ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ]))
            elements.append(header_table)

            # Title Section
            elements.append(Paragraph(
                f"<font size=14><b>Credit Transactions for {self.customer.name}</b></font>",
                getSampleStyleSheet()["Heading2"]
            ))
            elements.append(Paragraph(
                f"Opening Balance: RS {self.customer.opening_balance:.2f} | Current Credit: RS {self.customer.current_credit:.2f}",
                getSampleStyleSheet()["Normal"]
            ))
            elements.append(Paragraph(
                f"Mobile: {self.customer.phone or 'N/A'} | WhatsApp: {self.customer.whatsapp_number or 'N/A'}",
                getSampleStyleSheet()["Normal"]
            ))

            # Add some spacing
            elements.append(Paragraph("<br/><br/>", getSampleStyleSheet()["Normal"]))

            # Table Data
            table_data = [
                ["ID", "Date", "Present Credit", "Amount", "After", "Description", "Product Details", "Remarks"]
            ]

            total_credit = 0.0

            # Iterate through the rows in the table and populate the data
            for row in range(self.transactions_table.rowCount()):
                txn_id = self.transactions_table.item(row, 0).text()
                date = self.transactions_table.item(row, 1).text()
                present_credit = self.transactions_table.item(row, 2).text()
                amount = self.transactions_table.item(row, 3).text()
                after = self.transactions_table.item(row, 4).text()
                description = self.transactions_table.item(row, 5).text()
                remarks = self.transactions_table.item(row, 6).text()
                product_details = self.transactions_table.item(row, 7).text()

                # Accumulate total credit
                try:
                    amount_value = float(amount.replace("RS", "").strip().replace(",", ""))
                    total_credit += amount_value
                except ValueError:
                    pass  # Ignore malformed amounts

                # Use Paragraph for better text handling in product details and description
                product_paragraph = Paragraph(product_details.replace('\n', '<br/>'), getSampleStyleSheet()['Normal'])
                description_paragraph = Paragraph(description.replace('\n', '<br/>'), getSampleStyleSheet()['Normal'])

                table_data.append([
                    txn_id, date, present_credit, amount, after,
                    description_paragraph, remarks, product_paragraph
                ])

            # Add totals row
            table_data.append([
                "TOTAL", "", "", f"RS {total_credit:.2f}", "",
                "", "", ""
            ])

            # Define column widths for landscape (total should be <= 11 inches)
            table = Table(table_data, colWidths=[
                0.4 * inch, 1.0 * inch, 1.0 * inch, 0.8 * inch, 0.8 * inch,
                1.8 * inch, 2.5 * inch,  1.0* inch
            ])
            table_style = TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2C3E50")),  # Header background
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),  # Header text color
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#ECF0F1")),  # Data rows background
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("SPAN", (-9, -1), (-6, -1)),  # Merge first four columns for TOTAL
                ("ALIGN", (-9, -1), (-6, -1), "RIGHT"),
                ("FONTNAME", (-9, -1), (-6, -1), "Helvetica-Bold"),
            ])

            table.setStyle(table_style)
            elements.append(table)

            # Build PDF
            doc.build(elements)

            # Open the PDF using the default PDF viewer
            if sys.platform == "win32":
                os.startfile(file_path)
            elif sys.platform == "darwin":
                subprocess.call(["open", file_path])
            else:
                subprocess.call(["xdg-open", file_path])

            QMessageBox.information(self, "Success", "Report generated and opened successfully.")
            logger.info(f"Generated and opened PDF report: {file_path}")

        except Exception as e:
            logger.error(f"Error generating PDF: {e}")
            QMessageBox.critical(self, "Error", f"Failed to generate the report: {e}")


class CustomerView(QWidget):
    def __init__(self, register_view:RegisterView,session=None, main_window=None, parent=None):
        super().__init__()
        self.session = session if session else SessionLocal()
        self.main_window = main_window 
        self.register_view=register_view
        self.init_ui()
        self.load_customers()

    def init_ui(self):
        """Initialize the Customer Management UI with enhanced styling and layout."""
        self.setWindowTitle("Customer Management")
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

        # Header Layout with Title and Add Customer Button
        header_layout = QHBoxLayout()
        title_label = QLabel("Customer Management")
        title_label.setFont(QFont("Arial", 24, QFont.Bold))
        title_label.setAlignment(Qt.AlignLeft)

        add_customer_button = QPushButton("Add Customer")
        add_customer_button.setIcon(QIcon.fromTheme("list-add"))
        add_customer_button.setToolTip("Add a new customer to the system.")
        add_customer_button.clicked.connect(self.add_customer)
        
        add_resfrsh_button = QPushButton("Refresh")
        add_resfrsh_button.setIcon(QIcon.fromTheme("list-add"))
        add_resfrsh_button.setToolTip("Refresh List")
        add_resfrsh_button.clicked.connect(self.load_customers)

        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(add_customer_button)
        header_layout.addWidget(add_resfrsh_button)
        main_layout.addLayout(header_layout)
        

        # Search and Filter Layout
        search_filter_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by name, phone, or email...")
        self.search_input.textChanged.connect(self.filter_customers)
        search_filter_layout.addWidget(QLabel("Search:"))
        search_filter_layout.addWidget(self.search_input)
        self.category_filter_combo = QComboBox()
        self.category_filter_combo.addItem("All Categories", "all")
        self.category_filter_combo.addItem("Dealer", "Dealer")
        self.category_filter_combo.addItem("Customer","Customer")
        #self.category_filter_combo.addItem("Farmer", "Farmer")
        self.category_filter_combo.addItem("Employ","Employ")
        #self.category_filter_combo.addItem("staff","staff")
       # self.category_filter_combo.addItem("s/o","s/o")
        
        self.category_filter_combo.addItem("other", "other")
        self.category_filter_combo.currentIndexChanged.connect(self.load_customers)
        search_filter_layout.addWidget(QLabel("Category Filter:"))
        search_filter_layout.addWidget(self.category_filter_combo)

        # Filter by Credit Status
        self.filter_combo = QComboBox()
        self.filter_combo.addItem("All", "all")
        self.filter_combo.addItem("In Credit", "in_credit")
        self.filter_combo.addItem("No Credit", "no_credit")
        self.filter_combo.currentIndexChanged.connect(self.filter_customers)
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

        # Customers Table
        self.customers_table = QTableWidget()
        self.customers_table.setColumnCount(10)  # Updated column count
        self.customers_table.setHorizontalHeaderLabels([
            'Name', 'Contact Person', 'Phone', 'WhatsApp Number', 'Address',
            'Current Credit (RS)', 'Credit Limit (RS)','Category', 'Actions', 'Product History'
        ])

        self.customers_table.horizontalHeader().setStretchLastSection(False)
        self.customers_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.customers_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.customers_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.customers_table.horizontalHeader().resizeSection(8, 250)
        self.customers_table.horizontalHeader().resizeSection(4, 250)

        self.customers_table.horizontalHeader().setMinimumSectionSize(150)  # Set global minimum width for all columns

        self.customers_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.customers_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.customers_table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_layout.addWidget(self.customers_table)
        

        

        # Status Label
        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("font-size: 14px;")
        main_layout.addWidget(self.status_label)

    def load_customers(self):
        """Load customers from the database into the table."""
        self.customers_table.setRowCount(0)
        try:
            # Apply category filter
            category_filter = self.category_filter_combo.currentData()

            # Query customers based on the filter
            if category_filter == "all":
                customers = self.session.query(Customer).all()
            else:
                customers = self.session.query(Customer).filter_by(category=category_filter).all()

            for customer in customers:
                self.add_customer_to_table(customer)

        except Exception as e:
            logger.exception("Failed to load customers from the database.")
            QMessageBox.critical(self, "Database Error", f"Failed to load customers: {e}")
            self.status_label.setText("Failed to load customers.")
            self.status_label.setStyleSheet("color: red;")

    
    def filter_customers(self):
        """Filter customers based on search input and category filter."""
        search_text = self.search_input.text().lower()
        category_filter = self.category_filter_combo.currentData()

        for row in range(self.customers_table.rowCount()):
            match_search = False
            match_category = False

            # Extract customer data from the table
            name = self.customers_table.item(row, 0).text().lower()
            contact_person = self.customers_table.item(row, 1).text().lower()
            phone = self.customers_table.item(row, 2).text().lower()
            category = self.customers_table.item(row, 7).text().lower()

            # Search Matching (excluding Email and Address)
            if (search_text in name) or (search_text in contact_person) or (search_text in phone):
                match_search = True
            elif not search_text:
                match_search = True

            # Category Matching
            if category_filter == "all" or category_filter.lower() == category:
                match_category = True

            # Show or Hide the row based on both filters
            if match_search and match_category:
                self.customers_table.setRowHidden(row, False)
            else:
                self.customers_table.setRowHidden(row, True)
    
    def add_customer_to_table(self, customer):
        """Add a single customer to the table, excluding the ID column."""
        row = self.customers_table.rowCount()
        self.customers_table.insertRow(row)

        # Populate the table without the ID field
        self.customers_table.setItem(row, 0, QTableWidgetItem(customer.name))
        self.customers_table.setItem(row, 1, QTableWidgetItem(customer.contact_person or ''))
        self.customers_table.setItem(row, 2, QTableWidgetItem(customer.phone or ''))
       # self.customers_table.setItem(row, 4, QTableWidgetItem(customer.email or ''))  # Hidden
        self.customers_table.setItem(row, 5, QTableWidgetItem(f"RS {customer.current_credit:.2f}"))
        self.customers_table.setItem(row, 6, QTableWidgetItem(f"RS {customer.credit_limit:.2f}"))
        self.customers_table.setItem(row, 3, QTableWidgetItem(customer.whatsapp_number or ''))
        self.customers_table.setItem(row, 4, QTableWidgetItem(customer.address or ''))  # Update for visible Address
        self.customers_table.setItem(row, 7, QTableWidgetItem(customer.category))
                # Actions
        action_widget = QWidget()
        action_layout = QHBoxLayout(action_widget)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(5)

        btn_receive_payment = QPushButton("RP")
        #btn_receive_payment.setIcon(QIcon.fromTheme("money"))
        btn_receive_payment.setToolTip("Record a payment received from this customer.")
        btn_receive_payment.clicked.connect(lambda _, c=customer: self.receive_payment(c))
        action_layout.addWidget(btn_receive_payment)

        btn_view_payment_history = QPushButton("VH")
        #btn_view_payment_history.setIcon(QIcon.fromTheme("view-history"))
        btn_view_payment_history.setToolTip("View credit transaction history for this customer.")
        btn_view_payment_history.clicked.connect(lambda _, c=customer: self.view_payment_history(c))
        action_layout.addWidget(btn_view_payment_history)

       # btn_view_medicine_history = QPushButton("MH")
        #btn_view_medicine_history.setIcon(QIcon.fromTheme("applications-system"))
        #btn_view_medicine_history.setToolTip("View medicine purchase history for this customer.")
        #btn_view_medicine_history.clicked.connect(lambda _, c=customer: self.view_medicine_history(c))
        #action_layout.addWidget(btn_view_medicine_history)

        btn_edit_customer = QPushButton("EDT")
       # btn_edit_customer.setIcon(QIcon.fromTheme("document-edit"))
        btn_edit_customer.setToolTip("Edit customer details.")
        btn_edit_customer.clicked.connect(lambda _, c=customer: self.edit_customer(c))
        action_layout.addWidget(btn_edit_customer)

        btn_delete_customer = QPushButton("Dlt")
       # btn_delete_customer.setIcon(QIcon.fromTheme("edit-delete"))
        btn_delete_customer.setToolTip("Delete this customer from the system.")
        btn_delete_customer.clicked.connect(lambda _, c=customer: self.delete_customer(c))
        action_layout.addWidget(btn_delete_customer)

        action_layout.addStretch()
        self.customers_table.setCellWidget(row, 8, action_widget)

        # Medicine History (Button)
        btn_medicine_history = QPushButton("View Prdocuts")
        btn_medicine_history.setIcon(QIcon.fromTheme("view-list"))
        btn_medicine_history.setToolTip("View Product purchase history for this customer.")
        btn_medicine_history.clicked.connect(lambda _, c=customer: self.view_medicine_history(c))
        self.customers_table.setCellWidget(row, 9, btn_medicine_history)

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
        self.category_input.addItems(['Dealer', 'Customer','Employ', 'other'])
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
            self.load_customers()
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

    def edit_customer(self, customer):
        """Open the dialog to edit an existing customer."""
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Edit Customer - {customer.name}")
        dialog.setModal(True)
        dialog.setFixedSize(400, 600)
        layout = QVBoxLayout(dialog)

        # Form Group
        form_group = QGroupBox("Edit Customer Details")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        name_input = QLineEdit(customer.name)
        contact_person_input = QLineEdit(customer.contact_person or '')
        phone_input = QLineEdit(customer.phone or '')
        email_input = QLineEdit(customer.email or '')
        address_input = QTextEdit(customer.address or '')
        credit_limit_input = QLineEdit(str(customer.credit_limit))
        notes_input = QTextEdit(customer.notes or '')

        form_layout.addRow(QLabel("Name:"), name_input)
        form_layout.addRow(QLabel("Contact Person:"), contact_person_input)
        form_layout.addRow(QLabel("Phone:"), phone_input)
        form_layout.addRow(QLabel("Email:"), email_input)
        form_layout.addRow(QLabel("Address:"), address_input)
        form_layout.addRow(QLabel("Credit Limit (RS):"), credit_limit_input)
        form_layout.addRow(QLabel("Notes:"), notes_input)

        layout.addWidget(form_group)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("Save Changes")
        btn_save.setIcon(QIcon.fromTheme("document-save"))
        btn_save.clicked.connect(lambda: self.save_customer_changes(
            dialog, customer,
            name_input.text(), contact_person_input.text(),
            phone_input.text(), email_input.text(),
            address_input.toPlainText(),
            credit_limit_input.text(),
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

    def save_customer_changes(self, dialog, customer, name, contact_person, phone, email, address, credit_limit_str, notes):
        """Save the edited customer details to the database."""
        try:
            if not name.strip():
                raise ValueError("Customer name is required.")

            credit_limit = float(credit_limit_str) if credit_limit_str else 0.0

            customer.name = name.strip()
            customer.contact_person = contact_person.strip()
            customer.phone = phone.strip()
            customer.email = email.strip()
            customer.address = address.strip()
            customer.credit_limit = credit_limit
            customer.notes = notes.strip()

            self.session.commit()

            QMessageBox.information(self, "Success", "Customer details updated successfully.")
            logger.info(f"Updated customer: {customer.name}")
            self.load_customers()
            dialog.accept()
        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
            logger.warning(f"Input error while editing customer: {ve}")
        except IntegrityError:
            self.session.rollback()
            QMessageBox.warning(self, "Database Error", "A customer with this name already exists.")
            logger.warning("Attempted to update customer with duplicate name.")
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
            logger.exception("Unexpected error while editing customer.")

    def delete_customer(self, customer):
        """Delete a customer after confirmation."""
        confirm = QMessageBox.question(
            self,
            "Confirm Deletion",
            f"Are you sure you want to delete the customer '{customer.name}'?\nThis action cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            try:
                self.session.delete(customer)
                self.session.commit()
                QMessageBox.information(self, "Success", "Customer deleted successfully.")
                logger.info(f"Deleted customer: {customer.name}")
                self.load_customers()
            except Exception as e:
                self.session.rollback()
                QMessageBox.critical(self, "Error", f"An error occurred while deleting the customer: {e}")
                logger.exception("Error while deleting customer.")
    
    def receive_payment(self, customer):
        """Open the dialog to receive a payment or add credit for a customer."""
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Transaction for {customer.name}")
        dialog.setModal(True)
        dialog.setFixedSize(400, 350)
        layout = QVBoxLayout(dialog)

        # Form Group
        form_group = QGroupBox("Transaction Details")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        transaction_type_combo = QComboBox()
        transaction_type_combo.addItem("Receive Payment")
        transaction_type_combo.addItem("Add Credit")

        amount_input = QLineEdit()
        amount_input.setPlaceholderText("Enter amount (RS)")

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

        description_input = QLineEdit()
        description_input.setPlaceholderText("Enter transaction description")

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
            dialog, customer, transaction_type_combo.currentText(),
            amount_input.text(), description_input.text(),
            payment_method_combo.currentText(), bank_combo.currentData()
        ))
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setIcon(QIcon.fromTheme("process-stop"))
        btn_cancel.clicked.connect(dialog.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_cancel)

        layout.addLayout(btn_layout)

        dialog.exec_()

    def save_transaction(self, dialog, customer, transaction_type, amount_str, description, payment_method, bank_id):
        """Save the transaction (payment or credit) for the customer."""
        try:
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError("Amount must be positive.")

            if transaction_type == "Receive Payment":
                # Check if it's a bank transaction
                bank = self.session.query(Bank).get(bank_id) if payment_method == "Bank" else None

                # Update customer credit
                customer.current_credit -= amount

                # Add credit transaction
                transaction_description = (
                    description.strip() or f"Payment received via {payment_method}"
                )
                if payment_method == "Bank" and bank:
                    transaction_description = f"Payment received via Bank: {bank.name}"
               
                   
                  
                open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
                current_register_id = open_registers.id
                via="hard"
                if payment_method=="Bank" and bank:
                    via="bank"
                else:
                    via="hard"

                transaction = CreditTransaction(
                    customer_id=customer.id,
                    register_id=current_register_id,
                    via=via,
                    transaction_date=get_local_time(),
                    amount=-amount,  # Negative amount indicates payment
                    description=transaction_description,
                    current_credit=customer.current_credit + amount,
                    remaining_credit=customer.current_credit,
                    bank=bank
                )
                self.session.add(transaction)
                
                # Update bank balance if applicable
                if bank:
                    bank.current_balance += amount
                    
                    bank_transaction = BankTransaction(
                        bank_id=bank.id,
                        transaction_date=get_local_time(),
                        via="customer",
                        register_id=current_register_id,
                        amount=amount,
                        description=f"Payment received from {customer.name}",
                        current_balance=bank.current_balance -amount,
                        remaining_balance=bank.current_balance 
                    )
                    self.session.add(bank_transaction)

            elif transaction_type == "Add Credit":
                # Update customer credit
                customer.current_credit += amount
                # Add credit transaction
                open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
                current_register_id = open_registers.id
                transaction_description = description.strip() or "Credit added manually"
                transaction = CreditTransaction(
                    customer_id=customer.id,
                    register_id=current_register_id,
                    via="customer",
                    transaction_date=get_local_time(),
                    amount=amount,  # Positive amount indicates added credit
                    description=transaction_description,
                    current_credit=customer.current_credit - amount,
                    remaining_credit=customer.current_credit,
                    bank=None
                )
                self.session.add(transaction)
            
            self.session.commit()
            self.register_view.update_hard_cash_received()
            self.register_view.update_received_credit_from_customer()
            self.register_view.update_bank_credit_customer()
            QMessageBox.information(self, "Success", f"Transaction recorded successfully for {customer.name}.")
            self.load_customers()

            dialog.accept()
        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An error occurred while saving the transaction: {e}")

    def view_payment_history(self, customer):
        """Open the credit history in a new tab."""
        if hasattr(self.main_window, 'add_tab'):  # Ensure the main window has a tab management method
            credit_history_widget = CreditHistoryWidget(customer, self.session)
            self.main_window.add_tab(credit_history_widget, f"History - {customer.name}")
        else:
            QMessageBox.warning(self, "Error", "Main window does not support tabs.")
    def view_medicine_history(self, customer):
        """Open the product history in a new tab."""
        try:
            product_history_widget = ProductHistoryWidget(customer, self.session)
            tab_title = f"Product History - {customer.name}"
            self.main_window.add_tab(product_history_widget, tab_title)
        except Exception as e:
            logger.exception("Failed to open product history tab.")
            QMessageBox.critical(self, "Error", f"Failed to open product history: {e}")
    def filter_customers(self):
        """Filter customers based on search input and credit status."""
        search_text = self.search_input.text().lower()
        credit_filter = self.filter_combo.currentData()

        for row in range(self.customers_table.rowCount()):
            match_search = False
            match_credit = False

            # Extract customer data from the table
            name = self.customers_table.item(row, 0).text().lower()
            contact_person = self.customers_table.item(row, 1).text().lower()
            phone = self.customers_table.item(row, 2).text().lower()
            email = self.customers_table.item(row, 3).text().lower()  # Hidden
            address = self.customers_table.item(row, 4).text().lower()  # Hidden
            current_credit_text = self.customers_table.item(row, 5).text().replace("RS ", "").replace(",", "")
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
                self.customers_table.setRowHidden(row, False)
            else:
                self.customers_table.setRowHidden(row, True)

    def closeEvent(self, event):
        """Ensure the session is closed when the widget is closed."""
        self.session.close()
        event.accept()


class ProductHistoryWidget(QWidget):
    def __init__(self, customer, session, parent=None):
        super().__init__(parent)
        self.customer = customer
        self.session = session
        self.init_ui()

    def init_ui(self):
        """Initialize the UI for product history."""
        layout = QVBoxLayout(self)

        # Title
        title_label = QLabel(f"Product Purchase History for {self.customer.name}")
        title_label.setFont(QFont("Arial", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        # Sales Table
        self.sales_table = QTableWidget()
        self.sales_table.setColumnCount(5)
        self.sales_table.setHorizontalHeaderLabels([
            'Sale ID', 'Sale Date', 'Product Details', 'Total Price (RS)', 'Phone Number'
        ])
        self.sales_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.sales_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.sales_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.sales_table.setStyleSheet("""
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
        # Connect double-click signal
        self.sales_table.itemDoubleClicked.connect(self.show_product_details_popup)
        layout.addWidget(self.sales_table)

        # Load Data
        self.load_sales()

        # Close Button
        close_button = QPushButton("Close")
        close_button.setFont(QFont("Arial", 12, QFont.Bold))
        close_button.clicked.connect(self.close_tab)
        layout.addWidget(close_button, alignment=Qt.AlignRight)

    def load_sales(self):
        """Load sales data into the table."""
        try:
            sales = (
                self.session.query(Sale)
                .filter_by(customer_id=self.customer.id)
                .order_by(Sale.sale_date.desc())
                .all()
            )
            self.sales_table.setRowCount(0)

            for sale in sales:
                row = self.sales_table.rowCount()
                self.sales_table.insertRow(row)

                # Sale ID
                self.sales_table.setItem(row, 0, QTableWidgetItem(str(sale.id)))

                # Sale Date
                sale_date = sale.sale_date.strftime('%Y-%m-%d %H:%M:%S')
                self.sales_table.setItem(row, 1, QTableWidgetItem(sale_date))

                # Product Details: Product Name * Quantity * Price = Total Price
                product_details = ""
                for item in sale.sale_items:
                    product_name = item.product.name
                    quantity = item.quantity
                    price = item.unit_price
                    total_price = item.quantity * item.unit_price
                    product_details += f"{product_name} * {quantity} * RS {price:.2f} = RS {total_price:.2f}\n"
                self.sales_table.setItem(row, 2, QTableWidgetItem(product_details.strip()))

                # Total Price
                self.sales_table.setItem(row, 3, QTableWidgetItem(f"RS {sale.total_amount:.2f}"))

                # Phone Number
                phone_number = self.customer.phone or 'N/A'
                self.sales_table.setItem(row, 4, QTableWidgetItem(phone_number))

            if not sales:
                self.sales_table.setRowCount(1)
                self.sales_table.setItem(0, 0, QTableWidgetItem("No sales found."))
                self.sales_table.setSpan(0, 0, 1, 5)
                self.sales_table.item(0, 0).setTextAlignment(Qt.AlignCenter)

        except Exception as e:
            logger.exception("Failed to load product purchase history.")
            QMessageBox.critical(self, "Error", f"Failed to load product purchase history: {e}")

    def show_product_details_popup(self, item):
        """Show a popup with detailed product information when double-clicking the Product Details column."""
        if item.column() != 2:  # Only proceed if the double-click is on the Product Details column
            return

        row = item.row()
        sale_id = self.sales_table.item(row, 0).text()  # Get Sale ID from the first column

        try:
            # Fetch the sale from the database
            sale = self.session.query(Sale).filter_by(id=int(sale_id)).first()
            if not sale:
                QMessageBox.warning(self, "Error", "Sale not found.")
                return

            # Create a dialog to display product details
            dialog = QDialog(self)
            dialog.setWindowTitle(f"Product Details for Sale ID: {sale_id}")
            dialog.setModal(True)
            dialog.setFixedSize(700, 500)  # Increased size for better visibility
            layout = QVBoxLayout(dialog)

            # Title
            title_label = QLabel(f"Sale Date: {sale.sale_date.strftime('%Y-%m-%d %H:%M:%S')}")
            title_label.setFont(QFont("Arial", 14, QFont.Bold))
            layout.addWidget(title_label)

            # Scroll Area for Products Table
            scroll_area = QScrollArea()
            scroll_area.setWidgetResizable(True)
            scroll_content = QWidget()
            scroll_layout = QVBoxLayout(scroll_content)
            scroll_area.setWidget(scroll_content)
            scroll_area.setStyleSheet("""
                QScrollArea {
                    background-color: transparent;
                    border: none;
                }
            """)

            # Products Table
            products_table = QTableWidget()
            products_table.setColumnCount(4)
            products_table.setHorizontalHeaderLabels(['Product Name', 'Quantity', 'Unit Price (RS)', 'Total Price (RS)'])
            products_table.setEditTriggers(QTableWidget.NoEditTriggers)
            products_table.setStyleSheet("""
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

            # Set column resize modes: Product Name stretches, others fixed
            products_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)  # Product Name stretches
            products_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)  # Quantity
            products_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)  # Unit Price
            products_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)  # Total Price

            # Populate the table with sale items
            products_table.setRowCount(0)
            for sale_item in sale.sale_items:
                row = products_table.rowCount()
                products_table.insertRow(row)
                products_table.setItem(row, 0, QTableWidgetItem(sale_item.product.name))
                products_table.setItem(row, 1, QTableWidgetItem(str(sale_item.quantity)))
                products_table.setItem(row, 2, QTableWidgetItem(f"RS {sale_item.unit_price:.2f}"))
                products_table.setItem(row, 3, QTableWidgetItem(f"RS {sale_item.quantity * sale_item.unit_price:.2f}"))

            scroll_layout.addWidget(products_table)
            layout.addWidget(scroll_area)

            # Total Amount
            total_label = QLabel(f"Total Amount: RS {sale.total_amount:.2f}")
            total_label.setFont(QFont("Arial", 12, QFont.Bold))
            total_label.setAlignment(Qt.AlignRight)
            layout.addWidget(total_label)

            # Close Button
            close_button = QPushButton("Close")
            close_button.clicked.connect(dialog.accept)
            layout.addWidget(close_button, alignment=Qt.AlignRight)

            dialog.exec_()

        except Exception as e:
            logger.exception(f"Failed to load product details for sale ID {sale_id}.")
            QMessageBox.critical(self, "Error", f"Failed to load product details: {e}")

    def close_tab(self):
        """Emit a signal or call a method to close the tab."""
        parent = self.parent()
        while parent and not isinstance(parent, QTabWidget):
            parent = parent.parent()
        if parent:
            index = parent.indexOf(self)
            if index != -1:
                parent.removeTab(index)



