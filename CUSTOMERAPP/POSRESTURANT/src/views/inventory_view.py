from datetime import datetime
import logging 
import string
import random
import os
import math
from PyQt5.QtWidgets import QDateEdit, QLabel
from PyQt5.QtCore import QDate

import pandas as pd
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QStyle,
    QLineEdit, QTableWidget, QTableWidgetItem, QMessageBox, QComboBox,
    QSpinBox, QDoubleSpinBox, QHeaderView, QCompleter, QDialog,
    QDialogButtonBox, QFileDialog, QScrollArea, QFrame, QGroupBox, QGridLayout, QInputDialog
)
from PyQt5.QtCore import Qt, pyqtSignal, QObject, QEvent
from PyQt5.QtGui import QIcon, QColor, QDoubleValidator, QFont
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from models import Product, Supplier, SessionLocal, Formulation, Category, Shelf, BackupSetting, Base, Warehouse, WarehouseProduct, engine
from sqlalchemy import Date, create_engine
from sqlalchemy.orm import scoped_session

from views.supplier_view import AddEditSupplierDialog
from views.import_dialoges import  ImportProductTab 
# Configure logger
logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(
        filename='inventory_view.log',
        level=logging.DEBUG,  # Changed to DEBUG for more detailed logs
        format='%(asctime)s %(levelname)s:%(name)s:%(message)s'
    )

from PyQt5.QtWidgets import QItemDelegate, QComboBox
from functools import partial

class ComboBoxDelegate(QItemDelegate):
    def __init__(self, items, parent=None):
        super().__init__(parent)
        self.items = items

    def createEditor(self, parent, option, index):
        combo = QComboBox(parent)
        combo.setEditable(True)
        combo.addItem("N/A", None)
        for text, data in self.items:
            combo.addItem(text, data)
        return combo

    def setEditorData(self, editor, index):
        current_text = index.data(Qt.DisplayRole)
        idx = editor.findText(current_text)
        if idx >= 0:
            editor.setCurrentIndex(idx)

    def setModelData(self, editor, model, index):
        text = editor.currentText()
        data = editor.currentData()
        if data is None:
            model.setData(index, "N/A")
        else:
            model.setData(index, text)

class EditableTableWidget(QTableWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            # Custom behavior can be added here if needed
            super().keyPressEvent(event)
        else:
            super().keyPressEvent(event)


# Example ORM model imports (adapt to your actual models)
# from yourapp.models import Product, Formulation, Category, Supplier, Shelf

class AddEditProductDialog(QDialog):
    data_changed = pyqtSignal()

    def __init__(self, session, main_window, product=None):
        super().__init__()
        self.session = session
        self.main_window = main_window
        self.product = product
        self.single_price_edited = False  # Flag to track manual edits
        
       # self.setFixedSize(800, 600)
        self.setWindowTitle("Add Product" if product is None else "Edit Product")
        self.setWindowIcon(QIcon('src/views/pics/ur.ico'))  # اپنے آئیکون کا راستہ دیں

        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        form_grid = QGridLayout()
        form_grid.setSpacing(10)

        self.setStyleSheet("""
            QDialog {
                background-color: #ffffff;
                border-radius: 10px;
            }
            QLabel {
                font-size: 14px;
                font-weight: bold;
            }
            QLineEdit, QComboBox, QSpinBox {
                padding: 8px;
                border: 1px solid #ccc;
                border-radius: 4px;
                background-color: #ffffff;
                font-size: 14px;
                color: black;
            }
            QPushButton {
                padding: 10px 20px;
                border: none;
                border-radius: 5px;
                background-color: #2C3E50;
                color: white;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #2A3B4C;
            }
        """)

        # ----------------------------------------------------
        # Define your fields and add them to the layout
        # ----------------------------------------------------
        self.input_name = QLineEdit()
        self.input_name.setObjectName("input_name")

        self.input_code = QLineEdit()
        self.input_code.setObjectName("input_code")

        self.lbl_purchase_price_pack = QLabel("Purchase Price/Pack (RS):")
        self.input_purchase_price_pack = QLineEdit()
        self.input_purchase_price_pack.setValidator(QDoubleValidator(0.0, 1000000.0, 2))
        self.input_purchase_price_pack.setObjectName("input_purchase_price_pack")
        self.input_purchase_price_pack.textChanged.connect(self.on_pack_price_or_size_changed)

        self.lbl_sale_price_pack = QLabel("Sale Price/Pack (RS):")
        self.input_sale_price_pack = QLineEdit()
        self.input_sale_price_pack.setValidator(QDoubleValidator(0.0, 1000000.0, 2))
        self.input_sale_price_pack.setObjectName("input_sale_price_pack")
        self.input_sale_price_pack.textChanged.connect(self.on_pack_price_or_size_changed)

        self.lbl_pack_size = QLabel("Pack Size (Singles/Pack):")
        self.pack_size_spin = QSpinBox()
        self.pack_size_spin.setMinimum(1)
        self.pack_size_spin.setMaximum(10000)
        self.pack_size_spin.setValue(1)
        self.pack_size_spin.setObjectName("pack_size_spin")
        self.pack_size_spin.valueChanged.connect(self.on_pack_price_or_size_changed)

        self.lbl_purchase_price_single = QLabel("Purchase Price/Single (RS):")
        self.input_purchase_price_single = QLineEdit("0.00")
        self.input_purchase_price_single.setValidator(QDoubleValidator(0.0, 1000000.0, 2))
        self.input_purchase_price_single.setStyleSheet("background-color: #f0f0f0; padding: 5px;")
        self.input_purchase_price_single.setObjectName("input_purchase_price_single")
        self.input_purchase_price_single.textChanged.connect(self.on_single_price_changed)

        self.lbl_sale_price_single = QLabel("Sale Price/Single (RS):")
        self.input_sale_price_single = QLineEdit("0.00")
        self.input_sale_price_single.setValidator(QDoubleValidator(0.0, 1000000.0, 2))
        self.input_sale_price_single.setStyleSheet("background-color: #f0f0f0; padding: 5px;")
        self.input_sale_price_single.setObjectName("input_sale_price_single")
        self.input_sale_price_single.textChanged.connect(self.on_single_price_changed)

        self.lbl_wholesale_price_pack = QLabel("Wholesale Price/Pack (RS):")
        self.input_wholesale_price_pack = QLineEdit()
        self.input_wholesale_price_pack.setValidator(QDoubleValidator(0.0, 1000000.0, 2))
        self.input_wholesale_price_pack.setObjectName("input_wholesale_price_pack")
        self.input_wholesale_price_pack.textChanged.connect(self.on_pack_price_or_size_changed)

        self.lbl_wholesale_price_single = QLabel("Wholesale Price/Single (RS):")
        self.input_wholesale_price_single = QLineEdit("0.00")
        self.input_wholesale_price_single.setValidator(QDoubleValidator(0.0, 1000000.0, 2))
        self.input_wholesale_price_single.setStyleSheet("background-color: #f0f0f0; padding: 5px;")
        self.input_wholesale_price_single.setObjectName("input_wholesale_price_single")
        self.input_wholesale_price_single.textChanged.connect(self.on_single_price_changed)

        self.lbl_profit = QLabel("Profit (RS):")
        self.input_profit = QLabel("0.00")
        self.input_profit.setStyleSheet("background-color: #f0f0f0; padding: 5px;")
        self.input_profit.setObjectName("input_profit")

        self.lbl_stock_pack = QLabel("Stock (Packs):")
        self.input_stock_pack = QSpinBox()
        self.input_stock_pack.setMinimum(-1000000)
        self.input_stock_pack.setMaximum(1000000)
        self.input_stock_pack.setValue(0)
        self.input_stock_pack.setObjectName("input_stock_pack")

        self.lbl_stock_single = QLabel("Stock (Singles):")
        self.input_stock_single = QSpinBox()
        self.input_stock_single.setMinimum(-1000000)
        self.input_stock_single.setMaximum(1000000)
       


        self.input_stock_single.setValue(0)
        self.input_stock_single.setObjectName("input_stock_single")

        self.lbl_min_stock = QLabel("Min Stock Level:")
        self.input_min_stock = QSpinBox()
        self.input_min_stock.setMinimum(0)
        self.input_min_stock.setMaximum(99999999)
        self.input_min_stock.setValue(1)
        self.input_min_stock.setObjectName("input_min_stock")

        self.lbl_formulation = QLabel("Formulation:")
        self.formula_combo_layout = QHBoxLayout()
        
        self.formula_combo = QComboBox()
        self.formula_combo.setObjectName("formula_combo")
        self.formula_combo.setEditable(True)  # Make editable for search
        self.formula_combo.addItem("No Formulation", None)
        try:
            formulations = self.session.query(Formulation).all()
            formulation_names = [f.name for f in formulations]
            for f in formulations:
                self.formula_combo.addItem(f.name, f.id)
            formula_completer = QCompleter(formulation_names, self.formula_combo)
            formula_completer.setCaseSensitivity(Qt.CaseInsensitive)
            formula_completer.setFilterMode(Qt.MatchContains)
            self.formula_combo.setCompleter(formula_completer)
        except SQLAlchemyError:
            QMessageBox.critical(self, "Database Error", "Failed to load Formulation from the database.")
            logger.error("Failed to load Formulation from the database.")
        
        # "+" Button for Adding a New Formulation
        self.add_formulation_button = QPushButton("+")
        self.add_formulation_button.setFixedSize(25, 25)  # Adjust size as needed
        self.add_formulation_button.setStyleSheet("""
            QPushButton {
                font-size: 16px;
                font-weight: bold;
                background-color: #4CAF50;
                color: white;
                border-radius: 12px;
                padding: 5px;
            }
            QPushButton:hover {
                background-color: #45A049;
            }
        """)  # Consistent styling with other "+" buttons
        self.add_formulation_button.clicked.connect(self.add_formulation_directly)  # Connect to the method
        
        # Add ComboBox and Button to the Layout
        self.formula_combo_layout.addWidget(self.formula_combo)
        self.formula_combo_layout.addWidget(self.add_formulation_button)
        
        # Add to the grid layout
        #form_grid.addWidget(QLabel("Formulation:"), 1, 2)
        #form_grid.addLayout(self.formula_combo_layout, 1, 3)

        self.lbl_category = QLabel("Category:")
        self.category_combo_layout = QHBoxLayout()
        self.category_combo = QComboBox()
        self.category_combo.setObjectName("category_combo")
        self.category_combo.setEditable(True)  # Enable typing/search
        self.category_combo.addItem("No Category", None)

        try:
            categories = self.session.query(Category).all()
            category_names = [c.name for c in categories]
            for c in categories:
                self.category_combo.addItem(c.name, c.id)
            category_completer = QCompleter(category_names, self.category_combo)
            category_completer.setCaseSensitivity(Qt.CaseInsensitive)
            category_completer.setFilterMode(Qt.MatchContains)
            self.category_combo.setCompleter(category_completer)
        except SQLAlchemyError:
            QMessageBox.critical(self, "Database Error", "Failed to load categories.")
            logger.error("Failed to load categories.")

        # Add the + button to create a new category
        self.add_category_button = QPushButton("+")
        self.add_category_button.setFixedSize(25, 25)  # Optional: Adjust size
        self.add_category_button.setStyleSheet("""
            QPushButton {
                font-size: 16px;
                font-weight: bold;
                background-color: #4CAF50;
                color: white;
                border-radius: 12px;
                padding: 5px;
            }
            QPushButton:hover {
                background-color: #45A049;
            }
        """)  # Small button
        self.add_category_button.clicked.connect(self.add_category_directly)  # Connect to method

        # Add combo box and button to the layout
        self.category_combo_layout.addWidget(self.category_combo)
        self.category_combo_layout.addWidget(self.add_category_button)
        form_grid.addLayout(self.category_combo_layout, 2, 1) 
        
        

        self.lbl_supplier = QLabel("Company:")
        self.supplier_combo = QComboBox()
        self.supplier_combo.setObjectName("Company_combo")
        self.supplier_combo.setEditable(True)  # Enable typing/search
        self.supplier_combo.addItem("No Company", None)

        # Populate supplier combo with existing suppliers
        try:
            suppliers = self.session.query(Supplier).all()
            supplier_names = [s.name for s in suppliers]
            for s in suppliers:
                self.supplier_combo.addItem(s.name, s.id)
            supplier_completer = QCompleter(supplier_names, self.supplier_combo)
            supplier_completer.setCaseSensitivity(Qt.CaseInsensitive)
            supplier_completer.setFilterMode(Qt.MatchContains)
            self.supplier_combo.setCompleter(supplier_completer)
        except SQLAlchemyError:
            QMessageBox.critical(self, "Database Error", "Failed to load Companies.")
            logger.error("Failed to load  Companies.")

        # Add button to open Add Supplier dialog
        self.add_supplier_button = QPushButton("+")
        self.add_supplier_button.setFixedSize(25, 25)  # Optional: Adjust size
        self.add_supplier_button.setStyleSheet("""
            QPushButton {
                font-size: 16px;
                font-weight: bold;
                background-color: #4CAF50;
                color: white;
                border-radius: 12px;
                padding: 5px;
            }
            QPushButton:hover {
                background-color: #45A049;
            }
        """)
        self.add_supplier_button.clicked.connect(self.open_add_supplier_dialog)

        # Add Supplier Combo and Button to Form Layout
        supplier_layout = QHBoxLayout()
        supplier_layout.addWidget(self.supplier_combo)
        supplier_layout.addWidget(self.add_supplier_button)
        form_grid.addWidget(self.lbl_supplier, 2, 2)
        form_grid.addLayout(supplier_layout, 2, 3)

        self.lbl_expiry_date = QLabel("Expiry Date:")
        self.input_expiry_date = QDateEdit()
        self.input_expiry_date.setCalendarPopup(True)
        self.input_expiry_date.setDate(QDate.currentDate())
  # Set the default date to today's date
        self.input_expiry_date.setObjectName("input_expiry_date")

        self.lbl_shelf = QLabel("Shelf (Optional):")
        self.shelf_combo = QComboBox()
        self.shelf_combo.setObjectName("shelf_combo")
        self.shelf_combo.setEditable(True)
        self.shelf_combo.addItem("No Shelf Assigned", None)

        # Populate the combo box with shelves from the database
        try:
            shelves = self.session.query(Shelf).all()
            shelf_location_codes = [s.location_code for s in shelves]
            for shelf in shelves:
                self.shelf_combo.addItem(shelf.location_code, shelf.id)
            shelf_completer = QCompleter(shelf_location_codes, self.shelf_combo)
            shelf_completer.setCaseSensitivity(Qt.CaseInsensitive)
            shelf_completer.setFilterMode(Qt.MatchContains)
            self.shelf_combo.setCompleter(shelf_completer)
        except SQLAlchemyError as e:
            QMessageBox.critical(self, "Database Error", f"Failed to load shelves from the database: {str(e)}")
            logger.error(f"Failed to load shelves from the database: {str(e)}")

        # "+" Button for Adding a New Shelf
        self.add_shelf_button = QPushButton("+")
        self.add_shelf_button.setFixedSize(25, 25)
        self.add_shelf_button.setStyleSheet("""
            QPushButton {
                font-size: 16px;
                font-weight: bold;
                background-color: #4CAF50;
                color: white;
                border-radius: 12px;
                padding: 2px;
            }
            QPushButton:hover {
                background-color: #45A049;
            }
        """)
        self.add_shelf_button.clicked.connect(self.add_shelf_directly)

        # Shelf Layout (ComboBox + Button)
        shelf_layout = QHBoxLayout()
        shelf_layout.addWidget(self.shelf_combo)
        shelf_layout.addWidget(self.add_shelf_button)
        shelf_layout.setSpacing(1)
        shelf_layout.setContentsMargins(0, 0, 0, 0)

        # Add Widgets to the Grid Layout
        form_grid.addWidget(self.lbl_shelf, 8, 2)  # Shelf Label
        form_grid.addLayout(shelf_layout, 8, 3)






        self.lbl_barcode = QLabel("Barcode:")
        self.barcode_value_label = QLabel()
        self.barcode_value_label.setObjectName("barcode_value_label")

        self.btn_generate_barcode = QPushButton("Generate Barcode")
        self.btn_generate_barcode.setObjectName("btn_generate_barcode")
        self.btn_generate_barcode.clicked.connect(self.generate_barcode)

        self.lbl_unit_type = QLabel("Unit type:")
        self.unit_combo = QComboBox()
        self.unit_combo.setObjectName("unit_combo")
        self.unit_combo.addItems(["Pack", "Single"])
        self.unit_combo.setCurrentText("Single")
        self.unit_combo.currentIndexChanged.connect(self.toggle_unit_mode)
        self.input_translated_name = QLineEdit()
        self.input_translated_name.setObjectName("input_translated_name")
        

        # ----------------------------------------------------
        # Place widgets on form_grid
        # ----------------------------------------------------
        form_grid.addWidget(QLabel("Product Name:"), 0, 0)
        form_grid.addWidget(self.input_name, 0, 1, 1, 3)

        form_grid.addWidget(QLabel("Product Code:"), 1, 0)
        form_grid.addWidget(self.input_code, 1, 1)
        form_grid.addWidget(self.lbl_formulation, 1, 2)
        form_grid.addWidget(self.formula_combo, 1, 3)

        form_grid.addWidget(QLabel("Category:"), 2, 0)
        form_grid.addWidget(self.category_combo, 2, 1)
        form_grid.addWidget(QLabel("Company:"), 2, 2)
        form_grid.addWidget(self.supplier_combo, 2, 3)

        form_grid.addWidget(self.lbl_purchase_price_pack, 3, 0)
        form_grid.addWidget(self.input_purchase_price_pack, 3, 1)
        form_grid.addWidget(self.lbl_sale_price_pack, 3, 2)
        form_grid.addWidget(self.input_sale_price_pack, 3, 3)

        form_grid.addWidget(self.lbl_pack_size, 4, 0)
        form_grid.addWidget(self.pack_size_spin, 4, 1)
        form_grid.addWidget(self.lbl_purchase_price_single, 4, 2)
        form_grid.addWidget(self.input_purchase_price_single, 4, 3)

        form_grid.addWidget(self.lbl_sale_price_single, 5, 0)
        form_grid.addWidget(self.input_sale_price_single, 5, 1)
        form_grid.addWidget(self.lbl_wholesale_price_pack, 5, 2)
        form_grid.addWidget(self.input_wholesale_price_pack, 5, 3)

        form_grid.addWidget(self.lbl_wholesale_price_single, 6, 0)
        form_grid.addWidget(self.input_wholesale_price_single, 6, 1)
        form_grid.addWidget(self.lbl_profit, 6, 2)
        form_grid.addWidget(self.input_profit, 6, 3)

        form_grid.addWidget(self.lbl_stock_pack, 7, 0)
        form_grid.addWidget(self.input_stock_pack, 7, 1)
        form_grid.addWidget(self.lbl_stock_single, 7, 2)
        form_grid.addWidget(self.input_stock_single, 7, 3)

        form_grid.addWidget(self.lbl_min_stock, 8, 0)
        form_grid.addWidget(self.input_min_stock, 8, 1)
        form_grid.addWidget(self.lbl_shelf, 8, 2)
        form_grid.addWidget(self.shelf_combo, 8, 3)

        form_grid.addWidget(self.lbl_barcode, 9, 0)
        form_grid.addWidget(self.barcode_value_label, 9, 1, 1, 2)
        form_grid.addWidget(self.btn_generate_barcode, 9, 3)

        form_grid.addWidget(self.lbl_unit_type, 10, 0)
        form_grid.addWidget(self.unit_combo, 10, 1)
        
        form_grid.addWidget(self.lbl_expiry_date, 10, 2)  # Position label in column 2, row 10
        form_grid.addWidget(self.input_expiry_date, 10, 3)  # Position input in column 3, row 10

        form_grid.addWidget(QLabel("Code:"), 11, 0)  # New row for translated name
        form_grid.addWidget(self.input_translated_name, 11, 1, 1, 3)
        layout.addLayout(form_grid)
        

        # ----------------------------------------------------
        # Dialog buttons
        # ----------------------------------------------------
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.buttons.setObjectName("dialog_buttons")
        self.buttons.setStyleSheet("""
            QPushButton {
                background-color: #2C3E50;
                color: white;
                padding: 10px 20px;
                border: none;
                border-radius: 5px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #2A3B4C;
            }
        """)
        self.buttons.accepted.connect(self.validate_and_accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        self.setLayout(layout)

        # Connect stock normalization
        #self.input_stock_pack.valueChanged.connect(self.normalize_stock)

        # Initial unit mode
        self.toggle_unit_mode()

        # If editing product, load its data
        if self.product:
            self.load_product_data()

        # ----------------------------------------------------
        # Install event filters for the fields we want to control
        # ----------------------------------------------------
        self.input_name.setFocus()
        self.input_name.selectAll()
        for w in self.all_widgets_for_filter():
            w.installEventFilter(self)

    def all_widgets_for_filter(self):
        """
        Return the list of widgets on which we want to capture arrow keys / Enter / alt combos.
        """
        return [
            self.input_name,
            self.input_code,
            self.formula_combo,
            self.category_combo,
            self.supplier_combo,
            self.input_translated_name, 
            self.input_purchase_price_pack,
            self.input_sale_price_pack,
            self.input_wholesale_price_pack,
            self.pack_size_spin,
            self.input_purchase_price_single,
            self.input_sale_price_single,
            self.input_wholesale_price_single,
            self.input_stock_pack,
            self.input_stock_single,
            self.input_min_stock,
            self.shelf_combo,
        ]

    ####################################################################
    #              Event Filter to capture keys
    ####################################################################
    def add_shelf_directly(self):
        """Prompt user to add a new shelf."""
        shelf_location, ok = QInputDialog.getText(self, "Add Shelf", "Enter new shelf location code:")
        if ok and shelf_location.strip():  # Check if input is valid
            shelf_location = shelf_location.strip()
            try:
                # Check for duplicates
                existing = self.session.query(Shelf).filter(Shelf.location_code.ilike(shelf_location)).first()
                if existing:
                    QMessageBox.warning(self, "Duplicate Entry", "This shelf already exists.")
                    return

                # Add new shelf
                new_shelf = Shelf(location_code=shelf_location)
                self.session.add(new_shelf)
                self.session.commit()

                # Update combo box
                self.shelf_combo.addItem(new_shelf.location_code, new_shelf.id)
                self.shelf_combo.setCurrentText(new_shelf.location_code)

                QMessageBox.information(self, "Success", f"Shelf '{new_shelf.location_code}' added successfully.")
            except SQLAlchemyError as e:
                self.session.rollback()
                logger.error(f"Failed to add shelf: {e}")
                QMessageBox.critical(self, "Database Error", "Failed to add the shelf.")

    def open_add_supplier_dialog(self):
        """Opens the Add Supplier dialog and refreshes the supplier combo."""
        dialog = AddEditSupplierDialog(self.session, self)
        if dialog.exec_() == QDialog.Accepted:
            # Reload the supplier combo after adding a new supplier
            self.supplier_combo.clear()
            self.supplier_combo.addItem("No Company", None)
            try:
                suppliers = self.session.query(Supplier).all()
                for s in suppliers:
                    self.supplier_combo.addItem(s.name, s.id)
            except SQLAlchemyError:
                QMessageBox.critical(self, "Database Error", "Failed to load  Companies.")
                logger.error("Failed to reload  Companies.")

    # Inside AddEditProductDialog class

    def add_formulation_directly(self):
        """Prompt user to add a new formulation directly from the product dialog."""
        formulation_name, ok = QInputDialog.getText(self, "Add Formulation", "Enter new Formulation name:")
        if ok and formulation_name.strip():  # Ensure input is valid
            formulation_name = formulation_name.strip()
            try:
                # Check for duplicate formulations
                existing = self.session.query(Formulation).filter(Formulation.name.ilike(formulation_name)).first()
                if existing:
                    QMessageBox.warning(self, "Duplicate Entry", "This Formulation already exists.")
                    return

                # Create and add the new formulation
                new_formulation = Formulation(name=formulation_name)
                self.session.add(new_formulation)
                self.session.commit()

                # Update the formulation_combo with the new formulation
                self.formula_combo.addItem(new_formulation.name, new_formulation.id)
                self.formula_combo.setCurrentText(new_formulation.name)

                QMessageBox.information(self, "Success", f"Formulation '{new_formulation.name}' added successfully.")
                logger.info(f"Added new Formulation: {new_formulation.name}")
            except SQLAlchemyError as e:
                self.session.rollback()
                logger.error(f"Failed to add Formulation: {e}")
                QMessageBox.critical(self, "Database Error", "Failed to add the Formulation.")
            except Exception as e:
                self.session.rollback()
                logger.exception(f"Unexpected error while adding Formulation: {e}")
                QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
        elif ok:
            QMessageBox.warning(self, "Input Error", "Formulation name cannot be empty.")

    def add_category_directly(self):
        """Prompt user to add a new category."""
        category_name, ok = QInputDialog.getText(self, "Add Category", "Enter new category name:")
        if ok and category_name.strip():  # Check if input is valid
            category_name = category_name.strip()
            try:
                # Check for duplicates
                existing = self.session.query(Category).filter(Category.name.ilike(category_name)).first()
                if existing:
                    QMessageBox.warning(self, "Duplicate Entry", "This category already exists.")
                    return

                # Add new category
                new_category = Category(name=category_name)
                self.session.add(new_category)
                self.session.commit()

                # Update combo box
                self.category_combo.addItem(new_category.name, new_category.id)
                self.category_combo.setCurrentText(new_category.name)

                QMessageBox.information(self, "Success", f"Category '{new_category.name}' added successfully.")
            except SQLAlchemyError as e:
                self.session.rollback()
                logger.error(f"Failed to add category: {e}")
                QMessageBox.critical(self, "Database Error", "Failed to add the category.")

    def eventFilter(self, obj, event):
        """
        Capture:
          - Up/Down arrow keys => navigate among fields (skipping hidden)
          - Enter => go to next field (save if last)
          - Alt + P => switch to Pack
          - Alt + S => switch to Single
          - Alt + O => press Ok (validate_and_accept)
        """
        if event.type() == QEvent.KeyPress:
            key = event.key()
            modifiers = event.modifiers()

            # 1) Check for alt combos
            if (modifiers & Qt.AltModifier):
                # Alt + P => Switch to Pack
                if key == Qt.Key_P:
                    self.unit_combo.setCurrentText("Pack")
                    return True
                # Alt + S => Switch to Single
                elif key == Qt.Key_S:
                    self.unit_combo.setCurrentText("Single")
                    return True
                # Alt + O => Press Ok
                elif key == Qt.Key_O:
                    self.validate_and_accept()
                    return True

            # 2) Navigation logic (arrow keys, enter) if obj is in our fields list
            fields = self.get_navigation_fields()  # visible fields only
            if obj in fields:
                current_index = fields.index(obj)

                # Enter => next field or save if last
                if key in (Qt.Key_Return, Qt.Key_Enter):
                    if current_index == len(fields) - 1:
                        self.validate_and_accept()
                    else:
                        new_index = current_index + 1
                        self.focus_and_select(fields[new_index])
                    return True  # consume event

                # Up => previous
                if key == Qt.Key_Up:
                    new_index = max(0, current_index - 1)
                    self.focus_and_select(fields[new_index])
                    return True

                # Down => next
                if key == Qt.Key_Down:
                    new_index = min(len(fields) - 1, current_index + 1)
                    self.focus_and_select(fields[new_index])
                    return True

        return super().eventFilter(obj, event)

    ####################################################################
    #              Field Navigation Helpers
    ####################################################################

    def get_navigation_fields(self):
        """
        Return the list of fields in the order we want to navigate them,
        skipping pack purchase/sale if Single is chosen.
        """
        # Always present fields
        fields = [
            self.input_name,
            self.input_code,
            self.formula_combo,
            self.category_combo,
            self.supplier_combo,
            self.input_translated_name, 
        ]

        # If Pack mode is selected, include pack price fields
        if self.unit_combo.currentText() == "Pack":
            fields.extend([
                self.input_purchase_price_pack,
                self.input_sale_price_pack,
                self.input_wholesale_price_pack,
            ])

        # Then the rest
        fields.extend([
            self.pack_size_spin,
            self.input_purchase_price_single,
            self.input_sale_price_single,
            self.input_wholesale_price_single,
            self.input_stock_pack,
            self.input_stock_single,
            self.input_min_stock,
            self.shelf_combo,
        ])

        # Return only those that are currently visible (skip hidden)
        visible_fields = [f for f in fields if f.isVisible()]
        return visible_fields

    def focus_and_select(self, widget):
        """
        Give focus to a widget and, if it is a QLineEdit, an editable QComboBox,
        or a QSpinBox, select all its text.
        """
        widget.setFocus()
        if isinstance(widget, QLineEdit):
            widget.selectAll()
        elif isinstance(widget, QComboBox) and widget.isEditable():
            if widget.lineEdit() is not None:
                widget.lineEdit().selectAll()
        elif isinstance(widget, QSpinBox):
            if widget.lineEdit() is not None:
                widget.lineEdit().selectAll()

    ####################################################################
    #           Single/Pack Price Logic & Stock Normalization
    ####################################################################

    def on_single_price_changed(self):
        self.on_pack_price_or_size_changeds()
        self.single_price_edited = True

        
    def on_pack_price_or_size_changed(self):
        if not self.single_price_edited:
            self.calculate_single_prices()
    def on_pack_price_or_size_changeds(self):
        
        self.calculate_single_pricess()
    
    def toggle_unit_mode(self):
        """
        Switch between 'Pack' and 'Single' modes.
        If Single => pack size=1, hide pack price fields, show single price fields
        If Pack => show pack fields, recalc single if needed
        """
        current_mode = self.unit_combo.currentText()
        if current_mode == "Single":
            # Hide pack-related
            self.lbl_purchase_price_pack.hide()
            self.input_purchase_price_pack.hide()
            self.lbl_sale_price_pack.hide()
            self.input_sale_price_pack.hide()
            self.lbl_pack_size.hide()
            self.pack_size_spin.hide()
            self.lbl_wholesale_price_pack.hide()
            self.input_wholesale_price_pack.hide()

            # Show single
            self.lbl_purchase_price_single.show()
            self.input_purchase_price_single.show()
            self.lbl_sale_price_single.show()
            self.input_sale_price_single.show()
            self.lbl_wholesale_price_single.show()
            self.input_wholesale_price_single.show()
            self.lbl_stock_single.show()  # Show Stock (Singles)
            self.input_stock_single.show()
            self.lbl_expiry_date.show()
            self.input_expiry_date.show()

            # Force pack size = 1
            self.pack_size_spin.blockSignals(True)
            self.pack_size_spin.setValue(1)
            self.pack_size_spin.blockSignals(False)

            # Copy single => pack
            try:
                sp = float(self.input_purchase_price_single.text())
                ss = float(self.input_sale_price_single.text())
                sw = float(self.input_wholesale_price_single.text())
                self.input_purchase_price_pack.setText(f"{sp:.2f}")
                self.input_sale_price_pack.setText(f"{ss:.2f}")
                self.input_wholesale_price_pack.setText(f"{sw:.2f}")
                self.input_purchase_price_pack.setReadOnly(True)
                self.input_sale_price_pack.setReadOnly(True)
                self.input_wholesale_price_pack.setReadOnly(True)
            except ValueError:
                self.input_purchase_price_pack.setText("0.00")
                self.input_sale_price_pack.setText("0.00")
                self.input_wholesale_price_pack.setText("0.00")
                self.input_profit.setText("0.00")
        else:
            # Show pack
            self.lbl_purchase_price_pack.show()
            self.input_purchase_price_pack.show()
            self.lbl_sale_price_pack.show()
            self.input_sale_price_pack.show()
            self.lbl_pack_size.show()
            self.pack_size_spin.show()
            self.lbl_wholesale_price_pack.show()
            self.input_wholesale_price_pack.show()
            self.lbl_stock_pack.show()  # Show Stock (Packs)
            self.input_stock_pack.show()
            self.lbl_expiry_date.show()
            self.input_expiry_date.show()

            # Show single
            self.lbl_purchase_price_single.show()
            self.input_purchase_price_single.show()
            self.lbl_sale_price_single.show()
            self.input_sale_price_single.show()
            self.lbl_wholesale_price_single.show()
            self.input_wholesale_price_single.show()
            self.lbl_stock_single.show()  # Show Stock (Singles)
            self.input_stock_single.show()

            # Pack fields editable
            self.input_purchase_price_pack.setReadOnly(False)
            self.input_sale_price_pack.setReadOnly(False)
            self.input_wholesale_price_pack.setReadOnly(False)
       
            # If product loaded, check if user manually edited single
            if self.product:
                expected_single_purchase = (
                    self.product.purchase_price_pack / self.product.pack_size
                    if self.product.pack_size else 0.0
                )
                expected_single_sale = (
                    self.product.sale_price_pack / self.product.pack_size
                    if self.product.pack_size else 0.0
                )
                actual_sp = float(self.input_purchase_price_single.text())
                actual_ss = float(self.input_sale_price_single.text())
                if actual_ss>0.0:
                    self.single_price_edited = not (
                        math.isclose(expected_single_sale, actual_ss, rel_tol=1e-2)
                    )
                else:
                    self.single_price_edited=False
                if self.single_price_edited:
                    logger.debug("Single prices have been manually edited.")
            else:
                self.single_price_edited = False
            
            self.calculate_single_prices()
        self.lbl_formulation.hide()
        self.formula_combo.hide()
        
    def calculate_single_pricess(self):
        try:
            
            pack_size = self.pack_size_spin.value()
            if pack_size <= 0:
                raise ValueError("Pack size must be greater than zero.")

            if pack_size == 1:
                pack_purchase_text = self.input_purchase_price_single.text().strip()
                pack_sale_text = self.input_sale_price_single.text().strip()
                pack_size = self.pack_size_spin.value()
                

                pack_purchase_price = float(pack_purchase_text) if pack_purchase_text else 0.0
                pack_sale_price = float(pack_sale_text) if pack_sale_text else 0.0
                sp = pack_purchase_price 
                ss = pack_sale_price 
                profit = ss - sp
                self.input_profit.setText(f"RS {profit:.2f}" if profit else "0.00")
        except Exception as e:
            logger.exception(f"Error in calculate_single_prices: {e}")
    def calculate_single_prices(self):
        if self.unit_combo.currentText() == "Single":
            return
        
        if self.single_price_edited:
            logger.debug("Single prices have been manually edited; skip auto-calc.")
            return

        try:
            pack_purchase_text = self.input_purchase_price_pack.text().strip()
            pack_sale_text = self.input_sale_price_pack.text().strip()
            pack_wholesale_text = self.input_wholesale_price_pack.text().strip()
            pack_size = self.pack_size_spin.value()

            pack_purchase_price = float(pack_purchase_text) if pack_purchase_text else 0.0
            pack_sale_price = float(pack_sale_text) if pack_sale_text else 0.0
            pack_wholesale_price = float(pack_wholesale_text) if pack_wholesale_text else 0.0

            if pack_size <= 0:
                raise ValueError("Pack size must be greater than zero.")

            sp = pack_purchase_price / pack_size
            ss = pack_sale_price / pack_size
            sw = pack_wholesale_price / pack_size

            self.input_purchase_price_single.blockSignals(True)
            self.input_sale_price_single.blockSignals(True)
            self.input_wholesale_price_single.blockSignals(True)
            self.input_purchase_price_single.setText(f"{sp:.2f}")
            self.input_sale_price_single.setText(f"{ss:.2f}")
            self.input_wholesale_price_single.setText(f"{sw:.2f}")
            self.input_purchase_price_single.blockSignals(False)
            self.input_sale_price_single.blockSignals(False)
            self.input_wholesale_price_single.blockSignals(False)

            profit = ss - sp
            self.input_profit.setText(f"RS {profit:.2f}" if profit else "0.00")
            logger.debug(f"Single prices auto-calculated: Purchase={sp}, Sale={ss}, Wholesale={sw}")
        except ValueError as ve:
            QMessageBox.warning(self, "Calculation Error", str(ve))
            self.input_purchase_price_single.setText("0.00")
            self.input_sale_price_single.setText("0.00")
            self.input_wholesale_price_single.setText("0.00")
            self.input_profit.setText("0.00")
            logger.warning(f"Calculation Error: {ve}")
        except Exception as e:
            logger.exception(f"Error in calculate_single_prices: {e}")
            QMessageBox.critical(self, "Error", str(e))

    def normalize_stock(self):
        try:
            pack_size = self.pack_size_spin.value()
            if pack_size <= 0:
                raise ValueError("Pack size must be greater than zero.")

            stock_packs = self.input_stock_pack.value()
            stock_singles = self.input_stock_single.value()

            if stock_singles >= pack_size:
                extra_packs = stock_singles // pack_size
                remainder = stock_singles % pack_size
                self.input_stock_pack.setValue(stock_packs + extra_packs)
                self.input_stock_single.setValue(remainder)
        except ValueError as ve:
            QMessageBox.warning(self, "Stock Normalization Error", str(ve))
            logger.warning(f"Stock Normalization Error: {ve}")
        except Exception as e:
            logger.exception(f"Error in normalize_stock: {e}")
            QMessageBox.critical(self, "Error", str(e))

    ####################################################################
    #                           Barcode Logic
    ####################################################################

    def generate_barcode(self):
        try:
            code = self.input_code.text().strip()
            if not code:
                code = self.generate_random_barcode()
                self.input_code.setText(code)

            existing = self.session.query(Product).filter_by(code=code).first()
            if existing and (self.product is None or existing.id != self.product.id):
                QMessageBox.warning(self, "Duplicate Barcode", "This barcode already exists.")
                logger.warning(f"Duplicate Barcode Attempted: {code}")
                return

            self.barcode_value_label.setText(code)
            logger.debug(f"Barcode generated/updated: {code}")
        except SQLAlchemyError as e:
            logger.exception("DB error generating barcode.")
            QMessageBox.critical(self, "Database Error", "Failed to verify barcode uniqueness.")
        except Exception as e:
            logger.exception(f"Unexpected error in generate_barcode: {e}")
            QMessageBox.critical(self, "Error", str(e))

    def generate_random_barcode(self, length=12):
        try:
            characters = string.ascii_uppercase + string.digits
            code = ''.join(random.choices(characters, k=length))
            logger.debug(f"Random barcode generated: {code}")
            return code
        except Exception as e:
            logger.exception(f"Error generating random barcode: {e}")
            QMessageBox.critical(self, "Error", f"Failed to generate barcode: {e}")
            return ""

    ####################################################################
    #                       Load & Save Logic
    ####################################################################

    def load_product_data(self):
        try:
            self.input_name.setText(self.product.name)
            self.input_code.setText(self.product.code or "")
            self.input_purchase_price_pack.setText(f"{self.product.purchase_price_pack:.2f}")
            self.input_sale_price_pack.setText(f"{self.product.sale_price_pack:.2f}")
            self.input_wholesale_price_pack.setText(f"{self.product.wholesale_price_pack:.2f}")
            self.pack_size_spin.setValue(self.product.pack_size or 1)
            self.input_stock_pack.setValue(int(self.product.stock_pack))
            self.input_stock_single.setValue(int(self.product.stock_single))
            self.input_min_stock.setValue(int(self.product.min_stock_level))
            self.input_translated_name.setText(self.product.translated_name or "")
            if self.product.formulation_id:
                idx = self.formula_combo.findData(self.product.formulation_id)
                if idx >= 0:
                    self.formula_combo.setCurrentIndex(idx)

            if self.product.category_id:
                idx = self.category_combo.findData(self.product.category_id)
                if idx >= 0:
                    self.category_combo.setCurrentIndex(idx)

            if self.product.suppliers:
                supplier = self.product.suppliers[0]
                sup_idx = self.supplier_combo.findData(supplier.id)
                if sup_idx >= 0:
                    self.supplier_combo.setCurrentIndex(sup_idx)
            if self.product and self.product.expiry_date:
               self.input_expiry_date.setDate(self.product.expiry_date.date())  # Set the expiry date

            self.input_purchase_price_single.setText(f"{self.product.purchase_price_single:.2f}")
            self.input_sale_price_single.setText(f"{self.product.sale_price_single:.2f}")
            self.input_wholesale_price_single.setText(f"{self.product.wholesale_price_single:.2f}")
            self.input_profit.setText(f"RS {self.product.profit:.2f}" if self.product.profit else "0.00")
            if self.product.shelf_id:
                shelf_idx = self.shelf_combo.findData(self.product.shelf_id)
                if shelf_idx >= 0:
                    self.shelf_combo.setCurrentIndex(shelf_idx)
                else:
                    # If the shelf isn't in the combo box, fetch it and add it
                    shelf = self.session.query(Shelf).filter_by(id=self.product.shelf_id).first()
                    if shelf:
                        self.shelf_combo.addItem(shelf.location_code, shelf.id)
                        self.shelf_combo.setCurrentText(shelf.location_code)
                    else:
                        self.shelf_combo.setCurrentIndex(0)  # "No Shelf Assigned"
            else:
                self.shelf_combo.setCurrentIndex(0)
            if self.product.code:
                self.barcode_value_label.setText(self.product.code)

            if self.product.pack_size == 1:
                self.unit_combo.setCurrentText("Single")
            else:
                self.unit_combo.setCurrentText("Pack")

            self.toggle_unit_mode()

            if self.product.pack_size > 0:
                exp_ss = self.product.sale_price_pack / self.product.pack_size
                act_ss = self.product.sale_price_single
                if act_ss >0.0:
                    self.single_price_edited = not (
                        
                        math.isclose(exp_ss, act_ss, rel_tol=1e-2)
                    )
                else:
                    self.single_price_edited=False
                if self.single_price_edited:
                    logger.debug("Single prices have been manually edited.")
        except AttributeError as ae:
            logger.exception(f"Attribute error loading product data: {ae}")
            QMessageBox.critical(self, "Data Error", "Product data is incomplete or corrupted.")
        except SQLAlchemyError as e:
            logger.exception("Database error while loading product data.")
            QMessageBox.critical(self, "Database Error", "Failed to load product data.")
        except Exception as e:
            logger.exception(f"Unexpected error in load_product_data: {e}")
            QMessageBox.critical(self, "Error", str(e))
    def check_and_generate_barcode(self):
        """
        Check if the barcode field is empty. If so, generate a barcode.
        """
        barcode_field = self.input_code.text().strip()  # Retrieve the barcode field
        if not barcode_field:
            self.generate_barcode() 
    def validate_and_accept(self):
        self.check_and_generate_barcode()
        try:
            name = self.input_name.text().strip()
            code = self.input_code.text().strip()
            purchase_price_pack_text = self.input_purchase_price_pack.text().strip()
            sale_price_pack_text = self.input_sale_price_pack.text().strip()
            wholesale_price_pack_text = self.input_wholesale_price_pack.text().strip()
            pack_size = self.pack_size_spin.value()
            stock_pack = self.input_stock_pack.value()
            stock_single = self.input_stock_single.value()
            min_stock = self.input_min_stock.value()
            translated_name = self.input_translated_name.text().strip()

            if not name:
                raise ValueError("Product name is required.")
            if pack_size <= 0:
                raise ValueError("Pack size must be greater than zero.")

            purchase_price_pack = float(purchase_price_pack_text or "0.0")
            sale_price_pack = float(sale_price_pack_text or "0.0")
            wholesale_price_pack = float(wholesale_price_pack_text or "0.0")

            # فارمولیشن
            formulation_text = self.formula_combo.currentText().strip()
            formulation_id = self.formula_combo.currentData()
            if formulation_id is None and formulation_text != "No Formulation":
                formulation = self.session.query(Formulation).filter(
                    Formulation.name.ilike(f"%{formulation_text}%")
                ).first()
                formulation_id = formulation.id if formulation else None

            # کیٹیگری
            category_text = self.category_combo.currentText().strip()
            category_id = self.category_combo.currentData()
            if category_id is None and category_text != "No Category":
                category = self.session.query(Category).filter(
                    Category.name.ilike(f"%{category_text}%")
                ).first()
                category_id = category.id if category else None

            # سپلائر
            supplier_text = self.supplier_combo.currentText().strip()
            supplier_id = self.supplier_combo.currentData()
            if supplier_id is None and supplier_text != "No Company":
                supplier = self.session.query(Supplier).filter(
                    Supplier.name.ilike(f"%{supplier_text}%")
                ).first()
                supplier_id = supplier.id if supplier else None

            shelf_id = self.shelf_combo.currentData()

            # Unique product check
            existing_product = self.session.query(Product).filter_by(code=code).first()
            if existing_product and (self.product is None or existing_product.id != self.product.id):
                raise ValueError("Product code must be unique.")

            # Handle Pack/Single
            if self.unit_combo.currentText() == "Single":
                pack_size = 1
                sp_text = self.input_purchase_price_single.text().strip()
                ss_text = self.input_sale_price_single.text().strip()
                sw_text = self.input_wholesale_price_single.text().strip()

                if not sp_text or not ss_text:
                    raise ValueError("Purchase and Sale prices for Single unit are required.")

                single_purchase_price = float(sp_text)
                single_sale_price = float(ss_text)
                single_wholesale_price = float(sw_text or "0.0")
                purchase_price_pack = single_purchase_price
                sale_price_pack = single_sale_price
                wholesale_price_pack = single_wholesale_price
            else:
                if self.single_price_edited:
                    sp_text = self.input_purchase_price_single.text().strip()
                    ss_text = self.input_sale_price_single.text().strip()
                    sw_text = self.input_wholesale_price_single.text().strip()
                    single_purchase_price = float(sp_text or "0.0")
                    single_sale_price = float(ss_text or "0.0")
                    single_wholesale_price = float(sw_text or "0.0")
                else:
                    single_purchase_price = 0.0
                    single_sale_price = 0.0
                    single_wholesale_price = 0.0
                    if pack_size > 0:
                        single_purchase_price = purchase_price_pack / pack_size
                        single_sale_price = sale_price_pack / pack_size
                        single_wholesale_price = wholesale_price_pack / pack_size

            profit = single_sale_price - single_purchase_price

            # Normalize stock
            if pack_size > 0 and stock_single >= pack_size:
                extra_packs = stock_single // pack_size
                remainder = stock_single % pack_size
                stock_pack += extra_packs
                stock_single = remainder
            expiry_date = self.input_expiry_date.date().toPyDate() if self.input_expiry_date.date() else None
            if expiry_date:
                expiry_date = datetime.combine(expiry_date, self.input_expiry_date.time().toPyTime())

            # Create or update product
            if self.product is None:
                self.product = Product(
                    name=name,
                    code=code,
                    purchase_price_pack=purchase_price_pack,
                    translated_name=translated_name,
                    sale_price_pack=sale_price_pack,
                    wholesale_price_pack=wholesale_price_pack,
                    pack_size=pack_size,
                    purchase_price_single=single_purchase_price,
                    sale_price_single=single_sale_price,
                    wholesale_price_single=single_wholesale_price,
                    profit=profit,
                    stock_pack=stock_pack,
                    stock_single=stock_single,
                    min_stock_level=min_stock,
                    formulation_id=formulation_id,
                    category_id=category_id,
                    shelf_id=shelf_id,
                    expiry_date=expiry_date 
                )
                if supplier_id:
                    supplier = self.session.query(Supplier).get(supplier_id)
                    if supplier:
                        self.product.suppliers.append(supplier)
                self.session.add(self.product)
            else:
                self.product.name = name
                self.product.code = code
                self.product.expiry_date = expiry_date 
                self.product.translated_name = translated_name
                self.product.purchase_price_pack = purchase_price_pack
                self.product.sale_price_pack = sale_price_pack
                self.product.wholesale_price_pack = wholesale_price_pack
                self.product.pack_size = pack_size
                self.product.purchase_price_single = single_purchase_price
                self.product.sale_price_single = single_sale_price
                self.product.wholesale_price_single = single_wholesale_price
                self.product.profit = profit
                self.product.stock_pack = stock_pack
                self.product.stock_single = stock_single
                self.product.min_stock_level = min_stock
                self.product.formulation_id = formulation_id
                self.product.category_id = category_id
                self.product.shelf_id = shelf_id

                if supplier_id:
                    supplier = self.session.query(Supplier).get(supplier_id)
                    if supplier and supplier not in self.product.suppliers:
                        self.product.suppliers.append(supplier)

            self.session.commit()
            self.data_changed.emit()
            self.accept()
            logger.debug("Product validated and accepted successfully.")

            self.single_price_edited = False

        except ValueError as ve:
            QMessageBox.warning(self, "Validation Error", str(ve))
        except SQLAlchemyError as db_error:
            logger.exception("Database error while saving product.")
            QMessageBox.critical(self, "Database Error", str(db_error))
        except Exception as e:
            logger.exception(f"Unexpected error in validate_and_accept: {e}")
            QMessageBox.critical(self, "Error", str(e))


class InventoryView(QWidget):
    data_changed = pyqtSignal()

    def __init__(self, session, main_window):
        super().__init__()
        self.session = session
        self.main_window = main_window
        self.main_window.data_changed.connect(self.load_inventory)
        self.scale_factor = 1.0
        self.page = 1
        self.page_size = 100

        self.init_ui()
        self.load_inventory()
        self.setup_completer()

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setSpacing(1)
        main_layout.setContentsMargins(1, 1, 1, 1)

        self.setStyleSheet("""
            QWidget {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                font-size: 14px;
                color: #333333;
                background-color: #f0f2f5; 
            }
            QLabel {
                font-size: 14px;
                font-weight: bold;
            }
            QLineEdit {
                border: 1px solid #cccccc; 
                border-radius: 4px;
                background-color: #ffffff;
                font-size: 14px;
                padding: 8px;
            }
            QPushButton {
                padding: 10px 20px;
                border-radius: 6px;
                background-color: #2C3E50;
                color: white;
                font-size: 14px;
                font-weight: bold;
                border: none;
            }
            QPushButton:hover {
                background-color: #4682B4;
            }
            QComboBox {
                border: 1px solid #cccccc; 
                border-radius: 4px;
                background-color: #ffffff;
                padding: 6px;
                font-size: 14px;
            }
            QTableWidget {
                border: 1px solid #ccc;
                gridline-color: #eee;
                background-color: #ffffff; 
                alternate-background-color: #f9f9f9;
            }
            QTableWidget QHeaderView::section {
                background-color: #2A3B4C;  
                padding: 12px;
                border: 1px solid #ddd; 
                font-weight: bold;
                font-size: 16px;
                color: white;
            }
            QTableWidget::item:selected {
                background-color: #d0e7ff;
                color: black;
            }
            QPushButton#increasePriceButton, QPushButton#decreasePriceButton {
                background-color: #28a745;
            }
            QPushButton#increasePriceButton:hover, QPushButton#decreasePriceButton:hover {
                background-color: #218838;
            }
            QPushButton#decreasePriceButton {
                background-color: #dc3545;
            }
            QPushButton#decreasePriceButton:hover {
                background-color: #c82333;
            }
        """)

        # Top Toolbar: Filters and Bulk Operations
        top_toolbar_container = QHBoxLayout()

        # Filters Group
        filter_group = QGroupBox()
        filter_layout = QHBoxLayout()
        filter_group.setLayout(filter_layout)

        filter_layout.addWidget(QLabel("Category:"))
        self.category_filter_combo = QComboBox()
        self.category_filter_combo.addItem("All Categories", None)
        try:
            categories = self.session.query(Category).all()
            for c in categories:
                self.category_filter_combo.addItem(c.name, c.id)
        except SQLAlchemyError:
            QMessageBox.critical(self, "Database Error", "Failed to load categories for filtering.")
            logger.error("Failed to load categories for filtering.")
        filter_layout.addWidget(self.category_filter_combo)

        filter_layout.addWidget(QLabel("Company:"))
        self.supplier_filter_combo = QComboBox()
        self.supplier_filter_combo.addItem("Select a Company", None)
        try:
            suppliers = self.session.query(Supplier).all()
            for s in suppliers:
                self.supplier_filter_combo.addItem(s.name, s.id)
        except SQLAlchemyError:
            QMessageBox.critical(self, "Database Error", "Failed to load  Companies for filtering.")
            logger.error("Failed to load  Companies for filtering.")
        filter_layout.addWidget(self.supplier_filter_combo)

        btn_apply_filter = QPushButton("Apply Filters")
        btn_apply_filter.clicked.connect(self.apply_filters)
        filter_layout.addWidget(btn_apply_filter)

        btn_clear_filter = QPushButton("Clear Filters")
        btn_clear_filter.clicked.connect(self.clear_filters)
        filter_layout.addWidget(btn_clear_filter)

        # Bulk Operations Group
        bulk_group = QGroupBox()
        bulk_layout = QHBoxLayout()
        bulk_group.setLayout(bulk_layout)

        btn_increase_price = QPushButton("Increase Price (%)")
        btn_increase_price.setObjectName("increasePriceButton")
        btn_increase_price.clicked.connect(self.bulk_increase_price)
        bulk_layout.addWidget(btn_increase_price)

        btn_decrease_price = QPushButton("Decrease Price (%)")
        btn_decrease_price.setObjectName("decreasePriceButton")
        btn_decrease_price.clicked.connect(self.bulk_decrease_price)
        bulk_layout.addWidget(btn_decrease_price)
        bulk_group = QGroupBox()
        bulk_layout = QHBoxLayout()
        bulk_group.setLayout(bulk_layout)

        btn_import_stock = QPushButton("Import Stock")
        btn_import_stock.clicked.connect(self.bulk_import_stock)
        bulk_layout.addWidget(btn_import_stock)

        # Add button to the toolbar
        top_toolbar_container.addWidget(bulk_group)
        top_toolbar_container.addStretch()

        main_layout.addLayout(top_toolbar_container)

        top_toolbar_container.addWidget(filter_group)
        top_toolbar_container.addWidget(bulk_group)
        top_toolbar_container.addStretch()

        main_layout.addLayout(top_toolbar_container)

        # Secondary Toolbar: Search and Actions
        secondary_toolbar = QHBoxLayout()
        secondary_toolbar.setSpacing(1)

        self.search_mode_combo = QComboBox()
        self.search_mode_combo.addItems(["Name", "Formulation"])
        self.search_mode_combo.currentIndexChanged.connect(self.setup_completer)

        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("Enter search query")
        self.search_bar.returnPressed.connect(self.search_product)

        btn_search = QPushButton("Search")
        btn_add_product = QPushButton("Add Product")
        btn_import = QPushButton("Import CSV/XLSX")
        btn_export = QPushButton("Export CSV/XLSX")
        btn_refresh = QPushButton("Refresh")

        btn_search.clicked.connect(self.search_product)
        btn_add_product.clicked.connect(self.open_add_product_dialog)
        btn_import.clicked.connect(self.import_products)
        btn_export.clicked.connect(self.export_products)
        btn_refresh.clicked.connect(self.load_inventory)

        secondary_toolbar.addWidget(QLabel("Search By:"))
        secondary_toolbar.addWidget(self.search_mode_combo)
        secondary_toolbar.addWidget(self.search_bar)
        secondary_toolbar.addWidget(btn_search)
        secondary_toolbar.addWidget(btn_add_product)
        secondary_toolbar.addWidget(btn_import)
        secondary_toolbar.addWidget(btn_export)
        secondary_toolbar.addWidget(btn_refresh)
        secondary_toolbar.addStretch()

        main_layout.addLayout(secondary_toolbar)

        # Inventory Table
        self.inventory_table = EditableTableWidget()
        self.inventory_table.setColumnCount(21)
        self.inventory_table.setHorizontalHeaderLabels([
            "ID", "Product Code", "Name","Code","",  "Category",
            "Purchase Price/Pack (RS)", "Sale Price/Pack (RS)", "Wholesale Price/Pack (RS)",
            "Purchase Price/Single (RS)", "Sale Price/Single (RS)", "Wholesale Price/Single (RS)", "Profit (RS)",
            "Pack Size", "Stock (Packs)", "Stock (Singles)", "Total Units",
            "Min Stock", "Shelf", " Companies", "Actions"
        ])

        self.inventory_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.inventory_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.inventory_table.cellDoubleClicked.connect(self.on_cell_double_clicked)
        self.inventory_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.inventory_table.setSelectionMode(QTableWidget.MultiSelection)
        self.inventory_table.setWordWrap(True)
        self.inventory_table.setSortingEnabled(True)
        self.inventory_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOn)

        # Setting Column Widths (adjust as needed)
        column_widths = {
            0: 80,   # ID
            1: 120,  # Product Code
            2: 200,  # Name
            3: 150,  # Formulation
            4: 1,  # Category
            5: 180,  # Purchase Price/Pack
            6: 180,  # Sale Price/Pack
            7: 180,  # Purchase Price/Single
            8: 180,  # Sale Price/Single
            9: 100,  # Profit
            10: 100, # Pack Size
            11: 120, # Stock (Packs)
            12: 120, # Stock (Singles)
            13: 120, # Total Units
            14: 100, # Min Stock
            15: 150, # Shelf
            16: 150, # Suppliers
            17: 200  # Actions
        }
        for col, width in column_widths.items():
            self.inventory_table.setColumnWidth(col, width)

        self.inventory_table.itemChanged.connect(self.handle_item_changed)

        # Setting Delegates for ComboBox Columns
        try:
            shelves = self.session.query(Shelf).all()
            shelf_items = [(s.location_code, s.id) for s in shelves]
            suppliers = self.session.query(Supplier).all()
            supplier_items = [(s.name, s.id) for s in suppliers]
            categories = self.session.query(Category).all()
            category_items = [(c.name, c.id) for c in categories]

            self.inventory_table.setItemDelegateForColumn(15, ComboBoxDelegate(shelf_items, self))     # Shelf
            self.inventory_table.setItemDelegateForColumn(16, ComboBoxDelegate(supplier_items, self)) # Suppliers
            self.inventory_table.setItemDelegateForColumn(4, ComboBoxDelegate(category_items, self))  # Category
        except SQLAlchemyError:
            QMessageBox.critical(self, "Database Error", "Failed to load data for combo boxes.")
            logger.error("Failed to load data for combo boxes.")

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(self.inventory_table)

        main_layout.addWidget(scroll_area)

        # Bottom Toolbar: Stock Summary and Pagination
        bottom_layout = QHBoxLayout()
        bottom_layout.setSpacing(1)

        self.stock_summary_label = QLabel("Total Products: 0 | Total Stock (Units): 0")
        bottom_layout.addStretch()
        bottom_layout.addWidget(self.stock_summary_label)

        self.btn_prev_page = QPushButton("Previous Page")
        self.btn_prev_page.clicked.connect(self.prev_page)
        self.btn_next_page = QPushButton("Next Page")
        self.btn_next_page.clicked.connect(self.next_page)

        bottom_layout.addWidget(self.btn_prev_page)
        bottom_layout.addWidget(self.btn_next_page)

        # Label to show total pages
        self.lbl_total_pages = QLabel("")
        bottom_layout.addWidget(self.lbl_total_pages)

        # Add QLineEdit and Go button to jump to a specific page
        self.page_input = QLineEdit()
        self.page_input.setPlaceholderText("Enter page number")
        #self.page_input.setFixedWidth(100)
        bottom_layout.addWidget(self.page_input)

        self.btn_go_page = QPushButton("Go")
        self.btn_go_page.clicked.connect(self.go_to_page)
        bottom_layout.addWidget(self.btn_go_page)

        main_layout.addLayout(bottom_layout)

        self.setLayout(main_layout)

        self.btn_prev_page.setEnabled(False)

        # Add Zoom In and Zoom Out buttons
        btn_zoom_in = QPushButton("Zoom In")
        btn_zoom_out = QPushButton("Zoom Out")

        btn_zoom_in.setIcon(self.style().standardIcon(QStyle.SP_ArrowUp))  # Example icon
        btn_zoom_out.setIcon(self.style().standardIcon(QStyle.SP_ArrowDown))

        btn_zoom_in.clicked.connect(self.zoom_in)
        btn_zoom_out.clicked.connect(self.zoom_out)

        # Add buttons to the toolbar
        secondary_toolbar.addWidget(btn_zoom_in)
        secondary_toolbar.addWidget(btn_zoom_out)
    def setup_zoom_buttons(self):
        zoom_toolbar = QHBoxLayout()

        zoom_in_button = QPushButton("+")
        zoom_in_button.setFixedSize(30, 30)
        zoom_in_button.clicked.connect(self.zoom_in)

        zoom_out_button = QPushButton("-")
        zoom_out_button.setFixedSize(30, 30)
        zoom_out_button.clicked.connect(self.zoom_out)

        zoom_toolbar.addWidget(zoom_in_button)
        zoom_toolbar.addWidget(zoom_out_button)
        zoom_toolbar.addStretch()

        self.main_layout.addLayout(zoom_toolbar)
    
    def bulk_import_stock(self):
        try:
            import_tab = ImportProductTab(self.session, parent=self)
            self.main_window.add_tab(import_tab, "Import Products")  # Use main_window reference
            self.load_inventory()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
            logger.exception(f"Unexpected error in bulk_import_stock: {e}")
            
    def zoom_in(self):
        self.scale_factor += 0.1
        self.apply_zoom()

    def zoom_out(self):
        if self.scale_factor > 0.5:
            self.scale_factor -= 0.1
            self.apply_zoom()
    def adjust_table_columns(self):
        header = self.inventory_table.horizontalHeader()
        total_width = self.inventory_table.viewport().width()

        for col in range(self.inventory_table.columnCount()):
            # Allow users to manually resize columns
            header.setSectionResizeMode(col, QHeaderView.Interactive)

            # Dynamically adjust column widths based on zoom
            if self.scale_factor < 1.0:
                column_width = int(total_width / self.inventory_table.columnCount() * self.scale_factor)
            else:
                column_width = int(total_width / self.inventory_table.columnCount())
            
            self.inventory_table.setColumnWidth(col, column_width)

    def apply_zoom(self):
        # Update the stylesheet (same as before)
        font_size = self.scale_factor * 14
        padding_size = self.scale_factor * 8
        button_padding = self.scale_factor * 10
        header_font_size = self.scale_factor * 16

        # Set the dynamic stylesheet
        self.setStyleSheet(f"""
            QWidget {{
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                font-size: {font_size}px;
                color: #333333;
                background-color: #f0f2f5; 
            }}
            QLabel {{
                font-size: {font_size}px;
                font-weight: bold;
            }}
            QLineEdit {{
                border: 1px solid #cccccc; 
                border-radius: 4px;
                background-color: #ffffff;
                font-size: {font_size}px;
                padding: {padding_size}px;
            }}
            QPushButton {{
                padding: {button_padding}px 20px;
                border-radius: 6px;
                background-color: #2C3E50;
                color: white;
                font-size: {font_size}px;
                font-weight: bold;
                border: none;
            }}
            QPushButton:hover {{
                background-color: #4682B4;
            }}
            QComboBox {{
                border: 1px solid #cccccc; 
                border-radius: 4px;
                background-color: #ffffff;
                padding: {padding_size}px;
                font-size: {font_size}px;
            }}
            QTableWidget {{
                border: 1px solid #ccc;
                gridline-color: #eee;
                background-color: #ffffff; 
                alternate-background-color: #f9f9f9;
            }}
            QTableWidget QHeaderView::section {{
                background-color: #2A3B4C;  
                padding: 12px;
                border: 1px solid #ddd; 
                font-weight: bold;
                font-size: {header_font_size}px;
                color: white;
            }}
            QTableWidget::item:selected {{
                background-color: #d0e7ff;
                color: black;
            }}
        """)

        # Enable horizontal scroll bar for table
        self.inventory_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOn)

        # Adjust column sizes dynamically
        self.adjust_table_columns()

        header = self.inventory_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)

        # Force table to update its layout
        self.inventory_table.resizeColumnsToContents()
        self.inventory_table.updateGeometry()


    def adjust_table_columns(self):
        header = self.inventory_table.horizontalHeader()
        for col in range(self.inventory_table.columnCount()):
            header.setSectionResizeMode(col, QHeaderView.Stretch)  # Adjust columns proportionally

    

    def on_cell_double_clicked(self, row, column):
        try:
            product_id_item = self.inventory_table.item(row, 0)  # فرض کریں کہ کالم 0 ID ہے
            if not product_id_item:
                QMessageBox.warning(self, "Selection Error", "منتخب شدہ قطار میں کوئی پروڈکٹ ID نہیں ہے.")
                return
            product_id = int(product_id_item.text())
            product = self.session.query(Product).get(product_id)
            if product:
                self.open_edit_product_dialog(product)
                self.load_inventory
            else:
                QMessageBox.warning(self, "Selection Error", "منتخب پروڈکٹ موجود نہیں ہے.")
        except ValueError:
            QMessageBox.warning(self, "Selection Error", "غلط پروڈکٹ ID.")
            logger.warning(f"Invalid Product ID at row {row}.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"ایک غیر متوقع خرابی پیش آئی: {e}")
            logger.exception(f"Unexpected error in on_cell_double_clicked: {e}")
    def setup_completer(self):
        try:
            products = self.session.query(Product).all()
            if self.search_mode_combo.currentText() == "Name":
                product_list = [f"{p.name}" for p in products]
            else:
                product_list = [
                    f"{p.formulation.name} - {p.name}" if p.formulation else f"No Formulation - {p.name}"
                    for p in products
                ]

            completer = QCompleter(product_list)
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            self.search_bar.setCompleter(completer)
            popup = completer.popup()
            new_width = int(self.search_bar.width() * 1.5)  # Adjust the multiplier as needed
            popup.setMinimumWidth(new_width)

        except SQLAlchemyError:
            QMessageBox.critical(self, "Database Error", "Failed to load products for search suggestions.")
            logger.error("Failed to load products for search suggestions.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
            logger.exception(f"Unexpected error in setup_completer: {e}")

    
    
    
    
    
    def apply_filters(self):
        # Get selected filter values
        selected_category_id = self.category_filter_combo.currentData()
        selected_supplier_id = self.supplier_filter_combo.currentData()

        try:
            # Check if no filters are selected
            if selected_category_id is None and selected_supplier_id is None:
                QMessageBox.warning(self, "No Filters Applied", "Please select at least one filter before applying.")
                return  # Exit early if no filters are selected

            # Start the query without filters
            query = self.session.query(Product)

            # Apply filters only if a specific filter is selected
            if selected_category_id:
                query = query.filter(Product.category_id == selected_category_id)
            if selected_supplier_id:
                query = query.join(Product.suppliers).filter(Supplier.id == selected_supplier_id)

            # Execute the query and fetch products
            products = query.all()

            # Display results
            if products:
                self.display_filtered_products(products)
            else:
                QMessageBox.warning(self, "No Results", "No products match the applied filters.")
        except SQLAlchemyError:
            QMessageBox.critical(self, "Database Error", "Failed to apply filters due to a database error.")
            logger.exception("Failed to apply filters due to a database error.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
            logger.exception(f"Unexpected error in apply_filters: {e}")

    def clear_filters(self):
        self.category_filter_combo.setCurrentIndex(0)
        self.supplier_filter_combo.setCurrentIndex(0)
        self.page = 1
        self.load_inventory()

    def display_filtered_products(self, products):
        self.inventory_table.blockSignals(True)
        self.inventory_table.setRowCount(0)
        total_stock_units = 0
        try:
            for row_num, product in enumerate(products):
                self.inventory_table.insertRow(row_num)
                self.inventory_table.setItem(row_num, 0, QTableWidgetItem(str(product.id)))
                self.inventory_table.setItem(row_num, 1, QTableWidgetItem(product.code if product.code else "N/A"))
                self.inventory_table.setItem(row_num, 2, QTableWidgetItem(product.name))

                code_= product.translated_name if product.translated_name else "N/A"
                self.inventory_table.setItem(row_num,3 , QTableWidgetItem(code_))
                formulation_name = product.formulation.name if product.formulation else ""

                self.inventory_table.setItem(row_num,4 , QTableWidgetItem(formulation_name))

                category_name = product.category.name if product.category else "N/A"
                self.inventory_table.setItem(row_num, 5, QTableWidgetItem(category_name))

                self.inventory_table.setItem(row_num, 6, QTableWidgetItem(f"RS {product.purchase_price_pack:.2f}"))
                self.inventory_table.setItem(row_num, 7, QTableWidgetItem(f"RS {product.sale_price_pack:.2f}"))
                self.inventory_table.setItem(row_num, 8, QTableWidgetItem(f"RS {product.wholesale_price_pack:.2f}"))
                self.inventory_table.setItem(row_num, 9, QTableWidgetItem(f"RS {product.purchase_price_single:.2f}"))
                self.inventory_table.setItem(row_num, 10, QTableWidgetItem(f"RS {product.sale_price_single:.2f}"))
                self.inventory_table.setItem(row_num, 11, QTableWidgetItem(f"RS {product.wholesale_price_single:.2f}"))
                self.inventory_table.setItem(row_num, 12, QTableWidgetItem(f"RS {product.profit:.2f}"))

                self.inventory_table.setItem(row_num, 13, QTableWidgetItem(str(product.pack_size)))
                self.inventory_table.setItem(row_num, 14, QTableWidgetItem(str(product.stock_pack)))
                self.inventory_table.setItem(row_num, 15, QTableWidgetItem(str(product.stock_single)))

                total_units = (product.stock_pack * product.pack_size) + product.stock_single
                self.inventory_table.setItem(row_num, 16, QTableWidgetItem(str(total_units)))

                self.inventory_table.setItem(row_num, 17, QTableWidgetItem(str(product.min_stock_level)))

                shelf_name = product.shelf.location_code if product.shelf else "N/A"
                self.inventory_table.setItem(row_num, 18, QTableWidgetItem(shelf_name))

                suppliers = ", ".join([s.name for s in product.suppliers]) if product.suppliers else "N/A"
                supplier_item = QTableWidgetItem(suppliers)
                supplier_item.setFlags(supplier_item.flags() ^ Qt.ItemIsEditable)
                self.inventory_table.setItem(row_num, 19, supplier_item)

                # Actions (Edit/Delete)
                action_widget = QWidget()
                action_layout = QHBoxLayout()
                action_layout.setContentsMargins(1, 1, 1, 1)
                action_layout.setSpacing(0)

                btn_edit = QPushButton("Edit")
                btn_edit.setStyleSheet("background-color: #ffc107; border-radius: 5px;")
                btn_edit.clicked.connect(partial(self.open_edit_product_dialog, product))

                btn_delete = QPushButton("Delete")
                btn_delete.setStyleSheet("background-color: #dc3545; border-radius: 5px; color: white;")
                btn_delete.clicked.connect(partial(self.delete_product, product))

                action_layout.addWidget(btn_edit)
                action_layout.addWidget(btn_delete)
                action_layout.addStretch()
                action_widget.setLayout(action_layout)
                self.inventory_table.setCellWidget(row_num, 20, action_widget)

                total_stock_units += total_units

                # Highlight if stock is below or equal to min stock level
                if total_units <= product.min_stock_level:
                    for col in range(self.inventory_table.columnCount()):
                        item = self.inventory_table.item(row_num, col)
                        if item:
                            item.setBackground(QColor("#ffcccc"))

            total_products = len(products)
            self.stock_summary_label.setText(f"Total Products: {total_products} | Total Stock (Units): {total_stock_units}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred while displaying filtered products: {e}")
            logger.exception(f"Unexpected error in display_filtered_products: {e}")
        finally:
            self.inventory_table.blockSignals(False)

    def load_inventory(self):
        self.inventory_table.blockSignals(True)
        self.inventory_table.setRowCount(0)
        total_stock_units = 0
        try:
            total_count = self.session.query(Product).count()
            total_pages = math.ceil(total_count / self.page_size) if self.page_size > 0 else 1

            # Normalize stock for each product
            products = self.session.query(Product).offset((self.page - 1)*self.page_size).limit(self.page_size).all()

            for product in products:
                if product.pack_size > 0 and product.stock_single >= product.pack_size:
                    extra_packs = product.stock_single // product.pack_size
                    remainder_singles = product.stock_single % product.pack_size
                    product.stock_pack += extra_packs
                    product.stock_single = remainder_singles
                    try:
                        self.session.commit()
                    except SQLAlchemyError:
                        self.session.rollback()
                        QMessageBox.critical(self, "Database Error", f"Failed to normalize stock for product '{product.name}'.")
                        logger.exception(f"Failed to normalize stock for product '{product.name}'.")

            # Reload products after normalization
            products = self.session.query(Product).offset((self.page - 1)*self.page_size).limit(self.page_size).all()

            for row_num, product in enumerate(products):
                self.inventory_table.insertRow(row_num)
                self.inventory_table.setItem(row_num, 0, QTableWidgetItem(str(product.id)))
                self.inventory_table.setItem(row_num, 1, QTableWidgetItem(product.code if product.code else "N/A"))
                self.inventory_table.setItem(row_num, 2, QTableWidgetItem(product.name))
                code_= product.translated_name if product.translated_name else "N/A"
                self.inventory_table.setItem(row_num,3 , QTableWidgetItem(code_))
                formulation_name = product.formulation.name if product.formulation else ""
                self.inventory_table.setItem(row_num, 4, QTableWidgetItem(formulation_name))

                category_name = product.category.name if product.category else "N/A"
                self.inventory_table.setItem(row_num, 5, QTableWidgetItem(category_name))

                self.inventory_table.setItem(row_num, 6, QTableWidgetItem(f"RS {product.purchase_price_pack:.2f}"))
                self.inventory_table.setItem(row_num, 7, QTableWidgetItem(f"RS {product.sale_price_pack:.2f}"))
                self.inventory_table.setItem(row_num, 8, QTableWidgetItem(f"RS {product.wholesale_price_pack:.2f}"))
                self.inventory_table.setItem(row_num, 9, QTableWidgetItem(f"RS {product.purchase_price_single:.2f}"))
                self.inventory_table.setItem(row_num, 10, QTableWidgetItem(f"RS {product.sale_price_single:.2f}"))
                self.inventory_table.setItem(row_num, 11, QTableWidgetItem(f"RS {product.wholesale_price_single:.2f}"))
                self.inventory_table.setItem(row_num, 12, QTableWidgetItem(f"RS {product.profit:.2f}"))

                self.inventory_table.setItem(row_num, 13, QTableWidgetItem(str(product.pack_size)))
                self.inventory_table.setItem(row_num, 14, QTableWidgetItem(str(product.stock_pack)))
                self.inventory_table.setItem(row_num, 15, QTableWidgetItem(str(product.stock_single)))

                total_units = (product.stock_pack * product.pack_size) + product.stock_single
                self.inventory_table.setItem(row_num, 16, QTableWidgetItem(str(total_units)))

                self.inventory_table.setItem(row_num, 17, QTableWidgetItem(str(product.min_stock_level)))

                shelf_name = product.shelf.location_code if product.shelf else "N/A"
                self.inventory_table.setItem(row_num, 18, QTableWidgetItem(shelf_name))

                suppliers = ", ".join([s.name for s in product.suppliers]) if product.suppliers else "N/A"
                supplier_item = QTableWidgetItem(suppliers)
                supplier_item.setFlags(supplier_item.flags() ^ Qt.ItemIsEditable)
                self.inventory_table.setItem(row_num, 19, supplier_item)

                # Actions (Edit/Delete)
                action_widget = QWidget()
                action_layout = QHBoxLayout()
                action_layout.setContentsMargins(1, 1, 1, 1)
                action_layout.setSpacing(5)

                btn_edit = QPushButton("Edit")
                btn_edit.setStyleSheet("background-color: #ffc107; border-radius: 5px;")
                btn_edit.clicked.connect(partial(self.open_edit_product_dialog, product))

                btn_delete = QPushButton("Delete")
                btn_delete.setStyleSheet("background-color: #dc3545; border-radius: 5px; color: white;")
                btn_delete.clicked.connect(partial(self.delete_product, product))

                action_layout.addWidget(btn_edit)
                action_layout.addWidget(btn_delete)
                action_layout.addStretch()
                action_widget.setLayout(action_layout)
                self.inventory_table.setCellWidget(row_num, 20, action_widget)

                total_stock_units += total_units

                # Highlight if stock is below or equal to min stock level
                if total_units <= product.min_stock_level:
                    for col in range(self.inventory_table.columnCount()):
                        item = self.inventory_table.item(row_num, col)
                        if item:
                            item.setBackground(QColor("#ffcccc"))

            total_products = len(products)
            self.btn_next_page.setEnabled(total_products == self.page_size)
            self.btn_prev_page.setEnabled(self.page > 1)

            self.stock_summary_label.setText(f"Total Products on this page: {total_products} | Total Stock (Units): {total_stock_units}")

            total_count = self.session.query(Product).count()
            total_pages = math.ceil(total_count / self.page_size) if self.page_size > 0 else 1
            self.lbl_total_pages.setText(f"Page {self.page}/{total_pages} (Total {total_count} Products)")
        except SQLAlchemyError:
            QMessageBox.critical(self, "Database Error", "Failed to load inventory due to a database error.")
            logger.exception("Failed to load inventory due to a database error.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred while loading inventory: {e}")
            logger.exception(f"Unexpected error in load_inventory: {e}")
        finally:
            self.inventory_table.blockSignals(False)

    def handle_item_changed(self, item):
        try:
            row = item.row()
            column = item.column()
            product_id_item = self.inventory_table.item(row, 0)
            if not product_id_item:
                logger.warning(f"No product ID found at row {row}.")
                return
            product_id = int(product_id_item.text())
            product = self.session.query(Product).get(product_id)
            if not product:
                logger.warning(f"No product found with ID {product_id}.")
                return

            if column == 5:
                # Purchase Price/Pack
                value_text = item.text().replace('RS', '').strip()
                value = float(value_text)
                product.purchase_price_pack = value
                product.purchase_price_single = value / product.pack_size if product.pack_size else 0.0
                product.profit = product.sale_price_single - product.purchase_price_single
                # Update related fields
                self.inventory_table.item(row, 7).setText(f"RS {product.purchase_price_single:.2f}")
                self.inventory_table.item(row, 9).setText(f"RS {product.profit:.2f}")
            elif column == 6:
                # Sale Price/Pack
                value_text = item.text().replace('RS', '').strip()
                value = float(value_text)
                product.sale_price_pack = value
                product.sale_price_single = value / product.pack_size if product.pack_size else 0.0
                product.profit = product.sale_price_single - product.purchase_price_single
                # Update related fields
                self.inventory_table.item(row, 8).setText(f"RS {product.sale_price_single:.2f}")
                self.inventory_table.item(row, 9).setText(f"RS {product.profit:.2f}")
            elif column == 11:
                # Stock (Packs)
                value = int(item.text())
                product.stock_pack = value
            elif column == 12:
                # Stock (Singles)
                value = int(item.text())
                product.stock_single = value
            elif column == 10:
                # Pack Size
                value = int(item.text())
                if value <= 0:
                    QMessageBox.warning(self, "Invalid Input", "Pack size must be greater than zero.")
                    self.inventory_table.item(row, column).setText(str(product.pack_size))
                    return
                product.pack_size = value
                product.purchase_price_single = product.purchase_price_pack / value if value else 0.0
                product.sale_price_single = product.sale_price_pack / value if value else 0.0
                product.profit = product.sale_price_single - product.purchase_price_single
                # Update related fields
                self.inventory_table.item(row, 7).setText(f"RS {product.purchase_price_single:.2f}")
                self.inventory_table.item(row, 8).setText(f"RS {product.sale_price_single:.2f}")
                self.inventory_table.item(row, 9).setText(f"RS {product.profit:.2f}")

            self.session.commit()
            logger.info(f"Updated product ID {product.id} successfully.")
        except ValueError as ve:
            QMessageBox.warning(self, "Invalid Input", "Please enter a valid number.")
            logger.warning(f"ValueError in handle_item_changed: {ve}")
            self.load_inventory()
        except SQLAlchemyError:
            self.session.rollback()
            QMessageBox.critical(self, "Database Error", "Failed to update the product in the database.")
            logger.exception("SQLAlchemyError in handle_item_changed.")
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
            logger.exception(f"Unexpected error in handle_item_changed: {e}")

    # Pagination Methods
    def prev_page(self):
        if self.page > 1:
            self.page -= 1
            self.load_inventory()

    def next_page(self):
        # Optional: Check if there is a next page
        self.page += 1
        self.load_inventory()

    def go_to_page(self):
        try:
            page_num_str = self.page_input.text().strip()
            if not page_num_str.isdigit():
                QMessageBox.warning(self, "Invalid Input", "Please enter a valid page number.")
                return
            page_num = int(page_num_str)
            total_count = self.session.query(Product).count()
            total_pages = math.ceil(total_count / self.page_size) if self.page_size > 0 else 1
            if page_num < 1 or page_num > total_pages:
                QMessageBox.warning(self, "Invalid Input", f"Please enter a page number between 1 and {total_pages}.")
                return
            self.page = page_num
            self.load_inventory()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
            logger.exception(f"Unexpected error in go_to_page: {e}")

    def search_product(self):
        query = self.search_bar.text().strip()
        search_mode = self.search_mode_combo.currentText()

        if query:
            try:
                if search_mode == "Name":
                    products = self.session.query(Product).filter(Product.name.ilike(f"%{query}%")).all()
                else:
                    products = self.session.query(Product).join(Formulation, isouter=True).filter(Formulation.name.ilike(f"%{query}%")).all()

                if products:
                    # Instead of just highlighting, display only matched products in the table
                    self.display_filtered_products(products)
                    self.search_bar.clear()
                else:
                    QMessageBox.warning(self, "Search Result", f"No products found for '{query}' in {search_mode} search.")
            except SQLAlchemyError:
                QMessageBox.critical(self, "Database Error", "Failed to perform search due to a database error.")
                logger.exception("Failed to perform search due to a database error.")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
                logger.exception(f"Unexpected error in search_product: {e}")
        else:
            QMessageBox.warning(self, "Input Error", "Please enter a search query.")

    def open_add_product_dialog(self):
        try:
            dialog = AddEditProductDialog(self.session, self)
            dialog.data_changed.connect(self.data_changed.emit)
            if dialog.exec_() == QDialog.Accepted:
                self.data_changed.emit()
                self.load_inventory()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred while adding a product: {e}")
            logger.exception(f"Unexpected error in open_add_product_dialog: {e}")

    def open_edit_product_dialog(self, product):
        try:
            dialog = AddEditProductDialog(self.session, self, product)
            dialog.data_changed.connect(self.data_changed.emit)
            if dialog.exec_() == QDialog.Accepted:
                self.data_changed.emit()
                self.load_inventory()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred while editing the product: {e}")
            logger.exception(f"Unexpected error in open_edit_product_dialog: {e}")

    def delete_product(self, product):
        confirm = QMessageBox.question(
            self, "Delete Product",
            f"Are you sure you want to delete '{product.name}'?",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            try:
                self.session.delete(product)
                self.session.commit()
                self.data_changed.emit()
                QMessageBox.information(self, "Success", "Product deleted successfully.")
                self.load_inventory()
            except IntegrityError:
                self.session.rollback()
                QMessageBox.warning(self, "Deletion Error", "Cannot delete this product as it is referenced elsewhere.")
                logger.warning(f"IntegrityError: Cannot delete product '{product.name}' as it is referenced elsewhere.")
            except SQLAlchemyError:
                self.session.rollback()
                QMessageBox.critical(self, "Database Error", "Failed to delete product due to a database error.")
                logger.exception(f"SQLAlchemyError: Failed to delete product '{product.name}' due to a database error.")
            except Exception as e:
                self.session.rollback()
                QMessageBox.critical(self, "Error", f"An unexpected error occurred while deleting the product: {e}")
                logger.exception(f"Unexpected error in delete_product: {e}")
    
    def import_products(self):
        options = QFileDialog.Options()
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Import Products", "", "CSV Files (*.csv);;Excel Files (*.xlsx)", options=options
        )
        if file_name:
            try:
                if file_name.endswith('.csv'):
                    # Try different encodings to handle various CSV formats
                    encodings_to_try = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1', 'utf-8-sig']
                    df = None
                    
                    for encoding in encodings_to_try:
                        try:
                            df = pd.read_csv(file_name, encoding=encoding)
                            logger.info(f"Successfully read CSV file with {encoding} encoding")
                            break
                        except UnicodeDecodeError:
                            continue
                    
                    if df is None:
                        QMessageBox.warning(self, "Import Error", 
                                          "Could not read the CSV file. Please ensure the file is properly encoded (UTF-8, Latin-1, or Windows-1252).")
                        logger.error(f"Failed to read CSV file with any encoding: {file_name}")
                        return
                        
                elif file_name.endswith('.xlsx'):
                    df = pd.read_excel(file_name)
                else:
                    QMessageBox.warning(self, "File Formulation Error", "Unsupported file Formulation.")
                    logger.warning(f"Unsupported file Formulation attempted for import: {file_name}")
                    return

                required_columns = [
                    "Name", "Product Code","Code", "Purchase Price per Pack (RS)", "Sale Price per Pack (RS)",
                    "Pack Size", "Stock (Packs)", "Stock (Singles)", "Suppliers"
                ]
                missing_required_columns = [col for col in required_columns if col not in df.columns]
                if missing_required_columns:
                    QMessageBox.warning(
                        self, "Import Error", f"Missing required columns: {', '.join(missing_required_columns)}"
                    )
                    logger.warning(f"Import Error: Missing required columns: {', '.join(missing_required_columns)}")
                    return

                imported_count = 0
                skipped_count = 0

                for index, row in df.iterrows():
                    try:
                        name = row.get('Name')
                        code = row.get('Product Code')
                        translated_name = row.get('Code')

                        if pd.isna(name) or pd.isna(code):
                            skipped_count += 1
                            logger.warning(f"Row {index} skipped: Missing Name or Product Code.")
                            continue
                        if pd.isna(translated_name):
                            translated_name = ""
                        # Handle Formulation
                        formulation_name = row.get('Formulation')
                        formulation_id = None
                        if formulation_name and isinstance(formulation_name, str):
                            formulation = self.session.query(Formulation).filter_by(name=formulation_name.strip()).first()
                            if not formulation:
                                # Optionally create the formulation
                                formulation = Formulation(name=formulation_name.strip())
                                self.session.add(formulation)
                                self.session.commit()  # Commit to get the new ID
                            formulation_id = formulation.id

                        # Handle Category
                        category_name = row.get('Category')
                        category_id = None
                        if category_name and isinstance(category_name, str):
                            category = self.session.query(Category).filter_by(name=category_name.strip()).first()
                            if not category:
                                # Optionally create the category
                                category = Category(name=category_name.strip())
                                self.session.add(category)
                                self.session.commit()  # Commit to get the new ID
                            category_id = category.id

                        purchase_price_pack = float(row.get('Purchase Price per Pack (RS)', 0.0))
                        sale_price_pack = float(row.get('Sale Price per Pack (RS)', 0.0))
                        pack_size = int(row.get('Pack Size', 1))
                        stock_pack = int(float(row.get('Stock (Packs)', 0.0)))
                        stock_single = int(float(row.get('Stock (Singles)', 0.0)))
                        supplier_name = row.get('Suppliers') if 'Suppliers' in df.columns else None

                        if pack_size <= 0:
                            pack_size = 1

                        single_purchase_price = purchase_price_pack / pack_size if pack_size > 0 else 0.0
                        single_sale_price = sale_price_pack / pack_size if pack_size > 0 else 0.0
                        profit = single_sale_price - single_purchase_price

                        if stock_single >= pack_size and pack_size > 0:
                            extra_packs = stock_single // pack_size
                            remainder_singles = stock_single % pack_size
                            stock_pack += extra_packs
                            stock_single = remainder_singles

                        existing_product = self.session.query(Product).filter_by(code=code).first()
                        if existing_product:
                            skipped_count += 1
                            logger.warning(f"Row {index} skipped: Duplicate Product Code '{code}'.")
                            continue

                        product = Product(
                            name=name,
                            code=code,
                            translated_name=translated_name,
                            purchase_price_pack=purchase_price_pack,
                            sale_price_pack=sale_price_pack,
                            pack_size=pack_size,
                            purchase_price_single=single_purchase_price,
                            sale_price_single=single_sale_price,
                            profit=profit,
                            stock_pack=stock_pack,
                            stock_single=stock_single,
                            min_stock_level=10,
                            formulation_id=formulation_id,
                            category_id=category_id,
                        )

                        if supplier_name and isinstance(supplier_name, str):
                            supplier = self.session.query(Supplier).filter_by(name=supplier_name.strip()).first()
                            if supplier:
                                product.suppliers.append(supplier)
                            else:
                                skipped_count += 1
                                logger.warning(f"Row {index} skipped:  Company '{supplier_name}' not found.")
                                continue

                        self.session.add(product)
                        imported_count += 1
                    except (ValueError, TypeError) as ve:
                        skipped_count += 1
                        logger.warning(f"Row {index} skipped due to ValueError or Type Error: {ve}")
                    except SQLAlchemyError as e:
                        skipped_count += 1
                        self.session.rollback()
                        logger.exception(f"SQLAlchemyError at row {index}: {e}")
                    except Exception as e:
                        skipped_count += 1
                        logger.exception(f"Unexpected error at row {index}: {e}")

                try:
                    self.session.commit()
                    QMessageBox.information(
                        self, "Import Completed",
                        f"Successfully imported {imported_count} products.\nSkipped {skipped_count} products due to errors."
                    )
                    logger.info(f"Import Completed: {imported_count} imported, {skipped_count} skipped.")
                    self.data_changed.emit()
                    self.load_inventory()
                except SQLAlchemyError:
                    self.session.rollback()
                    QMessageBox.critical(self, "Import Error", "Failed to commit imported products to the database.")
                    logger.exception("Failed to commit imported products to the database.")
                except Exception as e:
                    self.session.rollback()
                    QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
                    logger.exception(f"Unexpected error during commit after import: {e}")

            except FileNotFoundError:
                QMessageBox.critical(self, "File Not Found", "The selected file was not found.")
                logger.error(f"FileNotFoundError: The selected file was not found: {file_name}")
            except pd.errors.EmptyDataError:
                QMessageBox.warning(self, "Import Error", "The selected file is empty.")
                logger.warning(f"Import Error: The selected file is empty: {file_name}")
            except pd.errors.ParserError:
                QMessageBox.warning(self, "Import Error", "Failed to parse the selected file. Please check the file format.")
                logger.warning(f"Import Error: Failed to parse the selected file: {file_name}")
            except Exception as e:
                self.session.rollback()
                QMessageBox.critical(self, "Import Error", f"An unexpected error occurred: {e}")
                logger.exception(f"Unexpected error in import_products: {e}")

    def export_products(self):
        options = QFileDialog.Options()
        file_name, _ = QFileDialog.getSaveFileName(
            self, "Export Products", "", "CSV Files (*.csv);;Excel Files (*.xlsx)", options=options
        )
        if file_name:
            try:
                products = self.session.query(Product).all()
                data = []
                for p in products:
                    data.append({
                        "ID": p.id,
                        "Product Code": p.code,
                        "Name": p.name,
                        "Code":p.translated_name,
                        "Formulation": p.formulation.name if p.formulation else "N/A",
                        "Category": p.category.name if p.category else "N/A",
                        "Purchase Price per Pack (RS)": p.purchase_price_pack,
                        "Sale Price per Pack (RS)": p.sale_price_pack,
                        "Purchase Price per Single (RS)": p.purchase_price_single,
                        "Sale Price per Single (RS)": p.sale_price_single,
                        "Profit (RS)": p.profit,
                        "Pack Size": p.pack_size,
                        "Stock (Packs)": p.stock_pack,
                        "Stock (Singles)": p.stock_single,
                        "Total Units": (p.stock_pack * p.pack_size) + p.stock_single,
                        "Min Stock": p.min_stock_level,
                        "Shelf": p.shelf.location_code if p.shelf else "N/A",
                        "Suppliers": ", ".join([s.name for s in p.suppliers]) if p.suppliers else "N/A"
                    })
                df = pd.DataFrame(data)
                if file_name.endswith('.csv'):
                    df.to_csv(file_name, index=False)
                elif file_name.endswith('.xlsx'):
                    df.to_excel(file_name, index=False)
                else:
                    QMessageBox.warning(self, "File Formulation Error", "Unsupported file Formulation.")
                    logger.warning(f"Unsupported file Formulation attempted for export: {file_name}")
                    return
                QMessageBox.information(
                    self, "Success", "Products exported successfully."
                )
                logger.info(f"Products exported successfully to {file_name}.")
            except PermissionError:
                QMessageBox.critical(self, "Export Error", "Permission denied. Please close the file if it's open and try again.")
                logger.error(f"PermissionError: Permission denied while exporting to {file_name}.")
            except FileNotFoundError:
                QMessageBox.critical(self, "File Not Found", "The specified path was not found.")
                logger.error(f"FileNotFoundError: The specified path was not found: {file_name}")
            except SQLAlchemyError:
                QMessageBox.critical(self, "Database Error", "Failed to export products due to a database error.")
                logger.exception("SQLAlchemyError: Failed to export products due to a database error.")
            except Exception as e:
                QMessageBox.critical(self, "Export Error", f"An unexpected error occurred: {e}")
                logger.exception(f"Unexpected error in export_products: {e}")

    def bulk_increase_price(self):
        selected_rows = set()
        for item in self.inventory_table.selectedItems():
            selected_rows.add(item.row())

        if not selected_rows:
            QMessageBox.warning(self, "No Selection", "Please select at least one product to increase its price.")
            return

        percentage, ok = QInputDialog.getDouble(
            self, "Increase Price", "Enter percentage to increase sale prices:", min=0.0, decimals=2
        )
        if ok:
            try:
                for row in selected_rows:
                    product_id_item = self.inventory_table.item(row, 0)
                    if not product_id_item:
                        logger.warning(f"No product ID found at row {row}. Skipping.")
                        continue
                    product_id = int(product_id_item.text())
                    product = self.session.query(Product).get(product_id)
                    if product:
                        product.sale_price_pack += (product.sale_price_pack * percentage / 100)
                        product.sale_price_single += (product.sale_price_single * percentage / 100)
                        product.profit = product.sale_price_single - product.purchase_price_single
                        # Update table items
                        self.inventory_table.item(row, 7).setText(f"RS {product.purchase_price_single:.2f}")
                        self.inventory_table.item(row, 8).setText(f"RS {product.sale_price_single:.2f}")
                        self.inventory_table.item(row, 9).setText(f"RS {product.profit:.2f}")
                self.session.commit()
                QMessageBox.information(self, "Success", f"Successfully increased sale prices by {percentage}%.")
                logger.info(f"Successfully increased sale prices by {percentage}%.")
                self.data_changed.emit()
                self.load_inventory()
            except SQLAlchemyError:
                self.session.rollback()
                QMessageBox.critical(self, "Database Error", "Failed to increase prices due to a database error.")
                logger.exception("SQLAlchemyError: Failed to increase prices due to a database error.")
            except Exception as e:
                self.session.rollback()
                QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
                logger.exception(f"Unexpected error in bulk_increase_price: {e}")

    def bulk_decrease_price(self):
        selected_rows = set()
        for item in self.inventory_table.selectedItems():
            selected_rows.add(item.row())

        if not selected_rows:
            QMessageBox.warning(self, "No Selection", "Please select at least one product to decrease its price.")
            return

        percentage, ok = QInputDialog.getDouble(
            self, "Decrease Price", "Enter percentage to decrease sale prices:", min=0.0, decimals=2
        )
        if ok:
            try:
                for row in selected_rows:
                    product_id_item = self.inventory_table.item(row, 0)
                    if not product_id_item:
                        logger.warning(f"No product ID found at row {row}. Skipping.")
                        continue
                    product_id = int(product_id_item.text())
                    product = self.session.query(Product).get(product_id)
                    if product:
                        product.sale_price_pack -= (product.sale_price_pack * percentage / 100)
                        product.sale_price_single -= (product.sale_price_single * percentage / 100)
                        # Ensure prices do not go negative
                        product.sale_price_pack = max(product.sale_price_pack, 0.0)
                        product.sale_price_single = max(product.sale_price_single, 0.0)
                        product.profit = product.sale_price_single - product.purchase_price_single
                        # Update table items
                        self.inventory_table.item(row, 7).setText(f"RS {product.purchase_price_single:.2f}")
                        self.inventory_table.item(row, 8).setText(f"RS {product.sale_price_single:.2f}")
                        self.inventory_table.item(row, 9).setText(f"RS {product.profit:.2f}")
                self.session.commit()
                QMessageBox.information(self, "Success", f"Successfully decreased sale prices by {percentage}%.")
                logger.info(f"Successfully decreased sale prices by {percentage}%.")
                self.data_changed.emit()
                self.load_inventory()
            except SQLAlchemyError:
                self.session.rollback()
                QMessageBox.critical(self, "Database Error", "Failed to decrease prices due to a database error.")
                logger.exception("SQLAlchemyError: Failed to decrease prices due to a database error.")
            except Exception as e:
                self.session.rollback()
                QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")
                logger.exception(f"Unexpected error in bulk_decrease_price: {e}")


