# src/views/supplier_view.py

from utils.signals import signals
import sys
import os
import logging
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QLineEdit, QTableWidget, QTableWidgetItem, QMessageBox, QDialog,
    QFormLayout, QDialogButtonBox, QHeaderView, QComboBox, QCompleter, QFileDialog,
    QSpacerItem, QSizePolicy, QScrollArea, QGridLayout
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QIcon, QDoubleValidator, QColor, QFont
from sqlalchemy.exc import IntegrityError
from models import Supplier, SessionLocal, User
from datetime import datetime
from functools import partial
import pandas as pd  # For handling CSV files

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.FileHandler('supplier_view.log')
handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


class AddEditSupplierDialog(QDialog):
    """Dialog to add or edit a supplier."""

    # Signal to indicate that data has changed (to refresh the supplier list)
    data_changed = pyqtSignal()

    def __init__(self, session, main_window, supplier=None, parent=None):
        """
        Initializes the dialog.

        :param session: SQLAlchemy session object.
        :param main_window: Reference to the main window for accessing user info.
        :param supplier: Supplier object to edit. If None, a new supplier is being added.
        :param parent: Parent widget.
        """
        super().__init__(parent)
        self.session = session
        self.main_window = main_window
        self.supplier = supplier
        self.setWindowTitle("Add Company" if supplier is None else "Edit Edit_Compant")
        self.init_ui()

    def init_ui(self):
        """Initializes the dialog UI."""
        layout = QVBoxLayout()
        form_layout = QFormLayout()

        # Set dialog style
        self.setStyleSheet("""
            QDialog {
                background-color: #f7f9fc;
                border-radius: 8px;
            }
            QLabel {
                color: #3e4a5e;
                font-size: 14px;
                font-weight: bold;
            }
            QLineEdit {
                padding: 10px;
                border: 1px solid #d1d9e6;
                border-radius: 5px;
                font-size: 14px;
                background-color: #ffffff;
                color: #333;
            }
            QLineEdit:focus {
                border-color: #4a90e2;
            }
            QDialogButtonBox QPushButton {
                padding: 8px 15px;
                font-weight: bold;
                color: #2C3E50;
                border-radius: 5px;
            }
            QDialogButtonBox QPushButton:hover {
                background-color: #357ABD;
            }
            QPushButton#okButton {
                background-color: #2C3E50";
            }
            QPushButton#cancelButton {
                background-color: #2C3E50";
            }
        """)

        # Input fields with placeholder text
        self.input_name = QLineEdit()
        self.input_name.setPlaceholderText("Enter Company name")

        self.input_contact = QLineEdit()
        self.input_contact.setPlaceholderText("Enter contact person")

        self.input_email = QLineEdit()
        self.input_email.setPlaceholderText("Enter email address")

        self.input_phone = QLineEdit()
        self.input_phone.setPlaceholderText("Enter phone number")

        # Add fields to form layout
        form_layout.addRow(QLabel("Company Name:"), self.input_name)
        form_layout.addRow(QLabel("Contact Person:"), self.input_contact)
        form_layout.addRow(QLabel("Email:"), self.input_email)
        form_layout.addRow(QLabel("Phone:"), self.input_phone)

        layout.addLayout(form_layout)

        # Dialog buttons
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok_button = buttons.button(QDialogButtonBox.Ok)
        ok_button.setObjectName("okButton")
        cancel_button = buttons.button(QDialogButtonBox.Cancel)
        cancel_button.setObjectName("cancelButton")

        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.setLayout(layout)
        self.setMinimumWidth(400)

        # Load existing supplier data if in edit mode
        if self.supplier:
            self.load_supplier_data()

    def load_supplier_data(self):
        """Loads the data of the supplier being edited into the input fields."""
        self.input_name.setText(self.supplier.name)
        self.input_contact.setText(self.supplier.contact_person or "")
        self.input_email.setText(self.supplier.email or "")
        self.input_phone.setText(self.supplier.phone or "")

    def validate_and_accept(self):
        """Validates input data and accepts if valid."""
        try:
            name = self.input_name.text().strip()
            contact_person = self.input_contact.text().strip()
            email = self.input_email.text().strip()
            phone = self.input_phone.text().strip()

            if not name:
                raise ValueError("Company name is required.")

            # Additional validation can be added here (e.g., email format)

            if self.supplier is None:  # Adding a new supplier
                self.supplier = Supplier(
                    name=name,
                    contact_person=contact_person,
                    email=email,
                    phone=phone
                )
                self.session.add(self.supplier)
                action_description = f"Added new Company '{self.supplier.name}' (ID: {self.supplier.id})"
            else:  # Editing an existing supplier
                old_data = {
                    'name': self.supplier.name,
                    'contact_person': self.supplier.contact_person,
                    'email': self.supplier.email,
                    'phone': self.supplier.phone
                }
                self.supplier.name = name
                self.supplier.contact_person = contact_person
                self.supplier.email = email
                self.supplier.phone = phone
                action_description = f"Edited Company '{self.supplier.name}' (ID: {self.supplier.id})"

            self.session.commit()
            logger.info(action_description)

            # Emit data_changed signal to notify other views
            self.data_changed.emit()

            QMessageBox.information(self, "Success", "Company information saved successfully.")
            self.accept()
        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
        except IntegrityError:
            self.session.rollback()
            logger.exception("Integrity error while adding/editing Company.")
            QMessageBox.warning(self, "Error", "Company with this email already exists.")
        except Exception as e:
            self.session.rollback()
            logger.exception(f"Unexpected error in AddEditCompanyDialog: {e}")
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")

    def get_supplier_data(self):
        """Returns the Supplier object (either new or updated)."""
        return self.supplier


class SupplierView(QWidget):
    """View to manage suppliers."""

    def __init__(self, session, main_window):
        """
        Initializes the Supplier Management view.

        :param session: SQLAlchemy session object.
        :param main_window: Reference to the main window for accessing user info and signals.
        """
        super().__init__()
        self.session = session
        self.main_window = main_window
        self.main_window.data_changed.connect(self.load_suppliers)  # Connect to data_changed signal
        self.init_ui()
        self.load_suppliers()
        self.setup_completer()

    def init_ui(self):
        """Initializes the UI components."""
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        signals.data_changed.connect(self.load_suppliers)
        signals.supplier_updated.connect(self.load_suppliers)

        # Set stylesheet for Supplier View
        self.setStyleSheet("""
            QWidget {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                font-size: 12px;
                color: #333333;
                background-color: #f0f2f5; 
            }
            QLineEdit {
                padding: 8px;
                border: 1px solid #cccccc; 
                border-radius: 4px;
                background-color: #ffffff;
            }
            QPushButton {
                padding: 10px 15px;
                border: none;
                border-radius: 5px;
                background-color: #4A637B; 
                color: white;
                font-weight: bold;
                min-width: 100px; 
                margin-left: 5px;
            }
            QPushButton:hover {
                background-color: #2A3B4C; 
            }
            QTableWidget {
                border: 1px solid #ccc;
                gridline-color: #eee;
                background-color: #ffffff; 
                alternate-background-color: #f9f9f9;
            }
            QHeaderView::section {
                background-color: #2A3B4C;  
                padding: 10px;
                border: 1px solid #ddd; 
                font-weight: bold;
                font-size: 14px;
                color: white;
            }
            /* Style for alternating row colors */
            QTableWidget::item:selected {
                background-color: #d0e7ff;
                color: black;           
            }
            /* Import and Export Buttons */
            QPushButton#importButton, QPushButton#exportButton {
                background-color: #2C3E50";
            }
            QPushButton#importButton:hover, QPushButton#exportButton:hover {
                background-color: #2C3E50";
            }
        """)

        # Top Layout - Search, Add Supplier, Import, Export, Refresh
        top_layout = QHBoxLayout()

        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("Search by Company name or email")
        self.search_bar.setFixedHeight(35)

        btn_search = QPushButton("Search")
        btn_search.setIcon(QIcon.fromTheme("edit-find"))
        btn_search.clicked.connect(self.search_supplier)

        btn_add_supplier = QPushButton("Add Company")
        btn_add_supplier.setIcon(QIcon.fromTheme("list-add"))
        btn_add_supplier.clicked.connect(self.open_add_supplier_dialog)

        btn_import = QPushButton("Import Companies")
        btn_import.setObjectName("importButton")
        btn_import.setIcon(QIcon.fromTheme("document-import"))
        btn_import.clicked.connect(self.import_suppliers)

        btn_export = QPushButton("Export Companies")
        btn_export.setObjectName("exportButton")
        btn_export.setIcon(QIcon.fromTheme("document-export"))
        btn_export.clicked.connect(self.export_suppliers)

        btn_refresh = QPushButton("Refresh")
        btn_refresh.setIcon(QIcon.fromTheme("view-refresh"))
        btn_refresh.clicked.connect(self.load_suppliers)

        top_layout.addWidget(self.search_bar)
        top_layout.addWidget(btn_search)
        top_layout.addWidget(btn_add_supplier)
        top_layout.addWidget(btn_import)
        top_layout.addWidget(btn_export)
        top_layout.addWidget(btn_refresh)

        main_layout.addLayout(top_layout)

        # Supplier Table within a Scroll Area for better responsiveness
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        self.supplier_table = QTableWidget()
        self.supplier_table.setColumnCount(5)
        self.supplier_table.setHorizontalHeaderLabels([
            "Name", "Contact Person", "Email", "Phone", "Actions"
        ])

        # Set size policies for responsiveness
        self.supplier_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        header = self.supplier_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        

        self.supplier_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.supplier_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.supplier_table.setSelectionMode(QTableWidget.SingleSelection)

        # Enable horizontal and vertical scrollbars
        self.supplier_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.supplier_table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        scroll_area.setWidget(self.supplier_table)

        main_layout.addWidget(scroll_area)
        self.setLayout(main_layout)

    def setup_completer(self):
        """Set up autocompletion for the supplier search bar."""
        try:
            suppliers = self.session.query(Supplier).all()
            supplier_list = [f"{supplier.name} ({supplier.email})" if supplier.email else supplier.name for supplier in suppliers]
            completer = QCompleter(supplier_list)
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            self.search_bar.setCompleter(completer)
        except Exception as e:
            logger.exception(f"Error setting up completer: {e}")

    def load_suppliers(self):
        """Load supplier data from the database into the table."""
        self.supplier_table.setRowCount(0)
        try:
            suppliers = self.session.query(Supplier).all()
            for row_num, supplier in enumerate(suppliers):
                self.supplier_table.insertRow(row_num)
                self.supplier_table.setItem(row_num, 0, QTableWidgetItem(supplier.name))
                self.supplier_table.setItem(row_num, 1, QTableWidgetItem(supplier.contact_person or "N/A"))
                self.supplier_table.setItem(row_num, 2, QTableWidgetItem(supplier.email or "N/A"))
                self.supplier_table.setItem(row_num, 3, QTableWidgetItem(supplier.phone or "N/A"))

                # Actions (Edit, Delete, and See Transactions buttons)
                action_widget = QWidget()
                action_layout = QHBoxLayout()
                action_layout.setContentsMargins(1, 1, 1, 1)  # Remove margins
                action_layout.setSpacing(5)  # Spacing between buttons

                btn_edit = QPushButton("Edit")
                btn_edit.setStyleSheet("background-color: #2196F3; color: white;")
                btn_edit.setFixedHeight(30)
               # btn_edit.setCursor(Qt.PointingHandCursor)
                btn_edit.clicked.connect(lambda _, s=supplier: self.open_edit_supplier_dialog(s))

                btn_delete = QPushButton("Delete")
                btn_delete.setStyleSheet("background-color: #f44336; color: white;")
                btn_delete.setFixedHeight(30)
               # btn_delete.setCursor(Qt.PointingHandCursor)
                btn_delete.clicked.connect(lambda _, s=supplier: self.delete_supplier(s))

                #btn_see_transactions = QPushButton("See Transactions")
                #btn_see_transactions.setStyleSheet("background-color: #FF9800; color: white;")
                #btn_see_transactions.setFixedHeight(30)
                #btn_see_transactions.setCursor(Qt.PointingHandCursor)
                #btn_see_transactions.clicked.connect(lambda _, s=supplier: self.show_transactions(s))

                action_layout.addWidget(btn_edit)
                action_layout.addWidget(btn_delete)
                #action_layout.addWidget(btn_see_transactions)
                action_layout.addStretch()  # Push buttons to the left

                action_widget.setLayout(action_layout)
                self.supplier_table.setCellWidget(row_num, 4, action_widget)
        except Exception as e:
            logger.exception(f"Error loading Company: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred while loading the Company: {e}")

    def open_add_supplier_dialog(self):
        """Opens the Add Supplier dialog."""
        dialog = AddEditSupplierDialog(self.session, self.main_window)
        dialog.data_changed.connect(self.load_suppliers)
        if dialog.exec_() == QDialog.Accepted:
            self.load_suppliers()

    def open_edit_supplier_dialog(self, supplier):
        """Opens the Edit Supplier dialog for the selected supplier."""
        dialog = AddEditSupplierDialog(self.session, self.main_window, supplier)
        dialog.data_changed.connect(self.load_suppliers)
        if dialog.exec_() == QDialog.Accepted:
            self.load_suppliers()

    def delete_supplier(self, supplier):
        """Deletes a supplier after confirmation."""
        confirm = QMessageBox.question(
            self, "Delete Company",
            f"Are you sure you want to delete the Company '{supplier.name}'?",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            try:
                self.session.delete(supplier)
                self.session.commit()
                QMessageBox.information(self, "Success", "Supplier deleted successfully.")
                logger.info(f"Deleted Company '{supplier.name}' (ID: {supplier.id}).")
                self.load_suppliers()
            except IntegrityError:
                self.session.rollback()
                logger.exception("Integrity error while deleting Company.")
                QMessageBox.warning(self, "Error", "Cannot delete Company due to related transactions.")
            except Exception as e:
                self.session.rollback()
                logger.exception(f"Error deleting Company '{supplier.name}': {e}")
                QMessageBox.critical(self, "Error", f"An error occurred while deleting the Company: {e}")

    def show_transactions(self, supplier):
        """Opens the Transaction History dialog for the selected supplier."""
        # Since credit functionality is removed, this method can be disabled or removed.
        # Alternatively, repurpose it for other supplier-related transactions if applicable.
        QMessageBox.information(self, "Info", "Transaction history functionality has been removed.")

    def search_supplier(self):
        """Searches for suppliers based on the search query."""
        query = self.search_bar.text().strip()
        if query:
            try:
                suppliers = self.session.query(Supplier).filter(
                    Supplier.name.ilike(f"%{query}%") | Supplier.email.ilike(f"%{query}%")
                ).all()
                self.supplier_table.setRowCount(0)
                for row_num, supplier in enumerate(suppliers):
                    self.supplier_table.insertRow(row_num)
                    self.supplier_table.setItem(row_num, 0, QTableWidgetItem(supplier.name))
                    self.supplier_table.setItem(row_num, 1, QTableWidgetItem(supplier.contact_person or "N/A"))
                    self.supplier_table.setItem(row_num, 2, QTableWidgetItem(supplier.email or "N/A"))
                    self.supplier_table.setItem(row_num, 3, QTableWidgetItem(supplier.phone or "N/A"))

                    # Actions (Edit, Delete, and See Transactions buttons)
                    action_widget = QWidget()
                    action_layout = QHBoxLayout()
                    action_layout.setContentsMargins(1, 1, 1, 1)  # Remove margins
                    action_layout.setSpacing(5)  # Spacing between buttons

                    btn_edit = QPushButton("Edit")
                    btn_edit.setStyleSheet("background-color: #2196F3; color: white;")
                    btn_edit.setFixedHeight(30)
                  #  btn_edit.setCursor(Qt.PointingHandCursor)
                    btn_edit.clicked.connect(lambda _, s=supplier: self.open_edit_supplier_dialog(s))

                    btn_delete = QPushButton("Delete")
                    btn_delete.setStyleSheet("background-color: #f44336; color: white;")
                    btn_delete.setFixedHeight(30)
                   # btn_delete.setCursor(Qt.PointingHandCursor)
                    btn_delete.clicked.connect(lambda _, s=supplier: self.delete_supplier(s))

                    btn_see_transactions = QPushButton("See Transactions")
                    btn_see_transactions.setStyleSheet("background-color: #FF9800; color: white;")
                    btn_see_transactions.setFixedHeight(30)
                  #  btn_see_transactions.setCursor(Qt.PointingHandCursor)
                    btn_see_transactions.clicked.connect(lambda _, s=supplier: self.show_transactions(s))

                    action_layout.addWidget(btn_edit)
                    action_layout.addWidget(btn_delete)
                    action_layout.addWidget(btn_see_transactions)
                    action_layout.addStretch()  # Push buttons to the left

                    action_widget.setLayout(action_layout)
                    self.supplier_table.setCellWidget(row_num, 4, action_widget)

                if not suppliers:
                    QMessageBox.information(self, "Search Result", f"No Company found for '{query}'.")
            except Exception as e:
                logger.exception(f"Error searching Company: {e}")
                QMessageBox.critical(self, "Error", f"An error occurred during the search: {e}")
        else:
            QMessageBox.warning(self, "Input Error", "Please enter a Company name or email to search.")

    def import_suppliers(self):
        """Imports suppliers from a CSV file."""
        try:
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "Import Company",
                "",
                "CSV Files (*.csv);;All Files (*)",
                options=QFileDialog.Options()
            )
            if file_path:
                # Try different encodings to handle various CSV formats
                encodings_to_try = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1', 'utf-8-sig']
                df = None
                
                for encoding in encodings_to_try:
                    try:
                        df = pd.read_csv(file_path, encoding=encoding)
                        logger.info(f"Successfully read CSV file with {encoding} encoding")
                        break
                    except UnicodeDecodeError:
                        continue
                
                if df is None:
                    QMessageBox.warning(self, "Import Error", 
                                      "Could not read the CSV file. Please ensure the file is properly encoded (UTF-8, Latin-1, or Windows-1252).")
                    logger.error(f"Failed to read CSV file with any encoding: {file_path}")
                    return
                required_columns = {'name', 'contact_person', 'email', 'phone'}
                if not required_columns.issubset(set(df.columns)):
                    QMessageBox.warning(
                        self, "Invalid File",
                        f"The CSV file must contain the following columns: {', '.join(required_columns)}."
                    )
                    return

                imported_count = 0
                duplicate_count = 0
                for _, row in df.iterrows():
                    name = str(row['name']).strip()
                    contact_person = str(row['contact_person']).strip()
                    email = str(row['email']).strip()
                    phone = str(row['phone']).strip()

                    if not name:
                        logger.warning("Skipping Company with empty name.")
                        continue

                    # Check for duplicates based on email
                    existing_supplier = self.session.query(Supplier).filter_by(email=email).first()
                    if existing_supplier:
                        duplicate_count += 1
                        logger.info(f"Duplicate found. Skipping Company with email: {email}")
                        continue

                    new_supplier = Supplier(
                        name=name,
                        contact_person=contact_person,
                        email=email,
                        phone=phone
                    )
                    self.session.add(new_supplier)
                    imported_count += 1

                self.session.commit()
                QMessageBox.information(
                    self, "Import Completed",
                    f"Successfully imported {imported_count} Company.\nSkipped {duplicate_count} duplicates."
                )
                logger.info(f"Imported {imported_count} Company. Skipped {duplicate_count} duplicates.")
                self.load_suppliers()
        except pd.errors.EmptyDataError:
            QMessageBox.warning(self, "Empty File", "The selected CSV file is empty.")
        except FileNotFoundError:
            QMessageBox.warning(self, "File Not Found", "The selected file was not found.")
        except Exception as e:
            self.session.rollback()
            logger.exception(f"Error importing Company: {e}")
            QMessageBox.critical(self, "Import Error", f"An error occurred while importing Company: {e}")

    def export_suppliers(self):
        """Exports current suppliers to a CSV file."""
        try:
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                "Export Company",
                "",
                "CSV Files (*.csv);;All Files (*)",
                options=QFileDialog.Options()
            )
            if file_path:
                if not file_path.lower().endswith('.csv'):
                    file_path += '.csv'

                suppliers = self.session.query(Supplier).all()
                data = []
                for supplier in suppliers:
                    data.append({
                        'name': supplier.name,
                        'contact_person': supplier.contact_person,
                        'email': supplier.email,
                        'phone': supplier.phone
                    })
                df = pd.DataFrame(data)
                df.to_csv(file_path, index=False)
                QMessageBox.information(
                    self, "Export Completed",
                    f"Successfully exported {len(suppliers)} Company to {file_path}."
                )
                logger.info(f"Exported {len(suppliers)} Company to {file_path}.")
        except Exception as e:
            logger.exception(f"Error exporting suppliers: {e}")
            QMessageBox.critical(self, "Export Error", f"An error occurred while exporting Companies: {e}")


def main():
    """Main function to run the Supplier Management view independently for testing."""
    app = QApplication(sys.argv)
    session = SessionLocal()

    # Simulate a user object (replace 'admin' with an actual user from your database)
    user = session.query(User).filter_by(username='admin').first()
    if not user:
        QMessageBox.critical(None, "User Not Found", "Admin user not found. Please create an admin user using the utility script.")
        sys.exit(1)

    # Simulate a main window (for standalone testing, we can pass None or mock)
    class MockMainWindow:
        """Mock MainWindow for standalone testing."""
        def __init__(self, user):
            self.current_user = user
            self.user_ip = '127.0.0.1'  # Replace with actual IP retrieval logic if needed
            # Initialize a signal for data changes
            self.data_changed = pyqtSignal()

    main_window = MockMainWindow(user)

    supplier_view = SupplierView(session, main_window)
    supplier_view.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()


