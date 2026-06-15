# src/views/purchase_order_form.py
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import logging
import os
import sys
from functools import partial
from datetime import datetime

import pdfplumber
from sqlalchemy import func
from sqlalchemy.orm import Session 
from sqlalchemy.exc import IntegrityError, OperationalError

from models import ( 
    Bank, BankTransaction, CreditTransaction, Customer, PurchaseOrder, PurchaseOrderItem, RegisterSession, RegisterSessionStatus, Shelf, User, SessionLocal, Vendor, Product, 
    PurchaseOrderStatusEnum, UnitTypeEnum, AuditLog, VendorCreditTransaction, Warehouse, WarehouseProduct,
    Ingredient, IngredientCategory, Supplier
)

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QTableWidgetItem, QFormLayout, QMessageBox, QLabel, QComboBox,
    QDateEdit, QHeaderView, QGroupBox, QStyledItemDelegate,QTextEdit,
    QDialog, QDialogButtonBox, QDoubleSpinBox, QListWidget, QListWidgetItem, QLineEdit, QCompleter, QSpacerItem, QShortcut,QFileDialog, QSizePolicy
)
from PyQt5.QtCore import Qt, QDate, QSize, pyqtSignal, QEvent, QSignalBlocker
from PyQt5.QtGui import QFont, QIcon, QKeySequence, QDoubleValidator

from views.register_view import RegisterView
from views.inventory_view import AddEditProductDialog


# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.FileHandler('purchase_order_form.log')
handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


# -------------------
# Custom Navigation Classes
# -------------------

# -------------------
# Custom Classes for Arrow-Key Navigation
# -------------------

from PyQt5.QtWidgets import QTableWidget, QStyledItemDelegate, QDoubleSpinBox, QCompleter
from PyQt5.QtCore import QEvent
class CustomLineEditWithDropdown(QLineEdit):
    def __init__(self, options=None, simple_options=None, parent=None, mode="Name"):
        super().__init__(parent)
        self.setPlaceholderText("Type or select an option")
        
        self.options = options if options else []
        self.simple_options = simple_options if simple_options else []
        self.mode = mode  # Mode to control whether "Name" or "Formula" comes first
        self.selected_key = None  # exact label from `options` that was selected/matched

        completer = QCompleter(self.options, self)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        completer.setCompletionMode(QCompleter.PopupCompletion)
        list_view = completer.popup()
        list_view.setFont(QFont("Arial", 12))  # Set font size for the dropdown
        list_view.setStyleSheet("QListView { min-width: 600px; max-width: 800px; }")  # Adjust dropdown size
        completer.activated.connect(self._on_completer_activated)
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

    def _on_completer_activated(self, text):
        # Store the exact key that was selected and show it in the field
        self.selected_key = str(text)
        self.setText(self.selected_key)

    def keyPressEvent(self, event):
        # Forward arrows to the table for navigation (consistent UX in PO table)
        if event.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right):
            parent_table = self.parentWidget()
            while parent_table and not isinstance(parent_table, CustomCartTable):
                parent_table = parent_table.parentWidget()
            if isinstance(parent_table, CustomCartTable):
                parent_table.keyPressEvent(event)
                return
        super().keyPressEvent(event)

    def focusOutEvent(self, event):
        # Try to resolve typed text to an option (case-insensitive)
        txt = (self.text() or "").strip()
        if txt:
            for opt in self.options:
                if opt.strip().lower() == txt.lower():
                    self.selected_key = opt
                    self.setText(opt)
                    break
        super().focusOutEvent(event)


class CustomCartTable(QTableWidget):
    """
    Custom table that overrides keyPressEvent to allow arrow-key navigation
    among all editable columns while skipping specific fields like Quantity columns.
    """
    def __init__(self, rows, columns, parent=None):
        super().__init__(rows, columns, parent)
        self.editable_columns = list(range(columns))  # All columns are navigable/editable
        self.setAlternatingRowColors(True)
        self.setSelectionMode(QTableWidget.SingleSelection)
        self.setSelectionBehavior(QTableWidget.SelectRows)
        # Make the table expand to fill available space
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        # Increase row height and other aesthetics
        self.verticalHeader().setDefaultSectionSize(40)
        self.horizontalHeader().setStretchLastSection(True)
        self.horizontalHeader().setDefaultAlignment(Qt.AlignCenter)

    def keyPressEvent(self, event):
        current_row = self.currentRow()
        current_col = self.currentColumn()
        nav_cols = getattr(self, "nav_columns", None)
        if not nav_cols:
            nav_cols = list(range(self.columnCount()))

        if event.key() in (Qt.Key_Up, Qt.Key_Down):
            # Move up/down in the same column
            # If current column isn't in nav, snap to first nav col
            col = current_col if current_col in nav_cols else nav_cols[0]
            next_row = current_row - 1 if event.key() == Qt.Key_Up else current_row + 1
            if 0 <= next_row < self.rowCount():
                self.setCurrentCell(next_row, col)
                self.focus_widget(next_row, col)

        elif event.key() in (Qt.Key_Left, Qt.Key_Right):
            direction = -1 if event.key() == Qt.Key_Left else 1
            if current_col not in nav_cols:
                next_col = nav_cols[0]
            else:
                idx = nav_cols.index(current_col)
                idx = max(0, min(len(nav_cols) - 1, idx + direction))
                next_col = nav_cols[idx]
            self.setCurrentCell(current_row, next_col)
            self.focus_widget(current_row, next_col)
        elif event.key() == Qt.Key_Return:
            super().keyPressEvent(event)
        else:
            super().keyPressEvent(event)

    def focus_widget(self, row, column):
        """Focuses on the widget in (row, column), if any."""
        widget = self.cellWidget(row, column)
        if widget:
            widget.setFocus()
            from PyQt5.QtWidgets import QComboBox, QLineEdit
            if isinstance(widget, QComboBox):
                widget.lineEdit().setFocus()
                widget.lineEdit().selectAll()
            elif isinstance(widget, QLineEdit):
                widget.selectAll()
            elif isinstance(widget, QDoubleSpinBox):
                widget.lineEdit().selectAll()
            elif isinstance(widget, QDateEdit):
                widget.setFocus()

class CustomLineEditF(QLineEdit):
    """
    Custom QLineEdit that forwards arrow keys to the parent QTableWidget
    so that the table can handle left/right/up/down navigation.
    """
    enter_pressed = pyqtSignal()  # Custom signal to notify when Enter is pressed

   
    def keyPressEvent(self, event):
        # Treat Enter as "go to next field" in the purchase-order table
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.enter_pressed.emit()
            return
        if event.key() in (Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right):
            parent_table = self.parentWidget()
            self.enter_pressed.emit()
            while parent_table and not isinstance(parent_table, CustomCartTable):
                parent_table = parent_table.parentWidget()
            if isinstance(parent_table, CustomCartTable):
                parent_table.keyPressEvent(event)
        else:
            super().keyPressEvent(event)


class NumericDelegate(QStyledItemDelegate):
    """Delegate to restrict inputs to numerical values in the table."""

    def __init__(self, navigate_callback, max_value=1_000_000.00, parent=None):
        super().__init__(parent)
        self.navigate_callback = navigate_callback
        self.max_value = max_value

    def createEditor(self, parent, option, index):
        spin_box = QDoubleSpinBox(parent)
        spin_box.setDecimals(2)
        spin_box.setMinimum(0.00)
        spin_box.setMaximum(self.max_value)
        spin_box.installEventFilter(self)  # For navigation
        return spin_box

    def setEditorData(self, editor, index):
        value = index.model().data(index, Qt.EditRole)
        try:
            editor.setValue(float(value) if value else 0.00)
        except ValueError:
            editor.setValue(0.00)

    def setModelData(self, editor, model, index):
        value = editor.value()
        model.setData(index, f"{value:.2f}")

    def eventFilter(self, obj, event):
        if event.type() == QEvent.KeyPress:
            if event.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.commitData.emit(obj)
                self.closeEditor.emit(obj, QStyledItemDelegate.NoHint)
                if self.navigate_callback:
                    self.navigate_callback(obj)
                return True
        return super().eventFilter(obj, event)


def set_table_delegates(table_widget, navigate_callback):
    """
    Assign numeric delegates to specific columns to ensure only numeric input is allowed.
    Adjust column indices to match your layout.
    """
    # Purchase Price per Unit => Column 5
    purchase_price_delegate = NumericDelegate(navigate_callback, parent=table_widget)
    table_widget.setItemDelegateForColumn(5, purchase_price_delegate)


# -------------------
# Product ComboBox
# -------------------

class ProductComboBox(QComboBox):
    """ComboBox with autocomplete for products and ingredients (restaurant-specific)."""

    def __init__(self, products, ingredients, navigate_callback, parent=None):
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.NoInsert)
        self.navigate_callback = navigate_callback
        self.products = products
        self.ingredients = ingredients

        # Populate with both products and ingredients
        self.populate_items()

        # Completer
        all_items = [f"{p.name} ({p.code}) - Product" if p.code else f"{p.name} - Product" for p in products]
        all_items.extend([f"{i.name} ({i.code}) - Ingredient" if i.code else f"{i.name} - Ingredient" for i in ingredients])
        
        completer = QCompleter(all_items, self)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        self.setCompleter(completer)
        self.setCurrentIndex(-1)  # No pre-selection

        # Navigate on return
        self.lineEdit().returnPressed.connect(self.handle_return_pressed)

    def populate_items(self):
        """Populate the combo box with products and ingredients."""
        self.clear()
        
        # Add products
        for product in self.products:
            label = f"{product.name} ({product.code}) - Product" if product.code else f"{product.name} - Product"
            self.addItem(label, {"type": "product", "item": product})
        
        # Add ingredients
        for ingredient in self.ingredients:
            label = f"{ingredient.name} ({ingredient.code}) - Ingredient" if ingredient.code else f"{ingredient.name} - Ingredient"
            self.addItem(label, {"type": "ingredient", "item": ingredient})

    def get_selected_item(self):
        """Get the currently selected item (product or ingredient)."""
        current_data = self.currentData()
        if current_data:
            return current_data["item"], current_data["type"]
        return None, None

    def handle_return_pressed(self):
        if self.navigate_callback:
            self.navigate_callback()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Left, Qt.Key_Right):
            parent_table = self.parentWidget()
            while parent_table and not isinstance(parent_table, CustomCartTable):
                parent_table = parent_table.parentWidget()
            if isinstance(parent_table, CustomCartTable):
                parent_table.keyPressEvent(event)
        else:
            super().keyPressEvent(event)


# -------------------
# PDF Import Helper
# -------------------

def extract_purchase_order_data_from_pdf(pdf_path):
    """
    Extract product data from a PDF file (example logic).
    Adjust to your PDF format as needed.
    """
    extracted_data = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if not text:
                    continue
                for line in text.split("\n"):
                    parts = line.strip().split()
                    # Example parse: "ProductName 5 100.00"
                    if len(parts) >= 3:
                        try:
                            qty = int(parts[-2])
                            price = float(parts[-1])
                            name = " ".join(parts[:-2])
                            extracted_data.append({
                                "product_name": name,
                                "quantity": qty,
                                "purchase_price_per_unit": price
                            })
                        except ValueError:
                            continue
    except Exception as e:
        logger.exception(f"Error reading PDF: {e}")
        raise e
    return extracted_data


# -------------------
# CreatePurchaseOrderDialog
# -------------------

class CreatePurchaseOrderDialog(QWidget):
    """
    Dialog to create or edit a Purchase Order.
    """

    purchase_order_created = pyqtSignal()  # Emitted when the Purchase Order is successfully created/updated

    def __init__(self, session: Session, main_window, parent=None, edit_mode=False, purchase_order=None):
        super().__init__(parent)
        self.setWindowTitle("Create Purchase Order" if not edit_mode else "Edit Purchase Order")
        self.session = session
        self.main_window = main_window
        self.edit_mode = edit_mode
        self.purchase_order = purchase_order
        self.products = self.session.query(Product).order_by(Product.name).all()
        self.ingredients = self.session.query(Ingredient).order_by(Ingredient.name).all()
        self.suppliers = self.session.query(Supplier).order_by(Supplier.name).all()
        self.shelves = self.session.query(Shelf).order_by(Shelf.location_code).all()
        self.items = []  # For storing purchase order items if editing
        self.init_dialog()
    def initialize_product_data(self):
        # Purchase Orders in restaurant flow are ingredients-only
        self.products = []
        self.ingredients = self.session.query(Ingredient).order_by(Ingredient.name).all()
        self.suppliers = self.session.query(Supplier).all()
        
        self.product_dict = {}
        self.product_list = []
        self.simple_product_list = []
        
        # Add ingredients
        for ingredient in self.ingredients:
            # Keep labels consistent between dropdown/search + lookup
            display_text = f"{ingredient.name} ({ingredient.code})" if ingredient.code else f"{ingredient.name}"
            self.product_dict[display_text] = {"type": "ingredient", "item": ingredient}
            self.product_list.append(display_text)
            self.simple_product_list.append(ingredient.name)

    def init_dialog(self):
        """Build the UI layout, apply styling, and set up shortcuts."""
        self.setWindowState(Qt.WindowMaximized)

        # Define base resolution
        self.base_width = 1920
        self.shelf_dict = {shelf.location_code: shelf.id for shelf in self.shelves}
        self.shelf_options = list(self.shelf_dict.keys())

        # Get initial screen width (will be refined in showEvent)
        current_width = QApplication.primaryScreen().size().width()
        self.scaling_factor = current_width / self.base_width

        # Main Layout
        main_layout = QVBoxLayout()
        main_layout.setSpacing(int(20 * self.scaling_factor))
        main_layout.setContentsMargins(int(20 * self.scaling_factor), int(20 * self.scaling_factor),
                                    int(20 * self.scaling_factor), int(20 * self.scaling_factor))
        self.setLayout(main_layout)
        self.initialize_product_data()

        # Style sheet with scaled font size (keeping pixels, relying on DPI scaling)
        self.setStyleSheet(f"""
            QWidget {{
                font-family: 'Segoe UI', Arial, sans-serif;
                font-size: 14px;  /* Qt DPI scaling will adjust this */
                color: #333;
                background-color: #f9f9f9;
            }}
            QGroupBox {{
                font-weight: bold;
            }}
            QPushButton {{
                padding: {int(8 * self.scaling_factor)}px {int(12 * self.scaling_factor)}px;
                border: none;
                border-radius: {int(6 * self.scaling_factor)}px;
                background-color: #4A637B;
                color: white;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #2A3B4C;
            }}
            QTableWidget {{
                background-color: #fff;
                border: {int(1 * self.scaling_factor)}px solid #ccc;
                gridline-color: #eee;
            }}
            QHeaderView::section {{
                background-color: #343a40;
                color: white;
                font-weight: bold;
                padding: {int(8 * self.scaling_factor)}px;
                border: none;
            }}
            QLineEdit, QComboBox, QDoubleSpinBox, QDateEdit {{
                padding: {int(5 * self.scaling_factor)}px;
                border: {int(1 * self.scaling_factor)}px solid #ccc;
                border-radius: {int(4 * self.scaling_factor)}px;
            }}
        """)

        # ----------------------------------------
        # 1) Header Row: Vendor Details and Action Buttons
        # ----------------------------------------
        header_layout = QHBoxLayout()
        header_layout.setSpacing(int(15 * self.scaling_factor))

        # Vendor Group
        vendor_group = QGroupBox("Vendor Details")
        vendor_layout = QHBoxLayout()
        vendor_layout.setSpacing(int(10 * self.scaling_factor))

        vendor_label = QLabel("Vendor:")
        self.vendor_combo = QComboBox()
        self.vendor_combo.setEditable(True)
        self.vendor_combo.setFixedWidth(int(300 * self.scaling_factor))
        self.load_vendors()

        add_vendor_button = QPushButton("Add Vendor")
        add_vendor_button.clicked.connect(self.open_vendor_dialog)

        vendor_layout.addWidget(vendor_label)
        vendor_layout.addWidget(self.vendor_combo)
        vendor_layout.addWidget(add_vendor_button)
        vendor_group.setLayout(vendor_layout)
        translated_group = QGroupBox("Code")
        translated_layout = QHBoxLayout()
        translated_label = QLabel("Code:")
        self.translated_name_edit = QLineEdit()
        self.translated_name_edit.setFixedWidth(int(200 * self.scaling_factor))
        self.translated_name_edit.setPlaceholderText("Enter code (optional)")
        translated_layout.addWidget(translated_label)
        translated_layout.addWidget(self.translated_name_edit)
        translated_group.setLayout(translated_layout)
        header_layout.addWidget(vendor_group)
        header_layout.addWidget(translated_group)
        header_layout.addStretch()

        # Add Item / Remove Item Buttons
        btn_add_item = QPushButton("Add Item (Alt+N)")
        btn_add_item.clicked.connect(self.add_blank_row)

        btn_remove_item = QPushButton("Remove Selected (Alt+D)")
        btn_remove_item.clicked.connect(self.remove_selected_item)

        header_layout.addWidget(btn_add_item)
        header_layout.addWidget(btn_remove_item)
        header_layout.addStretch()

        main_layout.addLayout(header_layout)

        # ----------------------------------------
        # 2) Purchase Type and Warehouse Selection in One Line
        # ----------------------------------------
        purchase_warehouse_layout = QHBoxLayout()
        purchase_warehouse_layout.setSpacing(int(20 * self.scaling_factor))

        # Purchase Type Group
        purchase_type_group = QGroupBox("Purchase Type")
        purchase_type_layout = QHBoxLayout()
        purchase_type_layout.setSpacing(int(10 * self.scaling_factor))

        purchase_type_label = QLabel("Select Purchase Type:")
        self.stock_type_combo = QComboBox()
        self.stock_type_combo.addItems(["Shop", "Warehouse"])
        self.stock_type_combo.currentTextChanged.connect(self.on_stock_type_change)

        # Restaurant Supplies vs Inventory Purchase Type
        supplies_type_label = QLabel("Purchase Category:")
        self.supplies_type_combo = QComboBox()
        self.supplies_type_combo.addItems(["Inventory", "Restaurant Supplies"])
        self.supplies_type_combo.currentTextChanged.connect(self.on_supplies_type_change)

        purchase_type_layout.addWidget(purchase_type_label)
        purchase_type_layout.addWidget(self.stock_type_combo)
        purchase_type_layout.addWidget(supplies_type_label)
        purchase_type_layout.addWidget(self.supplies_type_combo)
        purchase_type_group.setLayout(purchase_type_layout)

        purchase_warehouse_layout.addWidget(purchase_type_group)

        # Warehouse Selection Group
        warehouse_group = QGroupBox("Select Warehouse")
        warehouse_layout = QHBoxLayout()
        warehouse_layout.setSpacing(int(10 * self.scaling_factor))

        warehouse_label = QLabel("Warehouse:")
        self.warehouse_combo = QComboBox()
        self.load_warehouses()
        self.warehouse_combo.setEnabled(False)


        warehouse_layout.addWidget(warehouse_label)
        warehouse_layout.addWidget(self.warehouse_combo)
        warehouse_group.setLayout(warehouse_layout)

        purchase_warehouse_layout.addWidget(warehouse_group)
        purchase_warehouse_layout.addStretch()

        main_layout.addLayout(purchase_warehouse_layout)

        # ----------------------------------------
        # 3) Cart/Table Section: Full height
        # ----------------------------------------
        self.items_table = CustomCartTable(0, 10)
        self.items_table.setHorizontalHeaderLabels([
            "Item Type", "Ingredient", "Quantity", "Expiry Date", "Unit", "Purchase Price/Unit",
            "Total (RS)", "Notes", "", ""
        ])
        header = self.items_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        self.items_table.setColumnWidth(0, int(300 * self.scaling_factor))

        # Ingredient column (first visible column) minimum width
        self._ingredient_col_min_width = int(250 * self.scaling_factor)
        header.setSectionResizeMode(1, QHeaderView.Interactive)
        self.items_table.setColumnWidth(1, self._ingredient_col_min_width)

        def _enforce_min_ingredient_col_width(logical_index, _old_size, new_size):
            if logical_index == 1 and new_size < self._ingredient_col_min_width:
                with QSignalBlocker(header):
                    header.resizeSection(1, self._ingredient_col_min_width)

        header.sectionResized.connect(_enforce_min_ingredient_col_width)
        self.items_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.items_table.setFocusPolicy(Qt.StrongFocus)
        set_table_delegates(self.items_table, self.navigate_next)
        self.items_table.installEventFilter(self)
        # Navigation order for ingredients-only PO:
        # Ingredient -> Quantity -> Expiry -> Purchase Price -> Notes
        self._nav_columns = [1, 2, 3, 5, 7]
        self.items_table.nav_columns = self._nav_columns

        main_layout.addWidget(self.items_table, stretch=1)

        # Ingredients-only mode: lock purchase type and hide irrelevant columns
        self.supplies_type_combo.setCurrentText("Restaurant Supplies")
        self.supplies_type_combo.setEnabled(False)
        self.stock_type_combo.setCurrentText("Shop")
        self.stock_type_combo.setEnabled(False)
        self.warehouse_combo.setEnabled(False)

        # Hide columns we don't use
        self.items_table.setColumnHidden(0, True)  # Item Type
        self.items_table.setColumnHidden(8, True)  # unused
        self.items_table.setColumnHidden(9, True)  # shelf hidden

        self.add_blank_row()

        # Total cost
        total_layout = QHBoxLayout()
        total_layout.addStretch()
        self.total_cost_label = QLabel("Total Cost: RS 0.00")
        self.total_cost_label.setFont(QFont("Arial", 16, QFont.Bold))  # Point size, DPI scales it
        total_layout.addWidget(self.total_cost_label)
        main_layout.addLayout(total_layout)

        # ----------------------------------------
        # 4) Footer: All on one line
        # ----------------------------------------
        footer_layout = QHBoxLayout()
        footer_layout.setSpacing(int(10 * self.scaling_factor))

        # Payment Method Group
        payment_group = QGroupBox("Payment")
        payment_form = QFormLayout()
        payment_form.setSpacing(int(8 * self.scaling_factor))

        self.payment_method_combo = QComboBox()
        self.payment_method_combo.addItems(["Select", "Cash", "Credit", "Bank"])
        self.payment_method_combo.currentTextChanged.connect(self.toggle_cash_paid)

        self.cash_paid_spin = QDoubleSpinBox()
        self.cash_paid_spin.setRange(0.00, 1_000_000.00)
        self.cash_paid_spin.setDecimals(2)
        self.bank_combo = QComboBox()
        self.populate_banks()
        self.bank_combo.setEnabled(False)

        payment_form.addRow(QLabel("Method:"), self.payment_method_combo)
        payment_form.addRow(QLabel("Cash Paid:"), self.cash_paid_spin)
        payment_form.addRow("Select Bank:", self.bank_combo)
        payment_group.setLayout(payment_form)

        footer_layout.addWidget(payment_group)

        # Delivery Group
        delivery_group = QGroupBox("Delivery")
        delivery_form = QFormLayout()
        delivery_form.setSpacing(int(8 * self.scaling_factor))

        self.delivery_date_edit = QDateEdit()
        self.delivery_date_edit.setCalendarPopup(True)
        self.delivery_date_edit.setDate(QDate.currentDate())

        delivery_form.addRow(QLabel("Expected:"), self.delivery_date_edit)
        delivery_group.setLayout(delivery_form)

        footer_layout.addWidget(delivery_group)

        # Buttons
        pdf_button = QPushButton("Import from PDF")
        pdf_button.clicked.connect(self.import_from_pdf)

        finalize_button = QPushButton("Finalize (Alt+S)")
        finalize_button.clicked.connect(self.create_purchase_order)

        add_button = QPushButton("Add Product")
        add_button.clicked.connect(self.add_product_order)

       # fullscreen_button = QPushButton("Toggle Full-Screen")
       # fullscreen_button.clicked.connect(self.toggle_fullscreen)

        finalize_pdf_button = QPushButton("Finalize and PDF (Alt+P)")
        finalize_pdf_button.clicked.connect(self.finalize_and_create_pdf)

        footer_layout.addWidget(pdf_button)
        footer_layout.addWidget(finalize_button)
      #  footer_layout.addWidget(fullscreen_button)
        footer_layout.addWidget(add_button)
        footer_layout.addWidget(finalize_pdf_button)
        footer_layout.addStretch()

        main_layout.addLayout(footer_layout)

        # Shortcuts (unchanged)
        sc_finalize = QShortcut(QKeySequence("Alt+S"), self)
        sc_finalize.activated.connect(self.create_purchase_order)

        sc_remove = QShortcut(QKeySequence("Alt+D"), self)
        sc_remove.activated.connect(self.remove_selected_item)

        sc_focus_prod = QShortcut(QKeySequence("Alt+A"), self)
        sc_focus_prod.activated.connect(self.focus_product_combobox)

        sc_focus_vendor = QShortcut(QKeySequence("Alt+V"), self)
        sc_focus_vendor.activated.connect(self.focus_vendor_combo)

        sc_add_row = QShortcut(QKeySequence("Alt+N"), self)
        sc_add_row.activated.connect(self.add_blank_row)

        sc_focus_payment = QShortcut(QKeySequence("Alt+C"), self)
        sc_focus_payment.activated.connect(self.focus_payment_method)

        self.toggle_cash_paid(self.payment_method_combo.currentText())
        if self.edit_mode and self.purchase_order:
            self.populate_fields()
    
    def populate_banks(self):
        """Populate the bank combo box with available banks."""
        banks = self.session.query(Bank).all()
        for bank in banks:
            self.bank_combo.addItem(f"{bank.name} (Balance: {bank.current_balance:.2f})", userData=bank)

    def load_warehouses(self):
        """Load warehouses into the warehouse combo box."""
        try:
            # Clear existing entries in the combo box
            self.warehouse_combo.clear()

            # Add a default entry or placeholder
            self.warehouse_combo.addItem("-- Select Warehouse --", None)

            # Query all warehouses from the database
            warehouses = self.session.query(Warehouse).order_by(Warehouse.name).all()

            # Populate the combo box with warehouse names and ids
            for warehouse in warehouses:
                self.warehouse_combo.addItem(warehouse.name, warehouse.id)

        except Exception as e:
            logger.exception("Failed to load warehouses.")
            QMessageBox.critical(self, "Error", f"Failed to load warehouses: {e}")
    def on_stock_type_change(self):
        """Enable warehouse combo when 'Warehouse' is selected."""
        if self.stock_type_combo.currentText() == "Warehouse":
            self.warehouse_combo.setEnabled(True)
        else:
            self.warehouse_combo.setEnabled(False)

    def on_supplies_type_change(self):
        """Handle changes between Inventory and Restaurant Supplies purchase types."""
        supplies_type = self.supplies_type_combo.currentText()
        
        if supplies_type == "Restaurant Supplies":
            # For restaurant supplies, disable warehouse selection and set to shop
            self.stock_type_combo.setCurrentText("Shop")
            self.stock_type_combo.setEnabled(False)
            self.warehouse_combo.setEnabled(False)
            
            # Update table headers for restaurant supplies
            self.update_table_for_supplies_type(supplies_type)
        else:
            # For inventory, enable warehouse selection
            self.stock_type_combo.setEnabled(True)
            self.on_stock_type_change()
            
            # Update table headers for inventory
            self.update_table_for_supplies_type(supplies_type)

    def update_table_for_supplies_type(self, supplies_type):
        """Update table headers and behavior based on purchase type."""
        # Purchase Orders are ingredients-only in this flow, so keep a single consistent layout.
        self.items_table.setHorizontalHeaderLabels([
            "Item Type", "Ingredient", "Quantity", "Expiry Date", "Unit", "Purchase Price/Unit",
            "Total (RS)", "Notes", "", ""
        ])
        self.items_table.setColumnHidden(0, True)
        self.items_table.setColumnHidden(8, True)
        self.items_table.setColumnHidden(9, True)

    # ----------------------------------------------------------------
    # Section: UI / Data
    # ----------------------------------------------------------------
    def open_vendor_dialog(self):
        """Open the VendorDialog to add a new vendor."""
        self.add_customer()
        self.load_vendors()  # Refresh the vendor list after adding
    def add_product_order(self):
        product_dialoge=AddEditProductDialog( self.session, self.main_window)
        if product_dialoge.exec() == QDialog.Accepted:
           self.refresh_products()
    def load_vendors(self):
        """Populate the Vendor ComboBox with autocomplete functionality."""
        self.vendor_combo.clear()  # Clear the existing combo box items
        
        try:
            # Query all vendors from the database
            customers = self.session.query(Customer).order_by(Customer.name).all()

            # Create a list of vendor names for autocomplete
            vendor_names = [customer.name for customer in customers]
            
            # Add "-- Select Vendor --" as the first item
            self.vendor_combo.addItem("", None)
            
            # Add vendor names to the combo box

            for name in vendor_names:
                self.vendor_combo.addItem(name)
            
            # Set up the QCompleter for the combo box to allow autocomplete
            completer = QCompleter(vendor_names, self.vendor_combo)
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            completer.popup().setFixedWidth(400)
            self.vendor_combo.setCompleter(completer)

        except Exception as e:
            logger.exception("Failed to load vendors.")
            QMessageBox.critical(self, "Error", f"Failed to load vendors: {e}")


    def toggle_cash_paid(self, text):
        """Show or hide the Cash Paid spinbox based on Payment Method."""
        if text.lower() == "credit":
            self.cash_paid_spin.show()
            
            self.bank_combo.setEnabled(False)  # Disable Bank selection
        elif text.lower() == "bank":
            self.cash_paid_spin.hide()
            self.bank_combo.setEnabled(True)  # Enable Bank selection
        else:  # Cash
            self.cash_paid_spin.show()
            self.cash_paid_spin.hide()
            self.bank_combo.setEnabled(False)

    def focus_product_combobox(self):
        """Focus on the product combo of the current row."""
        row = self.items_table.currentRow()
        if row < 0:
            row = 0
        widget = self.items_table.cellWidget(row, 0)
        if widget and isinstance(widget, ProductComboBox):
            widget.lineEdit().setFocus()
            widget.lineEdit().selectAll()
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

    def focus_vendor_combo(self):
        self.vendor_combo.setFocus()
    def finalize_and_create_pdf(self):
        """Create PDF and finalize the purchase order."""
        try:
            vendor_id = self.vendor_combo.currentData()
            if not vendor_id:
                QMessageBox.warning(self, "Input Error", "Please select a Vendor.")
                return
            # Step 1: Generate the PDF
            purchase_order_data = self.generate_pdf_data()
            pdf_file_path = self.generate_pdf(purchase_order_data)

            # If the user canceled the file dialog, pdf_file_path will be an empty string
            if not pdf_file_path:
                # User canceled, just finalize the order without creating PDF
                self.create_purchase_order()
                QMessageBox.information(self, "Success", "Purchase Order finalized without generating PDF.")
            else:
                # Step 2: Finalize the purchase order if PDF is created
                self.create_purchase_order()
                QMessageBox.information(self, "Success", f"Purchase Order finalized and PDF saved at:\n{pdf_file_path}")
            
        except Exception as e:
            logger.exception("Error in Finalizing and PDF creation.")
            QMessageBox.critical(self, "Error", str(e))


    def generate_pdf_data(self):
        """Extract relevant data for the PDF generation."""
        data = []
        for row in range(self.items_table.rowCount()):
            product_combo = self.items_table.cellWidget(row, 0)
            if product_combo:
                product = product_combo.currentData()
                if product:
                    qty_packs = self._float_from_cell(row, 1)
                    data.append({
                        "product_name": product.name,
                        "company_name":product.suppliers[0].name if product.suppliers else "UnKnown",
                        "quantity": qty_packs
                    })
        return data

  

    def generate_pdf(self, data):
        """Generate PDF with product name, company, and quantity, and prompt user to save."""
        # Default file name based on timestamp
        default_filename = f"purchase_order_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        
        # Get the default directory for saving (Documents folder)
        documents_folder = os.path.expanduser('~') + '/Documents'
        
        # Open Save File Dialog to choose save location and filename
        file_path, _ = QFileDialog.getSaveFileName(self, "Save Purchase Order PDF", documents_folder, "PDF Files (*.pdf)")

        if not file_path:
            QMessageBox.warning(self, "Save Canceled", "You must select a location to save the PDF.")
            return

        # Ensure the file ends with .pdf
        if not file_path.endswith(".pdf"):
            file_path += ".pdf"
        
        # Create the PDF
        # Use A4 size for purchase order PDFs
        c = canvas.Canvas(file_path, pagesize=letter)
        width, height = letter

        # Title
        c.setFont("Helvetica", 16)
        c.drawString(100, height - 50, "Purchase Order Details")

        # Column headers
        c.setFont("Helvetica", 12)
        c.drawString(100, height - 80, "Product Name")
        c.drawString(300, height - 80, "Company Name")
        c.drawString(500, height - 80, "Quantity")

        # Data
        y_position = height - 100
        for entry in data:
            c.drawString(100, y_position, entry["product_name"])
            c.drawString(300, y_position, entry["company_name"])
            c.drawString(500, y_position, str(entry["quantity"]))
            y_position -= 20

        # Save the PDF to the selected file path
        c.save()
        return file_path

    def focus_payment_method(self):
        self.payment_method_combo.setFocus()

    def eventFilter(self, source, event):
        """Key events for navigation inside the items table."""
        if event.type() == QEvent.KeyPress and self._is_widget_in_items_table(source):
            # Enter navigation (our custom next-field flow)
            if event.key() in (Qt.Key_Return, Qt.Key_Enter):
                self.navigate_next(source)
                return True

            # Arrow navigation (works even when focus is inside cell editors)
            if event.key() in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
                r, c = self._find_cell_for_widget(source)
                if r is not None and c is not None and r >= 0 and c >= 0:
                    self.items_table.setCurrentCell(r, c)
                self.items_table.keyPressEvent(event)
                return True
        return super().eventFilter(source, event)

    def _is_widget_in_items_table(self, widget):
        """Return True if widget is contained inside items_table (including cell widgets)."""
        try:
            w = widget
            while w is not None:
                if w == self.items_table:
                    return True
                w = w.parentWidget()
        except Exception:
            pass
        return False

    def _find_cell_for_widget(self, widget):
        """Locate (row, col) in items_table for a cell widget (or its parent chain)."""
        if widget is None:
            return self.items_table.currentRow(), self.items_table.currentColumn()

        w = widget
        visited = set()
        while w is not None and w not in visited:
            visited.add(w)
            for r in range(self.items_table.rowCount()):
                for c in range(self.items_table.columnCount()):
                    if self.items_table.cellWidget(r, c) is w:
                        return r, c
            w = w.parentWidget()

        return self.items_table.currentRow(), self.items_table.currentColumn()

    def _focus_cell(self, row, col):
        """Focus the widget at (row,col) if present."""
        self.items_table.setCurrentCell(row, col)
        w = self.items_table.cellWidget(row, col)
        if not w:
            return
        w.setFocus()
        if isinstance(w, QComboBox) and w.lineEdit():
            w.lineEdit().setFocus()
            w.lineEdit().selectAll()
        elif isinstance(w, QLineEdit):
            w.selectAll()
        elif isinstance(w, QDateEdit):
            w.setFocus()

    def toggle_fullscreen(self):
        """Toggle Fullscreen vs. Normal."""
        if self.windowState() == Qt.WindowFullScreen:
            self.setWindowState(Qt.WindowNoState)
        else:
            self.setWindowState(Qt.WindowFullScreen)
    def refresh_products(self):
        """Refresh the product list in the items table."""
        try:
            # Fetch the latest products from the database
            self.products = self.session.query(Product).order_by(Product.name).all()
           
            # Update each row's product combo box
            
            last_row = self.items_table.rowCount() - 1
            last_product_combo = self.items_table.cellWidget(last_row, 0)
            if last_product_combo and isinstance(last_product_combo, QComboBox):
                
                QMessageBox.information(self, "Success", "Product list refreshed successfully.")
        except Exception as e:
            logger.exception("Failed to refresh products.")
            QMessageBox.critical(self, "Error", f"Failed to refresh products: {e}")

    # ----------------------------------------------------------------
    # Section: Table / Row Handling
    # ----------------------------------------------------------------

    def add_blank_row(self):
        """Adds a blank row to the items_table."""
        row_idx = self.items_table.rowCount()
        self.items_table.insertRow(row_idx)

        # Item Type (hidden): Ingredient only
        item_type_combo = QComboBox()
        item_type_combo.addItems(["Ingredient"])
        item_type_combo.setEnabled(False)
        self.items_table.setCellWidget(row_idx, 0, item_type_combo)

        # Ingredient selection (searchable custom line edit dropdown)
        ingredient_edit = CustomLineEditWithDropdown(
            options=self.product_list,
            simple_options=self.simple_product_list,
            parent=self.items_table
        )
        ingredient_edit.setPlaceholderText("Search ingredient...")
        ingredient_edit.editingFinished.connect(lambda r=row_idx: self.on_product_selected(r))
        ingredient_edit.installEventFilter(self)
        self.items_table.setCellWidget(row_idx, 1, ingredient_edit)
   
        # Quantity
        qty_edit = CustomLineEditF()
        qty_edit.setText("0")
        qty_edit.setValidator(QDoubleValidator(0, 10000000, 2))
        qty_edit.textChanged.connect(lambda txt, r=row_idx: self.handle_widget_change(r))
        self.items_table.setCellWidget(row_idx, 2, qty_edit)
        qty_edit.installEventFilter(self)
        qty_edit.enter_pressed.connect(lambda w=qty_edit: self.navigate_next(w))
        
        expiry_date_edit = QDateEdit()
        expiry_date_edit.setCalendarPopup(True)  # Show a calendar popup when clicking the date input
        expiry_date_edit.setDate(QDate.currentDate())  # Set the current date as the default value
        expiry_date_edit.dateChanged.connect(lambda txt, r=row_idx: self.handle_widget_change(r))
        self.items_table.setCellWidget(row_idx, 3, expiry_date_edit)
        expiry_date_edit.installEventFilter(self)
            
        
        # Unit (read-only, auto-filled from ingredient)
        unit_edit = CustomLineEditF()
        unit_edit.setText("")
        unit_edit.setReadOnly(True)
        self.items_table.setCellWidget(row_idx, 4, unit_edit)
        unit_edit.installEventFilter(self)

        # Purchase Price
        purchase_edit = CustomLineEditF()
        purchase_edit.setText("0.00")
        purchase_edit.setValidator(QDoubleValidator(0, 10000000, 2))
        purchase_edit.textChanged.connect(lambda txt, r=row_idx: self.handle_widget_change(r))
        self.items_table.setCellWidget(row_idx, 5, purchase_edit)
        purchase_edit.installEventFilter(self)
        purchase_edit.enter_pressed.connect(lambda w=purchase_edit: self.navigate_next(w))

        # Total (read-only)
        total_edit = CustomLineEditF()
        total_edit.setText("0.00")
        total_edit.setReadOnly(True)
        
        # Notes field
        notes_edit = CustomLineEditF()
        notes_edit.setPlaceholderText("Enter notes (optional)")
        notes_edit.installEventFilter(self)
        notes_edit.enter_pressed.connect(lambda w=notes_edit: self.navigate_next(w))
        
        # Fixed positions for ingredient-only flow
        self.items_table.setCellWidget(row_idx, 6, total_edit)
        self.items_table.setCellWidget(row_idx, 7, notes_edit)

        self.items_table.setRowHeight(row_idx, 50)
        self.initialize_product_data()

    def remove_selected_item(self):
        rows = self.items_table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.warning(self, "No Selection", "Select a row to remove.")
            return
        for index in sorted(rows, reverse=True):
            row = index.row()
            self.items_table.removeRow(row)

        self.calculate_total_cost()
        self.initialize_product_data()

    def handle_widget_change(self, row):
        """Recalculate row total + overall total when any cell changes."""
        self.calculate_row_total(row)
        self.calculate_total_cost()

    def calculate_row_total(self, row):
        """Calculate total cost for a single row."""
        try:
            quantity = self._float_from_cell(row, 2)
            purchase_price = self._float_from_cell(row, 5)
            total = purchase_price * quantity
            total_cell = self.items_table.cellWidget(row, 6)  # Total column
            
            if not total_cell:
                return

            total = max(total, 0.00)
            total_cell.setText(f"{total:.2f}")
        except Exception as e:
            logger.exception(f"Error calculating row {row}: {e}")

    def calculate_total_cost(self):
        """Sum up all row totals to get the final cost."""
        grand_total = 0.0
        
        for row in range(self.items_table.rowCount()):
            total_cell = self.items_table.cellWidget(row, 6)  # Total column
                
            product_combo = self.items_table.cellWidget(row, 1)
            if total_cell and product_combo:
                # Use text() instead of currentText() for QLineEdit-based widget
                if isinstance(product_combo, CustomLineEditWithDropdown) and product_combo.text().strip() == "":
                    continue
                try:
                    grand_total += float(total_cell.text())
                except ValueError:
                    pass
        self.total_cost_label.setText(f"Total Cost: RS {grand_total:.2f}")



    def navigate_next(self, current_widget):
        """Logic to move focus to the next cell automatically."""
        try:
            row, col = self._find_cell_for_widget(current_widget)

            nav_cols = getattr(self, "_nav_columns", [1, 2, 3, 5, 7])
            if col not in nav_cols:
                next_row, next_col = row, nav_cols[0]
            else:
                idx = nav_cols.index(col)
                if idx < len(nav_cols) - 1:
                    next_row, next_col = row, nav_cols[idx + 1]
                else:
                    next_row, next_col = row + 1, nav_cols[0]
                    if next_row >= self.items_table.rowCount():
                        self.add_blank_row()

            self._focus_cell(next_row, next_col)
        except Exception as e:
            logger.exception("Failed to navigate to next cell.")
            QMessageBox.critical(self, "Error", f"Failed to navigate to next cell: {e}")

    def on_product_selected(self, row):
        product_widget = self.items_table.cellWidget(row, 1)  # ingredient selector
        if not product_widget:
            return
            
        product = None
        item_type = "ingredient"

        if isinstance(product_widget, CustomLineEditWithDropdown):
            key = (product_widget.selected_key or product_widget.text() or "").strip()
            if not key:
                return
            product_data = self.product_dict.get(key)
            if not product_data:
                key_l = key.lower()
                for k, v in self.product_dict.items():
                    if k.strip().lower() == key_l:
                        product_data = v
                        product_widget.selected_key = k
                        product_widget.setText(k)
                        break
            if not product_data:
                return
            item_type = product_data["type"]
            product = product_data["item"]
        elif isinstance(product_widget, QComboBox):
            current_data = product_widget.currentData()
            if not current_data:
                return
            item_type = current_data["type"]
            product = current_data["item"]
        else:
            return

        # Update Unit Size
        unit_w = self.items_table.cellWidget(row, 4)
        if unit_w:
            unit_w.setText(getattr(product, "unit", "") or "")

        # Expiry Date
        expiry_date_w = self.items_table.cellWidget(row, 3)
        if expiry_date_w:
            if hasattr(product, 'expiry_date') and product.expiry_date:
                expiry_date_w.setDate(product.expiry_date.date())
            else:
                expiry_date_w.clear()

        # Purchase Price
        purchase_w = self.items_table.cellWidget(row, 5)
        if purchase_w:
            if item_type == "product":
                purchase_w.setText(f"{product.purchase_price_pack:.2f}")
            else:  # ingredient
                purchase_w.setText(f"{product.purchase_price_per_unit:.2f}")

        self.calculate_row_total(row)
    def reset_row(self, row):
        """Resets a row to blank defaults if product is unselected."""
       
        

       
    
    # ----------------------------------------------------------------
    # Section: PDF Import
    # ----------------------------------------------------------------

    def import_from_pdf(self):
        """Handle PDF import to populate items."""
        file_path, _ = QFileDialog.getOpenFileName(self, "Select PDF", "", "PDF Files (*.pdf)")
        if not file_path:
            return
        try:
            data = extract_purchase_order_data_from_pdf(file_path)
            if not data:
                QMessageBox.warning(self, "No Data", "No valid product data found in PDF.")
                return
            self.populate_items_from_pdf_data(data)
            QMessageBox.information(self, "Success", "PDF data imported successfully.")
        except Exception as e:
            logger.exception(f"Error importing from PDF: {e}")
            QMessageBox.critical(self, "Error", f"Failed to import data from PDF: {e}")

    def populate_items_from_pdf_data(self, data_list):
        """Populate table rows from extracted PDF data."""
        for item_data in data_list:
            self.add_blank_row()
            row = self.items_table.rowCount() - 1
            product_widget = self.items_table.cellWidget(row, 1)
            product_name = (item_data.get("product_name") or "").strip()
            if isinstance(product_widget, CustomLineEditWithDropdown):
                # Best-effort match by startswith/contains
                match_key = None
                if product_name:
                    pn = product_name.lower()
                    for k in self.product_list:
                        if k.lower() == pn:
                            match_key = k
                            break
                    if not match_key:
                        for k in self.product_list:
                            if pn in k.lower():
                                match_key = k
                                break
                if not match_key:
                    QMessageBox.warning(
                        self,
                        "Ingredient Not Found",
                        f"'{product_name}' not found. Row {row+1} will be blank."
                    )
                    continue
                product_widget.selected_key = match_key
                product_widget.setText(match_key)
                self.on_product_selected(row)

            # Fill quantity
            qty_w = self.items_table.cellWidget(row, 2)
            if qty_w:
                qty_w.setText(str(item_data.get("quantity", 0)))

            

            # Fill purchase price
            purchase_w = self.items_table.cellWidget(row, 5)
            if purchase_w:
                purchase_w.setText(f"{item_data.get('purchase_price_per_unit', 0.0):.2f}")

            # Optionally fill sale price if you have that data
            # or just keep the existing logic from the product table

            # Recalc total
            self.calculate_row_total(row)

    # ----------------------------------------------------------------
    # Section: Populate Fields in Edit Mode
    # ----------------------------------------------------------------

    def populate_fields(self):
        """Populate dialog from existing PurchaseOrder (edit mode)."""
        try:
            # Set vendor
            if self.purchase_order.customer:
                idx = self.vendor_combo.findData(self.purchase_order.customer.id)
                if idx != -1:
                    self.vendor_combo.setCurrentIndex(idx)

            # Payment method
            pm = self.purchase_order.payment_method
            self.payment_method_combo.setCurrentText(pm)
            self.toggle_cash_paid(pm)
            if pm.lower() == "credit":
                self.cash_paid_spin.setValue(self.purchase_order.cash_paid)

            # Purchase type
            if hasattr(self.purchase_order, 'purchase_type'):
                if self.purchase_order.purchase_type == 'restaurant_supplies':
                    self.supplies_type_combo.setCurrentText("Restaurant Supplies")
                else:
                    self.supplies_type_combo.setCurrentText("Inventory")
                self.on_supplies_type_change()

            # Delivery date
            # Here we assume order_date is being used as the 'expected_delivery_date'
            d = self.purchase_order.order_date
            self.delivery_date_edit.setDate(QDate(d.year, d.month, d.day))

            # Items
            for item in self.purchase_order.items:
                self.items.append(item)
                self.add_existing_item_row(item)

            self.calculate_total_cost()
        except Exception as e:
            logger.exception("Failed to populate edit mode fields.")
            QMessageBox.critical(self, "Error", f"Failed to populate: {e}")
    def load_warehouses(self):
        """Load warehouses into the warehouse combo box."""
        try:
            # Clear existing entries in the combo box
            self.warehouse_combo.clear()

            # Add a default entry or placeholder
            self.warehouse_combo.addItem("-- Select Warehouse --", None)

            # Query all warehouses from the database
            warehouses = self.session.query(Warehouse).order_by(Warehouse.name).all()

            # Populate the combo box with warehouse names and ids
            for warehouse in warehouses:
                self.warehouse_combo.addItem(warehouse.name, warehouse.id)

        except Exception as e:
            logger.exception("Failed to load warehouses.")
            QMessageBox.critical(self, "Error", f"Failed to load warehouses: {e}")
    def add_existing_item_row(self, item):
        """Adds an existing PurchaseOrderItem to the table in edit mode."""
        row_idx = self.items_table.rowCount()
        self.items_table.insertRow(row_idx)

        # Product (using QComboBox)
        prod_combo = QComboBox()
        prod_combo.setEditable(True)
        prod_combo.setInsertPolicy(QComboBox.NoInsert)
        
        # Set the product name from the existing item
        if item.product:
            label = f"{item.product.name} ({item.product.code}) - Product" if hasattr(item.product, 'code') and item.product.code else f"{item.product.name} - Product"
            prod_combo.addItem(label, {"type": "product", "item": item.product})
        elif item.ingredient:
            label = f"{item.ingredient.name} - Ingredient"
            prod_combo.addItem(label, {"type": "ingredient", "item": item.ingredient})
        self.items_table.setCellWidget(row_idx, 1, prod_combo)

        # Quantity
        qp = CustomLineEditF()
        qp.setText(str(item.quantity))
        qp.setValidator(QDoubleValidator(0, 10000000, 2))
        qp.textChanged.connect(lambda t, r=row_idx: self.handle_widget_change(r))
        self.items_table.setCellWidget(row_idx, 2, qp)

        # Expiry Date
        expiry_date_edit = QDateEdit()
        expiry_date_edit.setCalendarPopup(True)
        if item.expiry_date:
            # Convert to QDate format if it's a datetime object
            if isinstance(item.expiry_date, datetime):
                expiry_date_edit.setDate(QDate(item.expiry_date.year, item.expiry_date.month, item.expiry_date.day))
            elif isinstance(item.expiry_date, str):
                # If it's a string, parse it to a date and set
                expiry_date_edit.setDate(QDate.fromString(item.expiry_date, "yyyy-MM-dd"))
            else:
                # If expiry_date is invalid or None, use current date
                expiry_date_edit.setDate(QDate.currentDate())
        else:
            expiry_date_edit.setDate(QDate.currentDate())
        expiry_date_edit.dateChanged.connect(lambda date, r=row_idx: self.handle_widget_change(r))
        self.items_table.setCellWidget(row_idx, 2, expiry_date_edit)

        # Unit Size
        psize = CustomLineEditF()
        psize.setText(str(item.unit_size))
        psize.setValidator(QDoubleValidator(1, 10000000, 0))
        psize.textChanged.connect(lambda t, r=row_idx: self.handle_widget_change(r))
        self.items_table.setCellWidget(row_idx, 3, psize)

        # Purchase Price
        pprice = CustomLineEditF()
        pprice.setText(f"{item.purchase_price_per_unit:.2f}")
        pprice.setValidator(QDoubleValidator(0, 10000000, 2))
        pprice.textChanged.connect(lambda t, r=row_idx: self.handle_widget_change(r))
        self.items_table.setCellWidget(row_idx, 4, pprice)

        # Sale Price
        sprice = CustomLineEditF()
        sprice.setText(f"{item.sale_price_per_unit:.2f}")
        sprice.setValidator(QDoubleValidator(0, 10000000, 2))
        sprice.textChanged.connect(lambda t, r=row_idx: self.handle_widget_change(r))
        self.items_table.setCellWidget(row_idx, 5, sprice)

        # Discount
        disc = CustomLineEditF()
        disc.setText(f"{item.discount:.2f}")
        disc.setValidator(QDoubleValidator(0, 100, 2))
        disc.textChanged.connect(lambda t, r=row_idx: self.handle_widget_change(r))
        self.items_table.setCellWidget(row_idx, 6, disc)

        # Total - position depends on purchase type
        tot = CustomLineEditF()
        tot.setText(f"{item.total_price:.2f}")
        tot.setReadOnly(True)
        
        # Check if this is restaurant supplies or inventory
        supplies_type = self.supplies_type_combo.currentText()
        if supplies_type == "Restaurant Supplies":
            # For restaurant supplies: Total at column 6
            self.items_table.setCellWidget(row_idx, 6, tot)
        else:
            # For inventory: Total at column 8
            self.items_table.setCellWidget(row_idx, 8, tot)
        if row_idx == self.items_table.rowCount() - 1:
            shelf_edit = CustomLineEditF()
            shelf_edit.setPlaceholderText("Enter shelf location code")
            completer = QCompleter(self.shelf_options, shelf_edit)
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            completer.setFilterMode(Qt.MatchContains)
            shelf_edit.setCompleter(completer)
            if item.shelf_id:
                shelf = self.session.query(Shelf).filter_by(id=item.shelf_id).first()
                if shelf:
                    shelf_edit.setText(shelf.location_code)
            self.items_table.setCellWidget(row_idx, 9, shelf_edit)
        else:
            self.items_table.setItem(row_idx, 9, QTableWidgetItem(""))

        self.items_table.setRowHeight(row_idx, 50)
   
   
    # ----------------------------------------------------------------
    # Section: Create / Finalize PurchaseOrder
    # ----------------------------------------------------------------

    def create_purchase_order(self):
        """
        Validate and either create a new PurchaseOrder or update an existing one.
        """
        try:
            vendor_ids = self.vendor_combo.currentText()
            customers = self.session.query(Customer).filter(Customer.name == vendor_ids).first()
            
            if not customers:
                QMessageBox.warning(self, "Input Error", "Please select a Vendor.")
                return
            vendor_id=customers.id
            payment_method = self.payment_method_combo.currentText()
            if payment_method.lower() == "select":
                QMessageBox.warning(self, "Input Error", "Please select a payment method.")
                return

            delivery_date = self.delivery_date_edit.date().toPyDate()
            warehouse_id = self.warehouse_combo.currentData() if self.stock_type_combo.currentText() == "Warehouse" else None
            # Collect items
            translated_name = self.translated_name_edit.text().strip()
            items_data = []
            for r in range(self.items_table.rowCount()):
                # Check item type first
                item_type_combo = self.items_table.cellWidget(r, 0)
                product_combo = self.items_table.cellWidget(r, 1)
                
                if not item_type_combo or not product_combo:
                    continue
                    
                item_type = item_type_combo.currentText()
                if isinstance(product_combo, QComboBox):
                    current_data = product_combo.currentData()
                    if current_data:
                        product_obj = current_data["item"]
                        product_type = current_data["type"]
                    else:
                        product_obj = None
                        product_type = None
                elif isinstance(product_combo, CustomLineEditWithDropdown):
                    product_name = product_combo.text().strip()
                    # Lookup product in product_dict
                    product_data = self.product_dict.get(product_name)
                    if product_data:
                        product_obj = product_data["item"]
                        product_type = product_data["type"]
                    else:
                        product_obj = None
                        product_type = None
                else:
                    product_obj = None
                    product_type = None

                if not product_obj:
                    continue  # Skip if no valid product is found
                
                quantity = self._float_from_cell(r, 2)
                if quantity == 0:
                    continue
                    
                expiry_date = self.items_table.cellWidget(r, 3)  # The column with the expiry date
                if expiry_date:
                    # Get the date from the QDateEdit widget
                    expiry_date = expiry_date.date().toPyDate()  # Converts QDate to a Python datetime.date object
                else:
                    expiry_date = None  # Return None if no date is selected
                    
                # Ingredients-only: unit is shown in column 4 (text), unit_size stays 1 in DB
                unit_size = 1
                purchase_price = self._float_from_cell(r, 5)

                # Ingredients-only: no sale price/discount/shelf in PO
                sale_price = 0.0
                discount_percentage = 0.0
                row_total = max(purchase_price * quantity, 0.0)
                shelf_id = None

                items_data.append({
                    "product_id": product_obj.id,
                    "product_type": product_type,
                    "quantity": quantity,
                    "unit_size": unit_size,
                    "purchase_price_per_unit": purchase_price,
                    "sale_price_per_unit": sale_price,
                    "discount_percentage": discount_percentage,
                    "row_total": row_total,
                    "expiry_date": expiry_date,
                    "translated_name": translated_name,
                    "shelf_id": shelf_id
                })

            if not items_data:
                QMessageBox.warning(self, "Input Error", "Please add at least one valid item.")
                return

            total_cost = sum(i["row_total"] for i in items_data)

            # Payment logic
            cash_paid = 0.0
            vias="cash"
            credit_amount = 0.0
            if payment_method.lower() == "credit":
                cash_paid = self.cash_paid_spin.value()
                if cash_paid > total_cost:
                    QMessageBox.warning(self, "Input Error", "Cash Paid exceeds Total Cost.")
                    return
                credit_amount = total_cost - cash_paid
            elif payment_method.lower() == "bank":
                bank = self.bank_combo.currentData()
                cash_paid =total_cost 
                amount =cash_paid
                if not bank or amount <= 0:
                    QMessageBox.warning(self, "Invalid Bank Payment", "Please select a valid bank and amount.")
                    return
                bank_balance = bank.current_balance
                bank.current_balance -= float(amount)
                vias="bank"
                open_register = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
                bank_transaction = BankTransaction(
                bank_id=bank.id,
                register_id=open_register.id,
                via="purchase",
                amount= -amount,
                description="Payment for purchase",
                current_balance=bank.current_balance + float(amount),
                remaining_balance=bank.current_balance
            )
                  # Deduct from bank balance
                self.session.add(bank_transaction)
                self.session.add(bank)
                cash_paid=float(amount)
                credit_amount = 0.0
            else:
                cash_paid = total_cost
            
            # Editing or new?
            if self.edit_mode and self.purchase_order:
                # If already received, no further edits
                if self.purchase_order.status == PurchaseOrderStatusEnum.received:
                    QMessageBox.warning(self, "Edit Error", "Cannot edit a received order.")
                    return

                # Subtract old credit usage from vendor
                old_vendor = self.purchase_order.customer
                old_credit = self.purchase_order.total_cost - self.purchase_order.cash_paid
                if old_vendor:
                    old_vendor.current_credit += old_credit
                    self.session.add(old_vendor)

                # Delete old items
                self.session.query(PurchaseOrderItem).filter_by(purchase_order_id=self.purchase_order.id).delete()

                # Update main fields
                self.purchase_order.customer_id = vendor_id
                self.purchase_order.payment_method = payment_method
                self.purchase_order.order_date = datetime.combine(delivery_date, datetime.min.time())
                self.purchase_order.expected_delivery_date = datetime.combine(delivery_date, datetime.min.time())
                self.purchase_order.cash_paid = cash_paid
                self.purchase_order.total_cost = total_cost 
                self.purchase_order.warehouse_id = warehouse_id  # Will recalc
                self.purchase_order.purchase_type = 'restaurant_supplies' if self.supplies_type_combo.currentText() == "Restaurant Supplies" else 'inventory'
                po_obj = self.purchase_order
            else:
                open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
                current_register_id=open_registers.id
                po_obj = PurchaseOrder(
                    customer_id=vendor_id,
                    payment_method=payment_method,
                    register_id=current_register_id,
                    via=vias,
                    order_date=datetime.combine(delivery_date, datetime.min.time()),
                    expected_delivery_date=datetime.combine(delivery_date, datetime.min.time()),
                    status=PurchaseOrderStatusEnum.pending,
                    total_cost=total_cost,
                    cash_paid=cash_paid,  # Store cash_paid
                    warehouse_id=warehouse_id,  # Store warehouse ID
                    purchase_type='restaurant_supplies' if self.supplies_type_combo.currentText() == "Restaurant Supplies" else 'inventory'
                )
                self.session.add(po_obj)
                self.session.flush()

            # Add new items
            for it in items_data:
                poi = PurchaseOrderItem(
                    purchase_order_id=po_obj.id,
                    product_id=it["product_id"] if it["product_type"] == "product" else None,
                    ingredient_id=it["product_id"] if it["product_type"] == "ingredient" else None,
                    quantity=it["quantity"],
                    unit_size=it["unit_size"],
                    expiry_date=it["expiry_date"],
                    purchase_price_per_unit=it["purchase_price_per_unit"],
                    sale_price_per_unit=it["sale_price_per_unit"],
                    discount=it["discount_percentage"],
                    total_price=it["row_total"],
                    translated_name=it["translated_name"],
                    shelf_id=it["shelf_id"]
                )
                self.session.add(poi)
                #po_obj.total_cost += it["row_total"]
            self.session.commit()
            vendor_obj = self.session.query(Customer).filter_by(id=vendor_id).first()
            if not vendor_obj:
                raise ValueError(f"Vendor ID={vendor_id} not found.")

            if payment_method.lower() == "credit":
                # Check credit limit
                if vendor_obj.current_credit + credit_amount > vendor_obj.credit_limit:
                    QMessageBox.warning(self, "Credit Limit Exceeded",
                        f"Credit amount {credit_amount:.2f} will exceed vendor's limit {vendor_obj.credit_limit:.2f}.")
                    
                   
                vendor_obj.current_credit -= credit_amount
                self.session.add(vendor_obj)
                open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
                current_register_id = open_registers.id
                # Transaction log
                vct = CreditTransaction(
                    customer_id=vendor_obj.id,
                    amount= - credit_amount,
                    register_id=current_register_id,
                    via="purchase",
                    description=f"Credit from Purchase Order {po_obj.id}",
                    current_credit=vendor_obj.current_credit + credit_amount,
                    remaining_credit=vendor_obj.current_credit,
                    transaction_date=datetime.now()
                )
                self.session.add(vct)

            # Final commit
            self.session.commit()

            # Audit log
            try:
                current_user_id = self.main_window.current_user.id
                action_text = f"{'Edit' if self.edit_mode else 'Create'} PO #{po_obj.id}"
                audit = AuditLog(user_id=current_user_id, action=action_text)
                self.session.add(audit)
                self.session.commit()
            except Exception:
                logger.exception("Failed to log audit action.")

            QMessageBox.information(
                self, "Success",
                f"Purchase Order #{po_obj.id} {'updated' if self.edit_mode else 'created'} successfully!"
            )
            self.purchase_order_created.emit()
            self.close()
        
        except Exception as e:
            logger.exception("Failed to create/update PurchaseOrder.")
            self.session.rollback()
            QMessageBox.critical(self, "Error", str(e))

    # ----------------------------------------------------------------
    # Helper
    # ----------------------------------------------------------------

    def _float_from_cell(self, row, col):
        """Safely extract float from a QLineEdit cellWidget."""
        widget = self.items_table.cellWidget(row, col)
        if widget and hasattr(widget, 'text'):
            try:
                return float(widget.text())
            except ValueError:
                return 0.0
        return 0.0

    def on_item_type_changed(self, row_idx, item_type):
        """Handle when item type changes between Product and Ingredient."""
        try:
            # Clear the product/ingredient selection when type changes
            prod_combo = self.items_table.cellWidget(row_idx, 1)
            if prod_combo and isinstance(prod_combo, QComboBox):
                prod_combo.clear()
                
            # Update the options based on selected type
            if item_type == "Product":
                # Show only products
                for product in self.products:
                    label = f"{product.name} ({product.code}) - Product" if product.code else f"{product.name} - Product"
                    prod_combo.addItem(label, {"type": "product", "item": product})
            else:
                # Show only ingredients
                for ingredient in self.ingredients:
                    label = f"{ingredient.name} - Ingredient"
                    prod_combo.addItem(label, {"type": "ingredient", "item": ingredient})
                     
        except Exception as e:
            logger.error(f"Error changing item type: {e}")

class PurchaseOrderForm(QWidget):
    """Main form to generate Purchase Orders (includes advanced filters)."""
    data_changed = pyqtSignal()

    def __init__(self, session: Session, register_view: RegisterView ,main_window):
        super().__init__()
        self.session = session
        self.main_window = main_window
        self.register_view=register_view
        self.main_window.data_changed.connect(self.load_purchase_history)
        self.status_filter = None
        # Additional filters for vendor, product, and date range
        self.vendor_filter_text = ""
        self.product_filter_text = ""
        self.date_from = None
        self.date_to = None
        self.init_ui()
        self.load_purchase_history()

    def init_ui(self):
        try:
            main_layout = QVBoxLayout()
            main_layout.setSpacing(20)
            main_layout.setContentsMargins(30, 30, 30, 30)
            self.setLayout(main_layout)

            self.setStyleSheet("""
                QWidget {
                    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                    font-size: 12px;
                    color: #333333;
                    background-color: #f0f2f5; 
                }
                QPushButton {
                    padding: 10px 16px;
                    border: none;
                    border-radius: 6px;
                    background-color: #4A637B; 
                    color: white;
                    font-weight: bold;
                    min-width: 120px;
                }
                QPushButton:hover {
                    background-color: #2A3B4C; 
                }
                QTableWidget {
                    background-color: #ffffff;
                    border: 1px solid #ccc;
                    gridline-color: #eee;
                    alternate-background-color: #f2f2f2;
                }
                QHeaderView::section {
                    background-color: #2A3B4C;  
                    color: white;
                    font-weight: bold;
                    padding: 8px;
                    border: none;
                }
                QTableWidget::item:selected {
                    background-color: #d0e7ff;
                    color: black;
                }
            """)

            # Top Layout - Create PO Button
            top_layout = QHBoxLayout()
            btn_create_po = QPushButton("Create Purchase Order")
            btn_create_po.setIcon(QIcon.fromTheme("folder-documents"))
            btn_create_po.setToolTip("Generate a new purchase order")
            btn_create_po.setFixedSize(250, 50)
            btn_create_po.clicked.connect(self.open_create_purchase_order_dialog)
            top_layout.addStretch()
            top_layout.addWidget(btn_create_po)
            top_layout.addStretch()
            main_layout.addLayout(top_layout)

            # Advanced Filter Layout
            filter_layout = QHBoxLayout()

            # Date Range
            date_label = QLabel("Date Range:")
            self.date_from_edit = QDateEdit()
            self.date_from_edit.setCalendarPopup(True)
            self.date_from_edit.setDate(QDate.currentDate().addMonths(-1))
            self.date_to_edit = QDateEdit()
            self.date_to_edit.setCalendarPopup(True)
            self.date_to_edit.setDate(QDate.currentDate())

            # Vendor Filter
            vendor_label = QLabel("Vendor/Supplier:")
            self.vendor_filter = QLineEdit()
            self.vendor_filter.setPlaceholderText("Search by vendor or supplier name...")

            # Product Filter
            product_label = QLabel("Product/Ingredient:")
            self.product_filter = QLineEdit()
            self.product_filter.setPlaceholderText("Search by product or ingredient name...")

            # Apply/Reset Filter
            btn_apply_filter = QPushButton("Apply Filter")
            btn_apply_filter.clicked.connect(self.apply_advanced_filters)
            btn_reset_filter = QPushButton("Reset Filter")
            btn_reset_filter.clicked.connect(self.reset_all_filters)

            filter_layout.addWidget(date_label)
            filter_layout.addWidget(self.date_from_edit)
            filter_layout.addWidget(self.date_to_edit)
            filter_layout.addSpacing(20)
            filter_layout.addWidget(vendor_label)
            filter_layout.addWidget(self.vendor_filter)
            filter_layout.addSpacing(20)
            filter_layout.addWidget(product_label)
            filter_layout.addWidget(self.product_filter)
            filter_layout.addSpacing(20)
            filter_layout.addWidget(btn_apply_filter)
            filter_layout.addWidget(btn_reset_filter)
            filter_layout.addStretch()

            main_layout.addLayout(filter_layout)

            # Quick Status Filter Layout
            quick_filter_layout = QHBoxLayout()
            btn_filter_received = QPushButton("Filter Received")
            btn_filter_received.setToolTip("Show only received purchase orders")
            btn_filter_received.clicked.connect(lambda: self.apply_status_filter(PurchaseOrderStatusEnum.received.value))

            btn_filter_pending = QPushButton("Filter Pending")
            btn_filter_pending.setToolTip("Show only pending purchase orders")
            btn_filter_pending.clicked.connect(lambda: self.apply_status_filter(PurchaseOrderStatusEnum.pending.value))

            btn_reset_status = QPushButton("Reset Status Filter")
            btn_reset_status.setToolTip("Clear status filter")
            btn_reset_status.clicked.connect(lambda: self.apply_status_filter(None))

            quick_filter_layout.addWidget(btn_filter_received)
            quick_filter_layout.addWidget(btn_filter_pending)
            quick_filter_layout.addWidget(btn_reset_status)
            quick_filter_layout.addStretch()

            main_layout.addLayout(quick_filter_layout)

            # Purchase History Table
            self.history_table = QTableWidget(0, 10)
            self.history_table.setHorizontalHeaderLabels([
                "Order ID", "Vendor", "Payment Method", "Purchase Type", "Order Date",
                "Total Cost (RS)", "Status", "Products", "Edit", "Mark as Received"
            ])
            self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            self.history_table.setSelectionBehavior(QTableWidget.SelectRows)
            self.history_table.setEditTriggers(QTableWidget.NoEditTriggers)
            main_layout.addWidget(self.history_table)
        except Exception as e:
            logger.exception("Failed to initialize Purchase Order Form UI.")
            QMessageBox.critical(self, "Error", f"Failed to initialize UI: {e}")

    def open_create_purchase_order_dialog(self):
        try:
            self.open_create_purchase_order_tab(edit_mode=False)
        except Exception as e:
            logger.exception("Failed to open Create Purchase Order dialog.")
            QMessageBox.critical(self, "Error", f"Failed to open Create Purchase Order dialog: {e}")

    def open_create_purchase_order_tab(self, edit_mode=False, purchase_order=None):
        """Opens the Create Purchase Order dialog in a new tab."""
        try:
            # Check if the tab already exists
            for i in range(self.main_window.tab_widget.count()):
                # 
                # NOTE: This is a small fix because the original code references main_window.tab_widget
                # which might not be in a standard QMainWindow. Please ensure your main_window has a tab_widget.
                widget = self.main_window.tab_widget.widget(i)
                if isinstance(widget, CreatePurchaseOrderDialog) and widget.edit_mode == edit_mode and widget.purchase_order == purchase_order:
                    self.main_window.tab_widget.setCurrentIndex(i)
                    return

            # Create a new tab
            tab = CreatePurchaseOrderDialog(self.session, self.main_window, edit_mode=edit_mode, purchase_order=purchase_order)
            self.main_window.tab_widget.addTab(tab, "Create Purchase Order" if not edit_mode else f"Edit Order #{purchase_order.id if purchase_order else ''}")
            self.main_window.tab_widget.setCurrentWidget(tab)
            tab.purchase_order_created.connect(lambda: self.close_tab(tab))
            
        except Exception as e:
            logger.exception("Failed to open Create Purchase Order in a tab.")
            QMessageBox.critical(self, "Error", f"Failed to open Create Purchase Order in a tab: {e}")

    def close_tab(self, tab):
        index = self.main_window.tab_widget.indexOf(tab)
        if index != -1:
            self.main_window.tab_widget.removeTab(index)

        # Refresh after closing tab
        self.load_purchase_history()

    def load_purchase_history(self):
        """Loads purchase history from the database with all filters."""
        try:
            query = self.session.query(PurchaseOrder).order_by(PurchaseOrder.order_date.desc())
            self.register_view.bank_transfer_purchase()
            self.register_view.bank_transfer_purchase_hardss()
            self.register_view.bank_transfer_purchase_hardss_credit()
            if self.status_filter:
                query = query.filter(func.lower(PurchaseOrder.status) == self.status_filter.lower())

            # Date Range Filter
            if self.date_from and self.date_to:
                query = query.filter(
                    PurchaseOrder.order_date.between(self.date_from, self.date_to)
                )

            # Vendor Name Filter
            if self.vendor_filter_text:
                query = query.join(Customer).filter(func.lower(Customer.name).like(f"%{self.vendor_filter_text.lower()}%"))

            # Product Name Filter
            if self.product_filter_text:
                # Join items -> product
                query = query.join(PurchaseOrder.items).join(PurchaseOrderItem.product).filter(
                    func.lower(Product.name).like(f"%{self.product_filter_text.lower()}%")
                ).group_by(PurchaseOrder.id)

            purchase_orders = query.all()
            self.history_table.setRowCount(0)

            for po in purchase_orders:
                row_position = self.history_table.rowCount()
                self.history_table.insertRow(row_position)
                self.history_table.setItem(row_position, 0, QTableWidgetItem(str(po.id)))
                self.history_table.setItem(row_position, 1, QTableWidgetItem(po.customer.name if po.customer else "N/A"))
                self.history_table.setItem(row_position, 2, QTableWidgetItem(po.payment_method))
                
                # Purchase Type
                purchase_type = getattr(po, 'purchase_type', 'inventory')
                purchase_type_display = "Restaurant Supplies" if purchase_type == 'restaurant_supplies' else "Inventory"
                self.history_table.setItem(row_position, 3, QTableWidgetItem(purchase_type_display))
                
                self.history_table.setItem(row_position, 4, QTableWidgetItem(po.order_date.strftime("%Y-%m-%d")))
                self.history_table.setItem(row_position, 5, QTableWidgetItem(f"{po.total_cost:.2f}"))
                self.history_table.setItem(row_position, 6, QTableWidgetItem(po.status.value))

                product_names = [f"{item.product.name} (Qty: {item.quantity})"
                                 for item in po.items if item.product]
                products_str = ", ".join(product_names) if product_names else "N/A"
                self.history_table.setItem(row_position, 7, QTableWidgetItem(products_str))

                edit_button = QPushButton("Edit")
                edit_button.setIcon(QIcon.fromTheme("document-edit"))
                edit_button.clicked.connect(partial(self.edit_purchase_order, po.id))
                self.history_table.setCellWidget(row_position, 8, edit_button)

                received_button = QPushButton("Mark as Received")
                received_button.setIcon(QIcon.fromTheme("mail-mark-read"))
                received_button.clicked.connect(partial(self.mark_as_received, po.id))
                if po.status == PurchaseOrderStatusEnum.received:
                    received_button.setEnabled(False)
                self.history_table.setCellWidget(row_position, 9, received_button)
        except OperationalError as oe:
            logger.exception("Database operational error while loading purchase history.")
            QMessageBox.critical(self, "Database Error", f"Database error: {oe}")
        except Exception as e:
            logger.exception("Failed to load purchase history.")
            QMessageBox.critical(self, "Error", f"Failed to load purchase history: {e}")

    def apply_status_filter(self, status):
        """Applies a status filter to the purchase history."""
        self.status_filter = status
        self.load_purchase_history()

    def reset_filters(self):
        """Resets the status filter only."""
        self.status_filter = None
        self.load_purchase_history()

    def reset_all_filters(self):
        """Resets all advanced filters (date, vendor, product) and status filter."""
        self.date_from_edit.setDate(QDate.currentDate().addMonths(-1))
        self.date_to_edit.setDate(QDate.currentDate())
        self.vendor_filter.clear()
        self.product_filter.clear()
        self.status_filter = None
        self.vendor_filter_text = ""
        self.product_filter_text = ""
        self.date_from = None
        self.date_to = None
        self.load_purchase_history()

    def apply_advanced_filters(self):
        """Reads the UI filter inputs and applies them."""
        self.date_from = self.date_from_edit.date().toPyDate()
        self.date_to = self.date_to_edit.date().toPyDate()
        self.vendor_filter_text = self.vendor_filter.text().strip()
        self.product_filter_text = self.product_filter.text().strip()
        self.load_purchase_history()

    def edit_purchase_order(self, order_id):
        try:
            purchase_order = self.session.query(PurchaseOrder).filter_by(id=order_id).first()
            if not purchase_order:
                QMessageBox.warning(self, "Not Found", f"No purchase order found with ID {order_id}.")
                return
            self.open_create_purchase_order_tab(edit_mode=True, purchase_order=purchase_order)
        except Exception as e:
            logger.exception(f"Failed to edit purchase order #{order_id}.")
            QMessageBox.critical(self, "Error", f"Failed to edit purchase order: {e}")

    def mark_as_received(self, order_id): 
        try:
            # Retrieve the purchase order by ID
            purchase_order = self.session.query(PurchaseOrder).filter_by(id=order_id).first()
            if not purchase_order:
                QMessageBox.warning(self, "Not Found", f"No purchase order found with ID {order_id}.")
                return

            if purchase_order.status == PurchaseOrderStatusEnum.received:
                QMessageBox.information(self, "Info", f"Purchase Order #{order_id} is already marked as received.")
                return
            if purchase_order.status == PurchaseOrderStatusEnum.returned:
                QMessageBox.information(self, "Info", f"Purchase Order #{order_id} is already marked as returned.")
                return

            # Mark the purchase order as received
            purchase_order.status = PurchaseOrderStatusEnum.received
            self.session.add(purchase_order)

            # If the purchase order is for a warehouse, update stock in the warehouse
            warehouse = purchase_order.warehouse  # Get the warehouse associated with this purchase order

            # Process each item in the purchase order
            for item in purchase_order.items:
                 try:
                     # Check if this is a product or ingredient
                     if item.product_id:
                         # Handle Product
                         product = self.session.query(Product).filter_by(id=item.product_id).first()
                         if product:
                             prodct_qty=0
                             product_price=0
                             productt_whole=0
                             
                             total_stock_in_warehouses = self.session.query(func.sum(WarehouseProduct.stock).label("total_stock")) \
                                                 .filter_by(product_id=product.id) \
                                                 .scalar()
                             if total_stock_in_warehouses:
                                 prodct_qty=total_stock_in_warehouses
                             productt_whole=product.stock_pack + (product.stock_single/product.pack_size)
                             product_wholes=productt_whole + prodct_qty
                             product_price=product_wholes*product.purchase_price_pack
                             item_qty=item.quantity
                             priceamounts=(item_qty*item.purchase_price_per_unit) 
                             discount= (priceamounts * item.discount) / 100.0
                             price_qty_item=priceamounts-discount
                             total_qty=product_wholes + item_qty
                             total_price=price_qty_item+ product_price
                             final_price=total_price/total_qty
                             
                             # Update stock (warehouse or shop)
                             if warehouse:
                                 # If purchase is for warehouse, update warehouse stock
                                 warehouse_product = self.session.query(WarehouseProduct).filter_by(warehouse_id=warehouse.id, product_id=product.id).first()
                                 if warehouse_product:
                                     warehouse_product.stock += item.quantity
                                     self.session.add(warehouse_product)
                                 else:
                                     warehouse_product = WarehouseProduct(
                                         warehouse_id=warehouse.id,
                                         product_id=product.id,
                                         stock=item.quantity,
                                         stock_single=0
                                     )
                                     self.session.add(warehouse_product)
                             else:
                                 # Update shop stock
                                 product.stock_pack += item.quantity
                             
                             # Update unit size, purchase price, and sale price
                             if product.pack_size != item.unit_size:
                                 product.pack_size = item.unit_size

                             if product.purchase_price_pack != final_price:
                                 product.purchase_price_pack = final_price
                             product.expiry_date=item.expiry_date

                             if product.sale_price_pack != item.sale_price_per_unit:
                                 product.sale_price_pack = item.sale_price_per_unit
                             if item.translated_name:
                                 product.translated_name=item.translated_name
                             if item.shelf_id:
                                 product.shelf_id=item.shelf_id
                             self.session.add(product)
                         else:
                             logger.warning(f"Product ID {item.product_id} not found.")
                     
                     elif item.ingredient_id:
                         # Handle Ingredient
                         ingredient = self.session.query(Ingredient).filter_by(id=item.ingredient_id).first()
                         if ingredient:
                             # Weighted-average purchase price update using existing stock
                             received_qty = float(item.quantity or 0.0)
                             current_stock_before = float(getattr(ingredient, "current_stock", 0.0) or 0.0)
                             old_price = float(getattr(ingredient, "purchase_price_per_unit", 0.0) or 0.0)

                             # Apply discount on the received line (if any)
                             discount_pct = float(getattr(item, "discount", 0.0) or 0.0)
                             line_price = float(getattr(item, "purchase_price_per_unit", 0.0) or 0.0)
                             effective_line_price = max(line_price * (1.0 - (discount_pct / 100.0)), 0.0)

                             if received_qty > 0:
                                 new_stock = current_stock_before + received_qty
                                 if new_stock > 0:
                                     new_avg_price = (
                                         (current_stock_before * old_price) +
                                         (received_qty * effective_line_price)
                                     ) / new_stock
                                     ingredient.purchase_price_per_unit = float(new_avg_price)

                             # Update ingredient stock
                             ingredient.current_stock = current_stock_before + received_qty

                             # Update expiry date if provided
                             if item.expiry_date:
                                 ingredient.expiry_date = item.expiry_date

                             # Update translated name if provided
                             if item.translated_name:
                                 ingredient.translated_name = item.translated_name

                             self.session.add(ingredient)
                             logger.info(f"Updated ingredient {ingredient.name} stock to {ingredient.current_stock}")
                         else:
                             logger.warning(f"Ingredient ID {item.ingredient_id} not found.")
                     
                     else:
                         logger.warning(f"Item has neither product_id nor ingredient_id: {item.id}")
                         
                 except Exception as e:
                     if item.product_id:
                         logger.exception(f"Failed to update product ID {item.product_id}.")
                         QMessageBox.warning(self, "Update Error", f"Failed to update Product ID {item.product_id}: {e}")
                     elif item.ingredient_id:
                         logger.exception(f"Failed to update ingredient ID {item.ingredient_id}.")
                         QMessageBox.warning(self, "Update Error", f"Failed to update Ingredient ID {item.ingredient_id}: {e}")
                     else:
                         logger.exception(f"Failed to update item {item.id}.")
                         QMessageBox.warning(self, "Update Error", f"Failed to update item {item.id}: {e}")

            try:
                # Log the action of marking the order as received
                current_user_id = self.main_window.current_user.id
                action_description = f"Marked Purchase Order ID {order_id} as Received"
                audit_log = AuditLog(
                    user_id=current_user_id,
                    action=action_description
                )
                self.session.add(audit_log)
            except Exception as e:
                logger.exception("Failed to log audit action.")
                QMessageBox.warning(self, "Audit Log Error", "Failed to log the action in audit logs.")

            self.session.commit()
            QMessageBox.information(self, "Success", f"Purchase Order #{order_id} marked as Received.")
            self.load_purchase_history()

        except Exception as e:
            self.session.rollback()
            logger.exception(f"Failed to mark purchase order #{order_id} as received.")
            QMessageBox.critical(self, "Error", f"Failed to mark purchase order as received: {e}")


