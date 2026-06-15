# src/views/vendor_view.py
from sqlalchemy.exc import IntegrityError
import logging
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget, QTableWidgetItem,
    QMessageBox, QDialog, QGridLayout, QLineEdit, QTextEdit, QListWidget, QSplitter,
    QListWidgetItem, QLabel, QSpacerItem, QSizePolicy, QHeaderView, QGroupBox, QSizeGrip,
    QFormLayout
)
from PyQt5.QtCore import Qt, QSize, pyqtSignal
from PyQt5.QtGui import QFont, QIcon, QDoubleValidator, QPalette, QColor

from controllers.vendor_controller import VendorController  # Adjust your import if needed
from models import Vendor, Supplier, VendorCreditTransaction  # Ensure correct import for your project
from utils.logger import logging

logger = logging.getLogger(__name__)


class VendorDialog(QDialog):
    """
    Dialog to add or edit a vendor with a more modern, appealing design.
    """
    def __init__(self, session, main_window, parent=None, vendor=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Vendor" if vendor else "Add Vendor")
        self.vendor = vendor
        self.session = session
        self.main_window = main_window
        self.controller = VendorController(session=self.session)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(20)
        layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(layout)

        # Overall styling for this dialog
        self.setStyleSheet("""
            QDialog {
                background-color: #f9f9f9;
                border-radius: 8px;
                font-family: 'Segoe UI', Tahoma, Geneva, sans-serif;
                font-size: 14px;
            }
            QLabel {
                color: #333333;
                font-weight: bold;
            }
            QLineEdit, QTextEdit {
                padding: 8px;
                border: 1px solid #ccc;
                border-radius: 4px;
                background-color: #ffffff;
            }
            QLineEdit:focus, QTextEdit:focus {
                border: 1px solid #0078d7; /* Windows 10 accent color */
                outline: none;
            }
            QPushButton {
                padding: 10px 20px;
                border: none;
                border-radius: 6px;
                background-color: #0078d7; 
                color: white;
                font-weight: bold;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #005fa3;
            }
            QPushButton:pressed {
                background-color: #004a82;
            }
            QGroupBox {
                border: 1px solid #ccc;
                border-radius: 6px;
                margin-top: 20px;
                background-color: #fcfcfc;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top center;
                padding: 2px 8px;
                color: #0078d7;
                font-size: 13px;
                font-weight: bold;
            }
        """)

        # Vendor Information GroupBox
        vendor_group = QGroupBox("Vendor Information")
        vendor_grid = QGridLayout()
        vendor_grid.setSpacing(12)

        # Fields
        labels = [
            "Name:", "Contact Person:", "Phone:", "Email:",
            "Address:", "Credit Limit (PKR):", "Notes:"
        ]
        self.inputs = {}

        for row, text in enumerate(labels):
            label = QLabel(text)
            vendor_grid.addWidget(label, row, 0, Qt.AlignRight)

            if text in ["Address:", "Notes:"]:
                widget = QTextEdit()
                widget.setFixedHeight(60)
            elif text == "Credit Limit (PKR):":
                widget = QLineEdit()
                widget.setValidator(QDoubleValidator(0.00, 1_000_000.00, 2, self))
                widget.setPlaceholderText("Enter credit limit (e.g. 10000)")
            else:
                widget = QLineEdit()
                if text == "Email:":
                    widget.setPlaceholderText("someone@example.com")
                elif text == "Phone:":
                    widget.setPlaceholderText("0XXXXXXXXXX")

            self.inputs[text] = widget
            vendor_grid.addWidget(widget, row, 1)

        vendor_group.setLayout(vendor_grid)
        layout.addWidget(vendor_group)

        # Bottom Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self.save_button = QPushButton("Save")
        self.save_button.setIcon(QIcon.fromTheme("document-save"))
        self.save_button.clicked.connect(self.validate_and_accept)
        btn_layout.addWidget(self.save_button)

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setIcon(QIcon.fromTheme("process-stop"))
        self.cancel_button.clicked.connect(self.reject)
        btn_layout.addWidget(self.cancel_button)

        layout.addLayout(btn_layout)

        self.setFixedSize(QSize(550, 600))

        # If editing an existing vendor, load details
        if self.vendor:
            self.load_vendor_details()

    def load_vendor_details(self):
        self.inputs["Name:"].setText(self.vendor.name)
        self.inputs["Contact Person:"].setText(self.vendor.contact_person or "")
        self.inputs["Phone:"].setText(self.vendor.phone or "")
        self.inputs["Email:"].setText(self.vendor.email or "")
        self.inputs["Address:"].setPlainText(self.vendor.address or "")
        self.inputs["Credit Limit (PKR):"].setText(f"{self.vendor.credit_limit:.2f}")
        self.inputs["Notes:"].setPlainText(self.vendor.notes or "")

    def validate_and_accept(self):
        try:
            name = self.inputs["Name:"].text().strip()
            contact_person = self.inputs["Contact Person:"].text().strip()
            phone = self.inputs["Phone:"].text().strip()
            email = self.inputs["Email:"].text().strip()
            address = self.inputs["Address:"].toPlainText().strip()
            credit_str = self.inputs["Credit Limit (PKR):"].text().strip()
            notes = self.inputs["Notes:"].toPlainText().strip()

            if not name:
                raise ValueError("Vendor name is required.")
            if email and "@" not in email:
                raise ValueError("Please enter a valid email address.")
            if phone and not phone.isdigit():
                raise ValueError("Phone number must contain digits only.")

            credit_limit = float(credit_str) if credit_str else 0.0
            if credit_limit < 0:
                raise ValueError("Credit limit must be non-negative.")

            if self.vendor is None:
                # Adding new
                new_vendor = self.controller.add_vendor(
                    name=name, contact_person=contact_person,
                    phone=phone, email=email, address=address,
                    credit_limit=credit_limit, notes=notes,
                )
                action_desc = f"Added vendor '{new_vendor.name}' (ID: {new_vendor.id})"
            else:
                # Editing existing
                updated_vendor = self.controller.edit_vendor(
                    vendor_id=self.vendor.id,
                    name=name, contact_person=contact_person,
                    phone=phone, email=email, address=address,
                    credit_limit=credit_limit, notes=notes
                )
                if not updated_vendor:
                    raise ValueError("Vendor not found.")
                action_desc = f"Edited vendor '{updated_vendor.name}' (ID: {updated_vendor.id})"

            logger.info(action_desc)
            self.main_window.data_changed.emit()
            QMessageBox.information(self, "Success", "Vendor information saved successfully.")
            self.accept()

        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
        except IntegrityError:
            self.session.rollback()
            logger.exception("Integrity error while saving vendor.")
            QMessageBox.warning(self, "Error", "A vendor with this email or name already exists.")
        except Exception as e:
            self.session.rollback()
            logger.exception(f"Unexpected error in VendorDialog: {e}")
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")


class TransactionHistoryDialog(QDialog):
    """
    Dialog to display transaction history of a vendor in a more stylish table.
    """
    def __init__(self, session, vendor, main_window, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Transaction History: {vendor.name}")
        self.session = session
        self.vendor = vendor
        self.main_window = main_window
        self.controller = VendorController(session=self.session)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(layout)

        self.setStyleSheet("""
            QDialog {
                background-color: #f9f9f9;
                border-radius: 8px;
                font-family: 'Segoe UI', Tahoma, sans-serif;
                font-size: 13px;
            }
            QLabel {
                color: #333333;
                font-weight: bold;
            }
            QTableWidget {
                border: 1px solid #ccc;
                border-radius: 6px;
                background-color: #ffffff;
                gridline-color: #eee;
            }
            QHeaderView::section {
                background-color: #0078d7;
                color: white;
                font-weight: bold;
                padding: 6px;
                border: none;
            }
            QTableWidget::item:selected {
                background-color: #d0e7ff;
                color: #333;
            }
            QPushButton {
                padding: 8px 14px;
                border: none;
                border-radius: 6px;
                background-color: #0078d7;
                color: white;
                font-weight: bold;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #005fa3;
            }
            QPushButton:pressed {
                background-color: #004a82;
            }
        """)

        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Date", "Amount (PKR)", "Type", "Description"])
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(40)
        self.table.setAlternatingRowColors(True)

        layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        close_btn = QPushButton("Close")
        close_btn.setIcon(QIcon.fromTheme("process-stop"))
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

        self.setFixedSize(QSize(700, 480))
        self.load_transactions()

    def load_transactions(self):
        try:
            transactions = self.controller.get_vendor_transactions(self.vendor.id)
            self.table.setRowCount(0)
            for tx in transactions:
                rowpos = self.table.rowCount()
                self.table.insertRow(rowpos)

                date_item = QTableWidgetItem(tx.transaction_date.strftime("%Y-%m-%d %H:%M"))
                date_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(rowpos, 0, date_item)

                amt_item = QTableWidgetItem(f"{tx.amount:.2f}")
                amt_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(rowpos, 1, amt_item)

                tx_type = "Credit" if tx.amount > 0 else "Debit"
                type_item = QTableWidgetItem(tx_type)
                type_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(rowpos, 2, type_item)

                desc_item = QTableWidgetItem(tx.description or "")
                desc_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
                self.table.setItem(rowpos, 3, desc_item)

        except Exception as e:
            logger.error(f"Error loading vendor transactions: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load transactions:\n{str(e)}")


class PayCreditDialog(QDialog):
    """
    Dialog to pay (reduce) vendor's current credit with a more appealing layout.
    """
    def __init__(self, session, vendor, main_window, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Add Credit to '{vendor.name}'")
        self.session = session
        self.vendor = vendor
        self.main_window = main_window
        self.controller = VendorController(session=self.session)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(layout)

        self.setStyleSheet("""
            QDialog {
                background-color: #f9f9f9;
                border-radius: 8px;
                font-family: 'Segoe UI', Tahoma, sans-serif;
                font-size: 14px;
            }
            QLineEdit, QTextEdit {
                padding: 8px;
                border: 1px solid #ccc;
                border-radius: 4px;
                background-color: #ffffff;
            }
            QLineEdit:focus, QTextEdit:focus {
                border: 1px solid #0078d7; 
                outline: none;
            }
            QPushButton {
                padding: 10px 20px;
                border: none;
                border-radius: 6px;
                background-color: #27ae60;
                color: white;
                font-weight: bold;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #1e8449;
            }
            QPushButton:pressed {
                background-color: #196f3d;
            }
        """)

        form_box = QGroupBox("Payment Information")
        form_layout = QGridLayout()
        form_layout.setSpacing(12)

        name_label = QLabel("Vendor:")
        name_value = QLabel(self.vendor.name)
        form_layout.addWidget(name_label, 0, 0, Qt.AlignRight)
        form_layout.addWidget(name_value, 0, 1)

        curr_label = QLabel("Current Credit:")
        curr_value = QLabel(f"PKR {self.vendor.current_credit:.2f}")
        form_layout.addWidget(curr_label, 1, 0, Qt.AlignRight)
        form_layout.addWidget(curr_value, 1, 1)

        amt_label = QLabel("Payment Amount (PKR):")
        self.amt_input = QLineEdit()
        self.amt_input.setValidator(QDoubleValidator(0.01, 999999.99, 2, self))
        self.amt_input.setPlaceholderText("Enter an amount to add to credit")
        form_layout.addWidget(amt_label, 2, 0, Qt.AlignRight)
        form_layout.addWidget(self.amt_input, 2, 1)

        desc_label = QLabel("Description:")
        self.desc_input = QTextEdit()
        self.desc_input.setFixedHeight(60)
        form_layout.addWidget(desc_label, 3, 0, Qt.AlignRight)
        form_layout.addWidget(self.desc_input, 3, 1)

        form_box.setLayout(form_layout)
        layout.addWidget(form_box)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        pay_btn = QPushButton("Pay")
        pay_btn.clicked.connect(self.pay_credit)
        btn_layout.addWidget(pay_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

        self.setFixedSize(QSize(500, 350))

    def pay_credit(self):
        text = self.amt_input.text().strip()
        desc = self.desc_input.toPlainText().strip()
        try:
            amt = float(text)
            if amt <= 0:
                raise ValueError("Amount must be positive.")
        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
            return

        try:
            success, message = self.controller.deduct_credit_from_vendor(self.vendor.id, amt)
            if success:
                QMessageBox.information(self, "Success", message)
                self.main_window.data_changed.emit()
                self.accept()
            else:
                QMessageBox.critical(self, "Error", message)
        except Exception as e:
            logger.error(f"Error paying credit: {e}")
            QMessageBox.critical(self, "Error", f"Failed to pay credit:\n{str(e)}")


class ReceiveCreditDialog(QDialog):
    """
    Dialog to receive credit from a vendor with a more appealing layout.
    """
    def __init__(self, session, vendor, main_window, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Receive Credit from '{vendor.name}'")
        self.session = session
        self.vendor = vendor
        self.main_window = main_window
        self.controller = VendorController(session=self.session)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(layout)

        self.setStyleSheet("""
            QDialog {
                background-color: #f9f9f9;
                border-radius: 8px;
                font-family: 'Segoe UI', Tahoma, sans-serif;
                font-size: 14px;
            }
            QLineEdit, QTextEdit {
                padding: 8px;
                border: 1px solid #ccc;
                border-radius: 4px;
                background-color: #ffffff;
            }
            QLineEdit:focus, QTextEdit:focus {
                border: 1px solid #0078d7; 
                outline: none;
            }
            QPushButton {
                padding: 10px 20px;
                border: none;
                border-radius: 6px;
                background-color: #c0392b;
                color: white;
                font-weight: bold;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #a93226;
            }
            QPushButton:pressed {
                background-color: #922b21;
            }
        """)

        form_box = QGroupBox("Receive Credit Info")
        form_layout = QGridLayout()
        form_layout.setSpacing(12)

        name_label = QLabel("Vendor:")
        name_value = QLabel(self.vendor.name)
        form_layout.addWidget(name_label, 0, 0, Qt.AlignRight)
        form_layout.addWidget(name_value, 0, 1)

        curr_label = QLabel("Current Credit:")
        curr_value = QLabel(f"PKR {self.vendor.current_credit:.2f}")
        form_layout.addWidget(curr_label, 1, 0, Qt.AlignRight)
        form_layout.addWidget(curr_value, 1, 1)

        amt_label = QLabel("Receive Amount (PKR):")
        self.amt_input = QLineEdit()
        self.amt_input.setValidator(QDoubleValidator(0.01, 999999.99, 2, self))
        self.amt_input.setPlaceholderText("Enter amount to receive from vendor")
        form_layout.addWidget(amt_label, 2, 0, Qt.AlignRight)
        form_layout.addWidget(self.amt_input, 2, 1)

        desc_label = QLabel("Description:")
        self.desc_input = QTextEdit()
        self.desc_input.setFixedHeight(60)
        form_layout.addWidget(desc_label, 3, 0, Qt.AlignRight)
        form_layout.addWidget(self.desc_input, 3, 1)

        form_box.setLayout(form_layout)
        layout.addWidget(form_box)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        receive_btn = QPushButton("Receive")
        receive_btn.clicked.connect(self.receive_credit)
        btn_layout.addWidget(receive_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

        self.setFixedSize(QSize(500, 350))

    def receive_credit(self):
        text = self.amt_input.text().strip()
        desc = self.desc_input.toPlainText().strip()
        try:
            amt = float(text)
            if amt <= 0:
                raise ValueError("Amount must be positive.")
        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
            return

        try:
            success, message = self.controller.add_credit_to_vendor(self.vendor.id, amt)
            if success:
                QMessageBox.information(self, "Success", message)
                self.main_window.data_changed.emit()
                self.accept()
            else:
                QMessageBox.critical(self, "Error", message)
        except Exception as e:
            logger.error(f"Error receiving credit: {e}")
            QMessageBox.critical(self, "Error", f"Failed to receive credit:\n{str(e)}")


class VendorView(QWidget):
    """
    Main Vendor Management View with a modern UI design, larger spacing,
    and a search bar for filtering vendors.
    """
    data_changed = pyqtSignal()

    def __init__(self, session=None, main_window=None, parent=None, **kwargs):
        super().__init__(parent=parent, **kwargs)
        self.setWindowTitle("Vendor Management")
        self.setGeometry(100, 100, 1200, 800)
        self.session = session
        self.main_window = main_window
        self.controller = VendorController(session=self.session)

        self.init_ui()
        self.load_vendors()
        self.data_changed.connect(self.load_vendors)

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(main_layout)

        # Overall style for entire VendorView
        self.setStyleSheet("""
            QWidget {
                background-color: #f0f2f5;
                font-family: 'Segoe UI', Tahoma, sans-serif;
                font-size: 14px;
            }
            QGroupBox {
                border: 1px solid #ccc;
                border-radius: 6px;
                background-color: #fcfcfc;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top center;
                padding: 4px;
                color: #0078d7;
                font-weight: bold;
            }
            QLabel {
                color: #333333;
                font-weight: bold;
            }
            QLineEdit {
                padding: 8px;
                border: 1px solid #ccc;
                border-radius: 4px;
                background-color: #ffffff;
            }
            QLineEdit:focus {
                border: 1px solid #0078d7;
                outline: none;
            }
            QPushButton {
                padding: 10px 16px;
                border: none;
                border-radius: 6px;
                background-color: #2C3E50;
                color: white;
                font-weight: bold;
                min-width: 120px;
            }
            QPushButton:hover {
                background-color: #1A252F;
            }
            QPushButton:pressed {
                background-color: #142329;
            }
            QTableWidget {
                border: 1px solid #bdc3c7;
                gridline-color: #bdc3c7;
                background-color: #ffffff;
            }
            QHeaderView::section {
                background-color: #2C3E50;
                color: white;
                font-weight: bold;
                padding: 10px;
                border: none;
            }
            QTableWidget::item:selected {
                background-color: #2C3E50;
                color: white;
            }
        """)

        # Search Bar
        search_group = QGroupBox()
        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by vendor name...")
        self.search_input.textChanged.connect(self.filter_vendors)

        search_layout.addWidget(QLabel("Search:"))
        search_layout.addWidget(self.search_input)
        search_group.setLayout(search_layout)
        main_layout.addWidget(search_group)

        # Action Buttons
        action_group = QGroupBox()
        action_layout = QHBoxLayout()

        self.add_button = QPushButton("Add Vendor")
        self.add_button.setIcon(QIcon.fromTheme("list-add"))
        self.add_button.clicked.connect(self.add_vendor)

        self.edit_button = QPushButton("Edit Vendor")
        self.edit_button.setIcon(QIcon.fromTheme("document-edit"))
        self.edit_button.clicked.connect(self.edit_vendor)

        self.delete_button = QPushButton("Delete Vendor")
        self.delete_button.setIcon(QIcon.fromTheme("edit-delete"))
        self.delete_button.clicked.connect(self.delete_vendor)

        self.add_credit_button = QPushButton("Add Credit")
        self.add_credit_button.setIcon(QIcon.fromTheme("list-add"))
        self.add_credit_button.clicked.connect(self.handle_receive_credit)

        self.receive_credit_button = QPushButton("Receive Credit")
        self.receive_credit_button.setIcon(QIcon.fromTheme("list-remove"))
        self.receive_credit_button.clicked.connect(self.add_credit_for_selected_vendor)

        self.view_history_button = QPushButton("View Transaction History")
        self.view_history_button.setIcon(QIcon.fromTheme("view-history"))
        self.view_history_button.clicked.connect(self.view_transaction_history)

        # Lay out the buttons
        buttons = [
            self.add_button, self.edit_button, self.delete_button,
            self.add_credit_button, self.receive_credit_button, self.view_history_button
        ]
        for btn in buttons:
            action_layout.addWidget(btn)
        action_layout.addStretch()

        action_group.setLayout(action_layout)
        main_layout.addWidget(action_group)

        # Vendors Table
        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "ID", "Name", "Contact Person", "Phone", "Email",
            "Credit Limit (PKR)", "Current Credit (PKR)", "Actions"
        ])
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(45)
        
        self.table.setAlternatingRowColors(True)

        splitter = QSplitter(Qt.Vertical)
        splitter.addWidget(self.table)
        splitter.setStretchFactor(0, 1)

        # Size Grip
        size_grip_layout = QHBoxLayout()
        size_grip_layout.addStretch()
        size_grip = QSizeGrip(self)
        size_grip_layout.addWidget(size_grip)

        main_layout.addWidget(splitter)
        main_layout.addLayout(size_grip_layout)
        self.setLayout(main_layout)

    def load_vendors(self):
        try:
            vendors = self.controller.get_all_vendors()
            self.vendors = vendors
            self.display_vendors(vendors)
            logger.info(f"Loaded {len(vendors)} vendors.")
        except Exception as e:
            logger.error(f"Error loading vendors: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load vendors:\n{str(e)}")

    def display_vendors(self, vendors):
        self.table.setRowCount(0)
        for vendor in vendors:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(str(vendor.id)))
            self.table.setItem(row, 1, QTableWidgetItem(vendor.name))
            self.table.setItem(row, 2, QTableWidgetItem(vendor.contact_person or ""))
            self.table.setItem(row, 3, QTableWidgetItem(vendor.phone or ""))
            self.table.setItem(row, 4, QTableWidgetItem(vendor.email or ""))
            self.table.setItem(row, 5, QTableWidgetItem(f"{vendor.credit_limit:.2f}"))
            self.table.setItem(row, 6, QTableWidgetItem(f"{vendor.current_credit:.2f}"))

            actions_widget = self.create_actions_widget(vendor)
            self.table.setCellWidget(row, 7, actions_widget)

    def create_actions_widget(self, vendor):
        container = QWidget()
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        btn_add_credit = QPushButton("Add")
        btn_add_credit.setToolTip("Add credit to this vendor")

        btn_add_credit.setIcon(QIcon.fromTheme("list-add"))
        btn_add_credit.setStyleSheet("text-align: left;")
        btn_add_credit.clicked.connect(lambda _, v=vendor: self.open_add_credit_dialog(v))

        btn_receive_credit = QPushButton("Recv")
        btn_receive_credit.setToolTip("Receive credit from this vendor")
       # btn_receive_credit.setStyleSheet("background-color: #c0392b; color: #fff; padding:10px;")
        btn_receive_credit.setIcon(QIcon.fromTheme("list-remove"))
        
        btn_receive_credit.setStyleSheet("text-align: left;")
        btn_receive_credit.clicked.connect(lambda _, v=vendor: self.open_receive_credit_dialog(v))

        layout.addWidget(btn_add_credit)
        layout.addWidget(btn_receive_credit)
        layout.addStretch()

        container.setLayout(layout)
        return container

    def filter_vendors(self, text):
        filtered = [v for v in self.vendors if text.lower() in v.name.lower()]
        self.display_vendors(filtered)

    def add_vendor(self):
        dialog = VendorDialog(self.session, self.main_window)
        if dialog.exec_() == QDialog.Accepted:
            self.load_vendors()
            self.main_window.data_changed.emit()

    def edit_vendor(self):
        items = self.table.selectedItems()
        if not items:
            QMessageBox.warning(self, "No Selection", "Select a vendor to edit.")
            return
        vendor_id = int(items[0].text())
        vendor = self.controller.get_vendor_by_id(vendor_id)
        if not vendor:
            QMessageBox.warning(self, "Not Found", "Vendor not found.")
            return

        dialog = VendorDialog(self.session, self.main_window, vendor=vendor)
        if dialog.exec_() == QDialog.Accepted:
            self.load_vendors()
            self.main_window.data_changed.emit()

    def delete_vendor(self):
        items = self.table.selectedItems()
        if not items:
            QMessageBox.warning(self, "No Selection", "Select a vendor to delete.")
            return
        vendor_id = int(items[0].text())
        vendor_name = items[1].text()

        reply = QMessageBox.question(
            self, "Confirm Deletion",
            f"Are you sure you want to delete vendor '{vendor_name}'?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                success = self.controller.delete_vendor(vendor_id)
                if success:
                    QMessageBox.information(self, "Success", "Vendor deleted successfully.")
                    self.load_vendors()
                    self.main_window.data_changed.emit()
                else:
                    QMessageBox.warning(self, "Not Found", "Vendor not found or already deleted.")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to delete vendor: {e}")

    def add_credit_for_selected_vendor(self):
        items = self.table.selectedItems()
        if not items:
            QMessageBox.warning(self, "No Selection", "Select a vendor to receive credit.")
            return
        vendor_id = int(items[0].text())
        vendor = self.controller.get_vendor_by_id(vendor_id)
        if vendor:
            self.receive_credit_from_vendor(vendor)
        else:
            QMessageBox.warning(self, "Not Found", "Vendor not found.")

    def handle_receive_credit(self):
        """Shortcut for the 'Add Credit' button in the top Actions group, for selected vendor."""
        items = self.table.selectedItems()
        if not items:
            QMessageBox.warning(self, "No Selection", "Select a vendor to add credit.")
            return
        vendor_id = int(items[0].text())
        vendor = self.controller.get_vendor_by_id(vendor_id)
        if vendor:
            self.add_credit_to_vendor(vendor)
        else:
            QMessageBox.warning(self, "Not Found", "Vendor not found.")

    def open_add_credit_dialog(self, vendor):
        self.add_credit_to_vendor(vendor)

    def open_receive_credit_dialog(self, vendor):
        self.receive_credit_from_vendor(vendor)

    def add_credit_to_vendor(self, vendor):
        dlg = PayCreditDialog(self.session, vendor, self.main_window)
        if dlg.exec_() == QDialog.Accepted:
            self.load_vendors()
            self.main_window.data_changed.emit()

    def receive_credit_from_vendor(self, vendor):
        dlg = ReceiveCreditDialog(self.session, vendor, self.main_window)
        if dlg.exec_() == QDialog.Accepted:
            self.load_vendors()
            self.main_window.data_changed.emit()
    def view_transaction_history(self):
        items = self.table.selectedItems()
        if not items:
            QMessageBox.warning(self, "No Selection", "Select a vendor to view transaction history.")
            return
        vendor_id = int(items[0].text())
        vendor = self.controller.get_vendor_by_id(vendor_id)
        if not vendor:
            QMessageBox.warning(self, "Not Found", "Vendor not found.")
            return

        # Check if the tab already exists
        tab_title = f"Transaction History: {vendor.name}"
        for index in range(self.main_window.tab_widget.count()):
            if self.main_window.tab_widget.tabText(index) == tab_title:
                self.main_window.tab_widget.setCurrentIndex(index)
                return

        # Create a new tab
        history_tab = CreditHistoryWidget(vendor, self.session)
        self.main_window.add_tab(history_tab, tab_title)
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QDateEdit, QTableWidget, QTableWidgetItem, QGroupBox, QHeaderView, QMessageBox, QFileDialog
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QFont
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.units import inch


class CreditHistoryWidget(QWidget):
    def __init__(self, vendor, session, parent=None):
        super().__init__(parent)
        self.vendor = vendor
        self.session = session
        self.init_ui()

    def init_ui(self):
        """Initialize the advanced UI for vendor credit history."""
        self.setStyleSheet("""
            QWidget {
                background-color: #f9fafc;
                font-family: 'Segoe UI', Tahoma, sans-serif;
                font-size: 14px;
            }
            QLabel {
                font-weight: bold;
                color: #34495e;
            }
            QLineEdit, QDateEdit {
                padding: 6px;
                border: 1px solid #ced6e0;
                border-radius: 5px;
                font-size: 13px;
            }
            QLineEdit:focus, QDateEdit:focus {
                border: 1px solid #2980b9;
            }
            QPushButton {
                padding: 8px 16px;
                background-color: #2980b9;
                color: white;
                border: none;
                border-radius: 5px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1e6f9f;
            }
            QTableWidget {
                border: 1px solid #dcdde1;
                background-color: white;
            }
            QHeaderView::section {
                background-color: #2c3e50;
                color: white;
                font-size: 13px;
                font-weight: bold;
            }
            QTableWidget::item {
                padding: 5px;
            }
            QTableWidget::item:selected {
                background-color: #dff9fb;
                color: #130f40;
            }
            QGroupBox {
                border: 1px solid #ced6e0;
                border-radius: 5px;
                font-size: 14px;
                font-weight: bold;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 0 10px;
                background-color: #f5f6fa;
            }
        """)

        layout = QVBoxLayout(self)

        # Header Information
        header_layout = QVBoxLayout()
        header_layout.addWidget(self.create_label(f"Vendor: <b>{self.vendor.name}</b>", font_size=15))
        header_layout.addWidget(self.create_label(f"Opening Balance: RS {self.vendor.opening_balance:.2f}"))
        header_layout.addWidget(self.create_label(f"Current Credit: RS {self.vendor.current_credit:.2f}"))
        header_layout.addWidget(self.create_label(f"Credit Limit: RS {self.vendor.credit_limit:.2f}"))
        layout.addLayout(header_layout)

        # Filter Section
        filter_group = QGroupBox("Filters")
        filter_layout = QHBoxLayout()

        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("yyyy-MM-dd")
        self.date_from.setDate(QDate.currentDate().addMonths(-1))

        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("yyyy-MM-dd")
        self.date_to.setDate(QDate.currentDate())

        self.min_amount = QLineEdit()
        self.min_amount.setPlaceholderText("Min Amount (RS)")

        apply_btn = QPushButton("Apply")
        apply_btn.clicked.connect(self.apply_filters)

        reset_btn = QPushButton("Reset")
        reset_btn.clicked.connect(self.reset_filters)

        filter_layout.addWidget(QLabel("Date From:"))
        filter_layout.addWidget(self.date_from)
        filter_layout.addWidget(QLabel("Date To:"))
        filter_layout.addWidget(self.date_to)
        filter_layout.addWidget(QLabel("Min Amount:"))
        filter_layout.addWidget(self.min_amount)
        filter_layout.addWidget(apply_btn)
        filter_layout.addWidget(reset_btn)

        filter_group.setLayout(filter_layout)
        layout.addWidget(filter_group)

        # Transaction Table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["ID", "Date", "Amount", "Remaining Credit", "Description"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.table)

        # Summary
        self.summary_label = QLabel("Total Credit Transactions: RS 0.00")
        self.summary_label.setFont(QFont("Arial", 14, QFont.Bold))
        self.summary_label.setAlignment(Qt.AlignRight)
        layout.addWidget(self.summary_label)

        # Export Button
        export_btn = QPushButton("Export to PDF")
        export_btn.clicked.connect(self.export_to_pdf)
        layout.addWidget(export_btn)

        # Load Data
        self.load_transactions()

    def create_label(self, text, font_size=13):
        """Helper to create a styled QLabel."""
        label = QLabel(text)
        label.setFont(QFont("Segoe UI", font_size))
        return label

    def load_transactions(self):
        """Load transactions from the database."""
        try:
            transactions = (
                self.session.query(VendorCreditTransaction)
                .filter_by(vendor_id=self.vendor.id)
                .order_by(VendorCreditTransaction.transaction_date.desc())
                .all()
            )
            self.populate_table(transactions)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load transactions: {e}")

    def populate_table(self, transactions):
        """Populate the table with transaction data."""
        self.table.setRowCount(0)
        total_credit = 0
        current_balance = self.vendor.current_credit

        for txn in transactions:
            row = self.table.rowCount()
            self.table.insertRow(row)

            self.table.setItem(row, 0, QTableWidgetItem(str(txn.id)))
            self.table.setItem(row, 1, QTableWidgetItem(txn.transaction_date.strftime('%Y-%m-%d')))
            self.table.setItem(row, 2, QTableWidgetItem(f"RS {txn.amount:.2f}"))

            # Calculate remaining credit dynamically
            remaining_credit = current_balance
            current_balance -= txn.amount
            self.table.setItem(row, 3, QTableWidgetItem(f"RS {remaining_credit:.2f}"))

            self.table.setItem(row, 4, QTableWidgetItem(txn.description or "N/A"))
            total_credit += txn.amount

        self.summary_label.setText(f"Total Credit Transactions: RS {total_credit:.2f}")

    def apply_filters(self):
        """Apply filters and refresh the table."""
        try:
            query = self.session.query(VendorCreditTransaction).filter_by(vendor_id=self.vendor.id)

            if self.date_from.date().isValid():
                query = query.filter(VendorCreditTransaction.transaction_date >= self.date_from.date().toPyDate())
            if self.date_to.date().isValid():
                query = query.filter(VendorCreditTransaction.transaction_date <= self.date_to.date().toPyDate())

            if self.min_amount.text():
                min_amount = float(self.min_amount.text())
                query = query.filter(VendorCreditTransaction.amount >= min_amount)

            transactions = query.order_by(VendorCreditTransaction.transaction_date.desc()).all()
            self.populate_table(transactions)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to apply filters: {e}")

    def reset_filters(self):
        """Reset all filters and reload the table."""
        self.date_from.setDate(QDate.currentDate().addMonths(-1))
        self.date_to.setDate(QDate.currentDate())
        self.min_amount.clear()
        self.load_transactions()

    def export_to_pdf(self):
        """Export transactions to PDF."""
        file_path, _ = QFileDialog.getSaveFileName(self, "Save PDF", "", "PDF Files (*.pdf)")
        if not file_path:
            return

        try:
            doc = SimpleDocTemplate(file_path, pagesize=letter)
            elements = []

            table_data = [["ID", "Date", "Amount", "Remaining Credit", "Description"]]
            for row in range(self.table.rowCount()):
                table_data.append([self.table.item(row, col).text() for col in range(self.table.columnCount())])

            table = Table(table_data)
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2C3E50")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.gray),
            ]))

            elements.append(table)
            doc.build(elements)
            QMessageBox.information(self, "Success", "Transactions exported to PDF successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to export transactions to PDF: {e}")


