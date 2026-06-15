import sys
from reportlab.lib.pagesizes import letter, landscape
import os
import logging
from datetime import date
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QDateEdit, QTableWidget, QTableWidgetItem, QMessageBox,
    QFileDialog, QHeaderView, QGroupBox, QGridLayout, QComboBox, QFrame,QCompleter,QLineEdit,QSizePolicy,
)
from PyQt5.QtCore import Qt, QDate, QStandardPaths
from PyQt5.QtPrintSupport import QPrinter, QPrintDialog
from models import CompanyDetails, Supplier, UnitTypeEnum
from sqlalchemy import func, or_
from sqlalchemy.orm import aliased

from models import (
    SessionLocal,
    Sale,
    SaleItem,
    PurchaseOrder,
    PurchaseOrderItem,
    Product,
    Customer,
    Vendor,  # Updated import
    Category,
    Expense,
    CreditTransaction,
    FastFoodOrder,
    FastFoodOrderItem,
    FastFoodMenuItem,
    FastFoodDeal,
    FastFoodCategory
)

import pandas as pd
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import mm

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.FileHandler('report_view.log')
handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


class SalesReportsView(QWidget):
    def __init__(self, session):
        super().__init__()
        self.session = session
        self.setWindowTitle("Advanced Sales and Purchase Reports")
        self.init_ui()

        screen = QApplication.primaryScreen()
        available_geometry = screen.availableGeometry()
        self.resize(int(available_geometry.width() * 0.9), int(available_geometry.height() * 0.9))
        self.move(
            (available_geometry.width() - self.width()) // 2,
            (available_geometry.height() - self.height()) // 2
        )

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setSpacing(20)
        main_layout.setContentsMargins(30, 30, 30, 30)
        self.setLayout(main_layout)

        self.setStyleSheet(
            """
            QWidget {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                background-color: #f0f2f5;
            }
            QLabel {
                color: #333;
                font-weight: bold;
            }
            QDateEdit, QComboBox {
                padding: 5px;
                border: 1px solid #ccc;
                border-radius: 4px;
                background-color: white;
                font-size: 14px;
                color: black;
            }
            QPushButton {
                background-color: #2A3B4C;
                color: white;
                border: none;
                padding: 12px 24px;
                border-radius: 5px;
                font-weight: bold;
                margin: 5px;
                min-width: 150px;
            }
            QPushButton:hover {
                background-color: #485c70;
            }
            QTableWidget {
                border: 1px solid #ccc;
                font-size: 14px;
                background-color: #fff;
                alternate-background-color: #f8f8f8;
            }
            QHeaderView::section {
                background-color: #343a40;
                color: white;
                font-weight: bold;
                font-size: 16px;
            }
            QFrame#summaryBox {
                background-color: #ffffff;
                border: 1px solid #dee2e6;
                border-radius: 8px;
                padding: 15px;
                
            }
            #summaryBox QLabel {
                font-size: 14px;
            }
            #summaryBox QLabel#valueLabel {
                font-size: 18px;
                font-weight: bold;
                color: #28a745;
            }
            """
        )

        title_label = QLabel("🍔 Restaurant Sales & Analytics Dashboard")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("font-size: 24px; color: #E74C3C; font-weight: bold;")
        main_layout.addWidget(title_label)

        # Report Selection
        report_selection_layout = QHBoxLayout()
        main_layout.addLayout(report_selection_layout)

        self.report_type_combo = QComboBox()
        self.report_type_combo.addItems([
            "Select Report Type",
            "🍽️ Fast Food Orders by Date",
            "👥 Fast Food Orders by Customer", 
            "🍕 Fast Food Orders by Menu Item",
            "🎯 Fast Food Orders by Category",
            "💳 Fast Food Orders by Payment Status",
            "📊 Fast Food Orders by Order Status",
            "🔥 Popular Menu Items",
            "💰 Revenue Analysis",
            "📈 Sales Trends",
            "🔄 Deal Performance",
            "📋 Traditional Sales by Date",
            "📋 Traditional Sales by Customer",
            "📋 Traditional Sales by Product",
            "📋 Traditional Sales by Category",
            "📦 Purchases by Date",
            "📦 Purchases by Customer",
            "📦 Purchases by Product",
            "📦 Inventory Report",
            "💳 Customer Credit Transactions",
            "💰 Expense Reports",
        ])
        self.report_type_combo.currentIndexChanged.connect(self.on_report_type_changed)
        report_selection_layout.addWidget(QLabel("Report Type:"))
        report_selection_layout.addWidget(self.report_type_combo)
        report_selection_layout.addStretch()

        # Filters group
        self.filters_group = QGroupBox("Filters")
        self.filters_layout = QGridLayout()
        self.filters_group.setLayout(self.filters_layout)
        main_layout.addWidget(self.filters_group)

        # Report Table
        self.report_table = QTableWidget()
        self.report_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.report_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.report_table.setSelectionMode(QTableWidget.SingleSelection)
        self.report_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        main_layout.addWidget(self.report_table)

        # Summary Boxes
        summary_layout = QHBoxLayout()
        main_layout.addLayout(summary_layout)

        self.summary_boxes = {}
        summary_info = [
            ("💰 Total Revenue:", "Rs. 0.00", "totalAmountLabel"),
            ("🧾 Total Cost:", "Rs. 0.00", "totalCostLabel"),
            ("📈 Total Profit:", "Rs. 0.00", "totalProfitLabel"),
            ("🎁 Total Discount:", "Rs. 0.00", "totalDiscountLabel"),
            ("🎯 Total Orders:", "0", "totalRecordsLabel"),
            ("🍽️ Avg Order Value:", "Rs. 0.00", "avgOrderValueLabel"),
        ]
        for label_text, initial_value, object_name in summary_info:
            self.create_summary_box(summary_layout, label_text, initial_value, object_name)

        # Export Buttons
        export_layout = QHBoxLayout()
        main_layout.addLayout(export_layout)

        self.btn_generate_report = QPushButton("Generate Report")
        self.btn_generate_report.clicked.connect(self.generate_report)
        export_layout.addWidget(self.btn_generate_report)

        self.btn_export_excel = QPushButton("Export to Excel")
        self.btn_export_excel.clicked.connect(self.export_to_excel)
        export_layout.addWidget(self.btn_export_excel)

        self.btn_export_pdf = QPushButton("Export to PDF")
        self.btn_export_pdf.clicked.connect(self.export_to_pdf)
        export_layout.addWidget(self.btn_export_pdf)

        self.btn_print = QPushButton("Print Report")
        self.btn_print.clicked.connect(self.print_report)
        export_layout.addWidget(self.btn_print)

        export_layout.addStretch()

    def create_summary_box(self, parent_layout, label_text, initial_value, label_object_name):
        frame = QFrame()
        frame.setObjectName("summaryBox")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(10, 10, 10, 10)

        label = QLabel(label_text)
        layout.addWidget(label)

        value_label = QLabel(initial_value)
        value_label.setObjectName(label_object_name)
        value_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(value_label)

        parent_layout.addWidget(frame)
        self.summary_boxes[label_object_name] = value_label

    def update_summary_boxes(self, total_amount=0.0, total_discount=0.0, total_profit=0.0, total_records=0, total_cost=0.0):
        """Update summary boxes with restaurant-specific metrics"""
        self.summary_boxes["totalAmountLabel"].setText(f"Rs. {total_amount:.2f}")
        self.summary_boxes["totalRecordsLabel"].setText(str(total_records))
        # Total cost + profit (used heavily for fast food)
        if "totalCostLabel" in self.summary_boxes:
            self.summary_boxes["totalCostLabel"].setText(f"Rs. {float(total_cost or 0.0):.2f}")
        if "totalProfitLabel" in self.summary_boxes:
            self.summary_boxes["totalProfitLabel"].setText(f"Rs. {float(total_profit or 0.0):.2f}")
        # Total discount
        if "totalDiscountLabel" in self.summary_boxes:
            self.summary_boxes["totalDiscountLabel"].setText(f"Rs. {float(total_discount or 0.0):.2f}")
        # Average order value
        avg_order_value = total_amount / total_records if total_records > 0 else 0.0
        if "avgOrderValueLabel" in self.summary_boxes:
            self.summary_boxes["avgOrderValueLabel"].setText(f"Rs. {avg_order_value:.2f}")

    def on_report_type_changed(self, index):
        # Clear existing filters
        for i in reversed(range(self.filters_layout.count())):
            w = self.filters_layout.itemAt(i).widget()
            if w:
                w.setParent(None)

        report_type = self.report_type_combo.currentText()

        # Fast Food Restaurant Reports
        if report_type in [
            "🍽️ Fast Food Orders by Date", "👥 Fast Food Orders by Customer", 
            "🍕 Fast Food Orders by Menu Item", "🎯 Fast Food Orders by Category",
            "💳 Fast Food Orders by Payment Status", "📊 Fast Food Orders by Order Status"
        ]:
            self.add_date_filters()
            if report_type == "👥 Fast Food Orders by Customer":
                self.add_customer_filter()
            if report_type == "🍕 Fast Food Orders by Menu Item":
                self.add_menu_item_filter()
            if report_type == "🎯 Fast Food Orders by Category":
                self.add_menu_category_filter()
            if report_type == "💳 Fast Food Orders by Payment Status":
                self.add_payment_status_filter()
            if report_type == "📊 Fast Food Orders by Order Status":
                self.add_order_status_filter()
        
        # Restaurant Analytics Reports
        elif report_type in ["🔥 Popular Menu Items", "💰 Revenue Analysis", "📈 Sales Trends", "🔄 Deal Performance"]:
            self.add_date_filters()
            if report_type == "🔥 Popular Menu Items":
                self.add_menu_category_filter()
            if report_type == "🔄 Deal Performance":
                self.add_deal_filter()
        
        # Traditional Sales Reports
        elif report_type in [
            "📋 Traditional Sales by Date", "📋 Traditional Sales by Customer", 
            "📋 Traditional Sales by Product", "📋 Traditional Sales by Category"
        ]:
            self.add_date_filters()
            if report_type == "📋 Traditional Sales by Customer":
                self.add_customer_filter()
            if report_type == "📋 Traditional Sales by Product":
                self.add_product_filter()
            if report_type == "📋 Traditional Sales by Category":
                self.add_category_filter()
        
        # Purchase Reports
        elif report_type in ["📦 Purchases by Date", "📦 Purchases by Customer", "📦 Purchases by Product"]:
            self.add_date_filters()
            if report_type == "📦 Purchases by Customer":
               self.add_customer_filter()
            if report_type == "📦 Purchases by Product":
                self.add_product_filter()
        
        # Other Reports
        elif report_type == "📦 Inventory Report":
            self.add_category_filter()
        elif report_type == "💳 Customer Credit Transactions":
            self.add_customer_filter()
            self.add_date_filters()
        elif report_type == "💰 Expense Reports":
            self.add_date_filters()

    def add_date_filters(self):
        start_label = QLabel("Start Date:")
        self.start_date_edit = QDateEdit()
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setDate(QDate.currentDate().addMonths(-1))

        end_label = QLabel("End Date:")
        self.end_date_edit = QDateEdit()
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setDate(QDate.currentDate())

        self.filters_layout.addWidget(start_label, 0, 0)
        self.filters_layout.addWidget(self.start_date_edit, 0, 1)
        self.filters_layout.addWidget(end_label, 1, 0)
        self.filters_layout.addWidget(self.end_date_edit, 1, 1)
    
    def add_customer_filter(self):
        """Add customer filter for reports"""
        self.filters_layout.addWidget(QLabel("Customer:"), 0, 2)
        self.customer_combo = QComboBox()
        self.customer_combo.addItem("All Customers", None)
        
        try:
            customers = self.session.query(Customer).all()
            for customer in customers:
                self.customer_combo.addItem(customer.name, customer.id)
        except Exception as e:
            logger.error(f"Error loading customers: {e}")
        
        self.filters_layout.addWidget(self.customer_combo, 0, 3)
    
    def add_product_filter(self):
        """Add product filter for reports"""
        self.filters_layout.addWidget(QLabel("Product:"), 0, 2)
        self.product_combo = QComboBox()
        self.product_combo.addItem("All Products", None)
        
        try:
            products = self.session.query(Product).all()
            for product in products:
                self.product_combo.addItem(product.name, product.id)
        except Exception as e:
            logger.error(f"Error loading products: {e}")
        
        self.filters_layout.addWidget(self.product_combo, 0, 3)
    
    def add_category_filter(self):
        """Add category filter for reports"""
        self.filters_layout.addWidget(QLabel("Category:"), 0, 2)
        self.category_combo = QComboBox()
        self.category_combo.addItem("All Categories", None)
        
        try:
            categories = self.session.query(Category).all()
            for category in categories:
                self.category_combo.addItem(category.name, category.id)
        except Exception as e:
            logger.error(f"Error loading categories: {e}")
        
        self.filters_layout.addWidget(self.category_combo, 0, 3)
    
    def add_inventory_filters(self):
        """Add inventory filters for reports"""
        self.filters_layout.addWidget(QLabel("Stock Level:"), 0, 2)
        self.stock_combo = QComboBox()
        self.stock_combo.addItems(["All", "Low Stock (<10)", "Medium Stock (10-50)", "High Stock (>50)"])
        self.filters_layout.addWidget(self.stock_combo, 0, 3)

    def add_supplier_filter(self):
        """Add supplier filter for reports"""
        self.filters_layout.addWidget(QLabel("Supplier:"), 0, 2)
        self.supplier_combo = QComboBox()
        self.supplier_combo.addItem("All Suppliers", None)
        
        try:
            suppliers = self.session.query(Vendor).all()
            for supplier in suppliers:
                self.supplier_combo.addItem(supplier.name, supplier.id)
        except Exception as e:
            logger.error(f"Error loading suppliers: {e}")
        
        self.filters_layout.addWidget(self.supplier_combo, 0, 3)
    
    def add_menu_item_filter(self):
        """Add menu item filter for fast food reports"""
        self.filters_layout.addWidget(QLabel("Menu Item:"), 0, 2)
        self.menu_item_combo = QComboBox()
        self.menu_item_combo.addItem("All Menu Items", None)
        
        try:
            menu_items = self.session.query(FastFoodMenuItem).filter_by(is_available=True).all()
            for item in menu_items:
                self.menu_item_combo.addItem(item.name, item.id)
        except Exception as e:
            logger.error(f"Error loading menu items: {e}")
        
        self.filters_layout.addWidget(self.menu_item_combo, 0, 3)
    
    def add_menu_category_filter(self):
        """Add menu category filter for fast food reports"""
        self.filters_layout.addWidget(QLabel("Menu Category:"), 0, 2)
        self.menu_category_combo = QComboBox()
        self.menu_category_combo.addItem("All Categories", None)
        
        try:
            categories = self.session.query(FastFoodCategory).all()
            for category in categories:
                self.menu_category_combo.addItem(category.name, category.id)
        except Exception as e:
            logger.error(f"Error loading menu categories: {e}")
        
        self.filters_layout.addWidget(self.menu_category_combo, 0, 3)
    
    def add_payment_status_filter(self):
        """Add payment status filter for fast food reports"""
        self.filters_layout.addWidget(QLabel("Payment Status:"), 0, 2)
        self.payment_status_combo = QComboBox()
        self.payment_status_combo.addItems(["All", "Paid", "Pending", "Cancelled"])
        self.filters_layout.addWidget(self.payment_status_combo, 0, 3)
    
    def add_order_status_filter(self):
        """Add order status filter for fast food reports"""
        self.filters_layout.addWidget(QLabel("Order Status:"), 0, 2)
        self.order_status_combo = QComboBox()
        self.order_status_combo.addItems(["All", "Pending", "Preparing", "Ready", "Completed", "Cancelled"])
        self.filters_layout.addWidget(self.order_status_combo, 0, 3)
    
    def add_deal_filter(self):
        """Add deal filter for performance reports"""
        self.filters_layout.addWidget(QLabel("Deal:"), 0, 2)
        self.deal_combo = QComboBox()
        self.deal_combo.addItem("All Deals", None)
        
        try:
            deals = self.session.query(FastFoodDeal).filter_by(is_active=True).all()
            for deal in deals:
                self.deal_combo.addItem(deal.name, deal.id)
        except Exception as e:
            logger.error(f"Error loading deals: {e}")
        
        self.filters_layout.addWidget(self.deal_combo, 0, 3)

    def generate_purchases_by_customer_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id = getattr(self, 'selected_customer_id', None)  # Fetch selected customer

        query = self.session.query(PurchaseOrder).filter(
            func.date(PurchaseOrder.order_date).between(start_date, end_date)
        )

        if customer_id:
            query = query.filter(PurchaseOrder.customer_id == customer_id)  # Change to customer filter

        purchases = query.all()

        columns = ["Purchase ID", "Date", "Customer", "Total Amount", "Number of Items"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(purchases)

        for row_num, po in enumerate(purchases):
            purchase_total = sum(item.total_price for item in po.items)
            items_count = len(po.items)
            customer_name = po.customer.name if po.customer else "Unknown Customer"  # Show customer name

            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(po.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(po.order_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))  # Update to customer
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{purchase_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(str(items_count)))

            total_amount += purchase_total

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    def generate_sales_by_supplier_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        supplier_id = getattr(self, 'selected_supplier_id', None)

        # Query SaleItems with supplier association
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)  # Join through the suppliers relationship
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if supplier_id:
            query = query.filter(Supplier.id == supplier_id)

        sale_items = query.all()

        # Initialize supplier data aggregation
        supplier_data = {}
        for si in sale_items:
            for supplier in si.product.suppliers:
                supplier_id = supplier.id
                supplier_name = supplier.name

                if supplier_id not in supplier_data:
                    supplier_data[supplier_id] = {
                        'name': supplier_name,
                        'total_qty': 0.0,
                        'total_sale': 0.0,
                        'total_discount': 0.0,
                        'total_cost': 0.0
                    }

                if si.unit_type == 'pack':
                    total_qty = si.quantity * si.product.pack_size
                else:
                    total_qty = si.quantity

                supplier_data[supplier_id]['total_qty'] += total_qty
                supplier_data[supplier_id]['total_sale'] += total_qty * si.product.sale_price_single
                supplier_data[supplier_id]['total_cost'] += total_qty * si.product.purchase_price_single
                supplier_data[supplier_id]['total_discount'] += si.discount

        # Define report columns
        columns = ["Supplier Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        total_sale = total_discount = total_cost = total_profit = 0.0
        total_records = len(supplier_data)

        row_num = 0
        for supplier_id, data in supplier_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)

            # Get the supplier names as a comma-separated string
            suppliers = ", ".join([s.name for s in si.product.suppliers]) if si.product.suppliers else "N/A"
            supplier_item = QTableWidgetItem(suppliers)
            supplier_item.setFlags(supplier_item.flags() ^ Qt.ItemIsEditable)  # Make it non-editable
            self.report_table.setItem(row_num, 0, supplier_item)

            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_sale += data['total_sale']
            total_discount += data['total_discount']
            total_cost += data['total_cost']
            total_profit += profit
            row_num += 1

        # Update summary boxes with aggregated totals
        self.update_summary_boxes(
            total_amount=total_sale,
            total_discount=total_discount,
            total_profit=total_profit,
            total_records=total_records
        )

    
    
    def on_supplier_selected(self):
        """
        Handle the supplier selection from the search bar.
        """
        supplier_name = self.supplier_search_bar.text().strip()

        # Handle "All Suppliers" explicitly
        if supplier_name == "All Suppliers" or not supplier_name:
            self.selected_supplier_id = None
        else:
            # Map supplier name to its ID
            self.selected_supplier_id = self.supplier_dict.get(supplier_name, None)

            # Validate the supplier selection
            if self.selected_supplier_id is None:
                QMessageBox.warning(
                    self,
                    "Invalid Supplier",
                    "The selected supplier is not valid. Please choose a valid supplier from the suggestions or select 'All Suppliers'."
                )

    def add_vendor_filter(self):
        """
        Adds a vendor filter using a search bar with autocomplete functionality, including an 'All Vendors' option.
        """
        # Create label and search bar for the vendor filter
        label = QLabel("Vendor:")
        self.vendor_search_bar = QLineEdit()
        self.vendor_search_bar.setPlaceholderText("Search for a vendor or choose 'All Vendors'...")
        self.vendor_search_bar.setClearButtonEnabled(True)
        self.vendor_search_bar.setFixedWidth(300)
        self.vendor_search_bar.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)

        # Fetch vendor names and IDs, include 'All Vendors' as an option
        vendors = self.session.query(Vendor).order_by(Vendor.name).all()
        vendor_names = ["All Vendors"] + [v.name for v in vendors]
        self.vendor_dict = {v.name: v.id for v in vendors}
        self.vendor_dict["All Vendors"] = None  # Map "All Vendors" to None

        # Set up autocomplete with QCompleter
        completer = QCompleter(vendor_names, self)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setCompletionMode(QCompleter.PopupCompletion)
        self.vendor_search_bar.setCompleter(completer)

        # Connect the search bar to a handler for vendor selection
        self.vendor_search_bar.editingFinished.connect(self.on_vendor_selected)

        # Add the label and search bar to the filters layout without disrupting existing elements
        row = self.filters_layout.rowCount()
        self.filters_layout.addWidget(label, row, 0)
        self.filters_layout.addWidget(self.vendor_search_bar, row, 1)

    def on_vendor_selected(self):
        """
        Handle the vendor selection from the search bar, including the 'All Vendors' option.
        """
        # Get the vendor name entered in the search bar
        vendor_name = self.vendor_search_bar.text().strip()

        # Handle the 'All Vendors' selection explicitly
        if vendor_name == "All Vendors":
            self.selected_vendor_id = None
            print("All Vendors selected. No specific vendor filter will be applied.")
        else:
            # Map the vendor name to its ID
            self.selected_vendor_id = self.vendor_dict.get(vendor_name, None)

            # If valid vendor selected, log or use the ID
            if self.selected_vendor_id:
                print(f"Selected Vendor ID: {self.selected_vendor_id}")
            else:
                # Show a warning if the vendor name is not valid
                QMessageBox.warning(
                    self,
                    "Invalid Selection",
                    "Please select a valid vendor from the suggestions, or choose 'All Vendors'."
                )

    from PyQt5.QtWidgets import QLineEdit, QCompleter, QLabel, QMessageBox

    def add_product_filter(self):
        """
        Adds a product filter using a search bar with autocomplete functionality, including an 'All Products' option.
        """
        # Create label and search bar for the product filter
        label = QLabel("Product:")
        self.product_search_bar = QLineEdit()
        self.product_search_bar.setPlaceholderText("Search for a product or choose 'All Products'...")
        self.product_search_bar.setClearButtonEnabled(True)
        self.product_search_bar.setFixedWidth(300)
        self.product_search_bar.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        # Fetch product names and IDs, include 'All Products' as an option
        products = self.session.query(Product).order_by(Product.name).all()
        product_names = ["All Products"] + [p.name for p in products]
        self.product_dict = {p.name: p.id for p in products}
        self.product_dict["All Products"] = None  # Map "All Products" to None

        # Set up autocomplete with QCompleter
        completer = QCompleter(product_names, self)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setCompletionMode(QCompleter.PopupCompletion)
        self.product_search_bar.setCompleter(completer)

        # Connect the search bar to a handler for product selection
        self.product_search_bar.editingFinished.connect(self.on_product_selected)

        # Add the label and search bar to the filters layout without disrupting existing elements
        row = self.filters_layout.rowCount()
        self.filters_layout.addWidget(label, row, 0)
        self.filters_layout.addWidget(self.product_search_bar, row, 1)

    def on_product_selected(self):
        """
        Handle the product selection from the search bar, including the 'All Products' option.
        """
        # Get the product name entered in the search bar
        product_name = self.product_search_bar.text().strip()

        # Handle the 'All Products' selection explicitly
        if product_name == "All Products":
            self.selected_product_id = None
            print("All Products selected. No specific product filter will be applied.")
        else:
            # Map the product name to its ID
            self.selected_product_id = self.product_dict.get(product_name, None)

            # If valid product selected, log or use the ID
            if self.selected_product_id:
                print(f"Selected Product ID: {self.selected_product_id}")
            else:
                # Show a warning if the product name is not valid
                QMessageBox.warning(
                    self,
                    "Invalid Selection",
                    "Please select a valid product from the suggestions, or choose 'All Products'."
                )


    def add_category_filter(self):
        label = QLabel("Category:")
        self.category_combo = QComboBox()
        self.category_combo.addItem("All Categories", None)
        categories = self.session.query(Category).order_by(Category.name).all()
        for cat in categories:
            self.category_combo.addItem(cat.name, cat.id)
        row = self.filters_layout.rowCount()
        self.filters_layout.addWidget(label, row, 0)
        self.filters_layout.addWidget(self.category_combo, row, 1)

    def add_expense_type_filter(self):
        label = QLabel("Expense Type:")
        self.expense_type_combo = QComboBox()
        self.expense_type_combo.addItem("All Types", None)
        self.expense_type_combo.addItems(["Fixed", "Variable", "One-Time"])
        row = self.filters_layout.rowCount()
        self.filters_layout.addWidget(label, row, 0)
        self.filters_layout.addWidget(self.expense_type_combo, row, 1)

    def add_inventory_filters(self):
        label = QLabel("Product:")
        self.product_search_bar = QLineEdit()
        self.product_search_bar.setPlaceholderText("Search for a product or choose 'All Products'...")
        self.product_search_bar.setClearButtonEnabled(True)
        self.product_search_bar.setFixedWidth(300)
        self.product_search_bar.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)
        # Fetch product names and IDs, include 'All Products' as an option
        products = self.session.query(Product).order_by(Product.name).all()
        product_names = ["All Products"] + [p.name for p in products]
        self.product_dict = {p.name: p.id for p in products}
        self.product_dict["All Products"] = None  # Map "All Products" to None

        # Set up autocomplete with QCompleter
        completer = QCompleter(product_names, self)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setCompletionMode(QCompleter.PopupCompletion)
        self.product_search_bar.setCompleter(completer)

        # Connect the search bar to a handler for product selection
        self.product_search_bar.editingFinished.connect(self.on_product_selected)

        # Add the label and search bar to the filters layout without disrupting existing elements
        row = self.filters_layout.rowCount()
        self.filters_layout.addWidget(label, row, 0)
        self.filters_layout.addWidget(self.product_search_bar, row, 1)

        stock_label = QLabel("Stock Level:")
        self.stock_combo = QComboBox()
        self.stock_combo.addItems(["All", "Low Stock (<10)", "Medium Stock (10-50)", "High Stock (>50)"])
        row = self.filters_layout.rowCount()
        self.filters_layout.addWidget(stock_label, row, 0)
        self.filters_layout.addWidget(self.stock_combo, row, 1)

    def generate_report(self):
        """Generate report based on selected type"""
        report_type = self.report_type_combo.currentText()
        
        if report_type == "Select Report Type":
            QMessageBox.warning(self, "Warning", "Please select a report type!")
            return
        
        try:
            # Fast Food Restaurant Reports
            if report_type == "🍽️ Fast Food Orders by Date":
                self.generate_fast_food_orders_by_date_report()
            elif report_type == "👥 Fast Food Orders by Customer":
                self.generate_fast_food_orders_by_customer_report()
            elif report_type == "🍕 Fast Food Orders by Menu Item":
                self.generate_fast_food_orders_by_menu_item_report()
            elif report_type == "🎯 Fast Food Orders by Category":
                self.generate_fast_food_orders_by_category_report()
            elif report_type == "💳 Fast Food Orders by Payment Status":
                self.generate_fast_food_orders_by_payment_status_report()
            elif report_type == "📊 Fast Food Orders by Order Status":
                self.generate_fast_food_orders_by_order_status_report()
            
            # Restaurant Analytics Reports
            elif report_type == "🔥 Popular Menu Items":
                self.generate_popular_menu_items_report()
            elif report_type == "💰 Revenue Analysis":
                self.generate_revenue_analysis_report()
            elif report_type == "📈 Sales Trends":
                self.generate_sales_trends_report()
            elif report_type == "🔄 Deal Performance":
                self.generate_deal_performance_report()
            
            # Traditional Sales Reports
            elif report_type == "📋 Traditional Sales by Date":
                self.generate_sales_by_date_report()
            elif report_type == "📋 Traditional Sales by Customer":
                self.generate_sales_by_customer_report()
            elif report_type == "📋 Traditional Sales by Product":
                self.generate_sales_by_product_report()
            elif report_type == "📋 Traditional Sales by Category":
                self.generate_sales_by_category_report()
            
            # Purchase Reports
            elif report_type == "📦 Purchases by Date":
                self.generate_purchases_by_date_report()
            elif report_type == "📦 Purchases by Customer":
                self.generate_purchases_by_customer_report()
            elif report_type == "📦 Purchases by Product":
                self.generate_purchases_by_product_report()
            
            # Other Reports
            elif report_type == "📦 Inventory Report":
                self.generate_inventory_report()
            elif report_type == "💳 Customer Credit Transactions":
                self.generate_customer_credit_transactions_report()
            elif report_type == "💰 Expense Reports":
                self.generate_expense_reports()
            
        except Exception as e:
            logger.error(f"Error generating report: {e}")
            QMessageBox.critical(self, "Error", f"Failed to generate report: {e}")
    
    # ==================== RESTAURANT-SPECIFIC REPORTS ====================
    
    def generate_fast_food_orders_by_date_report(self):
        """Generate fast food orders report by date range"""
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        
        try:
            query = self.session.query(FastFoodOrder).filter(
                func.date(FastFoodOrder.created_at).between(start_date, end_date)
            ).order_by(FastFoodOrder.created_at.desc())
            
            orders = query.all()
            
            # Set up table
            self.report_table.setColumnCount(10)
            self.report_table.setHorizontalHeaderLabels([
                "Order #", "Customer", "Items", "Subtotal", "Tax", "Discount", "Total", "Cost", "Profit", "Status"
            ])
            
            self.report_table.setRowCount(len(orders))
            
            total_amount = 0.0
            total_cost = 0.0
            total_profit = 0.0
            total_tax = 0.0
            total_discount = 0.0
            
            for row, order in enumerate(orders):
                self.report_table.setItem(row, 0, QTableWidgetItem(order.order_number))
                customer_name = order.customer.name if order.customer else "Walk-in"
                self.report_table.setItem(row, 1, QTableWidgetItem(customer_name))
                
                # Count items
                item_count = len(order.order_items)
                self.report_table.setItem(row, 2, QTableWidgetItem(str(item_count)))
                
                self.report_table.setItem(row, 3, QTableWidgetItem(f"Rs. {order.subtotal:.2f}"))
                self.report_table.setItem(row, 4, QTableWidgetItem(f"Rs. {order.tax_amount:.2f}"))
                self.report_table.setItem(row, 5, QTableWidgetItem(f"Rs. {order.discount_amount:.2f}"))
                self.report_table.setItem(row, 6, QTableWidgetItem(f"Rs. {order.total_amount:.2f}"))
                order_cost = float(getattr(order, "total_cost", 0.0) or 0.0)
                order_profit = float(order.total_amount) - order_cost
                self.report_table.setItem(row, 7, QTableWidgetItem(f"Rs. {order_cost:.2f}"))
                self.report_table.setItem(row, 8, QTableWidgetItem(f"Rs. {order_profit:.2f}"))
                self.report_table.setItem(row, 9, QTableWidgetItem(order.order_status))
                
                total_amount += float(order.total_amount or 0.0)
                total_tax += float(order.tax_amount or 0.0)
                total_discount += float(order.discount_amount or 0.0)
                total_cost += order_cost
                total_profit += order_profit
            
            self.update_summary_boxes(
                total_amount=total_amount,
                total_discount=total_discount,
                total_profit=total_profit,
                total_records=len(orders),
                total_cost=total_cost
            )
            
        except Exception as e:
            logger.error(f"Error generating fast food orders by date report: {e}")
            QMessageBox.critical(self, "Error", f"Failed to generate report: {e}")
    
    def generate_fast_food_orders_by_customer_report(self):
        """Generate fast food orders report by customer"""
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id = getattr(self.customer_combo, 'currentData', lambda: None)()
        
        try:
            query = self.session.query(FastFoodOrder).filter(
                func.date(FastFoodOrder.created_at).between(start_date, end_date)
            )
            
            if customer_id:
                query = query.filter(FastFoodOrder.customer_id == customer_id)
            
            orders = query.order_by(FastFoodOrder.created_at.desc()).all()
            
            # Set up table
            self.report_table.setColumnCount(10)
            self.report_table.setHorizontalHeaderLabels([
                "Order #", "Customer", "Date", "Items", "Total", "Discount", "Cost", "Profit", "Payment Status", "Order Status"
            ])
            
            self.report_table.setRowCount(len(orders))
            
            total_amount = 0.0
            total_cost = 0.0
            total_profit = 0.0
            total_discount = 0.0
            for row, order in enumerate(orders):
                self.report_table.setItem(row, 0, QTableWidgetItem(order.order_number))
                customer_name = order.customer.name if order.customer else "Walk-in"
                self.report_table.setItem(row, 1, QTableWidgetItem(customer_name))
                self.report_table.setItem(row, 2, QTableWidgetItem(order.created_at.strftime('%Y-%m-%d %H:%M')))
                
                item_count = len(order.order_items)
                self.report_table.setItem(row, 3, QTableWidgetItem(str(item_count)))
                self.report_table.setItem(row, 4, QTableWidgetItem(f"Rs. {order.total_amount:.2f}"))
                disc_amt = float(getattr(order, "discount_amount", 0.0) or 0.0)
                self.report_table.setItem(row, 5, QTableWidgetItem(f"Rs. {disc_amt:.2f}"))
                order_cost = float(getattr(order, "total_cost", 0.0) or 0.0)
                order_profit = float(order.total_amount) - order_cost
                self.report_table.setItem(row, 6, QTableWidgetItem(f"Rs. {order_cost:.2f}"))
                self.report_table.setItem(row, 7, QTableWidgetItem(f"Rs. {order_profit:.2f}"))
                self.report_table.setItem(row, 8, QTableWidgetItem(order.payment_status))
                self.report_table.setItem(row, 9, QTableWidgetItem(order.order_status))
                
                total_amount += float(order.total_amount or 0.0)
                total_discount += disc_amt
                total_cost += order_cost
                total_profit += order_profit
            
            self.update_summary_boxes(
                total_amount=total_amount,
                total_discount=total_discount,
                total_profit=total_profit,
                total_records=len(orders),
                total_cost=total_cost
            )
            
        except Exception as e:
            logger.error(f"Error generating fast food orders by customer report: {e}")
            QMessageBox.critical(self, "Error", f"Failed to generate report: {e}")
    
    def generate_fast_food_orders_by_menu_item_report(self):
        """Generate fast food orders report by menu item"""
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        menu_item_id = getattr(self.menu_item_combo, 'currentData', lambda: None)()
        
        try:
            query = self.session.query(FastFoodOrderItem).join(FastFoodOrder).filter(
                func.date(FastFoodOrder.created_at).between(start_date, end_date)
            )
            
            if menu_item_id:
                query = query.filter(FastFoodOrderItem.fast_food_menu_item_id == menu_item_id)
            
            order_items = query.all()
            
            # Set up table
            self.report_table.setColumnCount(10)
            self.report_table.setHorizontalHeaderLabels([
                "Order #", "Menu Item", "Size", "Quantity", "Unit Price", "Total", "Cost/Unit", "Total Cost", "Profit", "Date"
            ])
            
            self.report_table.setRowCount(len(order_items))
            
            total_amount = 0.0
            total_cost = 0.0
            total_profit = 0.0
            for row, item in enumerate(order_items):
                self.report_table.setItem(row, 0, QTableWidgetItem(item.order.order_number))
                
                if item.fast_food_menu_item:
                    item_name = item.fast_food_menu_item.name
                else:
                    item_name = "Deal Package"
                
                self.report_table.setItem(row, 1, QTableWidgetItem(item_name))
                self.report_table.setItem(row, 2, QTableWidgetItem(item.size))
                self.report_table.setItem(row, 3, QTableWidgetItem(str(item.quantity)))
                self.report_table.setItem(row, 4, QTableWidgetItem(f"Rs. {item.unit_price:.2f}"))
                self.report_table.setItem(row, 5, QTableWidgetItem(f"Rs. {item.total_price:.2f}"))

                cost_per_unit = float(getattr(item, "cost_per_unit", 0.0) or 0.0)
                item_total_cost = float(getattr(item, "total_cost", 0.0) or 0.0)
                item_profit = float(item.total_price or 0.0) - item_total_cost
                self.report_table.setItem(row, 6, QTableWidgetItem(f"Rs. {cost_per_unit:.2f}"))
                self.report_table.setItem(row, 7, QTableWidgetItem(f"Rs. {item_total_cost:.2f}"))
                self.report_table.setItem(row, 8, QTableWidgetItem(f"Rs. {item_profit:.2f}"))

                self.report_table.setItem(row, 9, QTableWidgetItem(item.order.created_at.strftime('%Y-%m-%d')))
                
                total_amount += float(item.total_price or 0.0)
                total_cost += item_total_cost
                total_profit += item_profit
            
            self.update_summary_boxes(
                total_amount=total_amount,
                total_profit=total_profit,
                total_records=len(order_items),
                total_cost=total_cost
            )
            
        except Exception as e:
            logger.error(f"Error generating fast food orders by menu item report: {e}")
            QMessageBox.critical(self, "Error", f"Failed to generate report: {e}")
    
    def generate_popular_menu_items_report(self):
        """Generate popular menu items report"""
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        category_id = getattr(self.menu_category_combo, 'currentData', lambda: None)()
        
        try:
            query = self.session.query(
                FastFoodOrderItem.fast_food_menu_item_id,
                FastFoodMenuItem.name,
                func.sum(FastFoodOrderItem.quantity).label('total_quantity'),
                func.sum(FastFoodOrderItem.total_price).label('total_revenue')
            ).join(FastFoodOrder).join(FastFoodMenuItem).filter(
                func.date(FastFoodOrder.created_at).between(start_date, end_date),
                FastFoodOrderItem.fast_food_menu_item_id.isnot(None)
            ).group_by(FastFoodOrderItem.fast_food_menu_item_id, FastFoodMenuItem.name)
            
            if category_id:
                query = query.filter(FastFoodMenuItem.category_id == category_id)
            
            results = query.order_by(func.sum(FastFoodOrderItem.quantity).desc()).all()
            
            # Set up table
            self.report_table.setColumnCount(5)
            self.report_table.setHorizontalHeaderLabels([
                "Menu Item", "Category", "Total Quantity", "Total Revenue", "Avg Price"
            ])
            
            self.report_table.setRowCount(len(results))
            
            total_revenue = 0
            total_quantity = 0
            
            for row, result in enumerate(results):
                self.report_table.setItem(row, 0, QTableWidgetItem(result.name))
                
                # Get category name
                menu_item = self.session.query(FastFoodMenuItem).filter_by(id=result.fast_food_menu_item_id).first()
                category_name = menu_item.category.name if menu_item and menu_item.category else "N/A"
                self.report_table.setItem(row, 1, QTableWidgetItem(category_name))
                
                self.report_table.setItem(row, 2, QTableWidgetItem(str(result.total_quantity)))
                self.report_table.setItem(row, 3, QTableWidgetItem(f"Rs. {float(result.total_revenue):.2f}"))
                
                avg_price = float(result.total_revenue) / float(result.total_quantity) if result.total_quantity > 0 else 0
                self.report_table.setItem(row, 4, QTableWidgetItem(f"Rs. {avg_price:.2f}"))
                
                total_revenue += float(result.total_revenue)
                total_quantity += float(result.total_quantity)
            
            self.update_summary_boxes(total_revenue, 0, 0, len(results))
            
        except Exception as e:
            logger.error(f"Error generating popular menu items report: {e}")
            QMessageBox.critical(self, "Error", f"Failed to generate report: {e}")
    
    def generate_revenue_analysis_report(self):
        """Generate revenue analysis report"""
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        
        try:
            # Daily revenue breakdown
            daily_revenue = self.session.query(
                func.date(FastFoodOrder.created_at).label('date'),
                func.count(FastFoodOrder.id).label('order_count'),
                func.sum(FastFoodOrder.total_amount).label('daily_revenue'),
                func.avg(FastFoodOrder.total_amount).label('avg_order_value')
            ).filter(
                func.date(FastFoodOrder.created_at).between(start_date, end_date)
            ).group_by(func.date(FastFoodOrder.created_at)).order_by(func.date(FastFoodOrder.created_at)).all()
            
            # Set up table
            self.report_table.setColumnCount(5)
            self.report_table.setHorizontalHeaderLabels([
                "Date", "Orders", "Revenue", "Avg Order Value", "Day of Week"
            ])
            
            self.report_table.setRowCount(len(daily_revenue))
            
            total_revenue = 0
            total_orders = 0
            
            for row, day in enumerate(daily_revenue):
                self.report_table.setItem(row, 0, QTableWidgetItem(day.date.strftime('%Y-%m-%d')))
                self.report_table.setItem(row, 1, QTableWidgetItem(str(day.order_count)))
                self.report_table.setItem(row, 2, QTableWidgetItem(f"Rs. {day.daily_revenue:.2f}"))
                self.report_table.setItem(row, 3, QTableWidgetItem(f"Rs. {day.avg_order_value:.2f}"))
                
                # Get day of week
                day_of_week = day.date.strftime('%A')
                self.report_table.setItem(row, 4, QTableWidgetItem(day_of_week))
                
                total_revenue += day.daily_revenue
                total_orders += day.order_count
            
            self.update_summary_boxes(total_revenue, 0, 0, total_orders)
            
        except Exception as e:
            logger.error(f"Error generating revenue analysis report: {e}")
            QMessageBox.critical(self, "Error", f"Failed to generate report: {e}")
    
    def generate_deal_performance_report(self):
        """Generate deal performance report"""
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        deal_id = getattr(self.deal_combo, 'currentData', lambda: None)()
        
        try:
            query = self.session.query(FastFoodOrderItem).join(FastFoodOrder).filter(
                func.date(FastFoodOrder.created_at).between(start_date, end_date),
                FastFoodOrderItem.size == 'Deal Package'
            )
            
            if deal_id:
                # Filter by specific deal if selected
                query = query.filter(FastFoodOrderItem.custom_instructions.contains(f"DEAL_ID:{deal_id}"))
            
            deal_items = query.all()
            
            # Set up table
            self.report_table.setColumnCount(6)
            self.report_table.setHorizontalHeaderLabels([
                "Order #", "Deal Name", "Deal Price", "Original Price", "Savings", "Date"
            ])
            
            self.report_table.setRowCount(len(deal_items))
            
            total_deal_revenue = 0
            total_original_value = 0
            total_savings = 0
            
            for row, item in enumerate(deal_items):
                self.report_table.setItem(row, 0, QTableWidgetItem(item.order.order_number))
                
                # Parse deal info from custom instructions
                deal_name = "Deal Package"
                deal_price = item.unit_price
                original_price = item.unit_price
                savings = 0
                
                if 'DEAL_ID:' in item.custom_instructions:
                    parts = item.custom_instructions.split(' | ')
                    for part in parts:
                        if part.startswith('DEAL_ID:'):
                            try:
                                deal_id_from_instructions = int(part.split(':')[1])
                                deal = self.session.query(FastFoodDeal).filter_by(id=deal_id_from_instructions).first()
                                if deal:
                                    deal_name = deal.name
                            except (ValueError, IndexError):
                                pass
                        elif part.startswith('ORIGINAL_PRICE:'):
                            try:
                                original_price = float(part.split(':')[1])
                                savings = original_price - deal_price
                            except (ValueError, IndexError):
                                pass
                
                self.report_table.setItem(row, 1, QTableWidgetItem(deal_name))
                self.report_table.setItem(row, 2, QTableWidgetItem(f"Rs. {deal_price:.2f}"))
                self.report_table.setItem(row, 3, QTableWidgetItem(f"Rs. {original_price:.2f}"))
                self.report_table.setItem(row, 4, QTableWidgetItem(f"Rs. {savings:.2f}"))
                self.report_table.setItem(row, 5, QTableWidgetItem(item.order.created_at.strftime('%Y-%m-%d')))
                
                total_deal_revenue += deal_price
                total_original_value += original_price
                total_savings += savings
            
            self.update_summary_boxes(total_deal_revenue, total_savings, 0, len(deal_items))
            
        except Exception as e:
            logger.error(f"Error generating deal performance report: {e}")
            QMessageBox.critical(self, "Error", f"Failed to generate report: {e}")
    
    # Placeholder methods for other restaurant reports
    def generate_fast_food_orders_by_category_report(self):
        """Generate fast food orders report by category"""
        # Implementation similar to menu item report but grouped by category
        pass
    
    def generate_fast_food_orders_by_payment_status_report(self):
        """Generate fast food orders report by payment status"""
        # Implementation similar to customer report but filtered by payment status
        pass
    
    def generate_fast_food_orders_by_order_status_report(self):
        """Generate fast food orders report by order status"""
        # Implementation similar to customer report but filtered by order status
        pass
    
    def generate_sales_trends_report(self):
        """Generate sales trends report"""
        # Implementation for trend analysis over time
        pass

    def calculate_sale_metrics(self, sale):
        sale_total = 0.0
        sale_discount = 0.0
        sale_cost = 0.0

        for item in sale.sale_items:
            if item.unit_type == 'pack':
                total_qty = item.quantity * item.product.pack_size
                unit_price = item.product.sale_price_pack / item.product.pack_size
            else:
                total_qty = item.quantity
                unit_price = item.product.sale_price_single

            sale_total += total_qty * unit_price
            sale_discount += item.discount
            sale_cost += total_qty * item.product.purchase_price_single

        profit = sale_total - sale_cost - sale_discount
        return sale_total, sale_discount, profit

    # ------------------ Sales Reports ------------------

    def generate_sales_by_date_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        sales = (
            self.session.query(Sale)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
            .all()
        )

        # Define table columns
        columns = ["Sale ID", "Date", "Customer", "Total Amount", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        # Initialize aggregation variables
        total_amount = total_discount = total_cost = total_profit = 0.0
        total_records = len(sales)

        for row_num, sale in enumerate(sales):
            # Aggregate data for each sale
            sale_items = self.session.query(SaleItem).filter(SaleItem.sale_id == sale.id).all()
            sale_total = sum(si.unit_price * si.quantity for si in sale_items)
            sale_discount = sum(si.discount for si in sale_items)
            sale_cost = sum(si.total_price* si.quantity for si in sale_items)
            profit = sale_total - sale_cost - sale_discount

            customer_name = sale.customer.name if sale.customer else "Walk-in Customer"

            # Populate table
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(sale.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(sale.sale_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{sale_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{sale_discount:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{sale_cost:.2f}"))
            self.report_table.setItem(row_num, 6, QTableWidgetItem(f"{profit:.2f}"))

            # Aggregate totals
            total_amount += sale_total
            total_discount += sale_discount
            total_cost += sale_cost
            total_profit += profit

        # Update summary boxes
        self.update_summary_boxes(
            total_amount=total_amount,
            total_discount=total_discount,
            total_profit=total_profit,
            total_records=total_records
        )

    def generate_sales_by_customer_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id =getattr(self, 'selected_customer_id', None)

        # Query sales filtered by date and customer
        query = self.session.query(Sale).filter(
            func.date(Sale.sale_date).between(start_date, end_date)
        )
        if customer_id:
            print(customer_id)
            query = query.filter(Sale.customer_id == customer_id)
        sales = query.all()

        # Define table columns
        columns = ["Sale ID", "Date", "Customer", "Total Amount", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        # Initialize aggregation variables
        total_amount = total_discount = total_cost = total_profit = 0.0
        total_records = len(sales)

        for row_num, sale in enumerate(sales):
            # Fetch sale items for each sale
            sale_items = self.session.query(SaleItem).filter(SaleItem.sale_id == sale.id).all()

            # Calculate metrics
            sale_total = sum(si.unit_price * si.quantity for si in sale_items)
            sale_discount = sum(si.discount for si in sale_items)
            sale_cost = sum(si.total_price* si.quantity for si in sale_items)
            profit = sale_total - sale_cost - sale_discount

            customer_name = sale.customer.name if sale.customer else "Walk-in Customer"

            # Populate table
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(sale.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(sale.sale_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{sale_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{sale_discount:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{sale_cost:.2f}"))
            self.report_table.setItem(row_num, 6, QTableWidgetItem(f"{profit:.2f}"))

            # Aggregate totals
            total_amount += sale_total
            total_discount += sale_discount
            total_cost += sale_cost
            total_profit += profit

        # Update summary boxes with aggregated totals
        self.update_summary_boxes(
            total_amount=total_amount,
            total_discount=total_discount,
            total_profit=total_profit,
            total_records=total_records
        )

    def generate_sales_by_product_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        product_id = getattr(self, 'selected_product_id', None)

        # Fetch SaleItems with filters applied
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if product_id:
            query = query.filter(Product.id == product_id)

        sale_items = query.all()

        # Initialize data aggregation
        product_data = {}
        for si in sale_items:
            p = si.product
            if p.id not in product_data:
                product_data[p.id] = {
                    'name': p.name,
                    'total_qty_singles': 0.0,
                    'total_qty_packs': 0.0,
                    'total_sale': 0.0,
                    'total_discount': 0.0,
                    'total_cost': 0.0
                }

            # Differentiation based on unit_type
            if si.unit_type == UnitTypeEnum.pack:
                pack_qty = si.quantity
                single_qty = 0  # Pack quantity is not added to singles
            else:  # si.unit_type == UnitTypeEnum.single
                single_qty = si.quantity
                pack_qty = 0  # No pack sale

            # Aggregate data directly from the `SaleItem`
            product_data[p.id]['total_qty_packs'] += pack_qty
            product_data[p.id]['total_qty_singles'] += single_qty
            product_data[p.id]['total_sale'] += si.unit_price * si.quantity
            
            product_data[p.id]['total_cost'] += si.total_price * si.quantity
            product_data[p.id]['total_discount'] += si.discount

        # Define report columns
        columns = [
            "Product Name",
            "Quantity Sold (Packs)",
            "Quantity Sold (Singles)",
            "Total Sale",
            "Total Discount",
            "Total Cost",
            "Profit"
        ]
        self.init_table(columns)

        # Populate data into the table
        total_sale_sum = total_discount_sum = total_cost_sum = total_profit_sum = 0.0
        total_records = len(product_data)
        row_num = 0
        for pid, data in product_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty_packs']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_qty_singles']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 6, QTableWidgetItem(f"{profit:.2f}"))

            total_sale_sum += data['total_sale']
            total_discount_sum += data['total_discount']
            total_cost_sum += data['total_cost']
            total_profit_sum += profit
            row_num += 1

        # Update summary boxes with aggregated totals
        self.update_summary_boxes(
            total_amount=total_sale_sum,
            total_discount=total_discount_sum,
            total_profit=total_profit_sum,
            total_records=total_records
        )


    def generate_sales_by_category_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        category_id = self.category_combo.currentData()

        # Query SaleItems filtered by date and category
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if category_id:
            query = query.filter(Product.category_id == category_id)

        sale_items = query.all()

        # Initialize category data aggregation
        category_data = {}
        for si in sale_items:
            product = si.product
            category_id = product.category_id
            category_name = product.category.name if product.category else "No Category"

            if category_id not in category_data:
                category_data[category_id] = {
                    'name': category_name,
                    'total_qty': 0.0,
                    'total_sale': 0.0,
                    'total_discount': 0.0,
                    'total_cost': 0.0,
                }

            # Determine quantity based on unit_type
            if si.unit_type == UnitTypeEnum.pack:
                total_qty = si.quantity * product.pack_size
            else:
                total_qty = si.quantity

            # Aggregate values
            category_data[category_id]['total_qty'] += total_qty
            category_data[category_id]['total_sale'] += si.unit_price * si.quantity
            category_data[category_id]['total_discount'] += si.discount
            category_data[category_id]['total_cost'] += si.total_price* si.quantity

        # Define table columns
        columns = ["Category Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        # Populate table and calculate totals
        total_sale = total_discount = total_cost = total_profit = 0.0
        total_records = len(category_data)

        row_num = 0
        for category_id, data in category_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_sale += data['total_sale']
            total_discount += data['total_discount']
            total_cost += data['total_cost']
            total_profit += profit
            row_num += 1

        # Update summary boxes with aggregated totals
        self.update_summary_boxes(
            total_amount=total_sale,
            total_discount=total_discount,
            total_profit=total_profit,
            total_records=total_records
        )

    def generate_sales_by_vendor_report(self):
        """
        Generates a report aggregating sales based on vendors associated with the sold products.
        """
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)

        # Query SaleItems with vendor association
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)
            .join(Vendor, Vendor.id == Supplier.vendor_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if vendor_id:
            query = query.filter(Vendor.id == vendor_id)

        sale_items = query.all()

        # Initialize vendor data aggregation
        vendor_data = {}
        for si in sale_items:
            vendor = si.product.suppliers[0].vendor  # Assume first supplier's vendor
            vendor_id = vendor.id
            vendor_name = vendor.name

            if vendor_id not in vendor_data:
                vendor_data[vendor_id] = {
                    'name': vendor_name,
                    'total_qty': 0.0,
                    'total_sale': 0.0,
                    'total_discount': 0.0,
                    'total_cost': 0.0
                }

            # Quantity differentiation based on unit_type
            if si.unit_type == UnitTypeEnum.pack:
                total_qty = si.quantity * si.product.pack_size
            else:
                total_qty = si.quantity

            # Aggregate data
            vendor_data[vendor_id]['total_qty'] += total_qty
            vendor_data[vendor_id]['total_sale'] += si.unit_price * si.quantity
            vendor_data[vendor_id]['total_cost'] += si.total_price* si.quantity
            vendor_data[vendor_id]['total_discount'] += si.discount

        # Define report columns
        columns = ["Vendor Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        # Populate table and calculate totals
        total_sale = total_discount = total_cost = total_profit = 0.0
        total_records = len(vendor_data)

        row_num = 0
        for v_id, data in vendor_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_sale += data['total_sale']
            total_discount += data['total_discount']
            total_cost += data['total_cost']
            total_profit += profit
            row_num += 1

        # Update summary boxes
        self.update_summary_boxes(
            total_amount=total_sale,
            total_discount=total_discount,
            total_profit=total_profit,
            total_records=total_records
        )


    def generate_purchases_by_date_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        purchases = self.session.query(PurchaseOrder).filter(
            func.date(PurchaseOrder.order_date).between(start_date, end_date)
        ).all()

        columns = ["Purchase ID", "Date", "Vendor", "Total Amount", "Number of Items"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(purchases)
        

        for row_num, po in enumerate(purchases):
            purchase_total = sum(item.total_price for item in po.items)  # Using the correct relationship name
            items_count = len(po.items)  # Using the correct relationship name
            vendor_name = po.customer.name if po.customer else "Unknown Customer"

            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(po.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(po.order_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(vendor_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{purchase_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(str(items_count)))

            total_amount += purchase_total

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)


    def generate_purchases_by_product_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        product_id =  getattr(self, 'selected_product_id', None)

        query = (
            self.session.query(PurchaseOrderItem)
            .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderItem.purchase_order_id)
            .join(Product, Product.id == PurchaseOrderItem.product_id)
            .filter(func.date(PurchaseOrder.order_date).between(start_date, end_date))
        )
        if product_id:
            query = query.filter(Product.id == product_id)

        items = query.all()

        product_data = {}

        for it in items:
            p = it.product
            if p.id not in product_data:
                product_data[p.id] = {
                    'name': p.name,
                    'total_qty_packs': 0,
                    'total_qty_singles': 0,
                    'total_purchase': 0.0
                }

            # Sum up all quantities and compute the total purchase
            total_qty_packs = it.quantity_packs
            total_qty_singles = it.quantity_singles
            
            # Calculate single unit price from pack price if pack size is greater than zero
            if p.pack_size > 0:
                purchase_price_single = it.purchase_price_per_pack / p.pack_size
            else:
                purchase_price_single = 0  # Prevent division by zero

            total_purchase = it.purchase_price_per_pack * total_qty_packs + purchase_price_single * total_qty_singles

            product_data[p.id]['total_qty_packs'] += total_qty_packs
            product_data[p.id]['total_qty_singles'] += total_qty_singles
            product_data[p.id]['total_purchase'] += total_purchase

        columns = ["Product Name", "Quantity Purchased (Packs)", "Quantity Purchased (Singles)", "Total Purchase"]
        self.init_table(columns)

        total_purchase_sum = 0.0
        total_records = len(product_data)
        row_num = 0
        for pid, data in product_data.items():
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty_packs']}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_qty_singles']}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"RS {data['total_purchase']:.2f}"))

            total_purchase_sum += data['total_purchase']
            row_num += 1

        self.update_summary_boxes(total_purchase_sum, total_records=total_records)


    # ------------------ Inventory Report ------------------

   
    # ------------------ Customer Credit Transactions ------------------

    def generate_customer_credit_transactions_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id =getattr(self, 'selected_Customer_id', None)

        query = self.session.query(CreditTransaction).filter(
            func.date(CreditTransaction.transaction_date).between(start_date, end_date)
        )
        if customer_id:
            query = query.filter(CreditTransaction.customer_id == customer_id)

        transactions = query.all()

        columns = ["Transaction ID", "Date", "Customer", "Amount", "Description"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(transactions)

        for row_num, t in enumerate(transactions):
            customer_name = t.customer.name if t.customer else "Unknown Customer"
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(t.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(t.transaction_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{t.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(t.description if t.description else ""))

            total_amount += t.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    # ------------------ Expense Reports ------------------

    def generate_expense_reports(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        expense_type = self.expense_type_combo.currentText() if hasattr(self, 'expense_type_combo') else None

        query = self.session.query(Expense).filter(
            func.date(Expense.date).between(start_date, end_date)
        )
        if expense_type and expense_type != "All Types":
            query = query.filter(Expense.expense_type == expense_type)

        expenses = query.all()

        columns = ["Expense ID", "Date", "Name", "Amount", "Type", "Remarks"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(expenses)

        for row_num, e in enumerate(expenses):
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(e.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(e.date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(e.name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{e.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(e.expense_type.value))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(e.remarks if e.remarks else ""))

            total_amount += e.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    def generate_sales_by_vendor_report(self):
        """
        Generates a report aggregating sales based on vendors associated with the sold products.
        """
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)

        # Fetch all SaleItems in the given date range associated with vendors
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)
            .join(Vendor, Vendor.id == Supplier.vendor_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if vendor_id:
            query = query.filter(Vendor.id == vendor_id)

        sale_items = query.all()

        # Group by vendor
        vendor_data = {}

        for si in sale_items:
            if not si.product.suppliers:
                continue  # Skip if product has no suppliers
            # Assuming each product has at least one supplier; attribute to all associated vendors
            for supplier in si.product.suppliers:
                vendor = supplier.vendor
                if not vendor:
                    continue  # Skip if supplier has no vendor
                if vendor.id not in vendor_data:
                    vendor_data[vendor.id] = {
                        'name': vendor.name,
                        'total_qty': 0.0,
                        'total_sale': 0.0,
                        'total_discount': 0.0,
                        'total_cost': 0.0
                    }

                if si.unit_type == 'pack':
                    total_qty = si.quantity * si.product.pack_size
                else:
                    total_qty = si.quantity

                vendor_data[vendor.id]['total_qty'] += total_qty
                vendor_data[vendor.id]['total_sale'] += total_qty * si.product.sale_price_single
                vendor_data[vendor.id]['total_cost'] += total_qty * si.product.purchase_price_single
                vendor_data[vendor.id]['total_discount'] += si.discount

        columns = ["Vendor Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        total_amount = total_discount_sum = total_cost_sum = total_profit = 0.0
        total_records = len(vendor_data)

        row_num = 0
        for v_id, data in vendor_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_amount += data['total_sale']
            total_discount_sum += data['total_discount']
            total_cost_sum += data['total_cost']
            total_profit += profit
            row_num += 1

        self.update_summary_boxes(total_amount, total_discount_sum, total_profit, total_records)


    def generate_purchases_by_vendor_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)  # Ensure this is properly populated in your UI

        query = self.session.query(PurchaseOrder).filter(
            func.date(PurchaseOrder.order_date).between(start_date, end_date)
        )
        if vendor_id:
            query = query.filter(PurchaseOrder.vendor_id == vendor_id)

        purchases = query.all()

        columns = ["Purchase ID", "Date", "Vendor", "Total Amount", "Number of Items"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(purchases)

        for row_num, po in enumerate(purchases):
            purchase_total = sum(item.total_price for item in po.items)  # Corrected relationship name
            items_count = len(po.items)  # Corrected relationship name
            vendor_name = po.vendor.name if po.vendor else "Unknown Vendor"

            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(po.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(po.order_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(vendor_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{purchase_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(str(items_count)))

            total_amount += purchase_total

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)



    
    
    def generate_inventory_report(self):
        """
        Generates the Inventory Report by pulling data from generate_inventory_report_data
        and then populating the QTableWidget, as well as updating the summary boxes.
        """
        # Get the user-chosen filters from the UI
        product_id = getattr(self, 'selected_product_id', None)
        stock_filter = self.stock_combo.currentText()

        # Fetch inventory data
        data = self.generate_inventory_report_data(product_id=product_id, stock_filter=stock_filter)

        # Define table columns (expanded to include current and previous calculations)
        columns = [
            "Product Name",
            "Singles",
            "Packs",
            "PCS",
            "PPS",
            "PCP",
            "PPP",
            "SCS",
            "SPS",
            "SCP",
            "SPP",
            "TP",
            "TS",
            "Profit",
            "Status",
        ]
        self.init_table(columns)

        # Track totals for the summary
        total_records = 0
        grand_total_purchase = 0.0
        grand_total_sale = 0.0
        grand_total_profit = 0.0

        # Populate the table
        for row_idx, item in enumerate(data):
            self.report_table.insertRow(row_idx)

            # Set each cell in the row
            self.report_table.setItem(row_idx, 0, QTableWidgetItem(str(item["product_name"])))
            self.report_table.setItem(row_idx, 1, QTableWidgetItem(f"{item['net_singles_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 2, QTableWidgetItem(f"{item['net_packs_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 3, QTableWidgetItem(f"{item['purchase_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['purchase_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['purchase_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['purchase_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['sale_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 8, QTableWidgetItem(f"{item['sale_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 9, QTableWidgetItem(f"{item['sale_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 10, QTableWidgetItem(f"{item['sale_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 11, QTableWidgetItem(f"{item['total_purchase']:.2f}"))
            self.report_table.setItem(row_idx, 12, QTableWidgetItem(f"{item['total_sale']:.2f}"))
            self.report_table.setItem(row_idx, 13, QTableWidgetItem(f"{item['profit']:.2f}"))
            self.report_table.setItem(row_idx, 14, QTableWidgetItem(item["stock_status"]))

            # Accumulate totals
            grand_total_purchase += item["total_purchase"]
            grand_total_sale += item["total_sale"]
            grand_total_profit += item["profit"]
            total_records += 1

        # Update summary boxes:
        # - totalAmountLabel: show the grand_total_purchase
        # - totalDiscountLabel: 0.00 (no discounts in inventory)
        # - totalProfitLabel: grand_total_profit
        # - totalRecordsLabel: total_records
        self.update_summary_boxes(
            total_amount=grand_total_purchase,
            total_discount=0.0,
            total_profit=grand_total_profit,
            total_records=total_records
        )

    # ------------------ Inventory Report ------------------
 

    def generate_inventory_report_data(self, product_id=None, stock_filter="All"):
        """
        Returns a list of dictionaries containing detailed inventory data for products.
        Each dictionary in the returned list has:
            {
                "product_name": str,
                "net_singles_in_stock": float,
                "net_packs_in_stock": float,
                "purchase_current_singles": float,
                "purchase_previous_singles": float,
                "purchase_current_packs": float,
                "purchase_previous_packs": float,
                "sale_current_singles": float,
                "sale_previous_singles": float,
                "sale_current_packs": float,
                "sale_previous_packs": float,
                "total_purchase": float,
                "total_sale": float,
                "profit": float,
                "stock_status": str,
                "total_stock_units": float
            }

        :param product_id: Optional product ID to filter on.
        :param stock_filter: "All", "Low Stock (<10)", "Medium Stock (10-50)", or "High Stock (>50)".
        :return: List of dictionaries (inventory rows).
        """
        query = self.session.query(Product)
        
        if product_id:
            query = query.filter(Product.id == product_id)
        
        # Include products where current or previous stock is greater than zero
        query = query.filter(
            or_(
                Product.stock_single >= 0,
                Product.stock_pack >= 0,
                Product.previous_stock_single >= 0,
                Product.previous_stock_pack >= 0
            )
        )

        products = query.all()
        results = []

        for product in products:
            # Current stock
            current_singles = product.stock_single
            current_packs = product.stock_pack

            # Previous stock (default to 0 if None)
            previous_singles = product.previous_stock_single or 0.0
            previous_packs = product.previous_stock_pack or 0.0

            # Calculate net stock (current - previous)
            net_singles = current_singles - previous_singles
            net_packs = current_packs - previous_packs

            # Log significant stock decreases
            if net_singles < 0 or net_packs < 0:
                logger.warning(
                    f"Product ID {product.id} ('{product.name}') has a negative net stock change. "
                    f"Singles: {net_singles}, Packs: {net_packs}."
                )

            # Set negative net stock to zero to maintain data integrity
            

            # Include only products with net stock > 0
            

            # Calculate purchases based on current net stock
            purchase_current_singles = net_singles * product.purchase_price_single
            purchase_current_packs = net_packs * product.purchase_price_pack

            # Calculate purchases based on previous stock
            purchase_previous_singles = previous_singles * product.previous_purchase_single
            purchase_previous_packs = previous_packs * product.previous_purchase_price

            # Calculate sales based on current net stock
            sale_current_singles = net_singles * product.sale_price_single
            sale_current_packs = net_packs * product.sale_price_pack

            # Calculate sales based on previous stock
            sale_previous_singles = previous_singles * product.previous_sale_single
            sale_previous_packs = previous_packs * product. previous_sale_price

            # Compute total purchases and sales
            total_purchase = (
                purchase_current_singles +
                purchase_previous_singles +
                purchase_current_packs +
                purchase_previous_packs
            )
            total_sale = (
                sale_current_singles +
                sale_previous_singles +
                sale_current_packs +
                sale_previous_packs
            )
            profit = total_sale - total_purchase

            # Combined stock units for filtering and "Low/Medium/High" labeling
            total_stock_units = current_singles + (current_packs * product.pack_size)
            status = self.get_stock_status(total_stock_units)

            # Apply the user's chosen filter (Low/Medium/High/All)
            if not self.should_include(stock_filter, total_stock_units):
                continue

            results.append({
                "product_name": product.name,
                "net_singles_in_stock": current_singles,
                "net_packs_in_stock": current_packs,
                "purchase_current_singles": purchase_current_singles,
                "purchase_previous_singles": purchase_previous_singles,
                "purchase_current_packs": purchase_current_packs,
                "purchase_previous_packs": purchase_previous_packs,
                "sale_current_singles": sale_current_singles,
                "sale_previous_singles": sale_previous_singles,
                "sale_current_packs": sale_current_packs,
                "sale_previous_packs": sale_previous_packs,
                "total_purchase": total_purchase,
                "total_sale": total_sale,
                "profit": profit,
                "stock_status": status,
                "total_stock_units": total_stock_units,
            })

        return results


    

    def should_include(self, stock_filter, total_stock_units):
        if stock_filter == "Low Stock (<10)" and total_stock_units < 10:
            return True
        elif stock_filter == "Medium Stock (10-50)" and 10 <= total_stock_units <= 50:
            return True
        elif stock_filter == "High Stock (>50)" and total_stock_units > 50:
            return True
        elif stock_filter == "All":
            return True
        return False

    def get_stock_status(self, stock_level):
        if stock_level < 10:
            return "Low Stock"
        elif 10 <= stock_level <= 50:
            return "Medium Stock"
        else:
            return "High Stock"

    # ------------------ Customer Credit Transactions ------------------

    def generate_customer_credit_transactions_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id =getattr(self, 'selected_Customer_id', None)

        query = self.session.query(CreditTransaction).filter(
            func.date(CreditTransaction.transaction_date).between(start_date, end_date)
        )
        if customer_id:
            query = query.filter(CreditTransaction.customer_id == customer_id)

        transactions = query.all()

        columns = ["Transaction ID", "Date", "Customer", "Amount", "Description"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(transactions)

        for row_num, t in enumerate(transactions):
            customer_name = t.customer.name if t.customer else "Unknown Customer"
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(t.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(t.transaction_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{t.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(t.description if t.description else ""))

            total_amount += t.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    # ------------------ Expense Reports ------------------

    def generate_expense_reports(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        expense_type = self.expense_type_combo.currentText() if hasattr(self, 'expense_type_combo') else None

        query = self.session.query(Expense).filter(
            func.date(Expense.date).between(start_date, end_date)
        )
        if expense_type and expense_type != "All Types":
            query = query.filter(Expense.expense_type == expense_type)

        expenses = query.all()

        columns = ["Expense ID", "Date", "Name", "Amount", "Type", "Remarks"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(expenses)

        for row_num, e in enumerate(expenses):
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(e.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(e.date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(e.name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{e.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(e.expense_type.value))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(e.remarks if e.remarks else ""))

            total_amount += e.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    def generate_sales_by_vendor_report(self):
        """
        Generates a report aggregating sales based on vendors associated with the sold products.
        """
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)

        # Fetch all SaleItems in the given date range associated with vendors
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)
            .join(Vendor, Vendor.id == Supplier.vendor_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if vendor_id:
            query = query.filter(Vendor.id == vendor_id)

        sale_items = query.all()

        # Group by vendor
        vendor_data = {}

        for si in sale_items:
            if not si.product.suppliers:
                continue  # Skip if product has no suppliers
            # Assuming each product has at least one supplier; attribute to all associated vendors
            for supplier in si.product.suppliers:
                vendor = supplier.vendor
                if not vendor:
                    continue  # Skip if supplier has no vendor
                if vendor.id not in vendor_data:
                    vendor_data[vendor.id] = {
                        'name': vendor.name,
                        'total_qty': 0.0,
                        'total_sale': 0.0,
                        'total_discount': 0.0,
                        'total_cost': 0.0
                    }

                if si.unit_type == 'pack':
                    total_qty = si.quantity * si.product.pack_size
                else:
                    total_qty = si.quantity

                vendor_data[vendor.id]['total_qty'] += total_qty
                vendor_data[vendor.id]['total_sale'] += total_qty * si.product.sale_price_single
                vendor_data[vendor.id]['total_cost'] += total_qty * si.product.purchase_price_single
                vendor_data[vendor.id]['total_discount'] += si.discount

        columns = ["Vendor Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        total_amount = total_discount_sum = total_cost_sum = total_profit = 0.0
        total_records = len(vendor_data)

        row_num = 0
        for v_id, data in vendor_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_amount += data['total_sale']
            total_discount_sum += data['total_discount']
            total_cost_sum += data['total_cost']
            total_profit += profit
            row_num += 1

        self.update_summary_boxes(total_amount, total_discount_sum, total_profit, total_records)


    def generate_purchases_by_vendor_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)  # Ensure this is properly populated in your UI

        query = self.session.query(PurchaseOrder).filter(
            func.date(PurchaseOrder.order_date).between(start_date, end_date)
        )
        if vendor_id:
            query = query.filter(PurchaseOrder.vendor_id == vendor_id)

        purchases = query.all()

        columns = ["Purchase ID", "Date", "Vendor", "Total Amount", "Number of Items"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(purchases)

        for row_num, po in enumerate(purchases):
            purchase_total = sum(item.total_price for item in po.items)  # Corrected relationship name
            items_count = len(po.items)  # Corrected relationship name
            vendor_name = po.vendor.name if po.vendor else "Unknown Vendor"

            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(po.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(po.order_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(vendor_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{purchase_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(str(items_count)))

            total_amount += purchase_total

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)



    
    
    def generate_inventory_report(self):
        """
        Generates the Inventory Report by pulling data from generate_inventory_report_data
        and then populating the QTableWidget, as well as updating the summary boxes.
        """
        # Get the user-chosen filters from the UI
        product_id = getattr(self, 'selected_product_id', None)
        stock_filter = self.stock_combo.currentText()

        # Fetch inventory data
        data = self.generate_inventory_report_data(product_id=product_id, stock_filter=stock_filter)

        # Define table columns (expanded to include current and previous calculations)
        columns = [
            "Product Name",
            "Singles",
            "Packs",
            "PCS",
            "PPS",
            "PCP",
            "PPP",
            "SCS",
            "SPS",
            "SCP",
            "SPP",
            "TP",
            "TS",
            "Profit",
            "Status",
        ]
        self.init_table(columns)

        # Track totals for the summary
        total_records = 0
        grand_total_purchase = 0.0
        grand_total_sale = 0.0
        grand_total_profit = 0.0

        # Populate the table
        for row_idx, item in enumerate(data):
            self.report_table.insertRow(row_idx)

            # Set each cell in the row
            self.report_table.setItem(row_idx, 0, QTableWidgetItem(str(item["product_name"])))
            self.report_table.setItem(row_idx, 1, QTableWidgetItem(f"{item['net_singles_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 2, QTableWidgetItem(f"{item['net_packs_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 3, QTableWidgetItem(f"{item['purchase_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['purchase_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['purchase_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['purchase_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['sale_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 8, QTableWidgetItem(f"{item['sale_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 9, QTableWidgetItem(f"{item['sale_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 10, QTableWidgetItem(f"{item['sale_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 11, QTableWidgetItem(f"{item['total_purchase']:.2f}"))
            self.report_table.setItem(row_idx, 12, QTableWidgetItem(f"{item['total_sale']:.2f}"))
            self.report_table.setItem(row_idx, 13, QTableWidgetItem(f"{item['profit']:.2f}"))
            self.report_table.setItem(row_idx, 14, QTableWidgetItem(item["stock_status"]))

            # Accumulate totals
            grand_total_purchase += item["total_purchase"]
            grand_total_sale += item["total_sale"]
            grand_total_profit += item["profit"]
            total_records += 1

        # Update summary boxes:
        # - totalAmountLabel: show the grand_total_purchase
        # - totalDiscountLabel: 0.00 (no discounts in inventory)
        # - totalProfitLabel: grand_total_profit
        # - totalRecordsLabel: total_records
        self.update_summary_boxes(
            total_amount=grand_total_purchase,
            total_discount=0.0,
            total_profit=grand_total_profit,
            total_records=total_records
        )

    # ------------------ Inventory Report ------------------
 

    def generate_inventory_report_data(self, product_id=None, stock_filter="All"):
        """
        Returns a list of dictionaries containing detailed inventory data for products.
        Each dictionary in the returned list has:
            {
                "product_name": str,
                "net_singles_in_stock": float,
                "net_packs_in_stock": float,
                "purchase_current_singles": float,
                "purchase_previous_singles": float,
                "purchase_current_packs": float,
                "purchase_previous_packs": float,
                "sale_current_singles": float,
                "sale_previous_singles": float,
                "sale_current_packs": float,
                "sale_previous_packs": float,
                "total_purchase": float,
                "total_sale": float,
                "profit": float,
                "stock_status": str,
                "total_stock_units": float
            }

        :param product_id: Optional product ID to filter on.
        :param stock_filter: "All", "Low Stock (<10)", "Medium Stock (10-50)", or "High Stock (>50)".
        :return: List of dictionaries (inventory rows).
        """
        query = self.session.query(Product)
        
        if product_id:
            query = query.filter(Product.id == product_id)
        
        # Include products where current or previous stock is greater than zero
        query = query.filter(
            or_(
                Product.stock_single >= 0,
                Product.stock_pack >= 0,
                Product.previous_stock_single >= 0,
                Product.previous_stock_pack >= 0
            )
        )

        products = query.all()
        results = []

        for product in products:
            # Current stock
            current_singles = product.stock_single
            current_packs = product.stock_pack

            # Previous stock (default to 0 if None)
            previous_singles = product.previous_stock_single or 0.0
            previous_packs = product.previous_stock_pack or 0.0

            # Calculate net stock (current - previous)
            net_singles = current_singles - previous_singles
            net_packs = current_packs - previous_packs

            # Log significant stock decreases
            if net_singles < 0 or net_packs < 0:
                logger.warning(
                    f"Product ID {product.id} ('{product.name}') has a negative net stock change. "
                    f"Singles: {net_singles}, Packs: {net_packs}."
                )

            # Set negative net stock to zero to maintain data integrity
            

            # Include only products with net stock > 0
            

            # Calculate purchases based on current net stock
            purchase_current_singles = net_singles * product.purchase_price_single
            purchase_current_packs = net_packs * product.purchase_price_pack

            # Calculate purchases based on previous stock
            purchase_previous_singles = previous_singles * product.previous_purchase_single
            purchase_previous_packs = previous_packs * product.previous_purchase_price

            # Calculate sales based on current net stock
            sale_current_singles = net_singles * product.sale_price_single
            sale_current_packs = net_packs * product.sale_price_pack

            # Calculate sales based on previous stock
            sale_previous_singles = previous_singles * product.previous_sale_single
            sale_previous_packs = previous_packs * product. previous_sale_price

            # Compute total purchases and sales
            total_purchase = (
                purchase_current_singles +
                purchase_previous_singles +
                purchase_current_packs +
                purchase_previous_packs
            )
            total_sale = (
                sale_current_singles +
                sale_previous_singles +
                sale_current_packs +
                sale_previous_packs
            )
            profit = total_sale - total_purchase

            # Combined stock units for filtering and "Low/Medium/High" labeling
            total_stock_units = current_singles + (current_packs * product.pack_size)
            status = self.get_stock_status(total_stock_units)

            # Apply the user's chosen filter (Low/Medium/High/All)
            if not self.should_include(stock_filter, total_stock_units):
                continue

            results.append({
                "product_name": product.name,
                "net_singles_in_stock": current_singles,
                "net_packs_in_stock": current_packs,
                "purchase_current_singles": purchase_current_singles,
                "purchase_previous_singles": purchase_previous_singles,
                "purchase_current_packs": purchase_current_packs,
                "purchase_previous_packs": purchase_previous_packs,
                "sale_current_singles": sale_current_singles,
                "sale_previous_singles": sale_previous_singles,
                "sale_current_packs": sale_current_packs,
                "sale_previous_packs": sale_previous_packs,
                "total_purchase": total_purchase,
                "total_sale": total_sale,
                "profit": profit,
                "stock_status": status,
                "total_stock_units": total_stock_units,
            })

        return results


    

    def should_include(self, stock_filter, total_stock_units):
        if stock_filter == "Low Stock (<10)" and total_stock_units < 10:
            return True
        elif stock_filter == "Medium Stock (10-50)" and 10 <= total_stock_units <= 50:
            return True
        elif stock_filter == "High Stock (>50)" and total_stock_units > 50:
            return True
        elif stock_filter == "All":
            return True
        return False

    def get_stock_status(self, stock_level):
        if stock_level < 10:
            return "Low Stock"
        elif 10 <= stock_level <= 50:
            return "Medium Stock"
        else:
            return "High Stock"

    # ------------------ Customer Credit Transactions ------------------

    def generate_customer_credit_transactions_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id =getattr(self, 'selected_Customer_id', None)

        query = self.session.query(CreditTransaction).filter(
            func.date(CreditTransaction.transaction_date).between(start_date, end_date)
        )
        if customer_id:
            query = query.filter(CreditTransaction.customer_id == customer_id)

        transactions = query.all()

        columns = ["Transaction ID", "Date", "Customer", "Amount", "Description"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(transactions)

        for row_num, t in enumerate(transactions):
            customer_name = t.customer.name if t.customer else "Unknown Customer"
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(t.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(t.transaction_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{t.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(t.description if t.description else ""))

            total_amount += t.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    # ------------------ Expense Reports ------------------

    def generate_expense_reports(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        expense_type = self.expense_type_combo.currentText() if hasattr(self, 'expense_type_combo') else None

        query = self.session.query(Expense).filter(
            func.date(Expense.date).between(start_date, end_date)
        )
        if expense_type and expense_type != "All Types":
            query = query.filter(Expense.expense_type == expense_type)

        expenses = query.all()

        columns = ["Expense ID", "Date", "Name", "Amount", "Type", "Remarks"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(expenses)

        for row_num, e in enumerate(expenses):
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(e.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(e.date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(e.name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{e.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(e.expense_type.value))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(e.remarks if e.remarks else ""))

            total_amount += e.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    def generate_sales_by_vendor_report(self):
        """
        Generates a report aggregating sales based on vendors associated with the sold products.
        """
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)

        # Fetch all SaleItems in the given date range associated with vendors
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)
            .join(Vendor, Vendor.id == Supplier.vendor_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if vendor_id:
            query = query.filter(Vendor.id == vendor_id)

        sale_items = query.all()

        # Group by vendor
        vendor_data = {}

        for si in sale_items:
            if not si.product.suppliers:
                continue  # Skip if product has no suppliers
            # Assuming each product has at least one supplier; attribute to all associated vendors
            for supplier in si.product.suppliers:
                vendor = supplier.vendor
                if not vendor:
                    continue  # Skip if supplier has no vendor
                if vendor.id not in vendor_data:
                    vendor_data[vendor.id] = {
                        'name': vendor.name,
                        'total_qty': 0.0,
                        'total_sale': 0.0,
                        'total_discount': 0.0,
                        'total_cost': 0.0
                    }

                if si.unit_type == 'pack':
                    total_qty = si.quantity * si.product.pack_size
                else:
                    total_qty = si.quantity

                vendor_data[vendor.id]['total_qty'] += total_qty
                vendor_data[vendor.id]['total_sale'] += total_qty * si.product.sale_price_single
                vendor_data[vendor.id]['total_cost'] += total_qty * si.product.purchase_price_single
                vendor_data[vendor.id]['total_discount'] += si.discount

        columns = ["Vendor Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        total_amount = total_discount_sum = total_cost_sum = total_profit = 0.0
        total_records = len(vendor_data)

        row_num = 0
        for v_id, data in vendor_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_amount += data['total_sale']
            total_discount_sum += data['total_discount']
            total_cost_sum += data['total_cost']
            total_profit += profit
            row_num += 1

        self.update_summary_boxes(total_amount, total_discount_sum, total_profit, total_records)


    def generate_purchases_by_vendor_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)  # Ensure this is properly populated in your UI

        query = self.session.query(PurchaseOrder).filter(
            func.date(PurchaseOrder.order_date).between(start_date, end_date)
        )
        if vendor_id:
            query = query.filter(PurchaseOrder.vendor_id == vendor_id)

        purchases = query.all()

        columns = ["Purchase ID", "Date", "Vendor", "Total Amount", "Number of Items"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(purchases)

        for row_num, po in enumerate(purchases):
            purchase_total = sum(item.total_price for item in po.items)  # Corrected relationship name
            items_count = len(po.items)  # Corrected relationship name
            vendor_name = po.vendor.name if po.vendor else "Unknown Vendor"

            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(po.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(po.order_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(vendor_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{purchase_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(str(items_count)))

            total_amount += purchase_total

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)



    
    
    def generate_inventory_report(self):
        """
        Generates the Inventory Report by pulling data from generate_inventory_report_data
        and then populating the QTableWidget, as well as updating the summary boxes.
        """
        # Get the user-chosen filters from the UI
        product_id = getattr(self, 'selected_product_id', None)
        stock_filter = self.stock_combo.currentText()

        # Fetch inventory data
        data = self.generate_inventory_report_data(product_id=product_id, stock_filter=stock_filter)

        # Define table columns (expanded to include current and previous calculations)
        columns = [
            "Product Name",
            "Singles",
            "Packs",
            "PCS",
            "PPS",
            "PCP",
            "PPP",
            "SCS",
            "SPS",
            "SCP",
            "SPP",
            "TP",
            "TS",
            "Profit",
            "Status",
        ]
        self.init_table(columns)

        # Track totals for the summary
        total_records = 0
        grand_total_purchase = 0.0
        grand_total_sale = 0.0
        grand_total_profit = 0.0

        # Populate the table
        for row_idx, item in enumerate(data):
            self.report_table.insertRow(row_idx)

            # Set each cell in the row
            self.report_table.setItem(row_idx, 0, QTableWidgetItem(str(item["product_name"])))
            self.report_table.setItem(row_idx, 1, QTableWidgetItem(f"{item['net_singles_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 2, QTableWidgetItem(f"{item['net_packs_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 3, QTableWidgetItem(f"{item['purchase_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['purchase_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['purchase_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['purchase_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['sale_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 8, QTableWidgetItem(f"{item['sale_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 9, QTableWidgetItem(f"{item['sale_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 10, QTableWidgetItem(f"{item['sale_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 11, QTableWidgetItem(f"{item['total_purchase']:.2f}"))
            self.report_table.setItem(row_idx, 12, QTableWidgetItem(f"{item['total_sale']:.2f}"))
            self.report_table.setItem(row_idx, 13, QTableWidgetItem(f"{item['profit']:.2f}"))
            self.report_table.setItem(row_idx, 14, QTableWidgetItem(item["stock_status"]))

            # Accumulate totals
            grand_total_purchase += item["total_purchase"]
            grand_total_sale += item["total_sale"]
            grand_total_profit += item["profit"]
            total_records += 1

        # Update summary boxes:
        # - totalAmountLabel: show the grand_total_purchase
        # - totalDiscountLabel: 0.00 (no discounts in inventory)
        # - totalProfitLabel: grand_total_profit
        # - totalRecordsLabel: total_records
        self.update_summary_boxes(
            total_amount=grand_total_purchase,
            total_discount=0.0,
            total_profit=grand_total_profit,
            total_records=total_records
        )

    # ------------------ Inventory Report ------------------
 

    def generate_inventory_report_data(self, product_id=None, stock_filter="All"):
        """
        Returns a list of dictionaries containing detailed inventory data for products.
        Each dictionary in the returned list has:
            {
                "product_name": str,
                "net_singles_in_stock": float,
                "net_packs_in_stock": float,
                "purchase_current_singles": float,
                "purchase_previous_singles": float,
                "purchase_current_packs": float,
                "purchase_previous_packs": float,
                "sale_current_singles": float,
                "sale_previous_singles": float,
                "sale_current_packs": float,
                "sale_previous_packs": float,
                "total_purchase": float,
                "total_sale": float,
                "profit": float,
                "stock_status": str,
                "total_stock_units": float
            }

        :param product_id: Optional product ID to filter on.
        :param stock_filter: "All", "Low Stock (<10)", "Medium Stock (10-50)", or "High Stock (>50)".
        :return: List of dictionaries (inventory rows).
        """
        query = self.session.query(Product)
        
        if product_id:
            query = query.filter(Product.id == product_id)
        
        # Include products where current or previous stock is greater than zero
        query = query.filter(
            or_(
                Product.stock_single >= 0,
                Product.stock_pack >= 0,
                Product.previous_stock_single >= 0,
                Product.previous_stock_pack >= 0
            )
        )

        products = query.all()
        results = []

        for product in products:
            # Current stock
            current_singles = product.stock_single
            current_packs = product.stock_pack

            # Previous stock (default to 0 if None)
            previous_singles = product.previous_stock_single or 0.0
            previous_packs = product.previous_stock_pack or 0.0

            # Calculate net stock (current - previous)
            net_singles = current_singles - previous_singles
            net_packs = current_packs - previous_packs

            # Log significant stock decreases
            if net_singles < 0 or net_packs < 0:
                logger.warning(
                    f"Product ID {product.id} ('{product.name}') has a negative net stock change. "
                    f"Singles: {net_singles}, Packs: {net_packs}."
                )

            # Set negative net stock to zero to maintain data integrity
            

            # Include only products with net stock > 0
            

            # Calculate purchases based on current net stock
            purchase_current_singles = net_singles * product.purchase_price_single
            purchase_current_packs = net_packs * product.purchase_price_pack

            # Calculate purchases based on previous stock
            purchase_previous_singles = previous_singles * product.previous_purchase_single
            purchase_previous_packs = previous_packs * product.previous_purchase_price

            # Calculate sales based on current net stock
            sale_current_singles = net_singles * product.sale_price_single
            sale_current_packs = net_packs * product.sale_price_pack

            # Calculate sales based on previous stock
            sale_previous_singles = previous_singles * product.previous_sale_single
            sale_previous_packs = previous_packs * product. previous_sale_price

            # Compute total purchases and sales
            total_purchase = (
                purchase_current_singles +
                purchase_previous_singles +
                purchase_current_packs +
                purchase_previous_packs
            )
            total_sale = (
                sale_current_singles +
                sale_previous_singles +
                sale_current_packs +
                sale_previous_packs
            )
            profit = total_sale - total_purchase

            # Combined stock units for filtering and "Low/Medium/High" labeling
            total_stock_units = current_singles + (current_packs * product.pack_size)
            status = self.get_stock_status(total_stock_units)

            # Apply the user's chosen filter (Low/Medium/High/All)
            if not self.should_include(stock_filter, total_stock_units):
                continue

            results.append({
                "product_name": product.name,
                "net_singles_in_stock": current_singles,
                "net_packs_in_stock": current_packs,
                "purchase_current_singles": purchase_current_singles,
                "purchase_previous_singles": purchase_previous_singles,
                "purchase_current_packs": purchase_current_packs,
                "purchase_previous_packs": purchase_previous_packs,
                "sale_current_singles": sale_current_singles,
                "sale_previous_singles": sale_previous_singles,
                "sale_current_packs": sale_current_packs,
                "sale_previous_packs": sale_previous_packs,
                "total_purchase": total_purchase,
                "total_sale": total_sale,
                "profit": profit,
                "stock_status": status,
                "total_stock_units": total_stock_units,
            })

        return results


    

    def should_include(self, stock_filter, total_stock_units):
        if stock_filter == "Low Stock (<10)" and total_stock_units < 10:
            return True
        elif stock_filter == "Medium Stock (10-50)" and 10 <= total_stock_units <= 50:
            return True
        elif stock_filter == "High Stock (>50)" and total_stock_units > 50:
            return True
        elif stock_filter == "All":
            return True
        return False

    def get_stock_status(self, stock_level):
        if stock_level < 10:
            return "Low Stock"
        elif 10 <= stock_level <= 50:
            return "Medium Stock"
        else:
            return "High Stock"

    # ------------------ Customer Credit Transactions ------------------

    def generate_customer_credit_transactions_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id =getattr(self, 'selected_Customer_id', None)

        query = self.session.query(CreditTransaction).filter(
            func.date(CreditTransaction.transaction_date).between(start_date, end_date)
        )
        if customer_id:
            query = query.filter(CreditTransaction.customer_id == customer_id)

        transactions = query.all()

        columns = ["Transaction ID", "Date", "Customer", "Amount", "Description"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(transactions)

        for row_num, t in enumerate(transactions):
            customer_name = t.customer.name if t.customer else "Unknown Customer"
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(t.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(t.transaction_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{t.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(t.description if t.description else ""))

            total_amount += t.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    # ------------------ Expense Reports ------------------

    def generate_expense_reports(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        expense_type = self.expense_type_combo.currentText() if hasattr(self, 'expense_type_combo') else None

        query = self.session.query(Expense).filter(
            func.date(Expense.date).between(start_date, end_date)
        )
        if expense_type and expense_type != "All Types":
            query = query.filter(Expense.expense_type == expense_type)

        expenses = query.all()

        columns = ["Expense ID", "Date", "Name", "Amount", "Type", "Remarks"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(expenses)

        for row_num, e in enumerate(expenses):
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(e.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(e.date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(e.name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{e.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(e.expense_type.value))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(e.remarks if e.remarks else ""))

            total_amount += e.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    def generate_sales_by_vendor_report(self):
        """
        Generates a report aggregating sales based on vendors associated with the sold products.
        """
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)

        # Fetch all SaleItems in the given date range associated with vendors
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)
            .join(Vendor, Vendor.id == Supplier.vendor_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if vendor_id:
            query = query.filter(Vendor.id == vendor_id)

        sale_items = query.all()

        # Group by vendor
        vendor_data = {}

        for si in sale_items:
            if not si.product.suppliers:
                continue  # Skip if product has no suppliers
            # Assuming each product has at least one supplier; attribute to all associated vendors
            for supplier in si.product.suppliers:
                vendor = supplier.vendor
                if not vendor:
                    continue  # Skip if supplier has no vendor
                if vendor.id not in vendor_data:
                    vendor_data[vendor.id] = {
                        'name': vendor.name,
                        'total_qty': 0.0,
                        'total_sale': 0.0,
                        'total_discount': 0.0,
                        'total_cost': 0.0
                    }

                if si.unit_type == 'pack':
                    total_qty = si.quantity * si.product.pack_size
                else:
                    total_qty = si.quantity

                vendor_data[vendor.id]['total_qty'] += total_qty
                vendor_data[vendor.id]['total_sale'] += total_qty * si.product.sale_price_single
                vendor_data[vendor.id]['total_cost'] += total_qty * si.product.purchase_price_single
                vendor_data[vendor.id]['total_discount'] += si.discount

        columns = ["Vendor Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        total_amount = total_discount_sum = total_cost_sum = total_profit = 0.0
        total_records = len(vendor_data)

        row_num = 0
        for v_id, data in vendor_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_amount += data['total_sale']
            total_discount_sum += data['total_discount']
            total_cost_sum += data['total_cost']
            total_profit += profit
            row_num += 1

        self.update_summary_boxes(total_amount, total_discount_sum, total_profit, total_records)


    def generate_purchases_by_vendor_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)  # Ensure this is properly populated in your UI

        query = self.session.query(PurchaseOrder).filter(
            func.date(PurchaseOrder.order_date).between(start_date, end_date)
        )
        if vendor_id:
            query = query.filter(PurchaseOrder.vendor_id == vendor_id)

        purchases = query.all()

        columns = ["Purchase ID", "Date", "Vendor", "Total Amount", "Number of Items"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(purchases)

        for row_num, po in enumerate(purchases):
            purchase_total = sum(item.total_price for item in po.items)  # Corrected relationship name
            items_count = len(po.items)  # Corrected relationship name
            vendor_name = po.vendor.name if po.vendor else "Unknown Vendor"

            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(po.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(po.order_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(vendor_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{purchase_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(str(items_count)))

            total_amount += purchase_total

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)



    
    
    def generate_inventory_report(self):
        """
        Generates the Inventory Report by pulling data from generate_inventory_report_data
        and then populating the QTableWidget, as well as updating the summary boxes.
        """
        # Get the user-chosen filters from the UI
        product_id = getattr(self, 'selected_product_id', None)
        stock_filter = self.stock_combo.currentText()

        # Fetch inventory data
        data = self.generate_inventory_report_data(product_id=product_id, stock_filter=stock_filter)

        # Define table columns (expanded to include current and previous calculations)
        columns = [
            "Product Name",
            "Singles",
            "Packs",
            "PCS",
            "PPS",
            "PCP",
            "PPP",
            "SCS",
            "SPS",
            "SCP",
            "SPP",
            "TP",
            "TS",
            "Profit",
            "Status",
        ]
        self.init_table(columns)

        # Track totals for the summary
        total_records = 0
        grand_total_purchase = 0.0
        grand_total_sale = 0.0
        grand_total_profit = 0.0

        # Populate the table
        for row_idx, item in enumerate(data):
            self.report_table.insertRow(row_idx)

            # Set each cell in the row
            self.report_table.setItem(row_idx, 0, QTableWidgetItem(str(item["product_name"])))
            self.report_table.setItem(row_idx, 1, QTableWidgetItem(f"{item['net_singles_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 2, QTableWidgetItem(f"{item['net_packs_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 3, QTableWidgetItem(f"{item['purchase_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['purchase_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['purchase_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['purchase_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['sale_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 8, QTableWidgetItem(f"{item['sale_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 9, QTableWidgetItem(f"{item['sale_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 10, QTableWidgetItem(f"{item['sale_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 11, QTableWidgetItem(f"{item['total_purchase']:.2f}"))
            self.report_table.setItem(row_idx, 12, QTableWidgetItem(f"{item['total_sale']:.2f}"))
            self.report_table.setItem(row_idx, 13, QTableWidgetItem(f"{item['profit']:.2f}"))
            self.report_table.setItem(row_idx, 14, QTableWidgetItem(item["stock_status"]))

            # Accumulate totals
            grand_total_purchase += item["total_purchase"]
            grand_total_sale += item["total_sale"]
            grand_total_profit += item["profit"]
            total_records += 1

        # Update summary boxes:
        # - totalAmountLabel: show the grand_total_purchase
        # - totalDiscountLabel: 0.00 (no discounts in inventory)
        # - totalProfitLabel: grand_total_profit
        # - totalRecordsLabel: total_records
        self.update_summary_boxes(
            total_amount=grand_total_purchase,
            total_discount=0.0,
            total_profit=grand_total_profit,
            total_records=total_records
        )

    # ------------------ Inventory Report ------------------
 

    def generate_inventory_report_data(self, product_id=None, stock_filter="All"):
        """
        Returns a list of dictionaries containing detailed inventory data for products.
        Each dictionary in the returned list has:
            {
                "product_name": str,
                "net_singles_in_stock": float,
                "net_packs_in_stock": float,
                "purchase_current_singles": float,
                "purchase_previous_singles": float,
                "purchase_current_packs": float,
                "purchase_previous_packs": float,
                "sale_current_singles": float,
                "sale_previous_singles": float,
                "sale_current_packs": float,
                "sale_previous_packs": float,
                "total_purchase": float,
                "total_sale": float,
                "profit": float,
                "stock_status": str,
                "total_stock_units": float
            }

        :param product_id: Optional product ID to filter on.
        :param stock_filter: "All", "Low Stock (<10)", "Medium Stock (10-50)", or "High Stock (>50)".
        :return: List of dictionaries (inventory rows).
        """
        query = self.session.query(Product)
        
        if product_id:
            query = query.filter(Product.id == product_id)
        
        # Include products where current or previous stock is greater than zero
        query = query.filter(
            or_(
                Product.stock_single >= 0,
                Product.stock_pack >= 0,
                Product.previous_stock_single >= 0,
                Product.previous_stock_pack >= 0
            )
        )

        products = query.all()
        results = []

        for product in products:
            # Current stock
            current_singles = product.stock_single
            current_packs = product.stock_pack

            # Previous stock (default to 0 if None)
            previous_singles = product.previous_stock_single or 0.0
            previous_packs = product.previous_stock_pack or 0.0

            # Calculate net stock (current - previous)
            net_singles = current_singles - previous_singles
            net_packs = current_packs - previous_packs

            # Log significant stock decreases
            if net_singles < 0 or net_packs < 0:
                logger.warning(
                    f"Product ID {product.id} ('{product.name}') has a negative net stock change. "
                    f"Singles: {net_singles}, Packs: {net_packs}."
                )

            # Set negative net stock to zero to maintain data integrity
            

            # Include only products with net stock > 0
            

            # Calculate purchases based on current net stock
            purchase_current_singles = net_singles * product.purchase_price_single
            purchase_current_packs = net_packs * product.purchase_price_pack

            # Calculate purchases based on previous stock
            purchase_previous_singles = previous_singles * product.previous_purchase_single
            purchase_previous_packs = previous_packs * product.previous_purchase_price

            # Calculate sales based on current net stock
            sale_current_singles = net_singles * product.sale_price_single
            sale_current_packs = net_packs * product.sale_price_pack

            # Calculate sales based on previous stock
            sale_previous_singles = previous_singles * product.previous_sale_single
            sale_previous_packs = previous_packs * product. previous_sale_price

            # Compute total purchases and sales
            total_purchase = (
                purchase_current_singles +
                purchase_previous_singles +
                purchase_current_packs +
                purchase_previous_packs
            )
            total_sale = (
                sale_current_singles +
                sale_previous_singles +
                sale_current_packs +
                sale_previous_packs
            )
            profit = total_sale - total_purchase

            # Combined stock units for filtering and "Low/Medium/High" labeling
            total_stock_units = current_singles + (current_packs * product.pack_size)
            status = self.get_stock_status(total_stock_units)

            # Apply the user's chosen filter (Low/Medium/High/All)
            if not self.should_include(stock_filter, total_stock_units):
                continue

            results.append({
                "product_name": product.name,
                "net_singles_in_stock": current_singles,
                "net_packs_in_stock": current_packs,
                "purchase_current_singles": purchase_current_singles,
                "purchase_previous_singles": purchase_previous_singles,
                "purchase_current_packs": purchase_current_packs,
                "purchase_previous_packs": purchase_previous_packs,
                "sale_current_singles": sale_current_singles,
                "sale_previous_singles": sale_previous_singles,
                "sale_current_packs": sale_current_packs,
                "sale_previous_packs": sale_previous_packs,
                "total_purchase": total_purchase,
                "total_sale": total_sale,
                "profit": profit,
                "stock_status": status,
                "total_stock_units": total_stock_units,
            })

        return results


    

    def should_include(self, stock_filter, total_stock_units):
        if stock_filter == "Low Stock (<10)" and total_stock_units < 10:
            return True
        elif stock_filter == "Medium Stock (10-50)" and 10 <= total_stock_units <= 50:
            return True
        elif stock_filter == "High Stock (>50)" and total_stock_units > 50:
            return True
        elif stock_filter == "All":
            return True
        return False

    def get_stock_status(self, stock_level):
        if stock_level < 10:
            return "Low Stock"
        elif 10 <= stock_level <= 50:
            return "Medium Stock"
        else:
            return "High Stock"

    # ------------------ Customer Credit Transactions ------------------

    def generate_customer_credit_transactions_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id =getattr(self, 'selected_Customer_id', None)

        query = self.session.query(CreditTransaction).filter(
            func.date(CreditTransaction.transaction_date).between(start_date, end_date)
        )
        if customer_id:
            query = query.filter(CreditTransaction.customer_id == customer_id)

        transactions = query.all()

        columns = ["Transaction ID", "Date", "Customer", "Amount", "Description"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(transactions)

        for row_num, t in enumerate(transactions):
            customer_name = t.customer.name if t.customer else "Unknown Customer"
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(t.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(t.transaction_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{t.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(t.description if t.description else ""))

            total_amount += t.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    # ------------------ Expense Reports ------------------

    def generate_expense_reports(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        expense_type = self.expense_type_combo.currentText() if hasattr(self, 'expense_type_combo') else None

        query = self.session.query(Expense).filter(
            func.date(Expense.date).between(start_date, end_date)
        )
        if expense_type and expense_type != "All Types":
            query = query.filter(Expense.expense_type == expense_type)

        expenses = query.all()

        columns = ["Expense ID", "Date", "Name", "Amount", "Type", "Remarks"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(expenses)

        for row_num, e in enumerate(expenses):
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(e.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(e.date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(e.name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{e.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(e.expense_type.value))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(e.remarks if e.remarks else ""))

            total_amount += e.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    def generate_sales_by_vendor_report(self):
        """
        Generates a report aggregating sales based on vendors associated with the sold products.
        """
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)

        # Fetch all SaleItems in the given date range associated with vendors
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)
            .join(Vendor, Vendor.id == Supplier.vendor_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if vendor_id:
            query = query.filter(Vendor.id == vendor_id)

        sale_items = query.all()

        # Group by vendor
        vendor_data = {}

        for si in sale_items:
            if not si.product.suppliers:
                continue  # Skip if product has no suppliers
            # Assuming each product has at least one supplier; attribute to all associated vendors
            for supplier in si.product.suppliers:
                vendor = supplier.vendor
                if not vendor:
                    continue  # Skip if supplier has no vendor
                if vendor.id not in vendor_data:
                    vendor_data[vendor.id] = {
                        'name': vendor.name,
                        'total_qty': 0.0,
                        'total_sale': 0.0,
                        'total_discount': 0.0,
                        'total_cost': 0.0
                    }

                if si.unit_type == 'pack':
                    total_qty = si.quantity * si.product.pack_size
                else:
                    total_qty = si.quantity

                vendor_data[vendor.id]['total_qty'] += total_qty
                vendor_data[vendor.id]['total_sale'] += total_qty * si.product.sale_price_single
                vendor_data[vendor.id]['total_cost'] += total_qty * si.product.purchase_price_single
                vendor_data[vendor.id]['total_discount'] += si.discount

        columns = ["Vendor Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        total_amount = total_discount_sum = total_cost_sum = total_profit = 0.0
        total_records = len(vendor_data)

        row_num = 0
        for v_id, data in vendor_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_amount += data['total_sale']
            total_discount_sum += data['total_discount']
            total_cost_sum += data['total_cost']
            total_profit += profit
            row_num += 1

        self.update_summary_boxes(total_amount, total_discount_sum, total_profit, total_records)


    def generate_purchases_by_vendor_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)  # Ensure this is properly populated in your UI

        query = self.session.query(PurchaseOrder).filter(
            func.date(PurchaseOrder.order_date).between(start_date, end_date)
        )
        if vendor_id:
            query = query.filter(PurchaseOrder.vendor_id == vendor_id)

        purchases = query.all()

        columns = ["Purchase ID", "Date", "Vendor", "Total Amount", "Number of Items"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(purchases)

        for row_num, po in enumerate(purchases):
            purchase_total = sum(item.total_price for item in po.items)  # Corrected relationship name
            items_count = len(po.items)  # Corrected relationship name
            vendor_name = po.vendor.name if po.vendor else "Unknown Vendor"

            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(po.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(po.order_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(vendor_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{purchase_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(str(items_count)))

            total_amount += purchase_total

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)



    
    
    def generate_inventory_report(self):
        """
        Generates the Inventory Report by pulling data from generate_inventory_report_data
        and then populating the QTableWidget, as well as updating the summary boxes.
        """
        # Get the user-chosen filters from the UI
        product_id = getattr(self, 'selected_product_id', None)
        stock_filter = self.stock_combo.currentText()

        # Fetch inventory data
        data = self.generate_inventory_report_data(product_id=product_id, stock_filter=stock_filter)

        # Define table columns (expanded to include current and previous calculations)
        columns = [
            "Product Name",
            "Singles",
            "Packs",
            "PCS",
            "PPS",
            "PCP",
            "PPP",
            "SCS",
            "SPS",
            "SCP",
            "SPP",
            "TP",
            "TS",
            "Profit",
            "Status",
        ]
        self.init_table(columns)

        # Track totals for the summary
        total_records = 0
        grand_total_purchase = 0.0
        grand_total_sale = 0.0
        grand_total_profit = 0.0

        # Populate the table
        for row_idx, item in enumerate(data):
            self.report_table.insertRow(row_idx)

            # Set each cell in the row
            self.report_table.setItem(row_idx, 0, QTableWidgetItem(str(item["product_name"])))
            self.report_table.setItem(row_idx, 1, QTableWidgetItem(f"{item['net_singles_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 2, QTableWidgetItem(f"{item['net_packs_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 3, QTableWidgetItem(f"{item['purchase_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['purchase_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['purchase_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['purchase_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['sale_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 8, QTableWidgetItem(f"{item['sale_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 9, QTableWidgetItem(f"{item['sale_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 10, QTableWidgetItem(f"{item['sale_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 11, QTableWidgetItem(f"{item['total_purchase']:.2f}"))
            self.report_table.setItem(row_idx, 12, QTableWidgetItem(f"{item['total_sale']:.2f}"))
            self.report_table.setItem(row_idx, 13, QTableWidgetItem(f"{item['profit']:.2f}"))
            self.report_table.setItem(row_idx, 14, QTableWidgetItem(item["stock_status"]))

            # Accumulate totals
            grand_total_purchase += item["total_purchase"]
            grand_total_sale += item["total_sale"]
            grand_total_profit += item["profit"]
            total_records += 1

        # Update summary boxes:
        # - totalAmountLabel: show the grand_total_purchase
        # - totalDiscountLabel: 0.00 (no discounts in inventory)
        # - totalProfitLabel: grand_total_profit
        # - totalRecordsLabel: total_records
        self.update_summary_boxes(
            total_amount=grand_total_purchase,
            total_discount=0.0,
            total_profit=grand_total_profit,
            total_records=total_records
        )

    # ------------------ Inventory Report ------------------
 

    def generate_inventory_report_data(self, product_id=None, stock_filter="All"):
        """
        Returns a list of dictionaries containing detailed inventory data for products.
        Each dictionary in the returned list has:
            {
                "product_name": str,
                "net_singles_in_stock": float,
                "net_packs_in_stock": float,
                "purchase_current_singles": float,
                "purchase_previous_singles": float,
                "purchase_current_packs": float,
                "purchase_previous_packs": float,
                "sale_current_singles": float,
                "sale_previous_singles": float,
                "sale_current_packs": float,
                "sale_previous_packs": float,
                "total_purchase": float,
                "total_sale": float,
                "profit": float,
                "stock_status": str,
                "total_stock_units": float
            }

        :param product_id: Optional product ID to filter on.
        :param stock_filter: "All", "Low Stock (<10)", "Medium Stock (10-50)", or "High Stock (>50)".
        :return: List of dictionaries (inventory rows).
        """
        query = self.session.query(Product)
        
        if product_id:
            query = query.filter(Product.id == product_id)
        
        # Include products where current or previous stock is greater than zero
        query = query.filter(
            or_(
                Product.stock_single >= 0,
                Product.stock_pack >= 0,
                Product.previous_stock_single >= 0,
                Product.previous_stock_pack >= 0
            )
        )

        products = query.all()
        results = []

        for product in products:
            # Current stock
            current_singles = product.stock_single
            current_packs = product.stock_pack

            # Previous stock (default to 0 if None)
            previous_singles = product.previous_stock_single or 0.0
            previous_packs = product.previous_stock_pack or 0.0

            # Calculate net stock (current - previous)
            net_singles = current_singles - previous_singles
            net_packs = current_packs - previous_packs

            # Log significant stock decreases
            if net_singles < 0 or net_packs < 0:
                logger.warning(
                    f"Product ID {product.id} ('{product.name}') has a negative net stock change. "
                    f"Singles: {net_singles}, Packs: {net_packs}."
                )

            # Set negative net stock to zero to maintain data integrity
            

            # Include only products with net stock > 0
            

            # Calculate purchases based on current net stock
            purchase_current_singles = net_singles * product.purchase_price_single
            purchase_current_packs = net_packs * product.purchase_price_pack

            # Calculate purchases based on previous stock
            purchase_previous_singles = previous_singles * product.previous_purchase_single
            purchase_previous_packs = previous_packs * product.previous_purchase_price

            # Calculate sales based on current net stock
            sale_current_singles = net_singles * product.sale_price_single
            sale_current_packs = net_packs * product.sale_price_pack

            # Calculate sales based on previous stock
            sale_previous_singles = previous_singles * product.previous_sale_single
            sale_previous_packs = previous_packs * product. previous_sale_price

            # Compute total purchases and sales
            total_purchase = (
                purchase_current_singles +
                purchase_previous_singles +
                purchase_current_packs +
                purchase_previous_packs
            )
            total_sale = (
                sale_current_singles +
                sale_previous_singles +
                sale_current_packs +
                sale_previous_packs
            )
            profit = total_sale - total_purchase

            # Combined stock units for filtering and "Low/Medium/High" labeling
            total_stock_units = current_singles + (current_packs * product.pack_size)
            status = self.get_stock_status(total_stock_units)

            # Apply the user's chosen filter (Low/Medium/High/All)
            if not self.should_include(stock_filter, total_stock_units):
                continue

            results.append({
                "product_name": product.name,
                "net_singles_in_stock": current_singles,
                "net_packs_in_stock": current_packs,
                "purchase_current_singles": purchase_current_singles,
                "purchase_previous_singles": purchase_previous_singles,
                "purchase_current_packs": purchase_current_packs,
                "purchase_previous_packs": purchase_previous_packs,
                "sale_current_singles": sale_current_singles,
                "sale_previous_singles": sale_previous_singles,
                "sale_current_packs": sale_current_packs,
                "sale_previous_packs": sale_previous_packs,
                "total_purchase": total_purchase,
                "total_sale": total_sale,
                "profit": profit,
                "stock_status": status,
                "total_stock_units": total_stock_units,
            })

        return results


    

    def should_include(self, stock_filter, total_stock_units):
        if stock_filter == "Low Stock (<10)" and total_stock_units < 10:
            return True
        elif stock_filter == "Medium Stock (10-50)" and 10 <= total_stock_units <= 50:
            return True
        elif stock_filter == "High Stock (>50)" and total_stock_units > 50:
            return True
        elif stock_filter == "All":
            return True
        return False

    def get_stock_status(self, stock_level):
        if stock_level < 10:
            return "Low Stock"
        elif 10 <= stock_level <= 50:
            return "Medium Stock"
        else:
            return "High Stock"

    # ------------------ Customer Credit Transactions ------------------

    def generate_customer_credit_transactions_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id =getattr(self, 'selected_Customer_id', None)

        query = self.session.query(CreditTransaction).filter(
            func.date(CreditTransaction.transaction_date).between(start_date, end_date)
        )
        if customer_id:
            query = query.filter(CreditTransaction.customer_id == customer_id)

        transactions = query.all()

        columns = ["Transaction ID", "Date", "Customer", "Amount", "Description"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(transactions)

        for row_num, t in enumerate(transactions):
            customer_name = t.customer.name if t.customer else "Unknown Customer"
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(t.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(t.transaction_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{t.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(t.description if t.description else ""))

            total_amount += t.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    # ------------------ Expense Reports ------------------

    def generate_expense_reports(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        expense_type = self.expense_type_combo.currentText() if hasattr(self, 'expense_type_combo') else None

        query = self.session.query(Expense).filter(
            func.date(Expense.date).between(start_date, end_date)
        )
        if expense_type and expense_type != "All Types":
            query = query.filter(Expense.expense_type == expense_type)

        expenses = query.all()

        columns = ["Expense ID", "Date", "Name", "Amount", "Type", "Remarks"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(expenses)

        for row_num, e in enumerate(expenses):
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(e.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(e.date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(e.name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{e.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(e.expense_type.value))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(e.remarks if e.remarks else ""))

            total_amount += e.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    def generate_sales_by_vendor_report(self):
        """
        Generates a report aggregating sales based on vendors associated with the sold products.
        """
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)

        # Fetch all SaleItems in the given date range associated with vendors
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)
            .join(Vendor, Vendor.id == Supplier.vendor_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if vendor_id:
            query = query.filter(Vendor.id == vendor_id)

        sale_items = query.all()

        # Group by vendor
        vendor_data = {}

        for si in sale_items:
            if not si.product.suppliers:
                continue  # Skip if product has no suppliers
            # Assuming each product has at least one supplier; attribute to all associated vendors
            for supplier in si.product.suppliers:
                vendor = supplier.vendor
                if not vendor:
                    continue  # Skip if supplier has no vendor
                if vendor.id not in vendor_data:
                    vendor_data[vendor.id] = {
                        'name': vendor.name,
                        'total_qty': 0.0,
                        'total_sale': 0.0,
                        'total_discount': 0.0,
                        'total_cost': 0.0
                    }

                if si.unit_type == 'pack':
                    total_qty = si.quantity * si.product.pack_size
                else:
                    total_qty = si.quantity

                vendor_data[vendor.id]['total_qty'] += total_qty
                vendor_data[vendor.id]['total_sale'] += total_qty * si.product.sale_price_single
                vendor_data[vendor.id]['total_cost'] += total_qty * si.product.purchase_price_single
                vendor_data[vendor.id]['total_discount'] += si.discount

        columns = ["Vendor Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        total_amount = total_discount_sum = total_cost_sum = total_profit = 0.0
        total_records = len(vendor_data)

        row_num = 0
        for v_id, data in vendor_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_amount += data['total_sale']
            total_discount_sum += data['total_discount']
            total_cost_sum += data['total_cost']
            total_profit += profit
            row_num += 1

        self.update_summary_boxes(total_amount, total_discount_sum, total_profit, total_records)


    def generate_purchases_by_vendor_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)  # Ensure this is properly populated in your UI

        query = self.session.query(PurchaseOrder).filter(
            func.date(PurchaseOrder.order_date).between(start_date, end_date)
        )
        if vendor_id:
            query = query.filter(PurchaseOrder.vendor_id == vendor_id)

        purchases = query.all()

        columns = ["Purchase ID", "Date", "Vendor", "Total Amount", "Number of Items"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(purchases)

        for row_num, po in enumerate(purchases):
            purchase_total = sum(item.total_price for item in po.items)  # Corrected relationship name
            items_count = len(po.items)  # Corrected relationship name
            vendor_name = po.vendor.name if po.vendor else "Unknown Vendor"

            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(po.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(po.order_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(vendor_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{purchase_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(str(items_count)))

            total_amount += purchase_total

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)



    
    
    def generate_inventory_report(self):
        """
        Generates the Inventory Report by pulling data from generate_inventory_report_data
        and then populating the QTableWidget, as well as updating the summary boxes.
        """
        # Get the user-chosen filters from the UI
        product_id = getattr(self, 'selected_product_id', None)
        stock_filter = self.stock_combo.currentText()

        # Fetch inventory data
        data = self.generate_inventory_report_data(product_id=product_id, stock_filter=stock_filter)

        # Define table columns (expanded to include current and previous calculations)
        columns = [
            "Product Name",
            "Singles",
            "Packs",
            "PCS",
            "PPS",
            "PCP",
            "PPP",
            "SCS",
            "SPS",
            "SCP",
            "SPP",
            "TP",
            "TS",
            "Profit",
            "Status",
        ]
        self.init_table(columns)

        # Track totals for the summary
        total_records = 0
        grand_total_purchase = 0.0
        grand_total_sale = 0.0
        grand_total_profit = 0.0

        # Populate the table
        for row_idx, item in enumerate(data):
            self.report_table.insertRow(row_idx)

            # Set each cell in the row
            self.report_table.setItem(row_idx, 0, QTableWidgetItem(str(item["product_name"])))
            self.report_table.setItem(row_idx, 1, QTableWidgetItem(f"{item['net_singles_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 2, QTableWidgetItem(f"{item['net_packs_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 3, QTableWidgetItem(f"{item['purchase_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['purchase_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['purchase_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['purchase_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['sale_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 8, QTableWidgetItem(f"{item['sale_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 9, QTableWidgetItem(f"{item['sale_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 10, QTableWidgetItem(f"{item['sale_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 11, QTableWidgetItem(f"{item['total_purchase']:.2f}"))
            self.report_table.setItem(row_idx, 12, QTableWidgetItem(f"{item['total_sale']:.2f}"))
            self.report_table.setItem(row_idx, 13, QTableWidgetItem(f"{item['profit']:.2f}"))
            self.report_table.setItem(row_idx, 14, QTableWidgetItem(item["stock_status"]))

            # Accumulate totals
            grand_total_purchase += item["total_purchase"]
            grand_total_sale += item["total_sale"]
            grand_total_profit += item["profit"]
            total_records += 1

        # Update summary boxes:
        # - totalAmountLabel: show the grand_total_purchase
        # - totalDiscountLabel: 0.00 (no discounts in inventory)
        # - totalProfitLabel: grand_total_profit
        # - totalRecordsLabel: total_records
        self.update_summary_boxes(
            total_amount=grand_total_purchase,
            total_discount=0.0,
            total_profit=grand_total_profit,
            total_records=total_records
        )

    # ------------------ Inventory Report ------------------
 

    def generate_inventory_report_data(self, product_id=None, stock_filter="All"):
        """
        Returns a list of dictionaries containing detailed inventory data for products.
        Each dictionary in the returned list has:
            {
                "product_name": str,
                "net_singles_in_stock": float,
                "net_packs_in_stock": float,
                "purchase_current_singles": float,
                "purchase_previous_singles": float,
                "purchase_current_packs": float,
                "purchase_previous_packs": float,
                "sale_current_singles": float,
                "sale_previous_singles": float,
                "sale_current_packs": float,
                "sale_previous_packs": float,
                "total_purchase": float,
                "total_sale": float,
                "profit": float,
                "stock_status": str,
                "total_stock_units": float
            }

        :param product_id: Optional product ID to filter on.
        :param stock_filter: "All", "Low Stock (<10)", "Medium Stock (10-50)", or "High Stock (>50)".
        :return: List of dictionaries (inventory rows).
        """
        query = self.session.query(Product)
        
        if product_id:
            query = query.filter(Product.id == product_id)
        
        # Include products where current or previous stock is greater than zero
        query = query.filter(
            or_(
                Product.stock_single >= 0,
                Product.stock_pack >= 0,
                Product.previous_stock_single >= 0,
                Product.previous_stock_pack >= 0
            )
        )

        products = query.all()
        results = []

        for product in products:
            # Current stock
            current_singles = product.stock_single
            current_packs = product.stock_pack

            # Previous stock (default to 0 if None)
            previous_singles = product.previous_stock_single or 0.0
            previous_packs = product.previous_stock_pack or 0.0

            # Calculate net stock (current - previous)
            net_singles = current_singles - previous_singles
            net_packs = current_packs - previous_packs

            # Log significant stock decreases
            if net_singles < 0 or net_packs < 0:
                logger.warning(
                    f"Product ID {product.id} ('{product.name}') has a negative net stock change. "
                    f"Singles: {net_singles}, Packs: {net_packs}."
                )

            # Set negative net stock to zero to maintain data integrity
            

            # Include only products with net stock > 0
            

            # Calculate purchases based on current net stock
            purchase_current_singles = net_singles * product.purchase_price_single
            purchase_current_packs = net_packs * product.purchase_price_pack

            # Calculate purchases based on previous stock
            purchase_previous_singles = previous_singles * product.previous_purchase_single
            purchase_previous_packs = previous_packs * product.previous_purchase_price

            # Calculate sales based on current net stock
            sale_current_singles = net_singles * product.sale_price_single
            sale_current_packs = net_packs * product.sale_price_pack

            # Calculate sales based on previous stock
            sale_previous_singles = previous_singles * product.previous_sale_single
            sale_previous_packs = previous_packs * product. previous_sale_price

            # Compute total purchases and sales
            total_purchase = (
                purchase_current_singles +
                purchase_previous_singles +
                purchase_current_packs +
                purchase_previous_packs
            )
            total_sale = (
                sale_current_singles +
                sale_previous_singles +
                sale_current_packs +
                sale_previous_packs
            )
            profit = total_sale - total_purchase

            # Combined stock units for filtering and "Low/Medium/High" labeling
            total_stock_units = current_singles + (current_packs * product.pack_size)
            status = self.get_stock_status(total_stock_units)

            # Apply the user's chosen filter (Low/Medium/High/All)
            if not self.should_include(stock_filter, total_stock_units):
                continue

            results.append({
                "product_name": product.name,
                "net_singles_in_stock": current_singles,
                "net_packs_in_stock": current_packs,
                "purchase_current_singles": purchase_current_singles,
                "purchase_previous_singles": purchase_previous_singles,
                "purchase_current_packs": purchase_current_packs,
                "purchase_previous_packs": purchase_previous_packs,
                "sale_current_singles": sale_current_singles,
                "sale_previous_singles": sale_previous_singles,
                "sale_current_packs": sale_current_packs,
                "sale_previous_packs": sale_previous_packs,
                "total_purchase": total_purchase,
                "total_sale": total_sale,
                "profit": profit,
                "stock_status": status,
                "total_stock_units": total_stock_units,
            })

        return results


    

    def should_include(self, stock_filter, total_stock_units):
        if stock_filter == "Low Stock (<10)" and total_stock_units < 10:
            return True
        elif stock_filter == "Medium Stock (10-50)" and 10 <= total_stock_units <= 50:
            return True
        elif stock_filter == "High Stock (>50)" and total_stock_units > 50:
            return True
        elif stock_filter == "All":
            return True
        return False

    def get_stock_status(self, stock_level):
        if stock_level < 10:
            return "Low Stock"
        elif 10 <= stock_level <= 50:
            return "Medium Stock"
        else:
            return "High Stock"

    # ------------------ Customer Credit Transactions ------------------

    def generate_customer_credit_transactions_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id =getattr(self, 'selected_Customer_id', None)

        query = self.session.query(CreditTransaction).filter(
            func.date(CreditTransaction.transaction_date).between(start_date, end_date)
        )
        if customer_id:
            query = query.filter(CreditTransaction.customer_id == customer_id)

        transactions = query.all()

        columns = ["Transaction ID", "Date", "Customer", "Amount", "Description"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(transactions)

        for row_num, t in enumerate(transactions):
            customer_name = t.customer.name if t.customer else "Unknown Customer"
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(t.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(t.transaction_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{t.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(t.description if t.description else ""))

            total_amount += t.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    # ------------------ Expense Reports ------------------

    def generate_expense_reports(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        expense_type = self.expense_type_combo.currentText() if hasattr(self, 'expense_type_combo') else None

        query = self.session.query(Expense).filter(
            func.date(Expense.date).between(start_date, end_date)
        )
        if expense_type and expense_type != "All Types":
            query = query.filter(Expense.expense_type == expense_type)

        expenses = query.all()

        columns = ["Expense ID", "Date", "Name", "Amount", "Type", "Remarks"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(expenses)

        for row_num, e in enumerate(expenses):
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(e.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(e.date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(e.name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{e.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(e.expense_type.value))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(e.remarks if e.remarks else ""))

            total_amount += e.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    def generate_sales_by_vendor_report(self):
        """
        Generates a report aggregating sales based on vendors associated with the sold products.
        """
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)

        # Fetch all SaleItems in the given date range associated with vendors
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)
            .join(Vendor, Vendor.id == Supplier.vendor_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if vendor_id:
            query = query.filter(Vendor.id == vendor_id)

        sale_items = query.all()

        # Group by vendor
        vendor_data = {}

        for si in sale_items:
            if not si.product.suppliers:
                continue  # Skip if product has no suppliers
            # Assuming each product has at least one supplier; attribute to all associated vendors
            for supplier in si.product.suppliers:
                vendor = supplier.vendor
                if not vendor:
                    continue  # Skip if supplier has no vendor
                if vendor.id not in vendor_data:
                    vendor_data[vendor.id] = {
                        'name': vendor.name,
                        'total_qty': 0.0,
                        'total_sale': 0.0,
                        'total_discount': 0.0,
                        'total_cost': 0.0
                    }

                if si.unit_type == 'pack':
                    total_qty = si.quantity * si.product.pack_size
                else:
                    total_qty = si.quantity

                vendor_data[vendor.id]['total_qty'] += total_qty
                vendor_data[vendor.id]['total_sale'] += total_qty * si.product.sale_price_single
                vendor_data[vendor.id]['total_cost'] += total_qty * si.product.purchase_price_single
                vendor_data[vendor.id]['total_discount'] += si.discount

        columns = ["Vendor Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        total_amount = total_discount_sum = total_cost_sum = total_profit = 0.0
        total_records = len(vendor_data)

        row_num = 0
        for v_id, data in vendor_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_amount += data['total_sale']
            total_discount_sum += data['total_discount']
            total_cost_sum += data['total_cost']
            total_profit += profit
            row_num += 1

        self.update_summary_boxes(total_amount, total_discount_sum, total_profit, total_records)


    def generate_purchases_by_vendor_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)  # Ensure this is properly populated in your UI

        query = self.session.query(PurchaseOrder).filter(
            func.date(PurchaseOrder.order_date).between(start_date, end_date)
        )
        if vendor_id:
            query = query.filter(PurchaseOrder.vendor_id == vendor_id)

        purchases = query.all()

        columns = ["Purchase ID", "Date", "Vendor", "Total Amount", "Number of Items"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(purchases)

        for row_num, po in enumerate(purchases):
            purchase_total = sum(item.total_price for item in po.items)  # Corrected relationship name
            items_count = len(po.items)  # Corrected relationship name
            vendor_name = po.vendor.name if po.vendor else "Unknown Vendor"

            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(po.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(po.order_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(vendor_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{purchase_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(str(items_count)))

            total_amount += purchase_total

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)



    
    
    def generate_inventory_report(self):
        """
        Generates the Inventory Report by pulling data from generate_inventory_report_data
        and then populating the QTableWidget, as well as updating the summary boxes.
        """
        # Get the user-chosen filters from the UI
        product_id = getattr(self, 'selected_product_id', None)
        stock_filter = self.stock_combo.currentText()

        # Fetch inventory data
        data = self.generate_inventory_report_data(product_id=product_id, stock_filter=stock_filter)

        # Define table columns (expanded to include current and previous calculations)
        columns = [
            "Product Name",
            "Singles",
            "Packs",
            "PCS",
            "PPS",
            "PCP",
            "PPP",
            "SCS",
            "SPS",
            "SCP",
            "SPP",
            "TP",
            "TS",
            "Profit",
            "Status",
        ]
        self.init_table(columns)

        # Track totals for the summary
        total_records = 0
        grand_total_purchase = 0.0
        grand_total_sale = 0.0
        grand_total_profit = 0.0

        # Populate the table
        for row_idx, item in enumerate(data):
            self.report_table.insertRow(row_idx)

            # Set each cell in the row
            self.report_table.setItem(row_idx, 0, QTableWidgetItem(str(item["product_name"])))
            self.report_table.setItem(row_idx, 1, QTableWidgetItem(f"{item['net_singles_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 2, QTableWidgetItem(f"{item['net_packs_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 3, QTableWidgetItem(f"{item['purchase_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['purchase_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['purchase_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['purchase_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['sale_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 8, QTableWidgetItem(f"{item['sale_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 9, QTableWidgetItem(f"{item['sale_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 10, QTableWidgetItem(f"{item['sale_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 11, QTableWidgetItem(f"{item['total_purchase']:.2f}"))
            self.report_table.setItem(row_idx, 12, QTableWidgetItem(f"{item['total_sale']:.2f}"))
            self.report_table.setItem(row_idx, 13, QTableWidgetItem(f"{item['profit']:.2f}"))
            self.report_table.setItem(row_idx, 14, QTableWidgetItem(item["stock_status"]))

            # Accumulate totals
            grand_total_purchase += item["total_purchase"]
            grand_total_sale += item["total_sale"]
            grand_total_profit += item["profit"]
            total_records += 1

        # Update summary boxes:
        # - totalAmountLabel: show the grand_total_purchase
        # - totalDiscountLabel: 0.00 (no discounts in inventory)
        # - totalProfitLabel: grand_total_profit
        # - totalRecordsLabel: total_records
        self.update_summary_boxes(
            total_amount=grand_total_purchase,
            total_discount=0.0,
            total_profit=grand_total_profit,
            total_records=total_records
        )

    # ------------------ Inventory Report ------------------
 

    def generate_inventory_report_data(self, product_id=None, stock_filter="All"):
        """
        Returns a list of dictionaries containing detailed inventory data for products.
        Each dictionary in the returned list has:
            {
                "product_name": str,
                "net_singles_in_stock": float,
                "net_packs_in_stock": float,
                "purchase_current_singles": float,
                "purchase_previous_singles": float,
                "purchase_current_packs": float,
                "purchase_previous_packs": float,
                "sale_current_singles": float,
                "sale_previous_singles": float,
                "sale_current_packs": float,
                "sale_previous_packs": float,
                "total_purchase": float,
                "total_sale": float,
                "profit": float,
                "stock_status": str,
                "total_stock_units": float
            }

        :param product_id: Optional product ID to filter on.
        :param stock_filter: "All", "Low Stock (<10)", "Medium Stock (10-50)", or "High Stock (>50)".
        :return: List of dictionaries (inventory rows).
        """
        query = self.session.query(Product)
        
        if product_id:
            query = query.filter(Product.id == product_id)
        
        # Include products where current or previous stock is greater than zero
        query = query.filter(
            or_(
                Product.stock_single >= 0,
                Product.stock_pack >= 0,
                Product.previous_stock_single >= 0,
                Product.previous_stock_pack >= 0
            )
        )

        products = query.all()
        results = []

        for product in products:
            # Current stock
            current_singles = product.stock_single
            current_packs = product.stock_pack

            # Previous stock (default to 0 if None)
            previous_singles = product.previous_stock_single or 0.0
            previous_packs = product.previous_stock_pack or 0.0

            # Calculate net stock (current - previous)
            net_singles = current_singles - previous_singles
            net_packs = current_packs - previous_packs

            # Log significant stock decreases
            if net_singles < 0 or net_packs < 0:
                logger.warning(
                    f"Product ID {product.id} ('{product.name}') has a negative net stock change. "
                    f"Singles: {net_singles}, Packs: {net_packs}."
                )

            # Set negative net stock to zero to maintain data integrity
            

            # Include only products with net stock > 0
            

            # Calculate purchases based on current net stock
            purchase_current_singles = net_singles * product.purchase_price_single
            purchase_current_packs = net_packs * product.purchase_price_pack

            # Calculate purchases based on previous stock
            purchase_previous_singles = previous_singles * product.previous_purchase_single
            purchase_previous_packs = previous_packs * product.previous_purchase_price

            # Calculate sales based on current net stock
            sale_current_singles = net_singles * product.sale_price_single
            sale_current_packs = net_packs * product.sale_price_pack

            # Calculate sales based on previous stock
            sale_previous_singles = previous_singles * product.previous_sale_single
            sale_previous_packs = previous_packs * product. previous_sale_price

            # Compute total purchases and sales
            total_purchase = (
                purchase_current_singles +
                purchase_previous_singles +
                purchase_current_packs +
                purchase_previous_packs
            )
            total_sale = (
                sale_current_singles +
                sale_previous_singles +
                sale_current_packs +
                sale_previous_packs
            )
            profit = total_sale - total_purchase

            # Combined stock units for filtering and "Low/Medium/High" labeling
            total_stock_units = current_singles + (current_packs * product.pack_size)
            status = self.get_stock_status(total_stock_units)

            # Apply the user's chosen filter (Low/Medium/High/All)
            if not self.should_include(stock_filter, total_stock_units):
                continue

            results.append({
                "product_name": product.name,
                "net_singles_in_stock": current_singles,
                "net_packs_in_stock": current_packs,
                "purchase_current_singles": purchase_current_singles,
                "purchase_previous_singles": purchase_previous_singles,
                "purchase_current_packs": purchase_current_packs,
                "purchase_previous_packs": purchase_previous_packs,
                "sale_current_singles": sale_current_singles,
                "sale_previous_singles": sale_previous_singles,
                "sale_current_packs": sale_current_packs,
                "sale_previous_packs": sale_previous_packs,
                "total_purchase": total_purchase,
                "total_sale": total_sale,
                "profit": profit,
                "stock_status": status,
                "total_stock_units": total_stock_units,
            })

        return results


    

    def should_include(self, stock_filter, total_stock_units):
        if stock_filter == "Low Stock (<10)" and total_stock_units < 10:
            return True
        elif stock_filter == "Medium Stock (10-50)" and 10 <= total_stock_units <= 50:
            return True
        elif stock_filter == "High Stock (>50)" and total_stock_units > 50:
            return True
        elif stock_filter == "All":
            return True
        return False

    def get_stock_status(self, stock_level):
        if stock_level < 10:
            return "Low Stock"
        elif 10 <= stock_level <= 50:
            return "Medium Stock"
        else:
            return "High Stock"

    # ------------------ Customer Credit Transactions ------------------

    def generate_customer_credit_transactions_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id =getattr(self, 'selected_Customer_id', None)

        query = self.session.query(CreditTransaction).filter(
            func.date(CreditTransaction.transaction_date).between(start_date, end_date)
        )
        if customer_id:
            query = query.filter(CreditTransaction.customer_id == customer_id)

        transactions = query.all()

        columns = ["Transaction ID", "Date", "Customer", "Amount", "Description"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(transactions)

        for row_num, t in enumerate(transactions):
            customer_name = t.customer.name if t.customer else "Unknown Customer"
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(t.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(t.transaction_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{t.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(t.description if t.description else ""))

            total_amount += t.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    # ------------------ Expense Reports ------------------

    def generate_expense_reports(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        expense_type = self.expense_type_combo.currentText() if hasattr(self, 'expense_type_combo') else None

        query = self.session.query(Expense).filter(
            func.date(Expense.date).between(start_date, end_date)
        )
        if expense_type and expense_type != "All Types":
            query = query.filter(Expense.expense_type == expense_type)

        expenses = query.all()

        columns = ["Expense ID", "Date", "Name", "Amount", "Type", "Remarks"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(expenses)

        for row_num, e in enumerate(expenses):
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(e.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(e.date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(e.name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{e.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(e.expense_type.value))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(e.remarks if e.remarks else ""))

            total_amount += e.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    def generate_sales_by_vendor_report(self):
        """
        Generates a report aggregating sales based on vendors associated with the sold products.
        """
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)

        # Fetch all SaleItems in the given date range associated with vendors
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)
            .join(Vendor, Vendor.id == Supplier.vendor_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if vendor_id:
            query = query.filter(Vendor.id == vendor_id)

        sale_items = query.all()

        # Group by vendor
        vendor_data = {}

        for si in sale_items:
            if not si.product.suppliers:
                continue  # Skip if product has no suppliers
            # Assuming each product has at least one supplier; attribute to all associated vendors
            for supplier in si.product.suppliers:
                vendor = supplier.vendor
                if not vendor:
                    continue  # Skip if supplier has no vendor
                if vendor.id not in vendor_data:
                    vendor_data[vendor.id] = {
                        'name': vendor.name,
                        'total_qty': 0.0,
                        'total_sale': 0.0,
                        'total_discount': 0.0,
                        'total_cost': 0.0
                    }

                if si.unit_type == 'pack':
                    total_qty = si.quantity * si.product.pack_size
                else:
                    total_qty = si.quantity

                vendor_data[vendor.id]['total_qty'] += total_qty
                vendor_data[vendor.id]['total_sale'] += total_qty * si.product.sale_price_single
                vendor_data[vendor.id]['total_cost'] += total_qty * si.product.purchase_price_single
                vendor_data[vendor.id]['total_discount'] += si.discount

        columns = ["Vendor Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        total_amount = total_discount_sum = total_cost_sum = total_profit = 0.0
        total_records = len(vendor_data)

        row_num = 0
        for v_id, data in vendor_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_amount += data['total_sale']
            total_discount_sum += data['total_discount']
            total_cost_sum += data['total_cost']
            total_profit += profit
            row_num += 1

        self.update_summary_boxes(total_amount, total_discount_sum, total_profit, total_records)


    def generate_purchases_by_vendor_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)  # Ensure this is properly populated in your UI

        query = self.session.query(PurchaseOrder).filter(
            func.date(PurchaseOrder.order_date).between(start_date, end_date)
        )
        if vendor_id:
            query = query.filter(PurchaseOrder.vendor_id == vendor_id)

        purchases = query.all()

        columns = ["Purchase ID", "Date", "Vendor", "Total Amount", "Number of Items"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(purchases)

        for row_num, po in enumerate(purchases):
            purchase_total = sum(item.total_price for item in po.items)  # Corrected relationship name
            items_count = len(po.items)  # Corrected relationship name
            vendor_name = po.vendor.name if po.vendor else "Unknown Vendor"

            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(po.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(po.order_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(vendor_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{purchase_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(str(items_count)))

            total_amount += purchase_total

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)



    
    
    def generate_inventory_report(self):
        """
        Generates the Inventory Report by pulling data from generate_inventory_report_data
        and then populating the QTableWidget, as well as updating the summary boxes.
        """
        # Get the user-chosen filters from the UI
        product_id = getattr(self, 'selected_product_id', None)
        stock_filter = self.stock_combo.currentText()

        # Fetch inventory data
        data = self.generate_inventory_report_data(product_id=product_id, stock_filter=stock_filter)

        # Define table columns (expanded to include current and previous calculations)
        columns = [
            "Product Name",
            "Singles",
            "Packs",
            "PCS",
            "PPS",
            "PCP",
            "PPP",
            "SCS",
            "SPS",
            "SCP",
            "SPP",
            "TP",
            "TS",
            "Profit",
            "Status",
        ]
        self.init_table(columns)

        # Track totals for the summary
        total_records = 0
        grand_total_purchase = 0.0
        grand_total_sale = 0.0
        grand_total_profit = 0.0

        # Populate the table
        for row_idx, item in enumerate(data):
            self.report_table.insertRow(row_idx)

            # Set each cell in the row
            self.report_table.setItem(row_idx, 0, QTableWidgetItem(str(item["product_name"])))
            self.report_table.setItem(row_idx, 1, QTableWidgetItem(f"{item['net_singles_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 2, QTableWidgetItem(f"{item['net_packs_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 3, QTableWidgetItem(f"{item['purchase_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['purchase_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['purchase_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['purchase_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['sale_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 8, QTableWidgetItem(f"{item['sale_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 9, QTableWidgetItem(f"{item['sale_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 10, QTableWidgetItem(f"{item['sale_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 11, QTableWidgetItem(f"{item['total_purchase']:.2f}"))
            self.report_table.setItem(row_idx, 12, QTableWidgetItem(f"{item['total_sale']:.2f}"))
            self.report_table.setItem(row_idx, 13, QTableWidgetItem(f"{item['profit']:.2f}"))
            self.report_table.setItem(row_idx, 14, QTableWidgetItem(item["stock_status"]))

            # Accumulate totals
            grand_total_purchase += item["total_purchase"]
            grand_total_sale += item["total_sale"]
            grand_total_profit += item["profit"]
            total_records += 1

        # Update summary boxes:
        # - totalAmountLabel: show the grand_total_purchase
        # - totalDiscountLabel: 0.00 (no discounts in inventory)
        # - totalProfitLabel: grand_total_profit
        # - totalRecordsLabel: total_records
        self.update_summary_boxes(
            total_amount=grand_total_purchase,
            total_discount=0.0,
            total_profit=grand_total_profit,
            total_records=total_records
        )

    # ------------------ Inventory Report ------------------
 

    def generate_inventory_report_data(self, product_id=None, stock_filter="All"):
        """
        Returns a list of dictionaries containing detailed inventory data for products.
        Each dictionary in the returned list has:
            {
                "product_name": str,
                "net_singles_in_stock": float,
                "net_packs_in_stock": float,
                "purchase_current_singles": float,
                "purchase_previous_singles": float,
                "purchase_current_packs": float,
                "purchase_previous_packs": float,
                "sale_current_singles": float,
                "sale_previous_singles": float,
                "sale_current_packs": float,
                "sale_previous_packs": float,
                "total_purchase": float,
                "total_sale": float,
                "profit": float,
                "stock_status": str,
                "total_stock_units": float
            }

        :param product_id: Optional product ID to filter on.
        :param stock_filter: "All", "Low Stock (<10)", "Medium Stock (10-50)", or "High Stock (>50)".
        :return: List of dictionaries (inventory rows).
        """
        query = self.session.query(Product)
        
        if product_id:
            query = query.filter(Product.id == product_id)
        
        # Include products where current or previous stock is greater than zero
        query = query.filter(
            or_(
                Product.stock_single >= 0,
                Product.stock_pack >= 0,
                Product.previous_stock_single >= 0,
                Product.previous_stock_pack >= 0
            )
        )

        products = query.all()
        results = []

        for product in products:
            # Current stock
            current_singles = product.stock_single
            current_packs = product.stock_pack

            # Previous stock (default to 0 if None)
            previous_singles = product.previous_stock_single or 0.0
            previous_packs = product.previous_stock_pack or 0.0

            # Calculate net stock (current - previous)
            net_singles = current_singles - previous_singles
            net_packs = current_packs - previous_packs

            # Log significant stock decreases
            if net_singles < 0 or net_packs < 0:
                logger.warning(
                    f"Product ID {product.id} ('{product.name}') has a negative net stock change. "
                    f"Singles: {net_singles}, Packs: {net_packs}."
                )

            # Set negative net stock to zero to maintain data integrity
            

            # Include only products with net stock > 0
            

            # Calculate purchases based on current net stock
            purchase_current_singles = net_singles * product.purchase_price_single
            purchase_current_packs = net_packs * product.purchase_price_pack

            # Calculate purchases based on previous stock
            purchase_previous_singles = previous_singles * product.previous_purchase_single
            purchase_previous_packs = previous_packs * product.previous_purchase_price

            # Calculate sales based on current net stock
            sale_current_singles = net_singles * product.sale_price_single
            sale_current_packs = net_packs * product.sale_price_pack

            # Calculate sales based on previous stock
            sale_previous_singles = previous_singles * product.previous_sale_single
            sale_previous_packs = previous_packs * product. previous_sale_price

            # Compute total purchases and sales
            total_purchase = (
                purchase_current_singles +
                purchase_previous_singles +
                purchase_current_packs +
                purchase_previous_packs
            )
            total_sale = (
                sale_current_singles +
                sale_previous_singles +
                sale_current_packs +
                sale_previous_packs
            )
            profit = total_sale - total_purchase

            # Combined stock units for filtering and "Low/Medium/High" labeling
            total_stock_units = current_singles + (current_packs * product.pack_size)
            status = self.get_stock_status(total_stock_units)

            # Apply the user's chosen filter (Low/Medium/High/All)
            if not self.should_include(stock_filter, total_stock_units):
                continue

            results.append({
                "product_name": product.name,
                "net_singles_in_stock": current_singles,
                "net_packs_in_stock": current_packs,
                "purchase_current_singles": purchase_current_singles,
                "purchase_previous_singles": purchase_previous_singles,
                "purchase_current_packs": purchase_current_packs,
                "purchase_previous_packs": purchase_previous_packs,
                "sale_current_singles": sale_current_singles,
                "sale_previous_singles": sale_previous_singles,
                "sale_current_packs": sale_current_packs,
                "sale_previous_packs": sale_previous_packs,
                "total_purchase": total_purchase,
                "total_sale": total_sale,
                "profit": profit,
                "stock_status": status,
                "total_stock_units": total_stock_units,
            })

        return results


    

    def should_include(self, stock_filter, total_stock_units):
        if stock_filter == "Low Stock (<10)" and total_stock_units < 10:
            return True
        elif stock_filter == "Medium Stock (10-50)" and 10 <= total_stock_units <= 50:
            return True
        elif stock_filter == "High Stock (>50)" and total_stock_units > 50:
            return True
        elif stock_filter == "All":
            return True
        return False

    def get_stock_status(self, stock_level):
        if stock_level < 10:
            return "Low Stock"
        elif 10 <= stock_level <= 50:
            return "Medium Stock"
        else:
            return "High Stock"

    # ------------------ Customer Credit Transactions ------------------

    def generate_customer_credit_transactions_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id =getattr(self, 'selected_Customer_id', None)

        query = self.session.query(CreditTransaction).filter(
            func.date(CreditTransaction.transaction_date).between(start_date, end_date)
        )
        if customer_id:
            query = query.filter(CreditTransaction.customer_id == customer_id)

        transactions = query.all()

        columns = ["Transaction ID", "Date", "Customer", "Amount", "Description"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(transactions)

        for row_num, t in enumerate(transactions):
            customer_name = t.customer.name if t.customer else "Unknown Customer"
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(t.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(t.transaction_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{t.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(t.description if t.description else ""))

            total_amount += t.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    # ------------------ Expense Reports ------------------

    def generate_expense_reports(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        expense_type = self.expense_type_combo.currentText() if hasattr(self, 'expense_type_combo') else None

        query = self.session.query(Expense).filter(
            func.date(Expense.date).between(start_date, end_date)
        )
        if expense_type and expense_type != "All Types":
            query = query.filter(Expense.expense_type == expense_type)

        expenses = query.all()

        columns = ["Expense ID", "Date", "Name", "Amount", "Type", "Remarks"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(expenses)

        for row_num, e in enumerate(expenses):
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(e.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(e.date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(e.name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{e.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(e.expense_type.value))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(e.remarks if e.remarks else ""))

            total_amount += e.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    def generate_sales_by_vendor_report(self):
        """
        Generates a report aggregating sales based on vendors associated with the sold products.
        """
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)

        # Fetch all SaleItems in the given date range associated with vendors
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)
            .join(Vendor, Vendor.id == Supplier.vendor_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if vendor_id:
            query = query.filter(Vendor.id == vendor_id)

        sale_items = query.all()

        # Group by vendor
        vendor_data = {}

        for si in sale_items:
            if not si.product.suppliers:
                continue  # Skip if product has no suppliers
            # Assuming each product has at least one supplier; attribute to all associated vendors
            for supplier in si.product.suppliers:
                vendor = supplier.vendor
                if not vendor:
                    continue  # Skip if supplier has no vendor
                if vendor.id not in vendor_data:
                    vendor_data[vendor.id] = {
                        'name': vendor.name,
                        'total_qty': 0.0,
                        'total_sale': 0.0,
                        'total_discount': 0.0,
                        'total_cost': 0.0
                    }

                if si.unit_type == 'pack':
                    total_qty = si.quantity * si.product.pack_size
                else:
                    total_qty = si.quantity

                vendor_data[vendor.id]['total_qty'] += total_qty
                vendor_data[vendor.id]['total_sale'] += total_qty * si.product.sale_price_single
                vendor_data[vendor.id]['total_cost'] += total_qty * si.product.purchase_price_single
                vendor_data[vendor.id]['total_discount'] += si.discount

        columns = ["Vendor Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        total_amount = total_discount_sum = total_cost_sum = total_profit = 0.0
        total_records = len(vendor_data)

        row_num = 0
        for v_id, data in vendor_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_amount += data['total_sale']
            total_discount_sum += data['total_discount']
            total_cost_sum += data['total_cost']
            total_profit += profit
            row_num += 1

        self.update_summary_boxes(total_amount, total_discount_sum, total_profit, total_records)


    def generate_purchases_by_vendor_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)  # Ensure this is properly populated in your UI

        query = self.session.query(PurchaseOrder).filter(
            func.date(PurchaseOrder.order_date).between(start_date, end_date)
        )
        if vendor_id:
            query = query.filter(PurchaseOrder.vendor_id == vendor_id)

        purchases = query.all()

        columns = ["Purchase ID", "Date", "Vendor", "Total Amount", "Number of Items"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(purchases)

        for row_num, po in enumerate(purchases):
            purchase_total = sum(item.total_price for item in po.items)  # Corrected relationship name
            items_count = len(po.items)  # Corrected relationship name
            vendor_name = po.vendor.name if po.vendor else "Unknown Vendor"

            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(po.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(po.order_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(vendor_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{purchase_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(str(items_count)))

            total_amount += purchase_total

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)



    
    
    def generate_inventory_report(self):
        """
        Generates the Inventory Report by pulling data from generate_inventory_report_data
        and then populating the QTableWidget, as well as updating the summary boxes.
        """
        # Get the user-chosen filters from the UI
        product_id = getattr(self, 'selected_product_id', None)
        stock_filter = self.stock_combo.currentText()

        # Fetch inventory data
        data = self.generate_inventory_report_data(product_id=product_id, stock_filter=stock_filter)

        # Define table columns (expanded to include current and previous calculations)
        columns = [
            "Product Name",
            "Singles",
            "Packs",
            "PCS",
            "PPS",
            "PCP",
            "PPP",
            "SCS",
            "SPS",
            "SCP",
            "SPP",
            "TP",
            "TS",
            "Profit",
            "Status",
        ]
        self.init_table(columns)

        # Track totals for the summary
        total_records = 0
        grand_total_purchase = 0.0
        grand_total_sale = 0.0
        grand_total_profit = 0.0

        # Populate the table
        for row_idx, item in enumerate(data):
            self.report_table.insertRow(row_idx)

            # Set each cell in the row
            self.report_table.setItem(row_idx, 0, QTableWidgetItem(str(item["product_name"])))
            self.report_table.setItem(row_idx, 1, QTableWidgetItem(f"{item['net_singles_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 2, QTableWidgetItem(f"{item['net_packs_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 3, QTableWidgetItem(f"{item['purchase_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['purchase_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['purchase_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['purchase_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['sale_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 8, QTableWidgetItem(f"{item['sale_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 9, QTableWidgetItem(f"{item['sale_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 10, QTableWidgetItem(f"{item['sale_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 11, QTableWidgetItem(f"{item['total_purchase']:.2f}"))
            self.report_table.setItem(row_idx, 12, QTableWidgetItem(f"{item['total_sale']:.2f}"))
            self.report_table.setItem(row_idx, 13, QTableWidgetItem(f"{item['profit']:.2f}"))
            self.report_table.setItem(row_idx, 14, QTableWidgetItem(item["stock_status"]))

            # Accumulate totals
            grand_total_purchase += item["total_purchase"]
            grand_total_sale += item["total_sale"]
            grand_total_profit += item["profit"]
            total_records += 1

        # Update summary boxes:
        # - totalAmountLabel: show the grand_total_purchase
        # - totalDiscountLabel: 0.00 (no discounts in inventory)
        # - totalProfitLabel: grand_total_profit
        # - totalRecordsLabel: total_records
        self.update_summary_boxes(
            total_amount=grand_total_purchase,
            total_discount=0.0,
            total_profit=grand_total_profit,
            total_records=total_records
        )

    # ------------------ Inventory Report ------------------
 

    def generate_inventory_report_data(self, product_id=None, stock_filter="All"):
        """
        Returns a list of dictionaries containing detailed inventory data for products.
        Each dictionary in the returned list has:
            {
                "product_name": str,
                "net_singles_in_stock": float,
                "net_packs_in_stock": float,
                "purchase_current_singles": float,
                "purchase_previous_singles": float,
                "purchase_current_packs": float,
                "purchase_previous_packs": float,
                "sale_current_singles": float,
                "sale_previous_singles": float,
                "sale_current_packs": float,
                "sale_previous_packs": float,
                "total_purchase": float,
                "total_sale": float,
                "profit": float,
                "stock_status": str,
                "total_stock_units": float
            }

        :param product_id: Optional product ID to filter on.
        :param stock_filter: "All", "Low Stock (<10)", "Medium Stock (10-50)", or "High Stock (>50)".
        :return: List of dictionaries (inventory rows).
        """
        query = self.session.query(Product)
        
        if product_id:
            query = query.filter(Product.id == product_id)
        
        # Include products where current or previous stock is greater than zero
        query = query.filter(
            or_(
                Product.stock_single >= 0,
                Product.stock_pack >= 0,
                Product.previous_stock_single >= 0,
                Product.previous_stock_pack >= 0
            )
        )

        products = query.all()
        results = []

        for product in products:
            # Current stock
            current_singles = product.stock_single
            current_packs = product.stock_pack

            # Previous stock (default to 0 if None)
            previous_singles = product.previous_stock_single or 0.0
            previous_packs = product.previous_stock_pack or 0.0

            # Calculate net stock (current - previous)
            net_singles = current_singles - previous_singles
            net_packs = current_packs - previous_packs

            # Log significant stock decreases
            if net_singles < 0 or net_packs < 0:
                logger.warning(
                    f"Product ID {product.id} ('{product.name}') has a negative net stock change. "
                    f"Singles: {net_singles}, Packs: {net_packs}."
                )

            # Set negative net stock to zero to maintain data integrity
            

            # Include only products with net stock > 0
            

            # Calculate purchases based on current net stock
            purchase_current_singles = net_singles * product.purchase_price_single
            purchase_current_packs = net_packs * product.purchase_price_pack

            # Calculate purchases based on previous stock
            purchase_previous_singles = previous_singles * product.previous_purchase_single
            purchase_previous_packs = previous_packs * product.previous_purchase_price

            # Calculate sales based on current net stock
            sale_current_singles = net_singles * product.sale_price_single
            sale_current_packs = net_packs * product.sale_price_pack

            # Calculate sales based on previous stock
            sale_previous_singles = previous_singles * product.previous_sale_single
            sale_previous_packs = previous_packs * product. previous_sale_price

            # Compute total purchases and sales
            total_purchase = (
                purchase_current_singles +
                purchase_previous_singles +
                purchase_current_packs +
                purchase_previous_packs
            )
            total_sale = (
                sale_current_singles +
                sale_previous_singles +
                sale_current_packs +
                sale_previous_packs
            )
            profit = total_sale - total_purchase

            # Combined stock units for filtering and "Low/Medium/High" labeling
            total_stock_units = current_singles + (current_packs * product.pack_size)
            status = self.get_stock_status(total_stock_units)

            # Apply the user's chosen filter (Low/Medium/High/All)
            if not self.should_include(stock_filter, total_stock_units):
                continue

            results.append({
                "product_name": product.name,
                "net_singles_in_stock": current_singles,
                "net_packs_in_stock": current_packs,
                "purchase_current_singles": purchase_current_singles,
                "purchase_previous_singles": purchase_previous_singles,
                "purchase_current_packs": purchase_current_packs,
                "purchase_previous_packs": purchase_previous_packs,
                "sale_current_singles": sale_current_singles,
                "sale_previous_singles": sale_previous_singles,
                "sale_current_packs": sale_current_packs,
                "sale_previous_packs": sale_previous_packs,
                "total_purchase": total_purchase,
                "total_sale": total_sale,
                "profit": profit,
                "stock_status": status,
                "total_stock_units": total_stock_units,
            })

        return results


    

    def should_include(self, stock_filter, total_stock_units):
        if stock_filter == "Low Stock (<10)" and total_stock_units < 10:
            return True
        elif stock_filter == "Medium Stock (10-50)" and 10 <= total_stock_units <= 50:
            return True
        elif stock_filter == "High Stock (>50)" and total_stock_units > 50:
            return True
        elif stock_filter == "All":
            return True
        return False

    def get_stock_status(self, stock_level):
        if stock_level < 10:
            return "Low Stock"
        elif 10 <= stock_level <= 50:
            return "Medium Stock"
        else:
            return "High Stock"

    # ------------------ Customer Credit Transactions ------------------

    def generate_customer_credit_transactions_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id =getattr(self, 'selected_Customer_id', None)

        query = self.session.query(CreditTransaction).filter(
            func.date(CreditTransaction.transaction_date).between(start_date, end_date)
        )
        if customer_id:
            query = query.filter(CreditTransaction.customer_id == customer_id)

        transactions = query.all()

        columns = ["Transaction ID", "Date", "Customer", "Amount", "Description"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(transactions)

        for row_num, t in enumerate(transactions):
            customer_name = t.customer.name if t.customer else "Unknown Customer"
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(t.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(t.transaction_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{t.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(t.description if t.description else ""))

            total_amount += t.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    # ------------------ Expense Reports ------------------

    def generate_expense_reports(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        expense_type = self.expense_type_combo.currentText() if hasattr(self, 'expense_type_combo') else None

        query = self.session.query(Expense).filter(
            func.date(Expense.date).between(start_date, end_date)
        )
        if expense_type and expense_type != "All Types":
            query = query.filter(Expense.expense_type == expense_type)

        expenses = query.all()

        columns = ["Expense ID", "Date", "Name", "Amount", "Type", "Remarks"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(expenses)

        for row_num, e in enumerate(expenses):
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(e.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(e.date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(e.name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{e.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(e.expense_type.value))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(e.remarks if e.remarks else ""))

            total_amount += e.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    def generate_sales_by_vendor_report(self):
        """
        Generates a report aggregating sales based on vendors associated with the sold products.
        """
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)

        # Fetch all SaleItems in the given date range associated with vendors
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)
            .join(Vendor, Vendor.id == Supplier.vendor_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if vendor_id:
            query = query.filter(Vendor.id == vendor_id)

        sale_items = query.all()

        # Group by vendor
        vendor_data = {}

        for si in sale_items:
            if not si.product.suppliers:
                continue  # Skip if product has no suppliers
            # Assuming each product has at least one supplier; attribute to all associated vendors
            for supplier in si.product.suppliers:
                vendor = supplier.vendor
                if not vendor:
                    continue  # Skip if supplier has no vendor
                if vendor.id not in vendor_data:
                    vendor_data[vendor.id] = {
                        'name': vendor.name,
                        'total_qty': 0.0,
                        'total_sale': 0.0,
                        'total_discount': 0.0,
                        'total_cost': 0.0
                    }

                if si.unit_type == 'pack':
                    total_qty = si.quantity * si.product.pack_size
                else:
                    total_qty = si.quantity

                vendor_data[vendor.id]['total_qty'] += total_qty
                vendor_data[vendor.id]['total_sale'] += total_qty * si.product.sale_price_single
                vendor_data[vendor.id]['total_cost'] += total_qty * si.product.purchase_price_single
                vendor_data[vendor.id]['total_discount'] += si.discount

        columns = ["Vendor Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        total_amount = total_discount_sum = total_cost_sum = total_profit = 0.0
        total_records = len(vendor_data)

        row_num = 0
        for v_id, data in vendor_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_amount += data['total_sale']
            total_discount_sum += data['total_discount']
            total_cost_sum += data['total_cost']
            total_profit += profit
            row_num += 1

        self.update_summary_boxes(total_amount, total_discount_sum, total_profit, total_records)


    def generate_purchases_by_vendor_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)  # Ensure this is properly populated in your UI

        query = self.session.query(PurchaseOrder).filter(
            func.date(PurchaseOrder.order_date).between(start_date, end_date)
        )
        if vendor_id:
            query = query.filter(PurchaseOrder.vendor_id == vendor_id)

        purchases = query.all()

        columns = ["Purchase ID", "Date", "Vendor", "Total Amount", "Number of Items"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(purchases)

        for row_num, po in enumerate(purchases):
            purchase_total = sum(item.total_price for item in po.items)  # Corrected relationship name
            items_count = len(po.items)  # Corrected relationship name
            vendor_name = po.vendor.name if po.vendor else "Unknown Vendor"

            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(po.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(po.order_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(vendor_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{purchase_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(str(items_count)))

            total_amount += purchase_total

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)



    
    
    def generate_inventory_report(self):
        """
        Generates the Inventory Report by pulling data from generate_inventory_report_data
        and then populating the QTableWidget, as well as updating the summary boxes.
        """
        # Get the user-chosen filters from the UI
        product_id = getattr(self, 'selected_product_id', None)
        stock_filter = self.stock_combo.currentText()

        # Fetch inventory data
        data = self.generate_inventory_report_data(product_id=product_id, stock_filter=stock_filter)

        # Define table columns (expanded to include current and previous calculations)
        columns = [
            "Product Name",
            "Singles",
            "Packs",
            "PCS",
            "PPS",
            "PCP",
            "PPP",
            "SCS",
            "SPS",
            "SCP",
            "SPP",
            "TP",
            "TS",
            "Profit",
            "Status",
        ]
        self.init_table(columns)

        # Track totals for the summary
        total_records = 0
        grand_total_purchase = 0.0
        grand_total_sale = 0.0
        grand_total_profit = 0.0

        # Populate the table
        for row_idx, item in enumerate(data):
            self.report_table.insertRow(row_idx)

            # Set each cell in the row
            self.report_table.setItem(row_idx, 0, QTableWidgetItem(str(item["product_name"])))
            self.report_table.setItem(row_idx, 1, QTableWidgetItem(f"{item['net_singles_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 2, QTableWidgetItem(f"{item['net_packs_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 3, QTableWidgetItem(f"{item['purchase_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['purchase_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['purchase_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['purchase_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['sale_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 8, QTableWidgetItem(f"{item['sale_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 9, QTableWidgetItem(f"{item['sale_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 10, QTableWidgetItem(f"{item['sale_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 11, QTableWidgetItem(f"{item['total_purchase']:.2f}"))
            self.report_table.setItem(row_idx, 12, QTableWidgetItem(f"{item['total_sale']:.2f}"))
            self.report_table.setItem(row_idx, 13, QTableWidgetItem(f"{item['profit']:.2f}"))
            self.report_table.setItem(row_idx, 14, QTableWidgetItem(item["stock_status"]))

            # Accumulate totals
            grand_total_purchase += item["total_purchase"]
            grand_total_sale += item["total_sale"]
            grand_total_profit += item["profit"]
            total_records += 1

        # Update summary boxes:
        # - totalAmountLabel: show the grand_total_purchase
        # - totalDiscountLabel: 0.00 (no discounts in inventory)
        # - totalProfitLabel: grand_total_profit
        # - totalRecordsLabel: total_records
        self.update_summary_boxes(
            total_amount=grand_total_purchase,
            total_discount=0.0,
            total_profit=grand_total_profit,
            total_records=total_records
        )

    # ------------------ Inventory Report ------------------
 

    def generate_inventory_report_data(self, product_id=None, stock_filter="All"):
        """
        Returns a list of dictionaries containing detailed inventory data for products.
        Each dictionary in the returned list has:
            {
                "product_name": str,
                "net_singles_in_stock": float,
                "net_packs_in_stock": float,
                "purchase_current_singles": float,
                "purchase_previous_singles": float,
                "purchase_current_packs": float,
                "purchase_previous_packs": float,
                "sale_current_singles": float,
                "sale_previous_singles": float,
                "sale_current_packs": float,
                "sale_previous_packs": float,
                "total_purchase": float,
                "total_sale": float,
                "profit": float,
                "stock_status": str,
                "total_stock_units": float
            }

        :param product_id: Optional product ID to filter on.
        :param stock_filter: "All", "Low Stock (<10)", "Medium Stock (10-50)", or "High Stock (>50)".
        :return: List of dictionaries (inventory rows).
        """
        query = self.session.query(Product)
        
        if product_id:
            query = query.filter(Product.id == product_id)
        
        # Include products where current or previous stock is greater than zero
        query = query.filter(
            or_(
                Product.stock_single >= 0,
                Product.stock_pack >= 0,
                Product.previous_stock_single >= 0,
                Product.previous_stock_pack >= 0
            )
        )

        products = query.all()
        results = []

        for product in products:
            # Current stock
            current_singles = product.stock_single
            current_packs = product.stock_pack

            # Previous stock (default to 0 if None)
            previous_singles = product.previous_stock_single or 0.0
            previous_packs = product.previous_stock_pack or 0.0

            # Calculate net stock (current - previous)
            net_singles = current_singles - previous_singles
            net_packs = current_packs - previous_packs

            # Log significant stock decreases
            if net_singles < 0 or net_packs < 0:
                logger.warning(
                    f"Product ID {product.id} ('{product.name}') has a negative net stock change. "
                    f"Singles: {net_singles}, Packs: {net_packs}."
                )

            # Set negative net stock to zero to maintain data integrity
            

            # Include only products with net stock > 0
            

            # Calculate purchases based on current net stock
            purchase_current_singles = net_singles * product.purchase_price_single
            purchase_current_packs = net_packs * product.purchase_price_pack

            # Calculate purchases based on previous stock
            purchase_previous_singles = previous_singles * product.previous_purchase_single
            purchase_previous_packs = previous_packs * product.previous_purchase_price

            # Calculate sales based on current net stock
            sale_current_singles = net_singles * product.sale_price_single
            sale_current_packs = net_packs * product.sale_price_pack

            # Calculate sales based on previous stock
            sale_previous_singles = previous_singles * product.previous_sale_single
            sale_previous_packs = previous_packs * product. previous_sale_price

            # Compute total purchases and sales
            total_purchase = (
                purchase_current_singles +
                purchase_previous_singles +
                purchase_current_packs +
                purchase_previous_packs
            )
            total_sale = (
                sale_current_singles +
                sale_previous_singles +
                sale_current_packs +
                sale_previous_packs
            )
            profit = total_sale - total_purchase

            # Combined stock units for filtering and "Low/Medium/High" labeling
            total_stock_units = current_singles + (current_packs * product.pack_size)
            status = self.get_stock_status(total_stock_units)

            # Apply the user's chosen filter (Low/Medium/High/All)
            if not self.should_include(stock_filter, total_stock_units):
                continue

            results.append({
                "product_name": product.name,
                "net_singles_in_stock": current_singles,
                "net_packs_in_stock": current_packs,
                "purchase_current_singles": purchase_current_singles,
                "purchase_previous_singles": purchase_previous_singles,
                "purchase_current_packs": purchase_current_packs,
                "purchase_previous_packs": purchase_previous_packs,
                "sale_current_singles": sale_current_singles,
                "sale_previous_singles": sale_previous_singles,
                "sale_current_packs": sale_current_packs,
                "sale_previous_packs": sale_previous_packs,
                "total_purchase": total_purchase,
                "total_sale": total_sale,
                "profit": profit,
                "stock_status": status,
                "total_stock_units": total_stock_units,
            })

        return results


    

    def should_include(self, stock_filter, total_stock_units):
        if stock_filter == "Low Stock (<10)" and total_stock_units < 10:
            return True
        elif stock_filter == "Medium Stock (10-50)" and 10 <= total_stock_units <= 50:
            return True
        elif stock_filter == "High Stock (>50)" and total_stock_units > 50:
            return True
        elif stock_filter == "All":
            return True
        return False

    def get_stock_status(self, stock_level):
        if stock_level < 10:
            return "Low Stock"
        elif 10 <= stock_level <= 50:
            return "Medium Stock"
        else:
            return "High Stock"
   
    # ------------------ Customer Credit Transactions ------------------

    def generate_customer_credit_transactions_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id =getattr(self, 'selected_Customer_id', None)

        query = self.session.query(CreditTransaction).filter(
            func.date(CreditTransaction.transaction_date).between(start_date, end_date)
        )
        if customer_id:
            query = query.filter(CreditTransaction.customer_id == customer_id)

        transactions = query.all()

        columns = ["Transaction ID", "Date", "Customer", "Amount", "Description"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(transactions)

        for row_num, t in enumerate(transactions):
            customer_name = t.customer.name if t.customer else "Unknown Customer"
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(t.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(t.transaction_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{t.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(t.description if t.description else ""))

            total_amount += t.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    # ------------------ Expense Reports ------------------

    def generate_expense_reports(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        expense_type = self.expense_type_combo.currentText() if hasattr(self, 'expense_type_combo') else None

        query = self.session.query(Expense).filter(
            func.date(Expense.date).between(start_date, end_date)
        )
        if expense_type and expense_type != "All Types":
            query = query.filter(Expense.expense_type == expense_type)

        expenses = query.all()

        columns = ["Expense ID", "Date", "Name", "Amount", "Type", "Remarks"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(expenses)

        for row_num, e in enumerate(expenses):
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(e.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(e.date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(e.name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{e.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(e.expense_type.value))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(e.remarks if e.remarks else ""))

            total_amount += e.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    def generate_sales_by_vendor_report(self):
        """
        Generates a report aggregating sales based on vendors associated with the sold products.
        """
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)

        # Fetch all SaleItems in the given date range associated with vendors
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)
            .join(Vendor, Vendor.id == Supplier.vendor_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if vendor_id:
            query = query.filter(Vendor.id == vendor_id)

        sale_items = query.all()

        # Group by vendor
        vendor_data = {}

        for si in sale_items:
            if not si.product.suppliers:
                continue  # Skip if product has no suppliers
            # Assuming each product has at least one supplier; attribute to all associated vendors
            for supplier in si.product.suppliers:
                vendor = supplier.vendor
                if not vendor:
                    continue  # Skip if supplier has no vendor
                if vendor.id not in vendor_data:
                    vendor_data[vendor.id] = {
                        'name': vendor.name,
                        'total_qty': 0.0,
                        'total_sale': 0.0,
                        'total_discount': 0.0,
                        'total_cost': 0.0
                    }

                if si.unit_type == 'pack':
                    total_qty = si.quantity * si.product.pack_size
                else:
                    total_qty = si.quantity

                vendor_data[vendor.id]['total_qty'] += total_qty
                vendor_data[vendor.id]['total_sale'] += total_qty * si.product.sale_price_single
                vendor_data[vendor.id]['total_cost'] += total_qty * si.product.purchase_price_single
                vendor_data[vendor.id]['total_discount'] += si.discount

        columns = ["Vendor Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        total_amount = total_discount_sum = total_cost_sum = total_profit = 0.0
        total_records = len(vendor_data)

        row_num = 0
        for v_id, data in vendor_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_amount += data['total_sale']
            total_discount_sum += data['total_discount']
            total_cost_sum += data['total_cost']
            total_profit += profit
            row_num += 1

        self.update_summary_boxes(total_amount, total_discount_sum, total_profit, total_records)


    def generate_purchases_by_vendor_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)  # Ensure this is properly populated in your UI

        query = self.session.query(PurchaseOrder).filter(
            func.date(PurchaseOrder.order_date).between(start_date, end_date)
        )
        if vendor_id:
            query = query.filter(PurchaseOrder.vendor_id == vendor_id)

        purchases = query.all()

        columns = ["Purchase ID", "Date", "Vendor", "Total Amount", "Number of Items"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(purchases)

        for row_num, po in enumerate(purchases):
            purchase_total = sum(item.total_price for item in po.items)  # Corrected relationship name
            items_count = len(po.items)  # Corrected relationship name
            vendor_name = po.vendor.name if po.vendor else "Unknown Vendor"

            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(po.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(po.order_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(vendor_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{purchase_total:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(str(items_count)))

            total_amount += purchase_total

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)



    
    
    def generate_inventory_report(self):
        """
        Generates the Inventory Report by pulling data from generate_inventory_report_data
        and then populating the QTableWidget, as well as updating the summary boxes.
        """
        # Get the user-chosen filters from the UI
        product_id = getattr(self, 'selected_product_id', None)
        stock_filter = self.stock_combo.currentText()

        # Fetch inventory data
        data = self.generate_inventory_report_data(product_id=product_id, stock_filter=stock_filter)

        # Define table columns (expanded to include current and previous calculations)
        columns = [
            "Product Name",
            "Singles",
            "Packs",
            "PCS",
            "PPS",
            "PCP",
            "PPP",
            "SCS",
            "SPS",
            "SCP",
            "SPP",
            "TP",
            "TS",
            "Profit",
            "Status",
        ]
        self.init_table(columns)

        # Track totals for the summary
        total_records = 0
        grand_total_purchase = 0.0
        grand_total_sale = 0.0
        grand_total_profit = 0.0

        # Populate the table
        for row_idx, item in enumerate(data):
            self.report_table.insertRow(row_idx)

            # Set each cell in the row
            self.report_table.setItem(row_idx, 0, QTableWidgetItem(str(item["product_name"])))
            self.report_table.setItem(row_idx, 1, QTableWidgetItem(f"{item['net_singles_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 2, QTableWidgetItem(f"{item['net_packs_in_stock']:.2f}"))
            self.report_table.setItem(row_idx, 3, QTableWidgetItem(f"{item['purchase_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 4, QTableWidgetItem(f"{item['purchase_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 5, QTableWidgetItem(f"{item['purchase_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 6, QTableWidgetItem(f"{item['purchase_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 7, QTableWidgetItem(f"{item['sale_current_singles']:.2f}"))
            self.report_table.setItem(row_idx, 8, QTableWidgetItem(f"{item['sale_previous_singles']:.2f}"))
            self.report_table.setItem(row_idx, 9, QTableWidgetItem(f"{item['sale_current_packs']:.2f}"))
            self.report_table.setItem(row_idx, 10, QTableWidgetItem(f"{item['sale_previous_packs']:.2f}"))
            self.report_table.setItem(row_idx, 11, QTableWidgetItem(f"{item['total_purchase']:.2f}"))
            self.report_table.setItem(row_idx, 12, QTableWidgetItem(f"{item['total_sale']:.2f}"))
            self.report_table.setItem(row_idx, 13, QTableWidgetItem(f"{item['profit']:.2f}"))
            self.report_table.setItem(row_idx, 14, QTableWidgetItem(item["stock_status"]))

            # Accumulate totals
            grand_total_purchase += item["total_purchase"]
            grand_total_sale += item["total_sale"]
            grand_total_profit += item["profit"]
            total_records += 1

        # Update summary boxes:
        # - totalAmountLabel: show the grand_total_purchase
        # - totalDiscountLabel: 0.00 (no discounts in inventory)
        # - totalProfitLabel: grand_total_profit
        # - totalRecordsLabel: total_records
        self.update_summary_boxes(
            total_amount=grand_total_purchase,
            total_discount=0.0,
            total_profit=grand_total_profit,
            total_records=total_records
        )

    # ------------------ Inventory Report ------------------
 

    def generate_inventory_report_data(self, product_id=None, stock_filter="All"):
        """
        Returns a list of dictionaries containing detailed inventory data for products.
        Each dictionary in the returned list has:
            {
                "product_name": str,
                "net_singles_in_stock": float,
                "net_packs_in_stock": float,
                "purchase_current_singles": float,
                "purchase_previous_singles": float,
                "purchase_current_packs": float,
                "purchase_previous_packs": float,
                "sale_current_singles": float,
                "sale_previous_singles": float,
                "sale_current_packs": float,
                "sale_previous_packs": float,
                "total_purchase": float,
                "total_sale": float,
                "profit": float,
                "stock_status": str,
                "total_stock_units": float
            }

        :param product_id: Optional product ID to filter on.
        :param stock_filter: "All", "Low Stock (<10)", "Medium Stock (10-50)", or "High Stock (>50)".
        :return: List of dictionaries (inventory rows).
        """
        query = self.session.query(Product)
        
        if product_id:
            query = query.filter(Product.id == product_id)
        
        # Include products where current or previous stock is greater than zero
        query = query.filter(
            or_(
                Product.stock_single >= 0,
                Product.stock_pack >= 0,
                Product.previous_stock_single >= 0,
                Product.previous_stock_pack >= 0
            )
        )

        products = query.all()
        results = []

        for product in products:
            # Current stock
            current_singles = product.stock_single
            current_packs = product.stock_pack

            # Previous stock (default to 0 if None)
            previous_singles = product.previous_stock_single or 0.0
            previous_packs = product.previous_stock_pack or 0.0

            # Calculate net stock (current - previous)
            net_singles = current_singles - previous_singles
            net_packs = current_packs - previous_packs

            # Log significant stock decreases
            if net_singles < 0 or net_packs < 0:
                logger.warning(
                    f"Product ID {product.id} ('{product.name}') has a negative net stock change. "
                    f"Singles: {net_singles}, Packs: {net_packs}."
                )

            # Set negative net stock to zero to maintain data integrity
            

            # Include only products with net stock > 0
            

            # Calculate purchases based on current net stock
            purchase_current_singles = net_singles * product.purchase_price_single
            purchase_current_packs = net_packs * product.purchase_price_pack

            # Calculate purchases based on previous stock
            purchase_previous_singles = previous_singles * product.previous_purchase_single
            purchase_previous_packs = previous_packs * product.previous_purchase_price

            # Calculate sales based on current net stock
            sale_current_singles = net_singles * product.sale_price_single
            sale_current_packs = net_packs * product.sale_price_pack

            # Calculate sales based on previous stock
            sale_previous_singles = previous_singles * product.previous_sale_single
            sale_previous_packs = previous_packs * product. previous_sale_price

            # Compute total purchases and sales
            total_purchase = (
                purchase_current_singles +
                purchase_previous_singles +
                purchase_current_packs +
                purchase_previous_packs
            )
            total_sale = (
                sale_current_singles +
                sale_previous_singles +
                sale_current_packs +
                sale_previous_packs
            )
            profit = total_sale - total_purchase

            # Combined stock units for filtering and "Low/Medium/High" labeling
            total_stock_units = current_singles + (current_packs * product.pack_size)
            status = self.get_stock_status(total_stock_units)

            # Apply the user's chosen filter (Low/Medium/High/All)
            if not self.should_include(stock_filter, total_stock_units):
                continue

            results.append({
                "product_name": product.name,
                "net_singles_in_stock": current_singles,
                "net_packs_in_stock": current_packs,
                "purchase_current_singles": purchase_current_singles,
                "purchase_previous_singles": purchase_previous_singles,
                "purchase_current_packs": purchase_current_packs,
                "purchase_previous_packs": purchase_previous_packs,
                "sale_current_singles": sale_current_singles,
                "sale_previous_singles": sale_previous_singles,
                "sale_current_packs": sale_current_packs,
                "sale_previous_packs": sale_previous_packs,
                "total_purchase": total_purchase,
                "total_sale": total_sale,
                "profit": profit,
                "stock_status": status,
                "total_stock_units": total_stock_units,
            })

        return results


    

    def should_include(self, stock_filter, total_stock_units):
        if stock_filter == "Low Stock (<10)" and total_stock_units < 10:
            return True
        elif stock_filter == "Medium Stock (10-50)" and 10 <= total_stock_units <= 50:
            return True
        elif stock_filter == "High Stock (>50)" and total_stock_units > 50:
            return True
        elif stock_filter == "All":
            return True
        return False

    def get_stock_status(self, stock_level):
        if stock_level < 10:
            return "Low Stock"
        elif 10 <= stock_level <= 50:
            return "Medium Stock"
        else:
            return "High Stock"

    # ------------------ Customer Credit Transactions ------------------

    def generate_customer_credit_transactions_report(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        customer_id =getattr(self, 'selected_Customer_id', None)

        query = self.session.query(CreditTransaction).filter(
            func.date(CreditTransaction.transaction_date).between(start_date, end_date)
        )
        if customer_id:
            query = query.filter(CreditTransaction.customer_id == customer_id)

        transactions = query.all()

        columns = ["Transaction ID", "Date", "Customer", "Amount", "Description"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(transactions)

        for row_num, t in enumerate(transactions):
            customer_name = t.customer.name if t.customer else "Unknown Customer"
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(t.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(t.transaction_date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(customer_name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{t.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(t.description if t.description else ""))

            total_amount += t.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    # ------------------ Expense Reports ------------------

    def generate_expense_reports(self):
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        expense_type = self.expense_type_combo.currentText() if hasattr(self, 'expense_type_combo') else None

        query = self.session.query(Expense).filter(
            func.date(Expense.date).between(start_date, end_date)
        )
        if expense_type and expense_type != "All Types":
            query = query.filter(Expense.expense_type == expense_type)

        expenses = query.all()

        columns = ["Expense ID", "Date", "Name", "Amount", "Type", "Remarks"]
        self.init_table(columns)

        total_amount = 0.0
        total_records = len(expenses)

        for row_num, e in enumerate(expenses):
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(str(e.id)))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(e.date.strftime('%Y-%m-%d')))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(e.name))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{e.amount:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(e.expense_type.value))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(e.remarks if e.remarks else ""))

            total_amount += e.amount

        self.update_summary_boxes(total_amount, 0.0, 0.0, total_records)

    def generate_sales_by_vendor_report(self):
        """
        Generates a report aggregating sales based on vendors associated with the sold products.
        """
        start_date = self.start_date_edit.date().toPyDate()
        end_date = self.end_date_edit.date().toPyDate()
        vendor_id= getattr(self, 'selected_vendor_id', None)

        # Fetch all SaleItems in the given date range associated with vendors
        query = (
            self.session.query(SaleItem)
            .join(Sale, Sale.id == SaleItem.sale_id)
            .join(Product, Product.id == SaleItem.product_id)
            .join(Product.suppliers)
            .join(Vendor, Vendor.id == Supplier.vendor_id)
            .filter(func.date(Sale.sale_date).between(start_date, end_date))
        )
        if vendor_id:
            query = query.filter(Vendor.id == vendor_id)

        sale_items = query.all()

        # Group by vendor
        vendor_data = {}

        for si in sale_items:
            if not si.product.suppliers:
                continue  # Skip if product has no suppliers
            # Attribute to all associated vendors
            for supplier in si.product.suppliers:
                vendor = supplier.vendor
                if not vendor:
                    continue  # Skip if supplier has no vendor
                if vendor.id not in vendor_data:
                    vendor_data[vendor.id] = {
                        'name': vendor.name,
                        'total_qty': 0.0,
                        'total_sale': 0.0,
                        'total_discount': 0.0,
                        'total_cost': 0.0
                    }

                if si.unit_type == 'pack':
                    total_qty = si.quantity * si.product.pack_size
                else:
                    total_qty = si.quantity

                vendor_data[vendor.id]['total_qty'] += total_qty
                vendor_data[vendor.id]['total_sale'] += total_qty * si.product.sale_price_single
                vendor_data[vendor.id]['total_cost'] += total_qty * si.product.purchase_price_single
                vendor_data[vendor.id]['total_discount'] += si.discount

        columns = ["Vendor Name", "Quantity Sold (Units)", "Total Sale", "Total Discount", "Total Cost", "Profit"]
        self.init_table(columns)

        total_amount = total_discount_sum = total_cost_sum = total_profit = 0.0
        total_records = len(vendor_data)

        row_num = 0
        for v_id, data in vendor_data.items():
            profit = data['total_sale'] - data['total_cost'] - data['total_discount']
            self.report_table.insertRow(row_num)
            self.report_table.setItem(row_num, 0, QTableWidgetItem(data['name']))
            self.report_table.setItem(row_num, 1, QTableWidgetItem(f"{data['total_qty']:.2f}"))
            self.report_table.setItem(row_num, 2, QTableWidgetItem(f"{data['total_sale']:.2f}"))
            self.report_table.setItem(row_num, 3, QTableWidgetItem(f"{data['total_discount']:.2f}"))
            self.report_table.setItem(row_num, 4, QTableWidgetItem(f"{data['total_cost']:.2f}"))
            self.report_table.setItem(row_num, 5, QTableWidgetItem(f"{profit:.2f}"))

            total_amount += data['total_sale']
            total_discount_sum += data['total_discount']
            total_cost_sum += data['total_cost']
            total_profit += profit
            row_num += 1

        self.update_summary_boxes(total_amount, total_discount_sum, total_profit, total_records)

    def init_table(self, columns):
        """Initialize the report table with given columns"""
        self.report_table.setColumnCount(len(columns))
        self.report_table.setHorizontalHeaderLabels(columns)
        self.report_table.setRowCount(0)
        self.report_table.clearContents()

    def get_stock_status(self, stock_level):
        if stock_level < 10:
            return "Low Stock"
        elif 10 <= stock_level <= 50:
            return "Medium Stock"
        else:
            return "High Stock"

    def export_to_excel(self):
        options = QFileDialog.Options()
        documents_path = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Report to Excel",
            documents_path,
            "Excel Files (*.xlsx)",
            options=options
        )
        if file_path:
            try:
                df = self.get_data_from_table()
                with pd.ExcelWriter(file_path, engine='xlsxwriter') as writer:
                    df.to_excel(writer, sheet_name='Report', index=False)

                    workbook = writer.book
                    worksheet = writer.sheets['Report']
                    start_row = len(df) + 2

                    bold = workbook.add_format({'bold': True})
                    money_format = workbook.add_format({'num_format': '#,##0.00'})

                    total_amount = self.summary_boxes["totalAmountLabel"].text()
                    total_discount = self.summary_boxes["totalDiscountLabel"].text()
                    total_profit = self.summary_boxes["totalProfitLabel"].text()
                    total_records = self.summary_boxes["totalRecordsLabel"].text()

                    worksheet.write(start_row, 0, 'Total Amount:', bold)
                    worksheet.write(start_row, 1, total_amount, money_format)
                    worksheet.write(start_row + 1, 0, 'Total Discount:', bold)
                    worksheet.write(start_row + 1, 1, total_discount, money_format)
                    worksheet.write(start_row + 2, 0, 'Total Profit:', bold)
                    worksheet.write(start_row + 2, 1, total_profit, money_format)
                    worksheet.write(start_row + 3, 0, 'Total Records:', bold)
                    worksheet.write(start_row + 3, 1, total_records)

                QMessageBox.information(self, "Success", "Report exported to Excel successfully!")
                logger.info(f"Report exported to Excel at '{file_path}'.")
            except Exception as e:
                logger.exception("Failed to export report to Excel.")
                QMessageBox.critical(self, "Export Error", f"Error exporting to Excel: {e}")


    def generate_pdf_report(self, df: pd.DataFrame, file_path: str):
        try:
            # Fetch company details from the database
            company_details = self.session.query(CompanyDetails).first()
            company_name = company_details.name if company_details else "Your Shop Name"
            company_address = company_details.address if company_details else "Your Address"
            company_phone = company_details.phone if company_details else "Your Phone Number"

            # Set up the document
            doc = SimpleDocTemplate(
                file_path,
                pagesize=landscape(letter),
                rightMargin=20,
                leftMargin=20,
                topMargin=40,
                bottomMargin=30,
            )

            # Set up styles
            styles = getSampleStyleSheet()
            styles.add(ParagraphStyle(name="Header", fontSize=20, alignment=1, spaceAfter=10, textColor=colors.HexColor("#2A3B4C")))
            styles.add(ParagraphStyle(name="SubHeader", fontSize=10, alignment=1, spaceAfter=5))
            styles.add(ParagraphStyle(name="Title", fontSize=18, alignment=1, textColor=colors.HexColor("#4CAF50"), spaceAfter=12))
            styles.add(ParagraphStyle(name="TableHeader", fontSize=10, alignment=1, textColor=colors.whitesmoke, backColor=colors.HexColor("#4CAF50")))

            # Header with company details
            header_elements = [
                Spacer(1, 12),
                Paragraph(f"<b>{company_name}</b>", styles["Header"]),
                Paragraph(company_address, styles["SubHeader"]),
                Paragraph(f"Phone: {company_phone}", styles["SubHeader"]),
                Spacer(1, 12),
            ]

            # Add Title
            report_title = self.report_type_combo.currentText()
            header_elements.append(Paragraph(f"<b>{report_title}</b>", styles["Title"]))
            header_elements.append(Spacer(1, 12))

            # Add Filters (if any)
            filter_info = self.get_filter_info()
            if filter_info:
                header_elements.append(Paragraph(filter_info, styles['Normal']))
                header_elements.append(Spacer(1, 12))

            # Add Table
            table_data = [df.columns.tolist()] + df.values.tolist()
            table = Table(table_data, repeatRows=1)
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#4CAF50")),  # Header color
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),  # Header text color
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.whitesmoke, colors.lightgrey]),
                ('BOX', (0, 0), (-1, -1), 1, colors.HexColor("#DDDDDD")),
                ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#DDDDDD")),
            ]))
            header_elements.append(table)

            # Add Summary Section
            summary_text = self.get_summary_text()
            if summary_text:
                header_elements.append(Spacer(1, 12))
                summary_style = ParagraphStyle(
                    name="Summary",
                    fontSize=12,
                    alignment=12,  # Align Right
                    spaceBefore=10,
                    spaceAfter=10,
                    textColor=colors.HexColor("#4CAF50"),
                )
                header_elements.append(Paragraph(f"<b>Summary:</b><br/>{summary_text}", summary_style))

            # Add page footer
            def add_footer(canvas, doc):
                canvas.saveState()
                footer_text = f"{company_name} | Generated on: {date.today().strftime('%Y-%m-%d')}"
                page_num = f"Page {canvas.getPageNumber()}"
                canvas.setFont('Helvetica', 8)
                canvas.drawString(20, 15, footer_text)
                canvas.drawRightString(750, 15, page_num)
                canvas.restoreState()

            doc.build(header_elements, onFirstPage=add_footer, onLaterPages=add_footer)
            logger.info(f"PDF report generated at '{file_path}'.")
        except Exception as e:
            logger.exception("Failed to generate PDF report.")
            QMessageBox.critical(self, "Error", f"Error: {e}")



    def print_report(self):
        try:
            printer = QPrinter(QPrinter.HighResolution)
            dialog = QPrintDialog(printer, self)
            if dialog.exec_() == QPrintDialog.Accepted:
                self.report_table.render(dialog.printer())
                logger.info("Report sent to printer successfully.")
        except Exception as e:
            logger.exception("Failed to print report.")
            QMessageBox.critical(self, "Print Error", f"An error occurred while printing: {e}")

    def get_data_from_table(self) -> pd.DataFrame:
        rows = self.report_table.rowCount()
        cols = self.report_table.columnCount()
        data = []
        for row in range(rows):
            row_data = []
            for col in range(cols):
                item = self.report_table.item(row, col)
                if item is not None:
                    row_data.append(item.text())
                else:
                    row_data.append("")
            data.append(row_data)

        headers = [self.report_table.horizontalHeaderItem(col).text() for col in range(cols)]
        return pd.DataFrame(data, columns=headers)

    def generate_pdf_report(self, df: pd.DataFrame, file_path: str):
        try:
            # Fetch company details from the database
            company_details = self.session.query(CompanyDetails).first()
            company_name = company_details.name if company_details else "Your Shop Name"
            company_address = company_details.address if company_details else "Your Address"
            company_phone = company_details.phone if company_details else "Your Phone Number"

            # Set up the document
            doc = SimpleDocTemplate(
                file_path,
                pagesize=landscape(letter),
                rightMargin=20,
                leftMargin=20,
                topMargin=40,
                bottomMargin=30,
            )

            # Set up styles
            styles = getSampleStyleSheet()
            styles.add(ParagraphStyle(name="Header", fontSize=18, alignment=1, spaceAfter=10, textColor=colors.HexColor("#2A3B4C")))
            styles.add(ParagraphStyle(name="SubHeader", fontSize=10, alignment=1, spaceAfter=5))
            styles.add(ParagraphStyle(name="TableHeader", fontSize=10, alignment=1, textColor=colors.whitesmoke, backColor=colors.HexColor("#4CAF50")))

            # Header with company details
            header_elements = [
                Paragraph(company_name, styles["Header"]),
                Paragraph(company_address, styles["SubHeader"]),
                Paragraph(f"Phone: {company_phone}", styles["SubHeader"]),
                Spacer(1, 12),
            ]

            # Add Title
            report_title = self.report_type_combo.currentText()
            header_elements.append(Paragraph(f"<b>{report_title}</b>", styles["Header"]))
            header_elements.append(Spacer(1, 12))

            # Add Filters (if any)
            filter_info = self.get_filter_info()
            if filter_info:
                header_elements.append(Paragraph(filter_info, styles["Normal"]))
                header_elements.append(Spacer(1, 12))

            # Add Table
            table_data = [df.columns.tolist()] + df.values.tolist()
            table = Table(table_data, repeatRows=1)
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#4CAF50")),  # Header color
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),  # Header text color
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.whitesmoke, colors.lightgrey])
            ]))
            header_elements.append(table)

            # Add Summary Section
            summary_text = self.get_summary_text()
            if summary_text:
                header_elements.append(Spacer(1, 12))
                header_elements.append(Paragraph(f"<b>Summary:</b><br/>{summary_text}", styles["Normal"]))

            # Add page numbers
            def add_page_number(canvas, doc):
                page_num = canvas.getPageNumber()
                text = f"Page {page_num}"
                canvas.drawRightString(200 * mm, 15 * mm, text)

            doc.build(header_elements, onFirstPage=add_page_number, onLaterPages=add_page_number)
            logger.info(f"PDF report generated at '{file_path}'.")
        except Exception as e:
            logger.exception("Failed to generate PDF report.")
            QMessageBox.critical(self, "Error", f"Error: {e}")


    def get_filter_info(self):
        filter_info = ""
        if hasattr(self, 'start_date_edit') and hasattr(self, 'end_date_edit'):
            start_date = self.start_date_edit.date().toString("yyyy-MM-dd")
            end_date = self.end_date_edit.date().toString("yyyy-MM-dd")
            filter_info += f"<b>Date Range:</b> {start_date} to {end_date}<br/>"

        report_type = self.report_type_combo.currentText()
        if hasattr(self, 'customer_combo') and ("Customer" in report_type or "Credit Transactions" in report_type):
            cust = self.customer_combo.currentText() if self.customer_combo.currentIndex() > 0 else "All Customers"
            filter_info += f"<b>Customer:</b> {cust}<br/>"

        if hasattr(self, 'vendor_combo') and ("Vendor" in report_type):
            vend = self.vendor_combo.currentText() if self.vendor_combo.currentIndex() > 0 else "All Vendors"
            filter_info += f"<b>Vendor:</b> {vend}<br/>"

        if hasattr(self, 'supplier_combo') and ("Supplier" in report_type):
            sup = self.supplier_combo.currentText() if self.supplier_combo.currentIndex() > 0 else "All Suppliers"
            filter_info += f"<b>Supplier:</b> {sup}<br/>"

        if hasattr(self, 'product_combo') and ("Product" in report_type or "Inventory" in report_type):
            prod = self.product_combo.currentText() if self.product_combo.currentIndex() > 0 else "All Products"
            filter_info += f"<b>Product:</b> {prod}<br/>"

        if hasattr(self, 'category_combo') and "Category" in report_type:
            cat = self.category_combo.currentText() if self.category_combo.currentIndex() > 0 else "All Categories"
            filter_info += f"<b>Category:</b> {cat}<br/>"

        if hasattr(self, 'expense_type_combo') and "Expense Reports" in report_type:
            et = self.expense_type_combo.currentText() if self.expense_type_combo.currentText() != "All Types" else "All Types"
            filter_info += f"<b>Expense Type:</b> {et}<br/>"

        if hasattr(self, 'stock_combo') and "Inventory Report" in report_type:
            stock_level = self.stock_combo.currentText()
            filter_info += f"<b>Stock Level:</b> {stock_level}<br/>"

        return filter_info

    def get_summary_text(self):
        summary_text = ""
        rt = self.report_type_combo.currentText()
        if "totalAmountLabel" in self.summary_boxes:
            summary_text += f"Total Amount: {self.summary_boxes['totalAmountLabel'].text()}<br/>"
        if "totalDiscountLabel" in self.summary_boxes and any(x in rt for x in ["Sales", "Purchases by Product", "Sales by Vendor"]):
            summary_text += f"Total Discount: {self.summary_boxes['totalDiscountLabel'].text()}<br/>"
        if "totalProfitLabel" in self.summary_boxes and any(x in rt for x in ["Sales", "Purchases by Product", "Sales by Vendor"]):
            summary_text += f"Total Profit: {self.summary_boxes['totalProfitLabel'].text()}<br/>"
        if "totalRecordsLabel" in self.summary_boxes and self.summary_boxes["totalRecordsLabel"].text() != "0":
            summary_text += f"Total Records: {self.summary_boxes['totalRecordsLabel'].text()}<br/>"
        return summary_text

    # ------------------ Export Functions ------------------

    def export_to_excel(self):
        options = QFileDialog.Options()
        documents_path = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Report to Excel",
            documents_path,
            "Excel Files (*.xlsx)",
            options=options
        )
        if file_path:
            try:
                df = self.get_data_from_table()
                with pd.ExcelWriter(file_path, engine='xlsxwriter') as writer:
                    df.to_excel(writer, sheet_name='Report', index=False)

                    workbook = writer.book
                    worksheet = writer.sheets['Report']
                    start_row = len(df) + 2

                    bold = workbook.add_format({'bold': True})
                    money_format = workbook.add_format({'num_format': '#,##0.00'})

                    total_amount = self.summary_boxes["totalAmountLabel"].text()
                    total_discount = self.summary_boxes["totalDiscountLabel"].text()
                    total_profit = self.summary_boxes["totalProfitLabel"].text()
                    total_records = self.summary_boxes["totalRecordsLabel"].text()

                    worksheet.write(start_row, 0, 'Total Amount:', bold)
                    worksheet.write(start_row, 1, total_amount, money_format)
                    worksheet.write(start_row + 1, 0, 'Total Discount:', bold)
                    worksheet.write(start_row + 1, 1, total_discount, money_format)
                    worksheet.write(start_row + 2, 0, 'Total Profit:', bold)
                    worksheet.write(start_row + 2, 1, total_profit, money_format)
                    worksheet.write(start_row + 3, 0, 'Total Records:', bold)
                    worksheet.write(start_row + 3, 1, total_records)

                QMessageBox.information(self, "Success", "Report exported to Excel successfully!")
                logger.info(f"Report exported to Excel at '{file_path}'.")
            except Exception as e:
                logger.exception("Failed to export report to Excel.")
                QMessageBox.critical(self, "Export Error", f"Error exporting to Excel: {e}")

    def export_to_pdf(self):
        options = QFileDialog.Options()
        documents_path = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Report to PDF",
            documents_path,
            "PDF Files (*.pdf)",
            options=options,
        )
        if file_path:
            try:
                df = self.get_data_from_table()
                self.generate_pdf_report(df, file_path)
                QMessageBox.information(self, "Success", "Report exported to PDF successfully!")
                logger.info(f"Report exported to PDF at '{file_path}'.")
            except Exception as e:
                logger.exception("Failed to export report to PDF.")
                QMessageBox.critical(self, "Export Error", f"Error exporting to PDF: {e}")

    def print_report(self):
        try:
            printer = QPrinter(QPrinter.HighResolution)
            dialog = QPrintDialog(printer, self)
            if dialog.exec_() == QPrintDialog.Accepted:
                self.report_table.render(dialog.printer())
                logger.info("Report sent to printer successfully.")
        except Exception as e:
            logger.exception("Failed to print report.")
            QMessageBox.critical(self, "Print Error", f"An error occurred while printing: {e}")

    # ------------------ Helper Functions ------------------

    def get_data_from_table(self) -> pd.DataFrame:
        rows = self.report_table.rowCount()
        cols = self.report_table.columnCount()
        data = []
        for row in range(rows):
            row_data = []
            for col in range(cols):
                item = self.report_table.item(row, col)
                if item is not None:
                    row_data.append(item.text())
                else:
                    row_data.append("")
            data.append(row_data)

        headers = [self.report_table.horizontalHeaderItem(col).text() for col in range(cols)]
        return pd.DataFrame(data, columns=headers)

    def get_filter_info(self):
        filter_info = ""
        if hasattr(self, 'start_date_edit') and hasattr(self, 'end_date_edit'):
            start_date = self.start_date_edit.date().toString("yyyy-MM-dd")
            end_date = self.end_date_edit.date().toString("yyyy-MM-dd")
            filter_info += f"<b>Date Range:</b> {start_date} to {end_date}<br/>"

        report_type = self.report_type_combo.currentText()
        if hasattr(self, 'customer_combo') and ("Customer" in report_type or "Credit Transactions" in report_type):
            cust = self.customer_combo.currentText() if self.customer_combo.currentIndex() > 0 else "All Customers"
            filter_info += f"<b>Customer:</b> {cust}<br/>"

        if hasattr(self, 'vendor_combo') and ("Vendor" in report_type):
            vend = self.vendor_combo.currentText() if self.vendor_combo.currentIndex() > 0 else "All Vendors"
            filter_info += f"<b>Vendor:</b> {vend}<br/>"

        if hasattr(self, 'supplier_combo') and ("Supplier" in report_type):
            sup = self.supplier_combo.currentText() if self.supplier_combo.currentIndex() > 0 else "All Suppliers"
            filter_info += f"<b>Supplier:</b> {sup}<br/>"

        if hasattr(self, 'product_combo') and ("Product" in report_type or "Inventory" in report_type):
            prod = self.product_combo.currentText() if self.product_combo.currentIndex() > 0 else "All Products"
            filter_info += f"<b>Product:</b> {prod}<br/>"

        if hasattr(self, 'category_combo') and "Category" in report_type:
            cat = self.category_combo.currentText() if self.category_combo.currentIndex() > 0 else "All Categories"
            filter_info += f"<b>Category:</b> {cat}<br/>"

        if hasattr(self, 'expense_type_combo') and "Expense Reports" in report_type:
            et = self.expense_type_combo.currentText() if self.expense_type_combo.currentText() != "All Types" else "All Types"
            filter_info += f"<b>Expense Type:</b> {et}<br/>"

        if hasattr(self, 'stock_combo') and "Inventory Report" in report_type:
            stock_level = self.stock_combo.currentText()
            filter_info += f"<b>Stock Level:</b> {stock_level}<br/>"

        return filter_info

    def get_summary_text(self):
        summary_text = ""
        rt = self.report_type_combo.currentText()
        if "totalAmountLabel" in self.summary_boxes:
            summary_text += f"Total Amount: {self.summary_boxes['totalAmountLabel'].text()}<br/>"
        if "totalDiscountLabel" in self.summary_boxes and any(x in rt for x in ["Sales", "Purchases by Product", "Sales by Vendor"]):
            summary_text += f"Total Discount: {self.summary_boxes['totalDiscountLabel'].text()}<br/>"
        if "totalProfitLabel" in self.summary_boxes and any(x in rt for x in ["Sales", "Purchases by Product", "Sales by Vendor"]):
            summary_text += f"Total Profit: {self.summary_boxes['totalProfitLabel'].text()}<br/>"
        if "totalRecordsLabel" in self.summary_boxes and self.summary_boxes["totalRecordsLabel"].text() != "0":
            summary_text += f"Total Records: {self.summary_boxes['totalRecordsLabel'].text()}<br/>"
        return summary_text

# ------------------ Main Function ------------------

def main():
    app = QApplication(sys.argv)
    session = SessionLocal()
    form = SalesReportsView(session)
    form.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()


