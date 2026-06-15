from functools import partial
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, 
    QLabel, QLineEdit, QDialog, QDialogButtonBox, QSpinBox, QHeaderView,
    QPushButton, QSpacerItem, QSizePolicy, QTableWidget, QTableWidgetItem, 
    QMessageBox, QAbstractItemView, QFrame, QToolButton
)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QFont, QIcon
from sqlalchemy.orm import joinedload
from models import Warehouse

class AddEditWarehouseDialog(QDialog):
    """Dialog to Add/Edit a Warehouse."""

    def __init__(self, session, warehouse_id=None, parent=None):
        super().__init__(parent)
        self.session = session
        self.warehouse_id = warehouse_id  # To pass the warehouse ID for editing
        self.warehouse = None

        if self.warehouse_id:
            # Fetch the warehouse details from the DB if in edit mode
            self.warehouse = self.session.query(Warehouse).filter_by(id=self.warehouse_id).first()
        
        self.setWindowTitle("Edit Warehouse" if self.warehouse else "Add Warehouse")
        self.setMinimumSize(500, 300)
        self.setWindowIcon(QIcon.fromTheme("folder"))  # Set an appropriate icon
        self.setStyleSheet("""
            QDialog {
                background-color: #f0f4f7;
                border-radius: 10px;
            }
            QLabel {
                color: #34495E;
                font-size: 14px;
                font-weight: bold;
            }
            QLineEdit {
                padding: 8px;
                border: 1px solid #bdc3c7;
                border-radius: 5px;
                font-size: 14px;
                background-color: #ffffff;
                color: #2C3E50;
            }
            QLineEdit:focus {
                border-color: #3498DB;
            }
            QDialogButtonBox QPushButton {
                padding: 8px 20px;
                font-weight: bold;
                color: white;
                border-radius: 5px;
            }
            QPushButton#SaveButton {
                background-color: #27AE60;
            }
            QPushButton#SaveButton:hover {
                background-color: #2ECC71;
            }
            QPushButton#CancelButton {
                background-color: #C0392B;
            }
            QPushButton#CancelButton:hover {
                background-color: #E74C3C;
            }
        """)

        self.init_ui()

    def init_ui(self):
        """Initialize the dialog's UI components."""
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(20)
        self.setLayout(layout)

        # Form Layout
        form_layout = QFormLayout()
        form_layout.setSpacing(15)

        # Warehouse Name
        self.name_input = QLineEdit(self.warehouse.name if self.warehouse else "")
        self.name_input.setPlaceholderText("Enter warehouse name")
        self.name_input.setFont(QFont("Segoe UI", 12))
        form_layout.addRow(QLabel("Warehouse Name:"), self.name_input)

        # Warehouse Location
        self.location_input = QLineEdit(self.warehouse.location if self.warehouse else "")
        self.location_input.setPlaceholderText("Enter warehouse location")
        self.location_input.setFont(QFont("Segoe UI", 12))
        form_layout.addRow(QLabel("Location:"), self.location_input)

        layout.addLayout(form_layout)

        # Spacer
        layout.addSpacerItem(QSpacerItem(20, 20, QSizePolicy.Minimum, QSizePolicy.Expanding))

        # Dialog Buttons
        dialog_buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        dialog_buttons.setStyleSheet("""
            QDialogButtonBox QPushButton {
                padding: 8px 20px;
                font-size: 14px;
            }
        """)

        # Customize buttons
        save_button = dialog_buttons.button(QDialogButtonBox.Save)
        save_button.setObjectName("SaveButton")
        save_button.setIcon(QIcon.fromTheme("document-save"))

        cancel_button = dialog_buttons.button(QDialogButtonBox.Cancel)
        cancel_button.setObjectName("CancelButton")
        cancel_button.setIcon(QIcon.fromTheme("window-close"))

        dialog_buttons.accepted.connect(self.save_warehouse)
        dialog_buttons.rejected.connect(self.reject)
        layout.addWidget(dialog_buttons)

    def save_warehouse(self):
        """Save the warehouse to the database."""
        name = self.name_input.text().strip()
        location = self.location_input.text().strip()

        if not name or not location:
            QMessageBox.warning(self, "Input Error", "Name and location cannot be empty.")
            return

        try:
            if self.warehouse:  # Edit existing warehouse
                self.warehouse.name = name
                self.warehouse.location = location
            else:  # Add new warehouse
                new_warehouse = Warehouse(
                    name=name,
                    location=location
                )
                self.session.add(new_warehouse)
            
            self.session.commit()
            QMessageBox.information(self, "Success", "Warehouse information saved successfully.")
            self.accept()
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"Failed to save warehouse: {e}")



from functools import partial
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, 
    QLabel, QLineEdit, QDialog, QDialogButtonBox, QPushButton, 
    QSizePolicy, QTableWidget, QTableWidgetItem, QMessageBox, QAbstractItemView, QFrame, QToolButton, QSpacerItem
)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QFont, QIcon
from models import Warehouse  # Ensure this import points to your models.py


class WarehouseManagementView(QWidget):
    """Main Warehouse Management View for listing and managing all warehouses."""

    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.setWindowTitle("Warehouse Management")
        self.setMinimumSize(900, 600)
        self.setWindowIcon(QIcon.fromTheme("folder"))
        self.setStyleSheet("""
            QWidget {
                background-color: #ECF0F1; 
                font-family: "Segoe UI", sans-serif;
                font-size: 12pt;
                color: #2C3E50;
            }
            QLabel#TitleLabel {
                font-size: 24px;
                font-weight: bold;
                color: #2C3E50;
            }
            QPushButton {
                background-color: #2C3E50;
                color: white;
                padding: 10px 20px;
                font-size: 12pt;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #34495E;
            }
            QTableWidget {
                background-color: white;
                border: 1px solid #BDC3C7;
                border-radius: 5px;
                gridline-color: #BDC3C7;
            }
            QHeaderView::section {
                background-color: #2C3E50;
                color: white;
                padding: 10px;
                font-size: 12pt;
                font-weight: bold;
                border: none;
            }
            QTableWidget QTableCornerButton::section {
                background-color: #2C3E50;
            }
            QTableWidget::item:alternate {
                background-color: #f2f2f2;
            }
            QTableWidget::item {
                padding: 10px;
                border-bottom: 1px solid #BDC3C7;
            }
            QToolButton {
                border: none;
                background: transparent;
                padding: 5px;
            }
            QToolButton:hover {
                background-color: #f0f0f0;
            }
            QLineEdit#SearchInput {
                padding: 8px;
                border: 1px solid #bdc3c7;
                border-radius: 5px;
                font-size: 12pt;
                background-color: #ffffff;
                color: #2C3E50;
            }
            QLineEdit#SearchInput:focus {
                border-color: #3498DB;
            }
        """)

        self.init_ui()

    def init_ui(self):
        """Initialize the Warehouse Management UI components."""
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(20)
        self.setLayout(main_layout)

        # Title
        title_label = QLabel("Warehouse Management")
        title_label.setObjectName("TitleLabel")
        title_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title_label)

        # Action Buttons Layout
        action_buttons_layout = QHBoxLayout()
        action_buttons_layout.setSpacing(15)

        # Add Warehouse Button
        btn_add_warehouse = QPushButton("Add Warehouse")
        btn_add_warehouse.setFont(QFont("Segoe UI", 12))
        btn_add_warehouse.setIcon(QIcon.fromTheme("list-add"))
        btn_add_warehouse.clicked.connect(self.open_add_warehouse_dialog)
        action_buttons_layout.addWidget(btn_add_warehouse)

        # Edit Warehouse Button
        self.btn_edit_warehouse = QPushButton("Edit Warehouse")
        self.btn_edit_warehouse.setFont(QFont("Segoe UI", 12))
        self.btn_edit_warehouse.setIcon(QIcon.fromTheme("document-edit"))
        self.btn_edit_warehouse.clicked.connect(self.open_edit_warehouse_dialog)
        self.btn_edit_warehouse.setEnabled(False)  # Disabled initially
        action_buttons_layout.addWidget(self.btn_edit_warehouse)

        # Delete Warehouse Button
        self.btn_delete_warehouse = QPushButton("Delete Warehouse")
        self.btn_delete_warehouse.setFont(QFont("Segoe UI", 12))
        self.btn_delete_warehouse.setIcon(QIcon.fromTheme("trash"))
        self.btn_delete_warehouse.clicked.connect(self.delete_warehouse)
        self.btn_delete_warehouse.setEnabled(False)  # Disabled initially
        action_buttons_layout.addWidget(self.btn_delete_warehouse)

        # Spacer to push buttons to the left
        action_buttons_layout.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        main_layout.addLayout(action_buttons_layout)

        # Search Bar Layout
        search_layout = QHBoxLayout()
        search_layout.setSpacing(10)

        # Search Label
        search_label = QLabel("Search:")
        search_label.setFont(QFont("Segoe UI", 12))
        search_layout.addWidget(search_label)

        # Search Input
        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchInput")
        self.search_input.setPlaceholderText("Enter warehouse name to search...")
        self.search_input.setFixedHeight(30)
        self.search_input.setFont(QFont("Segoe UI", 12))
        self.search_input.textChanged.connect(self.search_warehouses)
        search_layout.addWidget(self.search_input)

        # Spacer
        search_layout.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        main_layout.addLayout(search_layout)

        # Warehouse Table
        self.warehouse_table = QTableWidget()
        self.warehouse_table.setColumnCount(2)  # Removed Actions column
        self.warehouse_table.setHorizontalHeaderLabels(["Warehouse Name", "Location"])
        self.warehouse_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.warehouse_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.warehouse_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.warehouse_table.setAlternatingRowColors(True)
        self.warehouse_table.setStyleSheet("alternate-background-color: #f2f2f2;")
        self.warehouse_table.setSortingEnabled(True)
        self.warehouse_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.warehouse_table.horizontalHeader().setStretchLastSection(True)
        self.warehouse_table.verticalHeader().setVisible(False)
        self.warehouse_table.setIconSize(QSize(16, 16))
        self.warehouse_table.setFont(QFont("Segoe UI", 12))
        main_layout.addWidget(self.warehouse_table)

        # Connect selection change to enable/disable Edit and Delete buttons
        self.warehouse_table.selectionModel().selectionChanged.connect(
            self.update_action_buttons_state
        )

        # Load warehouses into the table
        self.load_warehouses()

    def load_warehouses(self, filter_text=""):
        """Load all warehouses into the table with optional filtering."""
        self.warehouse_table.setRowCount(0)
        try:
            if filter_text:
                warehouses = self.session.query(Warehouse).filter(
                    Warehouse.name.ilike(f"%{filter_text}%")
                ).all()
            else:
                warehouses = self.session.query(Warehouse).all()

            for row_num, warehouse in enumerate(warehouses):
                self.warehouse_table.insertRow(row_num)

                # Warehouse Name
                name_item = QTableWidgetItem(warehouse.name)
                name_item.setFont(QFont("Segoe UI", 12))
                self.warehouse_table.setItem(row_num, 0, name_item)

                # Location
                location_item = QTableWidgetItem(warehouse.location)
                location_item.setFont(QFont("Segoe UI", 12))
                self.warehouse_table.setItem(row_num, 1, location_item)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load warehouses: {e}")

    def open_add_warehouse_dialog(self):
        """Open the dialog to add a new warehouse."""
        dialog = AddEditWarehouseDialog(self.session, parent=self)
        if dialog.exec_() == QDialog.Accepted:
            self.load_warehouses()

    def open_edit_warehouse_dialog(self):
        """Open the dialog to edit the selected warehouse."""
        selected_items = self.warehouse_table.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Selection Error", "Please select a warehouse to edit.")
            return
        row = selected_items[0].row()
        warehouse_name = self.warehouse_table.item(row, 0).text()
        warehouse = self.session.query(Warehouse).filter_by(name=warehouse_name).first()
        if not warehouse:
            QMessageBox.warning(self, "Error", "Selected warehouse not found.")
            return

        dialog = AddEditWarehouseDialog(self.session, warehouse_id=warehouse.id, parent=self)
        if dialog.exec_() == QDialog.Accepted:
            self.load_warehouses()

    def delete_warehouse(self):
        """Delete the selected warehouse from the database."""
        selected_items = self.warehouse_table.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Selection Error", "Please select a warehouse to delete.")
            return
        row = selected_items[0].row()
        warehouse_name = self.warehouse_table.item(row, 0).text()
        warehouse = self.session.query(Warehouse).filter_by(name=warehouse_name).first()
        if not warehouse:
            QMessageBox.warning(self, "Error", "Selected warehouse not found.")
            return

        reply = QMessageBox.question(
            self, 
            "Delete Warehouse", 
            f"Are you sure you want to delete the warehouse '{warehouse.name}'?", 
            QMessageBox.Yes | QMessageBox.No, 
            QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            try:
                self.session.delete(warehouse)
                self.session.commit()
                self.load_warehouses()
                QMessageBox.information(self, "Success", "Warehouse deleted successfully.")
            except Exception as e:
                self.session.rollback()
                QMessageBox.critical(self, "Error", f"Failed to delete warehouse: {e}")

    def search_warehouses(self, text):
        """Filter warehouses based on search input."""
        self.load_warehouses(filter_text=text)

    def update_action_buttons_state(self):
        """Enable or disable Edit and Delete buttons based on selection."""
        selected = self.warehouse_table.selectedItems()
        has_selection = bool(selected)
        self.btn_edit_warehouse.setEnabled(has_selection)
        self.btn_delete_warehouse.setEnabled(has_selection)


