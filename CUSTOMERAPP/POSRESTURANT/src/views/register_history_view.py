# register_history_view.py

import logging
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QTableWidget, QTableWidgetItem, QDateEdit,
    QPushButton, QMessageBox, QHBoxLayout, QHeaderView, QSizePolicy, QSpacerItem,
    QScrollArea, QGroupBox, QGridLayout, QStyle, QFrame
)
from PyQt5.QtCore import QDateTime, Qt, QDate
from PyQt5.QtGui import QFont, QIcon, QColor, QPalette
from models import RegisterSession, RegisterSessionStatus, Sale, SaleItem  # Assuming RegisterSession model exists
from datetime import datetime


class RegisterHistoryView(QWidget):
    def __init__(self, session, user, main_window, parent=None):
        super().__init__(parent)
        self.session = session
        self.user = user
        self.main_window = main_window  # Store main_window reference
        #self.logger = logging.getLogger(__name__)
        self.init_ui()

    def init_ui(self):
        """Initializes the UI components for Register History View with enhanced styling and responsiveness."""
        # Main Layout
        main_layout = QVBoxLayout()
        main_layout.setSpacing(20)
        main_layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(main_layout)

        # Apply Global Stylesheet
        self.setStyleSheet("""
            QWidget { 
                font-family: 'Segoe UI', Arial; 
                font-size: 12px; 
                background-color: #f0f2f5; 
            }
            QGroupBox { 
                border: 1px solid #ced4da;
                border-radius: 8px;
                margin-top: 10px;
                background-color: #ffffff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 5px;
                background-color: transparent;
            }
            QLabel { 
                font-weight: bold; 
                color: #333333; 
            }
            QDateEdit, QPushButton {
                padding: 6px;
                border: 1px solid #ced4da;
                border-radius: 4px;
                background-color: #ffffff;
            }
            QDateEdit:hover, QPushButton:hover {
                border-color: #a0a0a0;
            }
            QPushButton#search_button {
                background-color: #007bff;
                color: #ffffff;
                min-width: 120px;
            }
            QPushButton#search_button:hover {
                background-color: #0056b3;
            }
            QTableWidget {
                border: 1px solid #dee2e6;
                gridline-color: #dee2e6;
                background-color: #ffffff;
                alternate-background-color: #f8f9fa;
                border-radius: 4px;
            }
            QTableWidget QHeaderView::section {
                background-color: #343a40;
                color: #ffffff;
                font-size: 12px;
                font-weight: bold;
                padding: 8px;
                border: none;
            }
            QTableWidget::item:selected {
                background-color: #d0e7ff;
                color: #000000;
            }
            QScrollArea {
                border: none;
            }
        """)

        # Date Filter Group Box
        date_filter_group = QGroupBox("Filter by Date")
        date_filter_layout = QGridLayout()
        date_filter_layout.setSpacing(15)

        # Start Date Input
        start_date_label = QLabel("Start Date:")
        start_date_label.setFont(QFont("Segoe UI", 12))
        self.start_date_edit = QDateEdit(self)
        self.start_date_edit.setDate(QDate.currentDate().addDays(-7))  # Default to one week ago
        self.start_date_edit.setCalendarPopup(True)
        self.start_date_edit.setFont(QFont("Segoe UI", 12))
        self.start_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.start_date_edit.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.start_date_edit.setToolTip("Select the start date for filtering register history.")

        # End Date Input
        end_date_label = QLabel("End Date:")
        end_date_label.setFont(QFont("Segoe UI", 12))
        self.end_date_edit = QDateEdit(self)
        self.end_date_edit.setDate(QDate.currentDate())
        self.end_date_edit.setCalendarPopup(True)
        self.end_date_edit.setFont(QFont("Segoe UI", 12))
        self.end_date_edit.setDisplayFormat("yyyy-MM-dd")
        self.end_date_edit.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.end_date_edit.setToolTip("Select the end date for filtering register history.")

        # Search Button
        self.search_button = QPushButton("Search", self)
        self.search_button.setObjectName("search_button")
        self.search_button.setIcon(self.style().standardIcon(QStyle.SP_FileDialogContentsView))
        self.search_button.setFont(QFont("Segoe UI", 12))
        self.search_button.setFixedSize(140, 40)
        self.search_button.setToolTip("Click to search register history based on selected dates.")
        self.search_button.clicked.connect(self.load_register_history)

        # Adding Widgets to Date Filter Layout
        date_filter_layout.addWidget(start_date_label, 0, 0)
        date_filter_layout.addWidget(self.start_date_edit, 0, 1)
        date_filter_layout.addWidget(end_date_label, 0, 2)
        date_filter_layout.addWidget(self.end_date_edit, 0, 3)
        date_filter_layout.addWidget(self.search_button, 0, 4)

        date_filter_group.setLayout(date_filter_layout)
        main_layout.addWidget(date_filter_group)

        # Scroll Area for Table
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet("background-color: transparent;")
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setSpacing(10)
        scroll_layout.setContentsMargins(0, 0, 0, 0)

        # Register History Table
        self.history_table = QTableWidget(self)
        self.history_table.setColumnCount(12)
        self.history_table.setHorizontalHeaderLabels([
            "Register ID", "Opening Date", "Closing Date", "Opened By", "Opening Cash",
            "Cash Sales", "Credit Sales", "Total Sales", "Discount", "Expenses", "Return Amount", "Closing Balance"
        ])
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.history_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.history_table.setSelectionMode(QTableWidget.SingleSelection)
        self.history_table.setAlternatingRowColors(True)
        self.history_table.setStyleSheet("alternate-background-color: #f2f2f2;")
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.setFont(QFont("Segoe UI", 11))

        # Adding Table to Scroll Layout
        scroll_layout.addWidget(self.history_table)
        scroll_area.setWidget(scroll_content)
        main_layout.addWidget(scroll_area)

        # Set Size Policies
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.history_table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        # Load initial data
        self.load_register_history()

    def load_register_history(self):
        """Load the register history based on selected date range."""
        try:
            # Validate the date range
            start_date = self.start_date_edit.date().toPyDate()
            end_date = self.end_date_edit.date().toPyDate()

            # Check if start_date is later than end_date
            if start_date > end_date:
                QMessageBox.warning(self, "Invalid Date Range", "Start date cannot be later than end date.")
                return

            # Query for register history based on the selected dates
            query = self.session.query(RegisterSession).filter(
                RegisterSession.opening_time >= datetime.combine(start_date, datetime.min.time()),
                RegisterSession.opening_time <= datetime.combine(end_date, datetime.max.time())
            )

            # Fetch the register history
            register_history = query.order_by(RegisterSession.opening_time.desc()).all()

            # Update the table with the retrieved data
            self.history_table.setRowCount(len(register_history))

            for row, session in enumerate(register_history):
                self.history_table.setItem(row, 0, QTableWidgetItem(str(session.id)))

                # Display opening time
                opening_time = session.opening_time.strftime("%Y-%m-%d %H:%M:%S") if session.opening_time else "N/A"
                self.history_table.setItem(row, 1, QTableWidgetItem(opening_time))

                # Display closing time
                closing_time = session.closing_time.strftime("%Y-%m-%d %H:%M:%S") if session.closing_time else "N/A"
                self.history_table.setItem(row, 2, QTableWidgetItem(closing_time))

                # Opened By (username)
                opened_by = session.user.username if session.user else "N/A"
                self.history_table.setItem(row, 3, QTableWidgetItem(opened_by))

                # Opening Cash
                opening_cash = f"RS {session.opening_cash:.2f}" if session.opening_cash is not None else "N/A"
                self.history_table.setItem(row, 4, QTableWidgetItem(opening_cash))

                # Cash Sales
                cash_sales = f"RS {session.total_cash_sales:.2f}" if session.total_cash_sales is not None else "RS 0.00"
                self.history_table.setItem(row, 5, QTableWidgetItem(cash_sales))

                # Credit Sales
                credit_sales = f"RS {session.total_credit_sales:.2f}" if session.total_credit_sales is not None else "RS 0.00"
                self.history_table.setItem(row, 6, QTableWidgetItem(credit_sales))

                # Total Sales
                total_sales = f"RS {session.total_sales:.2f}" if session.total_sales is not None else "RS 0.00"
                self.history_table.setItem(row, 7, QTableWidgetItem(total_sales))

                # Discount (computed from sales for this register)
                try:
                    reg_sales = self.session.query(Sale).filter(
                        Sale.register_id == session.id,
                        Sale.is_return == False  # noqa: E712
                    ).all()
                    total_disc = 0.0
                    for s in reg_sales:
                        item_d = float(sum((float(si.discount or 0.0) for si in (s.sale_items or []))))
                        sale_d = float(getattr(s, "discount", 0.0) or 0.0)
                        total_disc += (sale_d if not s.sale_items else max(item_d, sale_d))
                    discount_str = f"RS {total_disc:.2f}"
                except Exception:
                    discount_str = "RS 0.00"
                self.history_table.setItem(row, 8, QTableWidgetItem(discount_str))

                # Expenses
                expenses = f"RS {session.total_expenses:.2f}" if session.total_expenses is not None else "RS 0.00"
                self.history_table.setItem(row, 9, QTableWidgetItem(expenses))

                # Return Amount (assuming `session.return_amount` attribute)
                return_amount = f"RS {session.return_amount:.2f}" if hasattr(session, 'return_amount') and session.return_amount is not None else "RS 0.00"
                self.history_table.setItem(row, 10, QTableWidgetItem(return_amount))

                # Net Balance
                net_balance = f"RS {session.net_balance:.2f}" if session.closing_cash is not None else "N/A"
                self.history_table.setItem(row, 11, QTableWidgetItem(net_balance))

            # Adjust row heights
            self.history_table.resizeRowsToContents()

            # Log the action
            #self.logger.info(f"Register history loaded from {start_date} to {end_date}.")

            # If no records are found, notify the user
            if not register_history:
                QMessageBox.information(self, "No Records Found", "No register sessions found for the selected date range.")
        except:
            return None
    def resizeEvent(self, event):
            """Handle window resizing to maintain responsiveness."""
            super().resizeEvent(event)
            self.history_table.resizeColumnsToContents()
            self.history_table.resizeRowsToContents()


