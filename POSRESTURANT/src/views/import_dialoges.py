"""
import_dialogue.py

This module defines the ImportProductTab widget which allows bulk import of products 
from warehouses. It features a modern, professional UI with custom styles, clear color 
schemes, and improved focus management. Pressing Enter in the product field will auto‑
select the product details and move focus to the quantity field.
"""

import logging
from functools import partial

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,QComboBox,
    QTableWidgetItem, QMessageBox, QLineEdit, QDoubleSpinBox, QCompleter, QInputDialog
)
from PyQt5.QtCore import Qt, QStringListModel, QSizeF
from PyQt5.QtGui import QFont, QTextDocument
from PyQt5.QtPrintSupport import QPrinter, QPrinterInfo

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import func
from models import Warehouse, WarehouseProduct, Product  # Ensure these are defined in your models module

# Configure logger
logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(
        filename='import_dialogue.log',
        level=logging.DEBUG,
        format='%(asctime)s %(levelname)s:%(name)s:%(message)s'
    )


class ImportProductTab(QWidget):
    """
    A widget to bulk import products from warehouses.

    - Only displays products that have available stock in a warehouse.
    - Uses a case-insensitive product search.
    - After entering the product name (and pressing Enter), it auto-selects the warehouse with the highest stock,
      updates available stock, enables quantity and unit type fields, and moves focus to the quantity widget.
    - Contains buttons to add rows, process imports, and process & print the receipt.
    """

    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.imported_items = []  # To record successful import details for receipt printing.
        self.init_ui()

    def init_ui(self):
        # Apply a custom stylesheet for a professional look.
        self.setStyleSheet("""
            QWidget {
                background-color: #ffff;
                font-family: 'Segoe UI', sans-serif;
                color: #333;
            }
            QTableWidget {
                background-color: #ffffff;
                border: 1px solid #ccc;
            }
            QHeaderView::section {
                background-color: #2C3E50;
                color: white;
                padding: 4px;
                border: none;
            }
            QLineEdit, QDoubleSpinBox, QComboBox {
                background-color: #ffffff;
                border: 1px solid #ccc;
                padding: 4px;
                font-size: 11pt;
            }
            QPushButton {
                background-color: #2C3E50;
                color: white;
                border: none;
                padding: 8px 12px;
                border-radius: 4px;
                font-size: 11pt;
            }
            QPushButton:hover {
                background-color: #005b9f;
            }
            QPushButton:disabled {
                background-color: #b0c4de;
            }
        """)

        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        # Create the table for import rows
        self.product_table = QTableWidget()
        self.product_table.setColumnCount(6)
        self.product_table.setHorizontalHeaderLabels([
            "Product", "Warehouse", "Available Stock", "Import Quantity", "Unit Type", "Action"
        ])
        self.product_table.horizontalHeader().setStretchLastSection(True)
       # self.product_table.horizontalHeader().setSectionResizeMode(QTableWidget.Stretch)
        main_layout.addWidget(self.product_table)

        # Buttons layout
        buttons_layout = QHBoxLayout()
        self.btn_add_row = QPushButton("Add Row")
        self.btn_add_row.clicked.connect(self.add_import_row)
        buttons_layout.addWidget(self.btn_add_row)

        self.btn_import = QPushButton("Process Import")
        self.btn_import.clicked.connect(self.import_products)
        buttons_layout.addWidget(self.btn_import)

        self.btn_process_print = QPushButton("Process & Print")
        self.btn_process_print.clicked.connect(self.process_and_print)
        buttons_layout.addWidget(self.btn_process_print)

        self.btn_print = QPushButton("Print Receipt")
        self.btn_print.clicked.connect(self.print_receipt)
        buttons_layout.addWidget(self.btn_print)

        buttons_layout.addStretch()
        main_layout.addLayout(buttons_layout)

        # Add one initial row
        self.add_import_row()

    def add_import_row(self):
        """
        Adds a new row to the table.
        The row contains:
          - Product input (with auto-completion).
          - Warehouse (auto-populated and read-only).
          - Available stock (read-only).
          - Import quantity (numeric input).
          - Unit type (dropdown).
          - Action (remove row button).
        """
        row_position = self.product_table.rowCount()
        self.product_table.insertRow(row_position)
        logger.debug(f"Adding row at position {row_position}.")

        # Column 0: Product input
        product_input = QLineEdit()
        product_input.setPlaceholderText("Type product name and press Enter")
        self.product_table.setCellWidget(row_position, 0, product_input)
        product_input.returnPressed.connect(partial(self.on_product_entered, row=row_position))

        # Set up auto-completion from products available in warehouses
        completer = QCompleter(self)
        product_names = self.get_product_names()
        model = QStringListModel(product_names)
        completer.setModel(model)
        completer.setFilterMode(Qt.MatchContains)
        product_input.setCompleter(completer)

        # Column 1: Warehouse (read-only)
        warehouse_item = QTableWidgetItem("")
        warehouse_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
        self.product_table.setItem(row_position, 1, warehouse_item)

        # Column 2: Available Stock (read-only)
        available_stock_item = QTableWidgetItem("0")
        available_stock_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
        self.product_table.setItem(row_position, 2, available_stock_item)

        # Column 3: Import Quantity
        quantity_input = QDoubleSpinBox()
        quantity_input.setMinimum(0.0)
        quantity_input.setMaximum(1000000.0)
        quantity_input.setDecimals(2)
        quantity_input.setValue(0.00)
        quantity_input.setEnabled(False)  # Enable after valid product selection
        quantity_input.valueChanged.connect(partial(self.on_quantity_changed, row=row_position))
        self.product_table.setCellWidget(row_position, 3, quantity_input)

        # Column 4: Unit Type
        unit_type_combo = QComboBox()
        unit_type_combo.addItems(["Pack", "Single"])
        unit_type_combo.setEnabled(False)
        self.product_table.setCellWidget(row_position, 4, unit_type_combo)

        # Column 5: Action - Remove row button
        remove_button = QPushButton("Remove")
        remove_button.clicked.connect(partial(self.remove_row, row=row_position))
        self.product_table.setCellWidget(row_position, 5, remove_button)

    def get_product_names(self):
        """
        Retrieves names of products that are available in at least one warehouse.
        """
        try:
            subq = self.session.query(WarehouseProduct.product_id).filter(WarehouseProduct.stock > 0).distinct().subquery()
            products = self.session.query(Product).filter(Product.id.in_(subq)).all()
            return [product.name for product in products]
        except SQLAlchemyError as e:
            logger.exception(f"Error fetching product names: {e}")
            return []

    def on_product_entered(self, row):
        """
        Triggered when Enter is pressed in the product field.
        - Performs a case-insensitive lookup.
        - Finds all warehouses where the product is available.
        - Automatically selects the warehouse with the highest stock.
        - Updates the Warehouse and Available Stock columns.
        - Enables the quantity and unit type inputs and moves focus to quantity.
        """
        try:
            product_input = self.product_table.cellWidget(row, 0)
            product_name = product_input.text().strip()
            if not product_name:
                QMessageBox.warning(self, "Input Error", "Please enter a product name.")
                return

            # Case-insensitive search
            product = self.session.query(Product).filter(func.lower(Product.name) == product_name.lower()).first()
            if not product:
                QMessageBox.warning(self, "Not Found", f"Product '{product_name}' not found.")
                self.product_table.item(row, 1).setText("")
                self.product_table.item(row, 2).setText("0")
                return

            # Find warehouse records with available stock for this product
            warehouse_products = self.session.query(WarehouseProduct).filter(
                WarehouseProduct.product_id == product.id,
                WarehouseProduct.stock > 0
            ).all()
            if not warehouse_products:
                QMessageBox.warning(self, "Not Available",
                                    f"Product '{product_name}' is not available in any warehouse.")
                self.product_table.item(row, 1).setText("N/A")
                self.product_table.item(row, 2).setText("0")
                return

            # Auto-select the warehouse with the highest stock
            selected_wp = max(warehouse_products, key=lambda wp: wp.stock)
            warehouse_obj = self.session.query(Warehouse).filter_by(id=selected_wp.warehouse_id).first()
            warehouse_name = warehouse_obj.name if warehouse_obj else "N/A"

            # Update UI fields
            self.product_table.item(row, 1).setText(warehouse_name)
            self.product_table.item(row, 2).setText(str(selected_wp.stock))
            # Store warehouse id using UserRole data for later use
            self.product_table.item(row, 1).setData(Qt.UserRole, selected_wp.warehouse_id)

            # Enable Quantity and Unit Type fields and set focus to quantity
            quantity_input = self.product_table.cellWidget(row, 3)
            unit_type_combo = self.product_table.cellWidget(row, 4)
            quantity_input.setEnabled(True)
            unit_type_combo.setEnabled(True)
            quantity_input.setFocus()
        except SQLAlchemyError as e:
            logger.exception(f"Database error in on_product_entered for row {row}: {e}")
            QMessageBox.critical(self, "Database Error", f"An error occurred: {str(e)}")
        except Exception as e:
            logger.exception(f"Unexpected error in on_product_entered for row {row}: {e}")
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {str(e)}")

    def on_quantity_changed(self, value, row):
        """
        Updates the available stock display as the user enters a quantity.
        Ensures that the entered quantity does not exceed the available stock.
        """
        try:
            quantity_input = self.product_table.cellWidget(row, 3)
            available_stock_item = self.product_table.item(row, 2)
            warehouse_id = self.product_table.item(row, 1).data(Qt.UserRole)
            product_input = self.product_table.cellWidget(row, 0)
            product_name = product_input.text().strip()

            if not warehouse_id or not product_name:
                return

            product = self.session.query(Product).filter(func.lower(Product.name) == product_name.lower()).first()
            if not product:
                return

            warehouse_product = self.session.query(WarehouseProduct).filter_by(
                warehouse_id=warehouse_id,
                product_id=product.id
            ).first()
            if not warehouse_product:
                return

            if value > warehouse_product.stock:
                QMessageBox.warning(self, "Stock Error", "Requested quantity exceeds available stock!")
                quantity_input.setValue(warehouse_product.stock)
                available_stock_item.setText("0")
            else:
                available_stock_item.setText(str(warehouse_product.stock - value))
        except Exception as e:
            logger.exception(f"Error updating quantity for row {row}: {e}")

    def remove_row(self, row):
        """
        Removes the row at the specified index.
        """
        logger.debug(f"Removing row {row}.")
        self.product_table.removeRow(row)

    def import_products(self):
        """
        Processes the import:
          - For each valid row, deducts the imported quantity from warehouse stock.
          - Updates the shop's stock (using fields such as stock_pack or stock_single).
          - Records details for receipt printing.
        """
        self.imported_items.clear()
        try:
            for row in range(self.product_table.rowCount()):
                product_input = self.product_table.cellWidget(row, 0)
                warehouse_item = self.product_table.item(row, 1)
                available_stock_item = self.product_table.item(row, 2)
                quantity_input = self.product_table.cellWidget(row, 3)
                unit_type_combo = self.product_table.cellWidget(row, 4)

                product_name = product_input.text().strip()
                quantity_to_import = quantity_input.value()
                unit_type = unit_type_combo.currentText()
                warehouse_id = warehouse_item.data(Qt.UserRole)
                warehouse_name = warehouse_item.text().strip()

                if not warehouse_id or not product_name or quantity_to_import <= 0:
                    continue

                product = self.session.query(Product).filter(func.lower(Product.name) == product_name.lower()).first()
                if not product:
                    QMessageBox.warning(self, "Not Found", f"Product '{product_name}' not found.")
                    continue

                warehouse_product = self.session.query(WarehouseProduct).filter_by(
                    warehouse_id=warehouse_id,
                    product_id=product.id
                ).first()
                if not warehouse_product:
                    QMessageBox.warning(
                        self, "Stock Error",
                        f"Product '{product_name}' is not available in warehouse '{warehouse_name}'."
                    )
                    continue

                if warehouse_product.stock < quantity_to_import:
                    QMessageBox.warning(
                        self, "Stock Error",
                        f"Not enough stock for '{product_name}' in warehouse '{warehouse_name}'. Available: {warehouse_product.stock}, Requested: {quantity_to_import}."
                    )
                    continue

                # Update warehouse stock
                warehouse_product.stock -= quantity_to_import

                # Update shop's stock (assumes product.stock_pack and product.stock_single exist)
                if unit_type == "Pack":
                    product.stock_pack += quantity_to_import
                else:
                    product.stock_single += quantity_to_import

                # Record details for receipt printing
                self.imported_items.append({
                    "product_name": product.name,
                    "quantity": quantity_to_import,
                    "unit_type": unit_type,
                    "warehouse_name": warehouse_name
                })

            self.session.commit()
            logger.info("Products imported successfully.")
            QMessageBox.information(self, "Success", "Products imported successfully!")
        except SQLAlchemyError as e:
            self.session.rollback()
            logger.exception(f"Database error during import: {e}")
            QMessageBox.critical(self, "Database Error", f"An error occurred: {str(e)}")
        except Exception as e:
            self.session.rollback()
            logger.exception(f"Unexpected error during import: {e}")
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {str(e)}")

    def process_and_print(self):
        """
        Shortcut that processes the import and then prints the receipt.
        """
        self.import_products()
        if self.imported_items:
            self.print_receipt()

    def print_receipt(self):
        """
        Generates and sends an HTML receipt to the printer.
        The receipt lists each imported product with quantity, unit type, and warehouse.
        """
        if not self.imported_items:
            QMessageBox.information(self, "No Data", "No import records available to print receipt.")
            return

        try:
            html = """
            <html>
            <head>
                <style>
                    body {
                        font-family: 'Arial', sans-serif;
                        padding: 10px;
                        color: #333;
                    }
                    .header {
                        text-align: center;
                        border-bottom: 2px solid #2C3E50;
                        padding-bottom: 10px;
                        margin-bottom: 10px;
                    }
                    .header h2 {
                        margin: 0;
                        font-size: 18pt;
                        color: #2C3E50;
                    }
                    .details table {
                        width: 100%;
                        border-collapse: collapse;
                    }
                    .details th, .details td {
                        border: 1px solid #ccc;
                        padding: 5px;
                        text-align: left;
                        font-size: 10pt;
                    }
                    .details th {
                        background-color: #f0f0f0;
                    }
                    .footer {
                        text-align: center;
                        margin-top: 15px;
                        border-top: 1px dashed #ccc;
                        padding-top: 5px;
                        font-size: 6pt;
                        color: #777;
                    }
                </style>
            </head>
            <body>
                <div class="header">
                    <h2>Khadim Karyana Store</h2>
                </div>
                <div class="details">
                    <table>
                        <tr>
                            <th>Product</th>
                            <th>Quantity</th>
                            <th>Unit Type</th>
                            <th>Warehouse</th>
                        </tr>
            """
            for item in self.imported_items:
                html += f"""
                        <tr>
                            <td>{item['product_name']}</td>
                            <td>{item['quantity']}</td>
                            <td>{item['unit_type']}</td>
                            <td>{item['warehouse_name']}</td>
                        </tr>
                """
            html += """
                    </table>
                </div>
                <div class="footer">
                    <p>*****************************</p>
                </div>
            </body>
            </html>
            """

            doc = QTextDocument()
            doc.setHtml(html)

            printer = QPrinter(QPrinter.HighResolution)
            printer_info = QPrinterInfo()
            default_printer_name = printer_info.defaultPrinterName()

            if not default_printer_name:
                available_printers = [p.printerName() for p in printer_info.availablePrinters()]
                if not available_printers:
                    QMessageBox.critical(self, "Printer Error", "No printers available.")
                    return
                selected_printer, ok = QInputDialog.getItem(
                    self, "Select Printer", "Choose a printer:", available_printers, 0, False
                )
                if not ok:
                    return
                printer.setPrinterName(selected_printer)
            else:
                printer.setPrinterName(default_printer_name)

            # Set a custom paper size for receipt (e.g., 80mm x 300mm)
            width_mm = 80
            height_mm = 300
            width_pt = width_mm / 25.4 * 72
            height_pt = height_mm / 25.4 * 72
            printer.setPageSize(QPrinter.Custom)
            printer.setPaperSize(QSizeF(width_pt, height_pt), QPrinter.Point)
            doc.setPageSize(QSizeF(width_pt, height_pt))

            printer.setPageMargins(5, 5, 5, 5, QPrinter.Point)
            printer.setFullPage(True)
            doc.print_(printer)

            QMessageBox.information(self, "Printed", f"Receipt sent to printer '{printer.printerName()}'.")
        except Exception as e:
            logger.exception(f"Error printing receipt: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred while printing the receipt:\n{e}")



