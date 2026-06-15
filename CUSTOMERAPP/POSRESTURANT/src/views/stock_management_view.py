from sqlalchemy.orm import aliased# src/views/stock_management_view.py 
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib import colors
from reportlab.lib.units import inch
import sys
import os
import logging
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QTableWidgetItem, QMessageBox, QLabel, QDialog, QFormLayout, QLineEdit, QSizePolicy,
    QDialogButtonBox, QSpinBox, QHeaderView, QCompleter, QGridLayout, QComboBox, QFileDialog, QSpacerItem, QShortcut
)

from PyQt5.QtCore import Qt, QSize, pyqtSignal, QEvent
from PyQt5.QtGui import QFont, QIcon, QColor, QKeySequence
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import joinedload
from models import (
    SessionLocal, Product, AuditLog, User, Supplier, Warehouse, WarehouseProduct  # Ensure Supplier model exists
)
from datetime import datetime
from functools import partial

from views.purchase_order_form import PurchaseOrderForm  # Ensure correct import path

# PDF Export Imports
from reportlab.lib.pagesizes import letter, landscape
from reportlab.pdfgen import canvas
from reportlab.platypus import Table, TableStyle
from reportlab.lib import colors


# Configure logging
logger = logging.getLogger(__name__)
if not logger.handlers:
    logger.setLevel(logging.DEBUG)
    handler = logging.FileHandler('stock_management_view.log')
    handler.setLevel(logging.DEBUG)
    formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)


class AddStockDialog(QDialog):
    """Dialog to add stock to a product."""

    def __init__(self, session, main_window, product, warehouse=None, parent=None):
        super().__init__(parent)
        self.session = session
        self.main_window = main_window
        self.product = product
        self.warehouse = warehouse  # Newly added: selected warehouse to add stock to
        self.setWindowTitle(f"Add Stock - {self.product.name}")
        self.setMinimumSize(400, 250)
        self.init_ui()
        self.set_focus_and_select()

    def init_ui(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        form_layout = QFormLayout()
        form_layout.setSpacing(20)

        # Product Name (Read-only)
        self.product_name_label = QLabel(self.product.name)
        self.product_name_label.setFont(QFont("Segoe UI", 12))
        form_layout.addRow(QLabel("Product:"), self.product_name_label)

        # Quantity to Add - Packs (only packs)
        self.quantity_pack_spin = QSpinBox()
        self.quantity_pack_spin.setRange(0, 1000000)
        self.quantity_pack_spin.setValue(0)
        self.quantity_pack_spin.setFont(QFont("Segoe UI", 12))
        form_layout.addRow(QLabel("Quantity to Add (Packs):"), self.quantity_pack_spin)

        layout.addLayout(form_layout)

        # Dialog Buttons
        dialog_buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        dialog_buttons.setStyleSheet("""
            QPushButton {
                background-color: #2C3E50;
                color: white;
                padding: 10px 20px;
                border: none;
                border-radius: 5px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #1A252F;
            }
        """)
        dialog_buttons.accepted.connect(self.add_stock)
        dialog_buttons.rejected.connect(self.reject)
        layout.addWidget(dialog_buttons)

    def set_focus_and_select(self):
        """Set focus to the first input field and select its content if applicable."""
        self.quantity_pack_spin.setFocus()

    def keyPressEvent(self, event):
        """Override Enter key to move focus to the next widget."""
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.focusNextChild()
            event.accept()
        else:
            super().keyPressEvent(event)

    def add_stock(self):
        quantity_pack = self.quantity_pack_spin.value()

        if quantity_pack <= 0:
            QMessageBox.warning(self, "Input Error", "Enter a quantity greater than zero.")
            return

        try:
            # If warehouse is selected, we add stock to that warehouse's product
            if self.warehouse:
                warehouse_product = self.session.query(WarehouseProduct).filter_by(
                    product_id=self.product.id, warehouse_id=self.warehouse.id
                ).first()

                if warehouse_product:
                    warehouse_product.stock += quantity_pack
                    self.session.add(warehouse_product)
                else:
                    # Create a new entry for this warehouse if no stock exists
                    new_warehouse_product = WarehouseProduct(
                        product_id=self.product.id,
                        warehouse_id=self.warehouse.id,
                        stock=quantity_pack
                    )
                    self.session.add(new_warehouse_product)
            else:
                # Add stock directly to the product (if no warehouse selected)
                self.product.stock_pack += quantity_pack
                self.session.add(self.product)

            # Log the action
            current_user_id = self.main_window.current_user.id
            action_description = f"Added {quantity_pack} Packs to Product ID {self.product.id}."
            audit_log = AuditLog(
                user_id=current_user_id,
                action=action_description,
                timestamp=datetime.now()
            )
            self.session.add(audit_log)
            self.session.commit()

            logger.info(f"Added {quantity_pack} Packs to Product ID {self.product.id} stock.")
            QMessageBox.information(self, "Success", f"Stock added to '{self.product.name}'.")
            self.accept()

        except IntegrityError:
            self.session.rollback()
            logger.exception("Integrity error while adding stock.")
            QMessageBox.critical(self, "Database Error", "Failed to add stock due to a database error.")
        except SQLAlchemyError:
            self.session.rollback()
            logger.exception("SQLAlchemy error while adding stock.")
            QMessageBox.critical(self, "Database Error", "Failed to add stock due to a database error.")
        except Exception as e:
            self.session.rollback()
            logger.exception("Unexpected error while adding stock.")
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")

class EditStockDialog(QDialog):
    """Dialog to edit stock of a product."""

    def __init__(self, session, main_window, product, warehouse=None, parent=None):
        super().__init__(parent)
        self.session = session
        self.main_window = main_window
        self.product = product
        self.warehouse = warehouse  # Warehouse passed to identify which stock to edit
        self.setWindowTitle(f"Edit Stock - {self.product.name}")
        self.setMinimumSize(400, 250)
        self.init_ui()
        self.set_focus_and_select()

    def init_ui(self):
        layout = QVBoxLayout()
        self.setLayout(layout)

        form_layout = QFormLayout()
        form_layout.setSpacing(20)

        # Product Name (Read-only)
        self.product_name_label = QLabel(self.product.name)
        self.product_name_label.setFont(QFont("Segoe UI", 12))
        form_layout.addRow(QLabel("Product:"), self.product_name_label)

        # Current Stock - Packs (only packs are editable)
        if self.warehouse:
            # If warehouse is selected, get the stock from the warehouse
            warehouse_product = self.session.query(WarehouseProduct).filter_by(
                product_id=self.product.id, warehouse_id=self.warehouse.id
            ).first()
            self.current_stock = warehouse_product.stock if warehouse_product else 0
        else:
            # If no warehouse is selected, get the product stock
            self.current_stock = self.product.stock_pack

        # Ensure the value is an integer (either cast or round)
        self.current_stock = int(round(self.current_stock))

        self.current_stock_pack_label = QLabel(str(self.current_stock))
        self.current_stock_pack_label.setFont(QFont("Segoe UI", 12))
        form_layout.addRow(QLabel("Current Stock (Packs):"), self.current_stock_pack_label)

        # New Stock Value - Packs
        self.new_stock_pack_spin = QSpinBox()
        self.new_stock_pack_spin.setRange(0, 1000000)
        self.new_stock_pack_spin.setValue(self.current_stock)
        self.new_stock_pack_spin.setFont(QFont("Segoe UI", 12))
        form_layout.addRow(QLabel("New Stock Value (Packs):"), self.new_stock_pack_spin)

        layout.addLayout(form_layout)

        # Dialog Buttons
        dialog_buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        dialog_buttons.setStyleSheet("""
            QPushButton {
                background-color: #2C3E50;
                color: white;
                padding: 10px 20px;
                border: none;
                border-radius: 5px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #1A252F;
            }
        """)
        dialog_buttons.accepted.connect(self.edit_stock)
        dialog_buttons.rejected.connect(self.reject)
        layout.addWidget(dialog_buttons)

    def set_focus_and_select(self):
        """Set focus to the first input field and select its content if applicable."""
        self.new_stock_pack_spin.setFocus()

    def keyPressEvent(self, event):
        """Override Enter key to move focus to the next widget."""
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.focusNextChild()
            event.accept()
        else:
            super().keyPressEvent(event)

    def edit_stock(self):
        new_stock_pack = self.new_stock_pack_spin.value()

        if new_stock_pack < 0:
            QMessageBox.warning(self, "Input Error", "Stock values cannot be negative.")
            return

        try:
            if self.warehouse:
                # Update stock in the selected warehouse
                warehouse_product = self.session.query(WarehouseProduct).filter_by(
                    product_id=self.product.id, warehouse_id=self.warehouse.id
                ).first()

                if warehouse_product:
                    old_stock = warehouse_product.stock
                    warehouse_product.stock = new_stock_pack
                    self.session.add(warehouse_product)

                    # Log the action
                    current_user_id = self.main_window.current_user.id
                    action_description = f"Edited stock of Product ID {self.product.id} in Warehouse ID {self.warehouse.id} from {old_stock} to {new_stock_pack} Packs"
                    audit_log = AuditLog(
                        user_id=current_user_id,
                        action=action_description,
                        timestamp=datetime.now()
                    )
                    self.session.add(audit_log)
                else:
                    # Create a new warehouse product if no stock exists in that warehouse
                    new_warehouse_product = WarehouseProduct(
                        product_id=self.product.id,
                        warehouse_id=self.warehouse.id,
                        stock=new_stock_pack
                    )
                    self.session.add(new_warehouse_product)
            else:
                # Update stock at the product level if no warehouse is selected
                old_stock = self.product.stock_pack
                self.product.stock_pack = new_stock_pack
                self.session.add(self.product)

                # Log the action
                current_user_id = self.main_window.current_user.id
                action_description = f"Edited stock of Product ID {self.product.id} from {old_stock} to {new_stock_pack} Packs"
                audit_log = AuditLog(
                    user_id=current_user_id,
                    action=action_description,
                    timestamp=datetime.now()
                )
                self.session.add(audit_log)

            self.session.commit()
            QMessageBox.information(self, "Success", f"Stock for '{self.product.name}' updated successfully.")
            self.accept()

        except IntegrityError:
            self.session.rollback()
            logger.exception("Integrity error while editing stock.")
            QMessageBox.critical(self, "Database Error", "Failed to edit stock due to a database error.")
        except SQLAlchemyError:
            self.session.rollback()
            logger.exception("SQLAlchemy error while editing stock.")
            QMessageBox.critical(self, "Database Error", "Failed to edit stock due to a database error.")
        except Exception as e:
            self.session.rollback()
            logger.exception("Unexpected error while editing stock.")
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")


class StockManagementView(QWidget):
    data_changed = pyqtSignal()  # Notifies other views of data changes

    def __init__(self, session, main_window, parent=None):
        super().__init__()
        self.session = session
        self.main_window = main_window
        self.current_page = 1
        self.page_size = 100
        self.total_pages = 1
        self.total_products = 0
        self.total_stock_units = 0
        self.total_stock_packs = 0
        self.search_mode = False
        self.search_query = ""
        self.init_ui()
        self.populate_supplier_filter()
        self.load_inventory()
        self.setup_completer()
        self.setup_shortcuts()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(layout)

        self.setStyleSheet("""
            QWidget {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                font-size: 14px;
                color: #333333;
                background-color: #FFFFFF; 
            }
            QLineEdit, QSpinBox, QComboBox {
                border: 1px solid #cccccc; 
                border-radius: 4px;
                background-color: #ffffff;
                font-size: 14px;def open_edit_stock_dialog(self, product_id):
            }
            QPushButton {
                padding: 10px 20px;
                border-radius: 6px;
                background-color: #2C3E50;
                color: white;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #1A252F;
            }
            QTableWidget {
                border: 1px solid #ccc;
                gridline-color: #eee;
                background-color: #ffffff; 
                alternate-background-color: #f9f9f9;
            }
            QHeaderView::section {
                background-color: #2A3B4C;  
                padding: 12px;
                border: 1px solid #ddd; 
                font-weight: bold;
                font-size: 16px;
                color: white;
            }
            QTableWidget::item:selected {
                background-color: #d0e7ff;
                color:black;
            }
            QCompleter {
                background-color: #ffffff;
                border: 1px solid #cccccc;
            }
            QCompleter::item {
                padding: 5px;
            }
            QCompleter::item:selected {
                background-color: #d0e7ff;
                color: #0c5460;
            }
            QLabel#stock_summary_label {
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton#btn_prev_page, QPushButton#btn_next_page, QPushButton#btn_jump_page {
                padding: 5px 10px;
                border-radius: 4px;
                background-color: #2C3E50;
                color: white;
                font-size: 12px;
            }
            QPushButton#btn_prev_page:hover, QPushButton#btn_next_page:hover, QPushButton#btn_jump_page:hover {
                background-color: #1A252F;
            }
        """)

        # Top Layout: Search and Filters
        top_layout = QHBoxLayout()
        top_layout.setSpacing(10)

        # Search Bar
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("Search by product name")
        self.search_bar.setFixedHeight(40)
        btn_search = QPushButton("Search")
        btn_search.setIcon(QIcon.fromTheme("system-search"))
        btn_search.setFixedHeight(40)

        btn_search.clicked.connect(self.search_product)
        self.search_bar.returnPressed.connect(self.search_product)

        top_layout.addWidget(self.search_bar)
        top_layout.addWidget(btn_search)
        self.filter_supplier_combo = QComboBox()
        self.filter_supplier_combo.setEditable(True)
        self.filter_supplier_combo.setInsertPolicy(QComboBox.NoInsert)
        self.filter_supplier_combo.setPlaceholderText("Filter by Supplier")
        self.filter_supplier_combo.currentIndexChanged.connect(self.apply_filters)
        top_layout.addWidget(self.filter_supplier_combo)
        self.filter_stock_type_combo = QComboBox()
        self.filter_stock_type_combo.addItems(["Shop", "Warehouse", "All"])
        self.filter_stock_type_combo.currentIndexChanged.connect(self.apply_filters)
        top_layout.addWidget(self.filter_stock_type_combo)
                
        self.filter_warehouse_combo = QComboBox()
        self.filter_warehouse_combo.setEditable(True)
        self.filter_warehouse_combo.setInsertPolicy(QComboBox.NoInsert)
        self.filter_warehouse_combo.setPlaceholderText("Filter by Warehouse")
        self.filter_warehouse_combo.currentIndexChanged.connect(self.apply_filters)
        top_layout.addWidget(self.filter_warehouse_combo)

        # Filter by Minimum Quantity
        self.filter_quantity_spin = QSpinBox()
        self.filter_quantity_spin.setRange(0, 1000000)
        self.filter_quantity_spin.setValue(0)
        self.filter_quantity_spin.setPrefix("Min Qty <= ")
        self.filter_quantity_spin.setFixedWidth(150)
        self.filter_quantity_spin.setToolTip("Filter products with minimum quantity")
        self.filter_quantity_spin.valueChanged.connect(self.apply_filters)
        top_layout.addWidget(self.filter_quantity_spin)

        # Clear Filters Button
        btn_clear_filters = QPushButton("Clear Filters")
        btn_clear_filters.setIcon(QIcon.fromTheme("edit-clear"))
        btn_clear_filters.setFixedHeight(40)
        btn_clear_filters.clicked.connect(self.clear_filters)
        top_layout.addWidget(btn_clear_filters)

        layout.addLayout(top_layout)

        # Stock Table
        self.stock_table = QTableWidget()
        self.stock_table.setColumnCount(7)
        self.stock_table.setHorizontalHeaderLabels([
            "Product Name", "Product Code", "Supplier", "Stock (Single Units)", "Stock (Packs)", "Wear House Stock","Actions"
        ])
        self.stock_table.setColumnWidth(0, 250)
        self.stock_table.setColumnWidth(1, 150)
        self.stock_table.setColumnWidth(2, 150)
        self.stock_table.setColumnWidth(3, 150)
        self.stock_table.setColumnWidth(4, 150)
        self.stock_table.setColumnWidth(5, 200)
        self.stock_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.stock_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.stock_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.stock_table.setSelectionMode(QTableWidget.SingleSelection)
        self.stock_table.setStyleSheet("alternate-background-color: #f9f9f9;")
        self.stock_table.setSizeAdjustPolicy(QTableWidget.AdjustToContents)
        self.stock_table.setWordWrap(True)
        self.stock_table.setSortingEnabled(True)
        self.stock_table.cellDoubleClicked.connect(self.edit_stock_via_double_click)

        self.stock_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.stock_table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        layout.addWidget(self.stock_table)

        # Bottom Layout: Pagination, Jump to Page, Refresh, Export, and Summary
        bottom_layout = QHBoxLayout()
        bottom_layout.setSpacing(10)

        # Pagination Controls
        self.btn_prev_page = QPushButton("Previous")
        self.btn_prev_page.setObjectName("btn_prev_page")
        self.btn_prev_page.clicked.connect(self.prev_page)
        self.btn_prev_page.setEnabled(False)
        bottom_layout.addWidget(self.btn_prev_page)

        self.lbl_current_page = QLabel("Page 1 of 1")
        bottom_layout.addWidget(self.lbl_current_page)

        self.btn_next_page = QPushButton("Next")
        self.btn_next_page.setObjectName("btn_next_page")
        self.btn_next_page.clicked.connect(self.next_page)
        self.btn_next_page.setEnabled(False)
        bottom_layout.addWidget(self.btn_next_page)

        # Jump to Page Controls
        self.jump_page_spinbox = QSpinBox()
        self.jump_page_spinbox.setRange(1, 1)
        self.jump_page_spinbox.setFixedWidth(60)
        self.jump_page_spinbox.setToolTip("Enter page number to jump")
        bottom_layout.addWidget(QLabel("Jump to Page:"))
        bottom_layout.addWidget(self.jump_page_spinbox)

        self.btn_jump_page = QPushButton("Go")
        self.btn_jump_page.setObjectName("btn_jump_page")
        self.btn_jump_page.clicked.connect(self.jump_to_page)
        self.btn_jump_page.setEnabled(False)
        bottom_layout.addWidget(self.btn_jump_page)

        # Spacer
        spacer = QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum)
        bottom_layout.addItem(spacer)

        # Export Button
        btn_export_pdf = QPushButton("Export to PDF")
        btn_export_pdf.setIcon(QIcon.fromTheme("document-export"))
        btn_export_pdf.setFixedHeight(40)
        btn_export_pdf.clicked.connect(self.export_to_pdf)
        bottom_layout.addWidget(btn_export_pdf)

        # Refresh Button
        btn_refresh = QPushButton("Refresh")
        btn_refresh.setIcon(QIcon.fromTheme("view-refresh"))
        btn_refresh.setFixedHeight(40)
        btn_refresh.clicked.connect(self.load_inventory)
        bottom_layout.addWidget(btn_refresh)

        # Stock Summary Label
        self.stock_summary_label = QLabel("Total Products: 0 | Total Stock (Units): 0 | Total Stock (Packs): 0")
        self.stock_summary_label.setObjectName("stock_summary_label")
        bottom_layout.addWidget(self.stock_summary_label)

        layout.addLayout(bottom_layout)
        self.populate_warehouse_filter()  # Add this line in the __init__ method

    def setup_completer(self):
        try:
            products = self.session.query(Product).all()
            product_list = [p.name for p in products]
            completer = QCompleter(product_list)
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            self.search_bar.setCompleter(completer)
        except Exception as e:
            logger.exception(f"Error setting up completer: {e}")
    def populate_warehouse_filter(self):
        """Populate the warehouse filter ComboBox with warehouse names."""
        try:
            warehouses = self.session.query(Warehouse).all()  # Fetch warehouses from the DB
            self.filter_warehouse_combo.clear()
            self.filter_warehouse_combo.addItem("")  # For no filter
            for warehouse in warehouses:
                self.filter_warehouse_combo.addItem(warehouse.name)  # Populate the combo box with warehouse names
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to populate warehouse filter: {e}")

    def populate_supplier_filter(self):
        """Populate the supplier filter ComboBox with supplier names."""
        try:
            suppliers = self.session.query(Supplier).order_by(Supplier.name).all()
            self.filter_supplier_combo.clear()
            self.filter_supplier_combo.addItem("")  # For no filter
            for supplier in suppliers:
                self.filter_supplier_combo.addItem(supplier.name)
            logger.debug("Supplier filter populated.")
        except Exception as e:
            logger.exception(f"Error populating supplier filter: {e}")
    def populate_warehouse_filter(self):
        """Populate the warehouse filter ComboBox with warehouse names."""
        try:
            warehouses = self.session.query(Warehouse).all()  # Fetch warehouses from the DB
            self.filter_warehouse_combo.clear()
            self.filter_warehouse_combo.addItem("")  # For no filter
            for warehouse in warehouses:
                self.filter_warehouse_combo.addItem(warehouse.name)  # Populate the combo box with warehouse names
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to populate warehouse filter: {e}")

    def display_filtered_products(self, products):
        """Display the filtered products in the table."""
        self.stock_table.setRowCount(0)
        self.total_stock_units = 0
        self.total_stock_packs = 0
        self.total_products = len(products)

        try:
            # Get selected warehouse filter for warehouse stock calculation
            warehouse_filter = self.filter_warehouse_combo.currentText().strip()
            stock_type_filter = self.filter_stock_type_combo.currentText()

            # Populate table with products
            for row_num, product in enumerate(products):
                self.stock_table.insertRow(row_num)
                self.stock_table.setItem(row_num, 0, QTableWidgetItem(product.name))
                self.stock_table.setItem(row_num, 1, QTableWidgetItem(product.code if product.code else "N/A"))

                suppliers = ", ".join([s.name for s in product.suppliers]) if product.suppliers else "N/A"
                supplier_item = QTableWidgetItem(suppliers)
                supplier_item.setFlags(supplier_item.flags() ^ Qt.ItemIsEditable)
                self.stock_table.setItem(row_num, 2, supplier_item)

                if stock_type_filter == "Shop":
                    self.stock_table.setItem(row_num, 3, QTableWidgetItem(str(product.stock_single)))
                    self.stock_table.setItem(row_num, 4, QTableWidgetItem(str(product.stock_pack)))
                    self.stock_table.setItem(row_num, 5, QTableWidgetItem("N/A"))
                elif stock_type_filter == "Warehouse" or stock_type_filter == "All":
                    warehouse_stock = sum(wp.stock for wp in product.warehouse_products if wp.warehouse.name.lower() == warehouse_filter.lower())
                    self.stock_table.setItem(row_num, 5, QTableWidgetItem(str(warehouse_stock)))

                # Actions widget (Add/Edit buttons)
                actions_widget = QWidget()
                actions_layout = QHBoxLayout()
                actions_layout.setContentsMargins(5, 5, 5, 5)

                add_button = QPushButton("Add")
                add_button.setIcon(QIcon.fromTheme("list-add"))
                add_button.setToolTip(f"Add stock to {product.name}")
                add_button.setStyleSheet("""
                    QPushButton {
                        background-color: #2C3E50;
                        color: white;
                        padding: 5px 10px;
                        border: none;
                        border-radius: 4px;
                        font-size: 10px;
                    }
                    QPushButton:hover {
                        background-color: #1A252F;
                    }
                """)
                add_button.clicked.connect(partial(self.open_add_stock_dialog, product.id))
                actions_layout.addWidget(add_button)

                edit_button = QPushButton("Edit")
                edit_button.setIcon(QIcon.fromTheme("document-edit"))
                edit_button.setToolTip(f"Edit stock of {product.name}")
                edit_button.setStyleSheet("""
                    QPushButton {
                        background-color: #2C3E50;
                        color: white;
                        padding: 5px 10px;
                        border: none;
                        border-radius: 4px;
                        font-size: 10px;
                    }
                    QPushButton:hover {
                        background-color: #1A252F;
                    }
                """)
                edit_button.clicked.connect(partial(self.open_edit_stock_dialog, product.id))
                actions_layout.addWidget(edit_button)

                actions_layout.addStretch()
                actions_widget.setLayout(actions_layout)
                self.stock_table.setCellWidget(row_num, 6, actions_widget)

            # Update stock summary
            self.total_stock_units = sum(p.stock_single for p in products)
            self.total_stock_packs = sum(p.stock_pack for p in products)
            self.stock_summary_label.setText(
                f"Total Products: {self.total_products} | Total Stock (Units): {self.total_stock_units} | Total Stock (Packs): {self.total_stock_packs}"
            )

            # Disable pagination controls during search mode
            self.btn_prev_page.setEnabled(False)
            self.btn_next_page.setEnabled(False)
            self.jump_page_spinbox.setEnabled(False)
            self.btn_jump_page.setEnabled(False)
            self.lbl_current_page.setText("Search Results")

            logger.info(f"Displayed {len(products)} filtered products in the table.")
        except Exception as e:
            logger.exception(f"Error displaying filtered products: {e}")
            QMessageBox.critical(self, "Error", f"Failed to display filtered products: {e}")
    

    def load_inventory(self):
        """Load the inventory into the table with current filters and pagination."""
        self.stock_table.setRowCount(0)
        self.total_stock_units = 0
        self.total_stock_packs = 0

        try:
            # Get selected warehouse filter
            supplier_filter = self.filter_supplier_combo.currentText().strip()
            warehouse_filter = self.filter_warehouse_combo.currentText().strip()
            stock_type_filter = self.filter_stock_type_combo.currentText()
            min_quantity = self.filter_quantity_spin.value()

            # Default query with filtering options
            query = self.session.query(Product)

            if self.search_mode:
                # In search mode, apply the search query filter
                query = query.filter(Product.name.ilike(f"%{self.search_query}%"))
                products = query.all()
                self.total_products = len(products)
                self.total_pages = 1
                self.current_page = 1

                # Disable pagination controls
                self.btn_prev_page.setEnabled(False)
                self.btn_next_page.setEnabled(False)
                self.jump_page_spinbox.setEnabled(False)
                self.btn_jump_page.setEnabled(False)
                self.lbl_current_page.setText("Search Results")
            else:
                # Apply filters (supplier, warehouse, stock type, min quantity)
                if min_quantity > 0:
                    if stock_type_filter == "Shop":
                        query = query.filter(or_(
                            Product.stock_pack <= min_quantity
                        ))
                    elif stock_type_filter == "Warehouse":
                        warehouse_product_alias = aliased(WarehouseProduct)
                        warehouse_alias = aliased(Warehouse)
                        query = query.join(warehouse_product_alias, Product.id == warehouse_product_alias.product_id) \
                                    .join(warehouse_alias, warehouse_alias.id == warehouse_product_alias.warehouse_id) \
                                    .filter(warehouse_alias.name.ilike(f"%{warehouse_filter}%")) \
                                    .filter(warehouse_product_alias.stock <= min_quantity)
                    elif stock_type_filter == "All":
                        warehouse_product_alias = aliased(WarehouseProduct)
                        warehouse_alias = aliased(Warehouse)
                        query = query.join(warehouse_product_alias, Product.id == warehouse_product_alias.product_id) \
                                    .join(warehouse_alias, warehouse_alias.id == warehouse_product_alias.warehouse_id) \
                                    .filter(warehouse_alias.name.ilike(f"%{warehouse_filter}%")) \
                                    .filter(or_(
                                        Product.stock_single <= min_quantity,
                                        Product.stock_pack <= min_quantity
                                    ) | (warehouse_product_alias.stock <= min_quantity))
                else:
                    if stock_type_filter == "Shop":
                        query = query.filter(or_(
                            Product.stock_pack < 0,
                            Product.stock_pack >= 0
                        ))
                    elif stock_type_filter == "Warehouse":
                        warehouse_product_alias = aliased(WarehouseProduct)
                        warehouse_alias = aliased(Warehouse)
                        query = query.join(warehouse_product_alias, Product.id == warehouse_product_alias.product_id) \
                                    .join(warehouse_alias, warehouse_alias.id == warehouse_product_alias.warehouse_id) \
                                    .filter(warehouse_alias.name.ilike(f"%{warehouse_filter}%"))
                    elif stock_type_filter == "All":
                        warehouse_product_alias = aliased(WarehouseProduct)
                        warehouse_alias = aliased(Warehouse)
                        query = query.join(warehouse_product_alias, Product.id == warehouse_product_alias.product_id) \
                                    .join(warehouse_alias, warehouse_alias.id == warehouse_product_alias.warehouse_id) \
                                    .filter(warehouse_alias.name.ilike(f"%{warehouse_filter}%"))

                if supplier_filter:
                    query = query.join(Product.suppliers).filter(Supplier.name.ilike(f"%{supplier_filter}%"))

                # Calculate total products after filters
                self.total_products = query.count()
                self.total_pages = max(1, (self.total_products + self.page_size - 1) // self.page_size)

                # Ensure current_page is within bounds
                if self.current_page > self.total_pages:
                    self.current_page = self.total_pages
                elif self.current_page < 1:
                    self.current_page = 1

                # Apply pagination
                products = query.offset((self.current_page - 1) * self.page_size).limit(self.page_size).all()

                # Update pagination controls
                self.btn_prev_page.setEnabled(self.current_page > 1)
                self.btn_next_page.setEnabled(self.current_page < self.total_pages)
                self.jump_page_spinbox.setEnabled(True)
                self.btn_jump_page.setEnabled(True)
                self.jump_page_spinbox.setRange(1, self.total_pages)
                self.jump_page_spinbox.setValue(self.current_page)
                self.lbl_current_page.setText(f"Page {self.current_page} of {self.total_pages}")

            # Populate table with products
            for row_num, product in enumerate(products):
                self.stock_table.insertRow(row_num)
                self.stock_table.setItem(row_num, 0, QTableWidgetItem(product.name))
                self.stock_table.setItem(row_num, 1, QTableWidgetItem(product.code if product.code else "N/A"))

                suppliers = ", ".join([s.name for s in product.suppliers]) if product.suppliers else "N/A"
                supplier_item = QTableWidgetItem(suppliers)
                supplier_item.setFlags(supplier_item.flags() ^ Qt.ItemIsEditable)
                self.stock_table.setItem(row_num, 2, supplier_item)

                if stock_type_filter == "Shop":
                    self.stock_table.setItem(row_num, 3, QTableWidgetItem(str(product.stock_single)))
                    self.stock_table.setItem(row_num, 4, QTableWidgetItem(str(product.stock_pack)))
                    self.stock_table.setItem(row_num, 5, QTableWidgetItem("N/A"))
                elif stock_type_filter == "Warehouse" or stock_type_filter == "All":
                    warehouse_stock = sum(wp.stock for wp in product.warehouse_products if wp.warehouse.name.lower() == warehouse_filter.lower())
                    self.stock_table.setItem(row_num, 5, QTableWidgetItem(str(warehouse_stock)))

                # Actions widget
                actions_widget = QWidget()
                actions_layout = QHBoxLayout()
                actions_layout.setContentsMargins(5, 5, 5, 5)

                add_button = QPushButton("Add")
                add_button.setIcon(QIcon.fromTheme("list-add"))
                add_button.setToolTip(f"Add stock to {product.name}")
                add_button.setStyleSheet("""
                    QPushButton {
                        background-color: #2C3E50;
                        color: white;
                        padding: 5px 10px;
                        border: none;
                        border-radius: 4px;
                        font-size: 10px;
                    }
                    QPushButton:hover {
                        background-color: #1A252F;
                    }
                """)
                add_button.clicked.connect(partial(self.open_add_stock_dialog, product.id))
                actions_layout.addWidget(add_button)

                edit_button = QPushButton("Edit")
                edit_button.setIcon(QIcon.fromTheme("document-edit"))
                edit_button.setToolTip(f"Edit stock of {product.name}")
                edit_button.setStyleSheet("""
                    QPushButton {
                        background-color: #2C3E50;
                        color: white;
                        padding: 5px 10px;
                        border: none;
                        border-radius: 4px;
                        font-size: 10px;
                    }
                    QPushButton:hover {
                        background-color: #1A252F;
                    }
                """)
                edit_button.clicked.connect(partial(self.open_edit_stock_dialog, product.id))
                actions_layout.addWidget(edit_button)

                actions_layout.addStretch()
                actions_widget.setLayout(actions_layout)
                self.stock_table.setCellWidget(row_num, 6, actions_widget)

            # Update stock summary
            self.total_stock_units = sum(p.stock_single for p in products)
            self.total_stock_packs = sum(p.stock_pack for p in products)
            self.stock_summary_label.setText(
                f"Total Products: {self.total_products} | Total Stock (Units): {self.total_stock_units} | Total Stock (Packs): {self.total_stock_packs}"
            )
            logger.info("Inventory loaded successfully with current filters and pagination.")
        except Exception as e:
            logger.exception(f"Error loading inventory: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load inventory: {e}")

    def search_product(self):
        """Search for all products with the query text in their name and display them in the table."""
        query = self.search_bar.text().strip()
        if query:
            try:
                # Search products by name (case-insensitive)
                products = self.session.query(Product).filter(Product.name.ilike(f"%{query}%")).all()
                if products:
                    self.search_mode = True
                    self.search_query = query
                    self.display_filtered_products(products)
                    logger.info(f"Found {len(products)} products matching query '{query}'.")
                else:
                    QMessageBox.warning(self, "Search Result", f"No products found for '{query}'.")
                    logger.info(f"No products found for query '{query}'.")
            except SQLAlchemyError as e:
                logger.exception(f"Database error during search: {e}")
                QMessageBox.critical(self, "Database Error", f"Error during search: {e}")
            except Exception as e:
                logger.exception(f"Error searching product: {e}")
                QMessageBox.critical(self, "Error", f"Error during search: {e}")
        else:
            # If search bar is empty, exit search mode and reload inventory
            if self.search_mode:
                self.search_mode = False
                self.search_query = ""
                self.load_inventory()
                logger.info("Exited search mode and reloaded inventory.")
            else:
                QMessageBox.warning(self, "Input Error", "Please enter a product name to search.")


    def highlight_product(self, product_id):
        """Highlight the row of the specified product."""
        product_code = self.get_product_code_by_id(product_id)
        if product_code:
            for row in range(self.stock_table.rowCount()):
                item = self.stock_table.item(row, 1)  # Product Code column
                if item and item.text() == product_code:
                    self.stock_table.selectRow(row)
                    self.stock_table.scrollToItem(item, QTableWidget.PositionAtCenter)
                    break

    def get_product_code_by_id(self, product_id):
        """Retrieve the product code by product ID."""
        product = self.session.query(Product).filter_by(id=product_id).first()
        return product.code if product else ""

    def open_add_stock_dialog(self, product_id):
        """Open the AddStockDialog for the specified product."""
        try:
            product = self.session.query(Product).filter_by(id=product_id).first()
            if not product:
                QMessageBox.warning(self, "Not Found", "Selected product does not exist.")
                return

            # Get the selected warehouse
            selected_warehouse_name = self.filter_warehouse_combo.currentText().strip()
            warehouse = self.session.query(Warehouse).filter_by(name=selected_warehouse_name).first() if selected_warehouse_name else None

            dialog = AddStockDialog(self.session, self.main_window, product, warehouse=warehouse, parent=self)
            if dialog.exec_() == QDialog.Accepted:
                self.load_inventory()
                self.data_changed.emit()
        except SQLAlchemyError as e:
            logger.exception("Database error while opening Add Stock dialog.")
            QMessageBox.critical(self, "Database Error", f"Failed to open Add Stock dialog: {e}")
        except Exception as e:
            logger.exception("Failed to open Add Stock dialog.")
            QMessageBox.critical(self, "Error", f"Failed to open Add Stock dialog: {e}")

    def open_edit_stock_dialog(self, product_id):
        """Open the EditStockDialog for the specified product."""
        try:
            product = self.session.query(Product).filter_by(id=product_id).first()
            if not product:
                QMessageBox.warning(self, "Not Found", "Selected product does not exist.")
                return

            # Get the selected warehouse
            selected_warehouse_name = self.filter_warehouse_combo.currentText().strip()
            warehouse = self.session.query(Warehouse).filter_by(name=selected_warehouse_name).first() if selected_warehouse_name else None

            dialog = EditStockDialog(self.session, self.main_window, product, warehouse=warehouse, parent=self)
            if dialog.exec_() == QDialog.Accepted:
                self.load_inventory()
                self.data_changed.emit()
        except SQLAlchemyError as e:
            logger.exception("Database error while opening Edit Stock dialog.")
            QMessageBox.critical(self, "Database Error", f"Failed to open Edit Stock dialog: {e}")
        except Exception as e:
            logger.exception("Failed to open Edit Stock dialog.")
            QMessageBox.critical(self, "Error", f"Failed to open Edit Stock dialog: {e}")


    def edit_stock_via_double_click(self, row, column):
        """Open the EditStockDialog when a row is double-clicked."""
        if column in [0, 1, 2, 3, 4]:
            product_code = self.stock_table.item(row, 1).text()
            product = self.session.query(Product).filter_by(code=product_code).first()
            if product:
                self.open_edit_stock_dialog(product.id)

    def apply_filters(self):
        """Apply filters based on supplier and minimum quantity and reset to first page."""
        try:
            self.current_page = 1
            self.search_mode = False
            self.search_query = ""
            self.load_inventory()
            logger.info("Filters applied and inventory loaded successfully.")
        except Exception as e:
            logger.exception("Failed to apply filters.")
            QMessageBox.critical(self, "Error", f"Failed to apply filters: {e}")

    def clear_filters(self):
 
        self.filter_quantity_spin.setValue(0)
        self.search_mode = False
        self.search_query = ""
        self.current_page = 1
        self.load_inventory()
        logger.info("Filters cleared and inventory reloaded.")

    def prev_page(self):
        """Navigate to the previous page."""
        if self.current_page > 1:
            self.current_page -= 1
            self.load_inventory()

    def next_page(self):
        """Navigate to the next page."""
        if self.current_page < self.total_pages:
            self.current_page += 1
            self.load_inventory()

    def jump_to_page(self):
        """Jump to a specific page entered by the user."""
        try:
            page = self.jump_page_spinbox.value()
            if 1 <= page <= self.total_pages:
                self.current_page = page
                self.load_inventory()
            else:
                QMessageBox.warning(self, "Input Error", f"Enter a page number between 1 and {self.total_pages}.")
        except Exception as e:
            logger.exception("Failed to jump to the specified page.")
            QMessageBox.critical(self, "Error", f"Failed to jump to the specified page: {e}")
   
    def export_to_pdf(self):
        """Export the current (filtered) stock inventory to a PDF file."""
        

        try:
            # Prompt user to select the file location
            options = QFileDialog.Options()
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                "Save PDF",
                "",
                "PDF Files (*.pdf)",
                options=options
            )
            if not file_path:
                return  # User canceled

            # Ensure .pdf extension
            if not file_path.lower().endswith('.pdf'):
                file_path += '.pdf'

            # Prepare data for PDF
            headers = ["Product Name", "Product Code", "Supplier", "Stock (Single Units)", "Stock (Packs)", "Warehouse Stock"]
            data = [headers]

            # Fetch filtered products (ignoring pagination for export)
            try:
                # Get selected filters
                warehouse_filter = self.filter_warehouse_combo.currentText().strip()
                stock_type_filter = self.filter_stock_type_combo.currentText()
                min_quantity = self.filter_quantity_spin.value()

                if self.search_mode:
                    # In search mode, export just the searched product
                    query = self.session.query(Product).filter(Product.id == self.search_query)
                else:
                    # Create aliases for the warehouse_products and warehouses
                    warehouse_product_alias = aliased(WarehouseProduct)
                    warehouse_alias = aliased(Warehouse)

                    # Default query with filtering options
                    query = self.session.query(Product)

                    if min_quantity > 0:
                        # Apply the minimum quantity filter only if min_quantity > 0
                        if stock_type_filter == "Shop":
                            query = query.filter(or_(
                                Product.stock_pack <= min_quantity
                            ))
                        elif stock_type_filter == "Warehouse":
                            query = query.join(warehouse_product_alias, Product.id == warehouse_product_alias.product_id) \
                                        .join(warehouse_alias, warehouse_alias.id == warehouse_product_alias.warehouse_id) \
                                        .filter(warehouse_alias.name.ilike(f"%{warehouse_filter}%")) \
                                        .filter(warehouse_product_alias.stock <= min_quantity)
                        elif stock_type_filter == "All":
                            query = query.join(warehouse_product_alias, Product.id == warehouse_product_alias.product_id) \
                                        .join(warehouse_alias, warehouse_alias.id == warehouse_product_alias.warehouse_id) \
                                        .filter(warehouse_alias.name.ilike(f"%{warehouse_filter}%")) \
                                        .filter(or_(
                                            Product.stock_single <= min_quantity,
                                            Product.stock_pack <= min_quantity
                                        ) | (warehouse_product_alias.stock <= min_quantity))
                    else:
                        # If minimum quantity is 0, no stock filtering is applied
                        if stock_type_filter == "Shop":
                            query = query.filter(or_(
                                Product.stock_pack < 0,
                                Product.stock_pack >= 0
                            ))
                        elif stock_type_filter == "Warehouse":
                            query = query.join(warehouse_product_alias, Product.id == warehouse_product_alias.product_id) \
                                        .join(warehouse_alias, warehouse_alias.id == warehouse_product_alias.warehouse_id) \
                                        .filter(warehouse_alias.name.ilike(f"%{warehouse_filter}%"))
                        elif stock_type_filter == "All":
                            query = query.join(warehouse_product_alias, Product.id == warehouse_product_alias.product_id) \
                                        .join(warehouse_alias, warehouse_alias.id == warehouse_product_alias.warehouse_id) \
                                        .filter(warehouse_alias.name.ilike(f"%{warehouse_filter}%"))

                # Get the filtered products
                all_products = query.all()

            except SQLAlchemyError as e:
                logger.exception("Database error while fetching data for export.")
                QMessageBox.critical(self, "Database Error", f"Failed to fetch data for export: {e}")
                return
            except Exception as e:
                logger.exception("Unexpected error while fetching data for export.")
                QMessageBox.critical(self, "Error", f"Failed to fetch data for export: {e}")
                return

            # Build each row for the PDF table
            for product in all_products:
                if product.suppliers:
                    if isinstance(product.suppliers, list) or isinstance(product.suppliers, tuple):
                        supplier_names = ", ".join([s.name for s in product.suppliers]) if product.suppliers else "N/A"
                    else:
                        # If there's a single supplier object
                        supplier_names = product.suppliers.name if product.suppliers else "N/A"
                else:
                    supplier_names = "N/A"

                # Warehouse stock calculation
                warehouse_stock = sum(wp.stock for wp in product.warehouse_products if wp.warehouse.name.lower() == self.filter_warehouse_combo.currentText().lower())

                # Add data row for the product
                row_data = [
                    product.name,  # Product Name
                    product.code if product.code else "N/A",  # Product Code
                    supplier_names,  # Supplier Names
                    str(product.stock_single),  # Stock (Single Units)
                    str(product.stock_pack),  # Stock (Packs)
                    str(warehouse_stock),  # Warehouse Stock
                ]
                data.append(row_data)

            # Use SimpleDocTemplate for multi-page (responsive) table rendering
            doc = SimpleDocTemplate(
                file_path,
                pagesize=landscape(letter),
                rightMargin=30, leftMargin=30,
                topMargin=30, bottomMargin=30
            )
            elements = []

            # Title
            styles = getSampleStyleSheet()
            title_style = styles['Title']
            title_paragraph = Paragraph("Stock Inventory Report", title_style)
            elements.append(title_paragraph)
            elements.append(Spacer(1, 0.2 * inch))

            # Create the table
            table = Table(data, repeatRows=1)
            table_style = TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#2C3E50")),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ])

            # Alternate row colors
            for row_idx in range(1, len(data)):
                bg_color = colors.whitesmoke if row_idx % 2 == 0 else colors.lightgrey
                table_style.add('BACKGROUND', (0, row_idx), (-1, row_idx), bg_color)

            table.setStyle(table_style)
            elements.append(table)

            # Build the PDF (handles multi-page automatically)
            doc.build(elements)

            QMessageBox.information(self, "Success", f"Stock inventory exported successfully to {file_path}.")
            logger.info(f"Stock inventory exported successfully to {file_path}.")
        except Exception as e:
            logger.exception("Failed to export stock inventory to PDF.")
            QMessageBox.critical(self, "Error", f"Failed to export stock inventory to PDF: {e}")



    def setup_shortcuts(self):
        """Setup keyboard shortcuts for adding and editing stock."""
        # Alt+A for Add Stock
        shortcut_add = QShortcut(QKeySequence("Alt+A"), self)
        shortcut_add.activated.connect(self.add_stock_shortcut)

        # Alt+E for Edit Stock
        shortcut_edit = QShortcut(QKeySequence("Alt+E"), self)
        shortcut_edit.activated.connect(self.edit_stock_shortcut)

    def add_stock_shortcut(self):
        """Handle Alt+A shortcut to add stock to the selected product."""
        selected_product = self.get_selected_product()
        if selected_product:
            self.open_add_stock_dialog(selected_product.id)
        else:
            QMessageBox.warning(self, "No Selection", "Please select a product to add stock.")

    def edit_stock_shortcut(self):
        """Handle Alt+E shortcut to edit stock of the selected product."""
        selected_product = self.get_selected_product()
        if selected_product:
            self.open_edit_stock_dialog(selected_product.id)
        else:
            QMessageBox.warning(self, "No Selection", "Please select a product to edit stock.")

    def get_selected_product(self):
        """Retrieve the currently selected product in the table."""
        selected_items = self.stock_table.selectedItems()
        if not selected_items:
            return None
        selected_row = selected_items[0].row()
        product_code = self.stock_table.item(selected_row, 1).text()
        product = self.session.query(Product).filter_by(code=product_code).first()
        return product

    def closeEvent(self, event):
        """Handle the window close event by closing the session."""
        try:
            pass  # Add any necessary cleanup here
        except Exception as e:
            logger.exception(f"Error during cleanup on close: {e}")
        finally:
            self.session.close()
            event.accept()
            logger.info("RMS(OT) System closed.")



