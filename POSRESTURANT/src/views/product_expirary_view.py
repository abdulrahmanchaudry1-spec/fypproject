from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QComboBox, QLabel, QTableWidget,
    QTableWidgetItem, QPushButton, QMessageBox, QHeaderView, QWidget
)
from PyQt5.QtWidgets import QFileDialog, QMessageBox
from reportlab.lib.pagesizes import letter, landscape
from reportlab.pdfgen import canvas
import os
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon, QFont,QIntValidator
from datetime import datetime
from sqlalchemy import and_
import logging
from sqlalchemy import func
from models import Product
from dateutil.relativedelta import relativedelta

class ProductExpiryView(QDialog):
    def __init__(self, session, main_window):
        super().__init__()
        self.session = session
        self.main_window = main_window
        self.setWindowTitle("Product Expiry Viewer")
        self.setWindowIcon(QIcon('src/views/pics/ur.ico'))  # Set your icon path
        self.setMinimumSize(850, 600)
        self.setup_styles()
        self.init_ui()

    def setup_styles(self):
        # Global style sheet for the dialog and widgets.
        self.setStyleSheet("""
            QDialog {
                background-color: #f9f9f9;
            }
            QLabel {
                font-size: 15px;
                font-weight: 600;
                color: #333;
            }
            QComboBox {
                padding: 6px 8px;
                border: 1px solid #ccc;
                border-radius: 4px;
                font-size: 14px;
                color: #333;
                background-color: #fff;
            }
            QComboBox::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 20px;
                border-left-width: 1px;
                border-left-color: darkgray;
                border-left-style: solid;
                border-top-right-radius: 3px;
                border-bottom-right-radius: 3px;
            }
            QPushButton {
                padding: 8px 16px;
                border: none;
                border-radius: 4px;
                background-color: #2C3E50;
                color: white;
                font-size: 14px;
                min-width: 80px;
            }
            QPushButton:hover {
                background-color: #3a506b;
            }
            QTableWidget {
                background-color: #fff;
                alternate-background-color: #f1f1f1;
                border: 1px solid #ddd;
                font-size: 14px;
                color: #444;
            }
            QHeaderView::section {
                background-color: #2C3E50;
                color: white;
                padding: 6px;
                border: 0px;
                font-size: 14px;
            }
        """)

    def init_ui(self):
        # Main layout
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)

        # Top filter section layout
        filter_widget = QWidget()
        filter_layout = QHBoxLayout(filter_widget)
        filter_layout.setContentsMargins(0, 0, 0, 0)
        filter_layout.setSpacing(10)

        # Label for expiry filter
        expiry_label = QLabel("Select Expiry (in months):")
        expiry_label.setFont(QFont("Arial", 12, QFont.Bold))
        filter_layout.addWidget(expiry_label, alignment=Qt.AlignVCenter)

        # ComboBox for selecting expiry months
        self.month_combo = QComboBox()
        self.month_combo.setObjectName("month_combo")
        self.month_combo.setFont(QFont("Arial", 12))

        # Add valid months (1-12) to ComboBox
        self.month_combo.addItems([str(i) for i in range(0, 13)])
        
        # Add a validator to ensure only numbers between 1 and 12 are entered
        self.month_combo.setValidator(QIntValidator(0, 12, self.month_combo))
        
        # Connect the signal to the slot method
        self.month_combo.currentIndexChanged.connect(self.filter_products_by_expiry)
        filter_layout.addWidget(self.month_combo, alignment=Qt.AlignVCenter)
        
    # Initial filtering call to populate the table with the default selection
    

        # Reset Filter Button
        self.reset_button = QPushButton("Reset Filter")
        self.reset_button.setFont(QFont("Arial", 12))
        self.reset_button.clicked.connect(self.reset_filter)
        filter_layout.addWidget(self.reset_button, alignment=Qt.AlignVCenter)
        # Add a button for generating the PDF
        self.generate_pdf_button = QPushButton("Generate PDF")
        self.generate_pdf_button.setFont(QFont("Arial", 12))
        self.generate_pdf_button.clicked.connect(self.generate_pdf)
        filter_layout.addWidget(self.generate_pdf_button, alignment=Qt.AlignVCenter)

        filter_layout.addStretch()  # Push items to the left

        # Add filter section to main layout
        main_layout.addWidget(filter_widget)

        # Table widget to display products
        self.table_widget = QTableWidget()
        self.table_widget.setColumnCount(6)
        self.table_widget.setHorizontalHeaderLabels(
            ["Product Name", "Code", "Category", "Supplier", "Expiry Date", "Stock"]
        )
        self.table_widget.verticalHeader().setVisible(False)
        self.table_widget.setAlternatingRowColors(True)
        self.table_widget.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table_widget.setSelectionBehavior(QTableWidget.SelectRows)
        self.table_widget.setSelectionMode(QTableWidget.SingleSelection)
        self.table_widget.horizontalHeader().setStretchLastSection(True)
        self.table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        main_layout.addWidget(self.table_widget)

        self.setLayout(main_layout)
        # Initial filtering call to populate table with default selection
        self.filter_products_by_expiry()

    def reset_filter(self):
        """Reset the filter to default value and update the table."""
        self.month_combo.setCurrentIndex(0)  # Reset to first item ("6")
        self.filter_products_by_expiry()

    def get_filtered_products_data(self):
        """Extract the filtered product data (name, company, quantity, expiry date) from the table."""
        filtered_products = []
        row_count = self.table_widget.rowCount()

        for row in range(row_count):
            product_name = self.table_widget.item(row, 0).text()
            company_name = self.table_widget.item(row, 3).text()  # Assuming supplier as company
            quantity = self.table_widget.item(row, 5).text()  # Stock column
            expiry_date = self.table_widget.item(row, 4).text()  # Expiry Date column (formatted as YYYY-MM-DD)

            filtered_products.append({
                "product_name": product_name,
                "company_name": company_name,
                "quantity": quantity,
                "expiry_date": expiry_date
            })

        return filtered_products
    def generate_pdf(self):
        """Generate a PDF with product name, company, quantity, and expiry date in landscape format."""
        try:
            # Get the filtered products from the table
            filtered_products = self.get_filtered_products_data()

            if not filtered_products:
                QMessageBox.warning(self, "No Products", "No products found to generate PDF.")
                return

            # Prompt user for file save location and name
            file_path, _ = QFileDialog.getSaveFileName(self, "Save Product Expiry PDF", 
                                                    os.path.expanduser('~') + '/Documents', "PDF Files (*.pdf)")

            if not file_path:
                # If user cancels, do not proceed with PDF creation
                return

            # Ensure the file ends with .pdf
            if not file_path.endswith(".pdf"):
                file_path += ".pdf"

            # Create PDF with landscape layout
            c = canvas.Canvas(file_path, pagesize=landscape(letter))  # Landscape format
            width, height = landscape(letter)  # width and height in landscape format

            # Title
            c.setFont("Helvetica", 16)
            c.drawString(100, height - 50, "Product Expiry Details")

            # Column headers (adjusted for landscape)
            c.setFont("Helvetica", 12)
            c.drawString(50, height - 80, "Product Name")
            c.drawString(200, height - 80, "Company Name")
            c.drawString(400, height - 80, "Quantity")
            c.drawString(600, height - 80, "Expiry Date")

            # Data starting position
            y_position = height - 100

            for entry in filtered_products:
                # Draw product name
                c.drawString(50, y_position, entry["product_name"])
                # Draw company name
                c.drawString(200, y_position, entry["company_name"])
                # Draw quantity
                c.drawString(400, y_position, str(entry["quantity"]))
                # Draw expiry date
                c.drawString(600, y_position, entry["expiry_date"])
                # Move to next line
                y_position -= 20

            # Save the PDF
            c.save()
            QMessageBox.information(self, "Success", f"PDF saved at: {file_path}")

        except Exception as e:
            QMessageBox.critical(self, "Error", f"An error occurred while generating the PDF: {str(e)}")
    

    def filter_products_by_expiry(self):
        try:
            # Get the selected number of months from the ComboBox
            selected_months = int(self.month_combo.currentText())
            
            # If the selected_months is invalid or out of bounds, default to 6 months
            if selected_months < 0 or selected_months > 12:
                selected_months = 6  # Default to 6 months
            
        except ValueError:
            selected_months = 6  # Default to 6 months if parsing fails

        current_date = datetime.now().date()  # Get the current date (without time)

        # Calculate the target date by adding the selected number of months to the current date.
        target_date = current_date + relativedelta(months=+selected_months)
        
        # Debug print to verify the current_date and target_date
        print("Current Date:", current_date)
        print("Target Date:", target_date)
        
        # Query the database to get products whose expiry date falls within the range from current_date to target_date
        try:
            if selected_months == 0:
        # 0 منتخب ہونے کی صورت میں، ہم کرنٹ ڈیٹ سے پہلے کی تمام پراڈکٹس دکھائیں گے
                filtered_products = (
                    self.session.query(Product)
                    .filter(
                        Product.expiry_date.isnot(None),  # expiry_date موجود ہو
                        func.date(Product.expiry_date) < current_date  # جو کرنٹ تاریخ سے پہلے ایکسپائر ہوچکے ہوں
                    )
                    .all()
                )
            else :
                filtered_products = self.session.query(Product).filter(
                    and_(
                        func.date(Product.expiry_date) >= current_date,  # Ensure expiry date is after today
                        func.date(Product.expiry_date) <= target_date,   # Ensure expiry date is within the target date
                        Product.expiry_date.isnot(None)  # Exclude products without an expiry date
                    )
                ).all()

            # Debug: Check the number of filtered products
            print(f"Filtered Products Count: {len(filtered_products)}")
            self.show_filtered_products(filtered_products)
        except Exception as e:
            logging.error(f"Error querying products by expiry date: {e}")
            QMessageBox.critical(self, "Database Error", f"Error while fetching products: {e}")

    def show_filtered_products(self, filtered_products):
        self.table_widget.setRowCount(len(filtered_products))
        for row, product in enumerate(filtered_products):
            # Product Name
            self.table_widget.setItem(row, 0, QTableWidgetItem(product.name))
            # Code
            self.table_widget.setItem(row, 1, QTableWidgetItem(product.code))
            # Category
            category_text = product.category.name if product.category else "N/A"
            self.table_widget.setItem(row, 2, QTableWidgetItem(category_text))
            # Supplier (first supplier if exists)
            supplier_text = product.suppliers[0].name if product.suppliers else "No Supplier"
            self.table_widget.setItem(row, 3, QTableWidgetItem(supplier_text))
            # Expiry Date formatted as YYYY-MM-DD
            expiry_text = product.expiry_date.strftime("%Y-%m-%d")
            self.table_widget.setItem(row, 4, QTableWidgetItem(expiry_text))
            # Stock (as string)
            self.table_widget.setItem(row, 5, QTableWidgetItem(str(product.stock_pack)))


