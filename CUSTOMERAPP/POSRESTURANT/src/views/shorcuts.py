from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QTabWidget, QVBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QWidget, QHeaderView, QHBoxLayout, QSizePolicy
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QPalette, QColor
import sys

class ShortcutsWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("POS System Shortcuts")
        self.setMinimumSize(1000, 700)
        self.setStyleSheet(self.get_stylesheet())
        self.init_ui()

    def get_stylesheet(self):
        """Define the stylesheet for the application."""
        return """
            QMainWindow {
                background-color: #f0f2f5;
            }
            QLabel#TitleLabel {
                color: #2C3E50;
            }
            QTabWidget::pane {
                border: 1px solid #cccccc;
                background-color: #ffffff;
            }
            QTabBar::tab {
                background: #2C3E50;
                padding: 10px;
                margin: 2px;
                border-radius: 4px;
                color:white;
            }
            QTabBar::tab:selected {
                background: #ffffff;
                border-bottom: 2px solid #0078d7;
                font-weight: bold;
                color:black;
            }
            QTableWidget {
                border: none;
                alternate-background-color: #f9f9f9;
                background-color: #ffffff;
            }
            QHeaderView::section {
                background-color: #2C3E50;
                color: white;
                padding: 4px;
                font-size: 14px;
                font-weight: bold;
            }
            QTableWidget::item {
                padding: 8px;
                font-size: 14px;
            }
            QTableWidget::item:selected {
                background-color: #d0e7ff;
            }
        """

    def init_ui(self):
        """Initialize the UI layout and tables for displaying shortcuts."""
        central_widget = QWidget()
        main_layout = QVBoxLayout()
        central_widget.setLayout(main_layout)
        self.setCentralWidget(central_widget)

        # Title Label
        title_label = QLabel("POS System Shortcuts Guide")
        title_label.setObjectName("TitleLabel")
        title_label.setFont(QFont("Segoe UI", 24, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        main_layout.addWidget(title_label)

        # Tab Widget
        tabs = QTabWidget()
        tabs.setFont(QFont("Segoe UI", 12))
        tabs.setTabPosition(QTabWidget.North)
        tabs.setTabShape(QTabWidget.Rounded)

        # Adding Tabs
        tabs.addTab(self.create_sales_panel_tab(), "Sales Panel")
        tabs.addTab(self.create_fast_food_orders_tab(), "Fast Food Orders")
        tabs.addTab(self.create_main_window_tab(), "Main Window")
        tabs.addTab(self.create_purchase_panel_tab(), "Purchase Panel")
        tabs.addTab(self.create_reports_tab(), "Reports")

        main_layout.addWidget(tabs)

    def create_sales_panel_tab(self):
        """Create the Sales Panel shortcuts tab."""
        data = [
            ("Alt+A", "Focus on the product selection combo box."),
            ("Alt+N", "Open a new sale window."),
            ("Alt+L", "Prompt to load an existing sale by Sale ID."),
            ("Alt+X", "Cycle through payment methods (Cash, Credit, Return)."),
            ("Alt+R", "Focus on the 'Received Amount' input field."),
            ("Alt+C", "Focus on the customer selection combo box."),
            ("Alt+S", "Process the payment."),
            ("Alt+D", "Remove the currently selected cart row."),
            ("Alt+V", "Add a new customer directly."),
            ("Alt+P", "Toggle the 'Print Receipt' checkbox."),
            ("F5", "Refresh product and customer data."),
        ]
        return self.create_tab("Sales Panel Shortcuts", data)

    def create_fast_food_orders_tab(self):
        """Create the Fast Food Orders shortcuts tab."""
        data = [
            ("F2", "Process Order - Complete and place the current order."),
            ("F3", "Clear Order - Remove all items from the current order."),
            ("F4", "Order History - Open order history and management."),
            ("F5", "Refresh Menu - Reload menu items and categories."),
            ("F6", "Manage Deals - Open deals management dialog."),
            ("F7", "Manage Tables - Open table management."),
            ("F8", "Kitchen Display - Open kitchen display system."),
            ("F9", "Check Order Status - Enter order number to check status."),
            ("F10", "Reopen / Edit - Load an existing order for editing."),
            ("F11", "Toggle Images - Show or hide item images in menu."),
            ("F12", "Waiter Calls - View waiter notifications."),
            ("Ctrl+Enter", "Process Order - Same as F2."),
            ("Ctrl+Shift+F", "Focus menu search - Jump to search box to find items."),
            ("Ctrl+Shift+C", "Focus customer name - Jump to customer input field."),
            ("Delete", "Remove selected item - Remove highlighted item from order."),
            ("Alt+1", "Switch to Menu tab - Go to Fast Food Menu."),
            ("Alt+2", "Switch to Deals tab - Go to Deals & Combos."),
            ("Alt+3", "Switch to Custom Order tab - Go to Custom Order."),
            ("Ctrl+Alt+D", "Apply discount - Apply percentage discount to order."),
            ("Ctrl+Alt+A", "Apply additional charges - Add extra charges to order."),
        ]
        return self.create_tab("Fast Food Orders Shortcuts", data)

    def create_main_window_tab(self):
        """Create the Main Window shortcuts tab."""
        data = [
            ("Ctrl+Q", "Toggle the visibility of the header."),
            ("Ctrl+S", "Open the Sales Panel."),
            ("Ctrl+Shift+S", "Open the Sales History tab."),
            ("Ctrl+C", "Open the CashBook."),
            ("Ctrl+H", "View the CashBook History."),
            ("Ctrl+I", "Open Inventory & Stock management."),
            ("Ctrl+M", "Open Stock Management view."),
            ("Ctrl+P", "Open Companies (Supplier Management)."),
            ("Ctrl+V", "Open Vendors (Vendor Management)."),
            ("Ctrl+G", "Open Categories view."),
            ("Ctrl+L", "Open Shelves view."),
            ("Ctrl+U", "Open User Management."),
            ("Ctrl+B", "Open Business Details form."),
            ("Ctrl+K", "Open Backup Settings view."),
            ("Ctrl+E", "Open Expense form to manage expenses."),
            ("Ctrl+R", "Open Sales Reports view."),
            ("Ctrl+O", "Open Purchase Orders view."),
            ("Ctrl+D", "Open the Dashboard."),
            ("Ctrl+Y", "Open Customers view."),
            ("Ctrl+Shift+Q", "Logout securely from the session."),
            ("Ctrl+Shift+H", "Open Shortcuts Guide (this window)."),
            ("Ctrl+T", "Toggle the visibility of the sidebar."),
        ]
        return self.create_tab("Main Window Shortcuts", data)

    def create_purchase_panel_tab(self):
        """Create the Purchase Panel shortcuts tab."""
        data = [
            ("Alt+S", "Finalize and create the purchase order."),
            ("Alt+D", "Delete the selected item from the order."),
            ("Alt+A", "Focus on the product selection combo box."),
            ("Alt+V", "Focus on the vendor selection combo box."),
            ("Alt+N", "Add a new blank row to the items table."),
            ("Alt+C", "Focus on the payment method combo box."),
        ]
        return self.create_tab("Purchase Panel Shortcuts", data)

    def create_reports_tab(self):
        """Create the Reports abbreviations tab."""
        data = [
            ("PCS", "Purchase (Current Singles)"),
            ("PPS", "Purchase (Previous Singles)"),
            ("PCP", "Purchase (Current Packs)"),
            ("PPP", "Purchase (Previous Packs)"),
            ("SCS", "Sale (Current Singles)"),
            ("SPS", "Sale (Previous Singles)"),
            ("SCP", "Sale (Current Packs)"),
            ("SPP", "Sale (Previous Packs)"),
            ("TP", "Total Purchase"),
            ("TS", "Total Sale"),
        ]
        return self.create_tab("Reports Abbreviations", data)

    def create_tab(self, title, data):
        """Creates a tab with a table to display shortcuts or abbreviations."""
        widget = QWidget()
        layout = QVBoxLayout()
        widget.setLayout(layout)

        # Title Label within Tab
        title_label = QLabel(title)
        title_label.setFont(QFont("Segoe UI", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        layout.addWidget(title_label)

        # Table
        table = QTableWidget()
        table.setColumnCount(2)
        table.setRowCount(len(data))
        table.setHorizontalHeaderLabels(["Shortcut/Abbreviation", "Functionality/Meaning"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.setSelectionMode(QTableWidget.NoSelection)
        table.setAlternatingRowColors(True)
        table.setStyleSheet("QTableWidget { font-size: 14px; }")

        for row, (shortcut, functionality) in enumerate(data):
            shortcut_item = QTableWidgetItem(shortcut)
            shortcut_item.setTextAlignment(Qt.AlignCenter)
            table.setItem(row, 0, shortcut_item)
            table.setItem(row, 1, QTableWidgetItem(functionality))

        layout.addWidget(table)
        return widget

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ShortcutsWindow()
    window.show()
    sys.exit(app.exec_())


