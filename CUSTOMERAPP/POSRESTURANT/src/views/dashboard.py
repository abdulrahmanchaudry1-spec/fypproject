# src/views/dashboard.py

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QHBoxLayout, QFrame,
    QTableWidget, QTableWidgetItem, QMessageBox, QHeaderView,
    QComboBox, QGroupBox, QAbstractItemView, QScrollArea,
    QSizePolicy, QPushButton
)
from PyQt5.QtGui import QFont, QIcon
from PyQt5.QtCore import Qt
from models import SessionLocal, Sale, PurchaseOrder, Product, User, Customer, SaleItem, FastFoodOrder
import pyqtgraph as pg
from datetime import datetime, timedelta
from sqlalchemy import func
import logging

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.FileHandler('dashboard_view.log')
handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


class DashboardView(QWidget):
    """
    The Dashboard View for displaying KPIs, recent activities, sales charts,
    top 10 selling products, and top customers with timeframe filtering.
    """
    def __init__(self, session, main_window):
        super().__init__()
        self.session = session
        self.main_window = main_window
        self.main_window.data_changed.connect(self.load_data)  # Connect to data_changed signal
        self.current_timeframe = "Last 7 Days"  # Default timeframe
        self.init_ui()
        self.load_data()

    def init_ui(self):
        """Initialize the Dashboard UI with enhanced styling and layout."""
        # Create a QScrollArea
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        # Create a widget to hold all dashboard content
        scroll_widget = QWidget()
        scroll.setWidget(scroll_widget)

        # Main layout inside scroll area
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setSpacing(30)  # Increased spacing for better aesthetics
        scroll_layout.setContentsMargins(30, 30, 30, 30)  # Increased margins

        # Set the main layout of DashboardView to include the scroll area
        main_layout = QVBoxLayout()
        main_layout.addWidget(scroll)
        self.setLayout(main_layout)

        self.setWindowTitle("Dashboard")
        self.setStyleSheet("""
            QWidget {
                background-color: #f0f2f5;
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                color: #333;
            }
            QLabel {
                color: #333;
                font-size: 14px;
            }
            QComboBox {
                padding: 5px;
                border: 1px solid #ccc;
                border-radius: 5px;
                background-color: #ffffff;
                min-width: 150px;
                font-size: 14px;
            }
            QComboBox::drop-down {
                border-left: 1px solid #ccc;
                width: 30px;
            }
            QPushButton {
                padding: 5px 10px;
                border: 1px solid #ccc;
                border-radius: 5px;
                background-color: #ffffff;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #e6e6e6;
            }
            /* Table Enhancements */
            QTableWidget {
                border: 1px solid #ddd;
                gridline-color: #e0e0e0;
                background-color: #ffffff;
                font-size: 14px;
            }
            QTableWidget::item {
                padding: 10px;
                font-size: 14px;
            }
            QHeaderView::section {
                background-color: #2C3E50;
                color: white;
                font-size: 14px;
                font-weight: bold;
                padding: 10px;
                border: none;
            }
            QTableWidget::item:selected {
                background-color: #cce6ff;
                color: #000;
            }
            QLabel#footerLabel {
                font-size: 16px;
                color: #777777;
                margin-top: 40px;
            }
            QGroupBox {
                border: 1px solid #ccc;
                border-radius: 10px;
                margin-top: 20px;
                background-color: #ffffff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top center;
                padding: 0 5px;
                font-size: 16px;
                font-weight: bold;
                color: #333333;
            }
        """)

        # --- Timeframe Filter Section ---
        timeframe_layout = QHBoxLayout()
        timeframe_label = QLabel("Select Timeframe:")
        self.timeframe_combo = QComboBox()
        # Add shorter recent-range options per request: Last 2/3/4 days
        self.timeframe_combo.addItems([
            "Last 2 Days", "Last 3 Days", "Last 4 Days", "Last 7 Days",
            "Today", "This Month", "Last 3 Months", "Last 6 Months", "This Year"
        ])
        # Ensure the combo reflects the current default timeframe
        try:
            self.timeframe_combo.setCurrentText(self.current_timeframe)
        except Exception:
            pass
        self.timeframe_combo.currentTextChanged.connect(self.update_timeframe)

        btn_refresh = QPushButton("Refresh")
        btn_refresh.setIcon(QIcon.fromTheme("view-refresh"))
        btn_refresh.clicked.connect(self.refresh_data)  # Connect to the refresh method

        timeframe_layout.addWidget(timeframe_label)
        timeframe_layout.addWidget(self.timeframe_combo)
        timeframe_layout.addWidget(btn_refresh)  # Add refresh button to the layout
        timeframe_layout.addStretch()
        scroll_layout.addLayout(timeframe_layout)

        # --- KPIs Section ---
        kpi_frame = QFrame()
        kpi_frame.setObjectName("kpiFrame")
        kpi_layout = QHBoxLayout()
        kpi_layout.setSpacing(30)  # Increased spacing between KPI boxes
        kpi_frame.setLayout(kpi_layout)
        scroll_layout.addWidget(kpi_frame)

        # Define KPI boxes without icons
        self.kpi_boxes = {}
        kpi_info = [
            ("Total Sales", "RS 0.00", "totalSales"),
            ("Total Purchases", "RS 0.00", "totalPurchases"),
            ("Total Products", "0", "totalProducts"),
            ("Discount Given", "RS 0.00", "totalDiscounts")
        ]

        for title, value, key in kpi_info:
            frame = QFrame()
            frame.setStyleSheet("""
                QFrame {
                    background-color: #2C3E50;
                    border-radius: 10px;
                    padding: 20px;
                }
                QLabel#title {
                    font-size: 16px;
                    color: #ffffff;
                }
                                
                QLabel#value {
                    font-size: 26px;
                    font-weight: bold;
                    color: #ffffff;
                }
            """)
            layout = QVBoxLayout()
            layout.setSpacing(5)

            title_label = QLabel(title)
            title_label.setObjectName("title")
            value_label = QLabel(value)
            value_label.setObjectName("value")
            layout.addWidget(title_label, alignment=Qt.AlignLeft)
            layout.addWidget(value_label, alignment=Qt.AlignLeft)
            frame.setLayout(layout)
            kpi_layout.addWidget(frame)
            self.kpi_boxes[key] = value_label

        # --- Sales Chart Section ---
        chart_group = QGroupBox("Sales Over Time")
        chart_layout = QVBoxLayout()
        chart_group.setLayout(chart_layout)
        scroll_layout.addWidget(chart_group)

        # Plot Widget
        self.sales_chart = pg.PlotWidget()
        self.sales_chart.setBackground('w')  # White background
        self.sales_chart.showGrid(x=True, y=True, alpha=0.3)
        self.sales_chart.setLabel('left', 'Sales Amount (RS)', color='#2C3E50', size='12pt')
        self.sales_chart.setLabel('bottom', 'Date', color='#2C3E50', size='12pt')
        self.sales_chart.getAxis('left').setPen(pg.mkPen(color='#2C3E50'))
        self.sales_chart.getAxis('bottom').setPen(pg.mkPen(color='#2C3E50'))
        self.sales_chart.setMinimumHeight(400)  # Set minimum height
        self.sales_chart.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        chart_layout.addWidget(self.sales_chart)

        # --- Top 10 Selling Products Section ---
        top_products_group = QGroupBox("Top 10 Selling Products")
        top_products_layout = QVBoxLayout()
        top_products_group.setLayout(top_products_layout)
        scroll_layout.addWidget(top_products_group)

        self.top_products_table = QTableWidget(0, 3)
        self.top_products_table.setHorizontalHeaderLabels([
            "Product Name", "Quantity Sold", "Total Sales (RS)"
        ])
        self.top_products_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.top_products_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.top_products_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.top_products_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.top_products_table.setMinimumHeight(400)  # Set minimum height
        self.top_products_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #ddd;
                gridline-color: #e0e0e0;
                background-color: #ffffff;
                font-size: 14px;
            }
            QTableWidget::item {
                padding: 10px;
                font-size: 14px;
            }
        """)
        self.top_products_table.verticalHeader().setDefaultSectionSize(50)  # Increased row height
        self.top_products_table.setAlternatingRowColors(True)
        top_products_layout.addWidget(self.top_products_table)

        # --- Top Customers Section ---
        top_customers_group = QGroupBox("Top Customers")
        top_customers_layout = QVBoxLayout()
        top_customers_group.setLayout(top_customers_layout)
        scroll_layout.addWidget(top_customers_group)

        self.top_customers_table = QTableWidget(0, 3)
        self.top_customers_table.setHorizontalHeaderLabels([
            "Customer Name", "Total Purchases (RS)", "Number of Purchases"
        ])
        self.top_customers_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.top_customers_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.top_customers_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.top_customers_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.top_customers_table.setMinimumHeight(400)  # Set minimum height
        self.top_customers_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #ddd;
                gridline-color: #e0e0e0;
                background-color: #ffffff;
                font-size: 14px;
            }
            QTableWidget::item {
                padding: 10px;
                font-size: 14px;
            }
        """)
        self.top_customers_table.verticalHeader().setDefaultSectionSize(50)  # Increased row height
        self.top_customers_table.setAlternatingRowColors(True)
        top_customers_layout.addWidget(self.top_customers_table)

        # --- Recent Activities Section ---
        recent_layout = QHBoxLayout()
        recent_layout.setSpacing(30)
        scroll_layout.addLayout(recent_layout)

        # Recent Sales
        sales_group = QGroupBox("Recent Sales")
        sales_layout = QVBoxLayout()
        sales_group.setLayout(sales_layout)
        recent_layout.addWidget(sales_group)

        self.sales_table = QTableWidget(0, 4)
        self.sales_table.setHorizontalHeaderLabels(["Sale ID", "Customer", "Amount", "Date"])
        self.sales_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.sales_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.sales_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.sales_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.sales_table.setMinimumHeight(400)  # Set minimum height
        self.sales_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #ddd;
                gridline-color: #e0e0e0;
                background-color: #ffffff;
                font-size: 14px;
            }
            QTableWidget::item {
                padding: 10px;
                font-size: 14px;
            }
        """)
        self.sales_table.verticalHeader().setDefaultSectionSize(50)  # Increased row height
        self.sales_table.setAlternatingRowColors(True)
        sales_layout.addWidget(self.sales_table)

        # Recent Purchases
        purchases_group = QGroupBox("Recent Purchases")
        purchases_layout = QVBoxLayout()
        purchases_group.setLayout(purchases_layout)
        recent_layout.addWidget(purchases_group)

        self.purchases_table = QTableWidget(0, 4)
        self.purchases_table.setHorizontalHeaderLabels(["PO ID", "Vendor", "Cost", "Date"])
        self.purchases_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.purchases_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.purchases_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.purchases_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.purchases_table.setMinimumHeight(400)  # Set minimum height
        self.purchases_table.setStyleSheet("""
            QTableWidget {
                border: 1px solid #ddd;
                gridline-color: #e0e0e0;
                background-color: #ffffff;
                font-size: 14px;
            }
            QTableWidget::item {
                padding: 10px;
                font-size: 14px;
            }
        """)
        self.purchases_table.verticalHeader().setDefaultSectionSize(50)  # Increased row height
        self.purchases_table.setAlternatingRowColors(True)
        purchases_layout.addWidget(self.purchases_table)

        # --- Footer Section ---
        footer_label = QLabel("Welcome to RMS(OT)! Manage your sales and purchases efficiently.")
        footer_label.setObjectName("footerLabel")
        footer_label.setAlignment(Qt.AlignCenter)
        scroll_layout.addWidget(footer_label)

    def refresh_data(self):
        """Refresh data on the dashboard."""
        try:
            self.load_data()
            # Optionally, display a status message
            QMessageBox.information(self, "Data Refreshed", "Dashboard data has been refreshed successfully.")
        except Exception as e:
            logger.exception("Failed to refresh dashboard data.")
            QMessageBox.critical(self, "Error", f"An error occurred while refreshing dashboard data: {e}")

    def load_data(self):
        """Load all dashboard data based on the current timeframe."""
        self.load_kpis()
        self.load_recent_sales()
        self.load_recent_purchases()
        self.load_top_selling_products()
        self.load_top_customers()
        self.load_sales_chart()

    def load_kpis(self):
        """Load KPI data. Use mutually exclusive sources to avoid double-counting."""
        try:
            start_date, end_date = self.get_timeframe_dates()

            # Total sales: split by source to avoid double-counting.
            # Traditional = Sale where fast_food_order_number IS NULL (no FF link).
            # Fast food = FastFoodOrder only (exclude cancelled). Sale may have duplicates.
            traditional_sales = (self.session.query(func.sum(Sale.total_amount))
                                 .filter(
                                     Sale.sale_date >= start_date,
                                     Sale.sale_date <= end_date,
                                     Sale.fast_food_order_number.is_(None)
                                 )
                                 .scalar() or 0.0)

            fast_food_sales = (self.session.query(func.sum(FastFoodOrder.total_amount))
                              .filter(
                                  FastFoodOrder.created_at >= start_date,
                                  FastFoodOrder.created_at <= end_date,
                                  FastFoodOrder.order_status != 'cancelled'
                              )
                              .scalar() or 0.0)

            total_sales = traditional_sales + fast_food_sales

            # Total purchases
            total_purchases = (self.session.query(func.sum(PurchaseOrder.total_cost))
                               .filter(PurchaseOrder.order_date >= start_date, PurchaseOrder.order_date <= end_date)
                               .scalar() or 0.0)

            # Total products (inventory products; fast food uses FastFoodMenuItem)
            total_products = self.session.query(func.count(Product.id)).scalar() or 0

            # Total discounts: same split to avoid double-counting.
            traditional_sale_discounts = (self.session.query(func.sum(Sale.discount))
                                         .filter(
                                             Sale.sale_date >= start_date,
                                             Sale.sale_date <= end_date,
                                             Sale.fast_food_order_number.is_(None)
                                         )
                                         .scalar() or 0.0)

            traditional_item_discounts = (self.session.query(func.sum(SaleItem.discount))
                                         .join(Sale, SaleItem.sale_id == Sale.id)
                                         .filter(
                                             Sale.sale_date >= start_date,
                                             Sale.sale_date <= end_date,
                                             Sale.fast_food_order_number.is_(None)
                                         )
                                         .scalar() or 0.0)

            fast_food_discounts = (self.session.query(func.sum(FastFoodOrder.discount_amount))
                                  .filter(
                                      FastFoodOrder.created_at >= start_date,
                                      FastFoodOrder.created_at <= end_date,
                                      FastFoodOrder.order_status != 'cancelled'
                                  )
                                  .scalar() or 0.0)

            total_discounts = (traditional_sale_discounts or 0.0) + (traditional_item_discounts or 0.0) + (fast_food_discounts or 0.0)

            # Update KPI labels
            self.kpi_boxes["totalSales"].setText(f"RS {total_sales:,.2f}")
            self.kpi_boxes["totalPurchases"].setText(f"RS {total_purchases:,.2f}")
            self.kpi_boxes["totalProducts"].setText(str(total_products))
            self.kpi_boxes["totalDiscounts"].setText(f"RS {total_discounts:,.2f}")

        except Exception as e:
            logger.exception("Error loading KPIs.")
            QMessageBox.critical(self, "Error", f"An error occurred while loading KPIs: {e}")

    def load_recent_sales(self):
        """Load recent sales into the sales table based on the selected timeframe."""
        try:
            start_date, end_date = self.get_timeframe_dates()

            recent_sales = (
                self.session.query(Sale)
                .filter(Sale.sale_date >= start_date, Sale.sale_date <= end_date)
                .order_by(Sale.sale_date.desc())
                .limit(8)
                .all()
            )
            self.sales_table.setRowCount(0)
            for sale in recent_sales:
                row_position = self.sales_table.rowCount()
                self.sales_table.insertRow(row_position)
                self.sales_table.setItem(row_position, 0, QTableWidgetItem(str(sale.id)))
                customer_name = sale.customer.name if sale.customer else "Walk-in Customer"
                self.sales_table.setItem(row_position, 1, QTableWidgetItem(customer_name))
                self.sales_table.setItem(row_position, 2, QTableWidgetItem(f"RS {sale.total_amount:,.2f}"))
                self.sales_table.setItem(row_position, 3, QTableWidgetItem(sale.sale_date.strftime("%Y-%m-%d %H:%M:%S")))
        except Exception as e:
            logger.exception("Error loading recent sales.")
            QMessageBox.critical(self, "Error", f"An error occurred while loading recent sales: {e}")
    def load_recent_purchases(self):
        """Load recent purchase orders into the purchases table based on the selected timeframe."""
        try:
            start_date, end_date = self.get_timeframe_dates()

            recent_purchases = (
                self.session.query(PurchaseOrder)
                .filter(PurchaseOrder.order_date >= start_date, PurchaseOrder.order_date <= end_date)
                .order_by(PurchaseOrder.order_date.desc())
                .limit(8)
                .all()
            )
            self.purchases_table.setRowCount(0)
            for po in recent_purchases:
                row_position = self.purchases_table.rowCount()
                self.purchases_table.insertRow(row_position)
                self.purchases_table.setItem(row_position, 0, QTableWidgetItem(str(po.id)))
                vendor_name = po.customer.name if po.customer else "Unknown Vendor"
                self.purchases_table.setItem(row_position, 1, QTableWidgetItem(vendor_name))
                self.purchases_table.setItem(row_position, 2, QTableWidgetItem(f"RS {po.total_cost:,.2f}"))
                self.purchases_table.setItem(row_position, 3, QTableWidgetItem(po.order_date.strftime("%Y-%m-%d %H:%M:%S")))
        except Exception as e:
            logger.exception("Error loading recent purchases.")
            QMessageBox.critical(self, "Error", f"An error occurred while loading recent purchases: {e}")

    def load_top_selling_products(self):
        """Load top 10 selling products based on the selected timeframe."""
        try:
            start_date, end_date = self.get_timeframe_dates()

            top_products = (
                self.session.query(
                    Product.name.label('product_name'),
                    func.sum(SaleItem.quantity).label('quantity_sold'),
                    func.sum(SaleItem.quantity*SaleItem.unit_price -SaleItem.discount).label('total_sales')
                )
                .join(SaleItem, SaleItem.product_id == Product.id)
                .join(Sale, Sale.id == SaleItem.sale_id)
                .filter(Sale.sale_date >= start_date, Sale.sale_date <= end_date)
                .group_by(Product.id)
                .order_by(func.sum(SaleItem.quantity).desc())
                .limit(10)
                .all()
            )
            self.top_products_table.setRowCount(0)
            for product in top_products:
                row_position = self.top_products_table.rowCount()
                self.top_products_table.insertRow(row_position)
                self.top_products_table.setItem(row_position, 0, QTableWidgetItem(product.product_name))
                self.top_products_table.setItem(row_position, 1, QTableWidgetItem(str(int(product.quantity_sold))))
                self.top_products_table.setItem(row_position, 2, QTableWidgetItem(f"RS {product.total_sales:,.2f}"))
        except Exception as e:
            logger.exception("Error loading top selling products.")
            QMessageBox.critical(self, "Error", f"An error occurred while loading top selling products: {e}")

    def load_top_customers(self):
        """Load top customers based on the selected timeframe."""
        try:
            start_date, end_date = self.get_timeframe_dates()

            top_customers = (
                self.session.query(
                    Customer.name.label('customer_name'),
                    func.sum(Sale.total_amount).label('total_purchases'),
                    func.count(Sale.id).label('number_of_purchases')
                )
                .join(Sale, Sale.customer_id == Customer.id)
                .filter(Sale.sale_date >= start_date, Sale.sale_date <= end_date)
                .group_by(Customer.id)
                .order_by(func.sum(Sale.total_amount).desc())
                .limit(10)
                .all()
            )
            self.top_customers_table.setRowCount(0)
            for customer in top_customers:
                row_position = self.top_customers_table.rowCount()
                self.top_customers_table.insertRow(row_position)
                self.top_customers_table.setItem(row_position, 0, QTableWidgetItem(customer.customer_name))
                self.top_customers_table.setItem(row_position, 1, QTableWidgetItem(f"RS {customer.total_purchases:,.2f}"))
                self.top_customers_table.setItem(row_position, 2, QTableWidgetItem(str(customer.number_of_purchases)))
        except Exception as e:
            logger.exception("Error loading top customers.")
            QMessageBox.critical(self, "Error", f"An error occurred while loading top customers: {e}")

    def load_sales_chart(self):
        """Load a sales chart based on the selected timeframe."""
        try:
            self.sales_chart.clear()
            start_date, end_date = self.get_timeframe_dates()

            # Determine the appropriate timeframe for the chart
            timeframe = self.current_timeframe
            if timeframe == "Today":
                group_by = func.date_format(Sale.sale_date, '%H')
                interval = 'hour'
                labels_format = '%H:%M'
            elif timeframe in ["Last 7 Days", "This Month"]:
                group_by = func.date_format(Sale.sale_date, '%Y-%m-%d')
                interval = 'day'
                labels_format = '%d-%m'
            elif timeframe in ["Last 3 Months", "Last 6 Months", "This Year"]:
                group_by = func.date_format(Sale.sale_date, '%Y-%m')
                interval = 'month'
                labels_format = '%b %Y'
            else:
                # Default to last 7 days
                group_by = func.date_format(Sale.sale_date, '%Y-%m-%d')
                interval = 'day'
                labels_format = '%d-%m'

            # Query sales data
            sales_data = (
                self.session.query(
                    group_by.label('period'),
                    func.sum(Sale.total_amount).label('total_sales')
                )
                .filter(Sale.sale_date >= start_date, Sale.sale_date <= end_date)
                .group_by('period')
                .order_by('period')
                .all()
            )

            # Prepare data for plotting
            periods = [record.period for record in sales_data]
            sales_amounts = [record.total_sales for record in sales_data]

            # Ensure periods are sorted
            sorted_data = sorted(zip(periods, sales_amounts), key=lambda x: x[0])
            periods, sales_amounts = zip(*sorted_data) if sorted_data else ([], [])

            x = list(range(len(periods)))
            y = sales_amounts

            # Dynamic Y-axis range based on data
            max_y = max(y) if y else 100
            self.sales_chart.setYRange(0, max_y * 1.2)  # Add 20% headroom

            # Choose color based on timeframe
            color_map = {
                "Today": (255, 99, 132),
                "Last 7 Days": (54, 162, 235),
                "This Month": (255, 206, 86),
                "Last 3 Months": (75, 192, 192),
                "Last 6 Months": (153, 102, 255),
                "This Year": (255, 159, 64)
            }
            pen_color = color_map.get(timeframe, (54, 162, 235))
            pen = pg.mkPen(color=pen_color, width=3)
            symbol_brush = pen_color

            self.sales_chart.plot(
                x, y, pen=pen, symbol='o', symbolSize=10, symbolBrush=symbol_brush
            )

            # Set X-axis labels
            labels = {}
            for i, period in enumerate(periods):
                try:
                    if interval == 'hour':
                        label = datetime.strptime(period, '%H').strftime('%H:%M')
                    elif interval == 'day':
                        label = datetime.strptime(period, '%Y-%m-%d').strftime(labels_format)
                    elif interval == 'month':
                        label = datetime.strptime(period, '%Y-%m').strftime(labels_format)
                    else:
                        label = period  # fallback
                except ValueError:
                    label = period  # Fallback in case of parsing error
                labels[i] = label

            ax = self.sales_chart.getAxis('bottom')
            ax.setTicks([labels.items()])
        except Exception as e:
            logger.exception("Error loading sales chart.")
            QMessageBox.critical(self, "Error", f"An error occurred while loading the sales chart: {e}")

    def update_timeframe(self):
        """Update the current timeframe based on the selection and reload all data."""
        self.current_timeframe = self.timeframe_combo.currentText()
        self.load_data()

    def get_timeframe_dates(self):
        """Return the start and end dates based on the current timeframe."""
        today = datetime.today()
        if self.current_timeframe == "Today":
            start_date = datetime(today.year, today.month, today.day)
            end_date = start_date + timedelta(days=1) - timedelta(seconds=1)
        elif self.current_timeframe == "Last 2 Days":
            start_date = today - timedelta(days=1)
            start_date = datetime(start_date.year, start_date.month, start_date.day)
            end_date = datetime(today.year, today.month, today.day, 23, 59, 59)
        elif self.current_timeframe == "Last 3 Days":
            start_date = today - timedelta(days=2)
            start_date = datetime(start_date.year, start_date.month, start_date.day)
            end_date = datetime(today.year, today.month, today.day, 23, 59, 59)
        elif self.current_timeframe == "Last 4 Days":
            start_date = today - timedelta(days=3)
            start_date = datetime(start_date.year, start_date.month, start_date.day)
            end_date = datetime(today.year, today.month, today.day, 23, 59, 59)
        elif self.current_timeframe == "Last 7 Days":
            start_date = today - timedelta(days=6)
            start_date = datetime(start_date.year, start_date.month, start_date.day)
            end_date = datetime(today.year, today.month, today.day, 23, 59, 59)
        elif self.current_timeframe == "This Month":
            start_date = datetime(today.year, today.month, 1)
            # Calculate the first day of the next month
            if today.month == 12:
                next_month = datetime(today.year + 1, 1, 1)
            else:
                next_month = datetime(today.year, today.month + 1, 1)
            end_date = next_month - timedelta(seconds=1)
        elif self.current_timeframe == "Last 3 Months":
            month = (today.month - 2) % 12 or 12
            year = today.year - (1 if today.month <= 3 else 0)
            start_date = datetime(year, month, 1)
            end_date = datetime(today.year, today.month, today.day, 23, 59, 59)
        elif self.current_timeframe == "Last 6 Months":
            month = (today.month - 5) % 12 or 12
            year = today.year - (1 if today.month <= 6 else 0)
            start_date = datetime(year, month, 1)
            end_date = datetime(today.year, today.month, today.day, 23, 59, 59)
        elif self.current_timeframe == "This Year":
            start_date = datetime(today.year, 1, 1)
            end_date = datetime(today.year, 12, 31, 23, 59, 59)
        else:
            # Default to last 7 days
            start_date = today - timedelta(days=6)
            start_date = datetime(start_date.year, start_date.month, start_date.day)
            end_date = datetime(today.year, today.month, today.day, 23, 59, 59)
        return start_date, end_date

    def closeEvent(self, event):
        """Ensure the session is closed when the widget is closed."""
        self.session.close()
        event.accept()


