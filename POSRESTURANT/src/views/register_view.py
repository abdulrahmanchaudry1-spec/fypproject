# register_view.py
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image,
    PageBreak,
)
from reportlab.lib.units import inch

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import Table, TableStyle
from reportlab.pdfgen import canvas
import os

from requests import session
from utils.signals import signals
import os
import logging
from datetime import datetime
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QDoubleSpinBox, QMessageBox, QDialog, QGroupBox, QGridLayout, QFileDialog,
    QSizePolicy, QScrollArea, QStyle, QSpacerItem, QStatusBar, QProgressBar
)
from PyQt5.QtCore import Qt, QPropertyAnimation, QRect, QEasingCurve
from PyQt5.QtGui import QFont, QIcon, QColor, QPalette
from sqlalchemy import func
from models import BankTransaction, CompanyDetails, CreditTransaction, Expense, FastFoodOrder, Product, PurchaseOrder, RegisterSession, SalaryPayment, Sale, RegisterSessionStatus, SaleItem, UnitTypeEnum, VendorCreditTransaction

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
import subprocess
import sys


class ExpenseDialog(QDialog):
    """Dialog to input expenses when closing the register."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Enter Expenses")
        self.setModal(True)
        self.setWindowIcon(QIcon.fromTheme("edit"))
        self.expense_input = QDoubleSpinBox(self)
        self.expense_input.setRange(0.00, 1000000.00)
        self.expense_input.setDecimals(2)
        self.expense_input.setValue(0.00)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(20)
        layout.setContentsMargins(20, 20, 20, 20)
        self.setStyleSheet("""
    QWidget { 
        font-family: 'Segoe UI', Arial; 
        font-size: 13px; 
        background-color: #1E1E2E;  
        color: #ECECEC;
    }
    
    QLabel {
        font-weight: 600;
        font-size: 14px;
        color: #ECECEC;
        margin-bottom: 5px;
    }

    QLineEdit, QDoubleSpinBox {
        padding: 8px;
        border: 2px solid #4A4A6A;
        border-radius: 6px;
        background-color: #2A2A3C;
        color: #FFFFFF;
        font-size: 13px;
    }
    
    QLineEdit:focus, QDoubleSpinBox:focus {
        border: 2px solid #6A79FF;
        background-color: #31314A;
    }

    QPushButton {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #6A79FF, stop:1 #4E50FA);
        color: white;
        padding: 10px 20px;
        border-radius: 6px;
        font-size: 13px;
        font-weight: bold;
    }

    QPushButton:hover {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7A89FF, stop:1 #5E60FA);
    }

    QPushButton:pressed {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #4E50FA, stop:1 #6A79FF);
    }

    QGroupBox {
        border: 2px solid rgba(255, 255, 255, 0.1);
        border-radius: 10px;
        margin-top: 15px;
        background: rgba(255, 255, 255, 0.05);
        padding: 15px;
    }

    QGroupBox::title {
        subcontrol-origin: margin;
        left: 15px;
        top: -10px;
        padding: 5px 10px;
        background-color: #1E1E2E;
        color: #ECECEC;
        font-size: 14px;
        font-weight: bold;
    }

    QStatusBar {
        background-color: #2A2A3C;
        color: #ECECEC;
        font-size: 12px;
        border-top: 1px solid #3A3A5A;
        padding: 5px;
    }

    QProgressBar {
        border: 2px solid #4A4A6A;
        border-radius: 6px;
        text-align: center;
        color: #ECECEC;
        background-color: #2A2A3C;
    }

    QProgressBar::chunk {
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #6A79FF, stop:1 #4E50FA);
        width: 20px;
    }

    QScrollArea {
        border: none;
    }
""")

        label = QLabel("Enter Total Expenses:")
        label.setFont(QFont("Segoe UI", 12))
        self.expense_input.setFixedWidth(250)
        self.expense_input.setFont(QFont("Segoe UI", 12))

        layout.addWidget(label, alignment=Qt.AlignCenter)
        layout.addWidget(self.expense_input, alignment=Qt.AlignCenter)

        button_layout = QHBoxLayout()
        button_layout.setSpacing(15)

        ok_button = QPushButton("OK", self)
        ok_button.setFixedSize(100, 40)
        ok_button.setFont(QFont("Segoe UI", 11))
        ok_button.setIcon(QIcon.fromTheme("dialog-ok-apply"))
        ok_button.setToolTip("Confirm Expenses")
        ok_button.clicked.connect(self.accept)

        cancel_button = QPushButton("Cancel", self)
        cancel_button.setFixedSize(100, 40)
        cancel_button.setFont(QFont("Segoe UI", 11))
        cancel_button.setIcon(QIcon.fromTheme("dialog-cancel"))
        cancel_button.setToolTip("Cancel and Close")
        cancel_button.clicked.connect(self.reject)

        button_layout.addStretch()
        button_layout.addWidget(ok_button)
        button_layout.addWidget(cancel_button)
        button_layout.addStretch()

        layout.addLayout(button_layout)
        self.setLayout(layout)
        self.setFixedSize(450, 250)

    def get_expenses(self):
        return self.expense_input.value()


class RegisterView(QWidget):
    def __init__(self, session, user, parent=None):
        super().__init__(parent)
        self.session = session
        self.user = user
        self.logger = logging.getLogger(__name__)
        self.current_register_session = None
        self.init_ui()
        self.load_register_status()
       

   

    def init_ui(self):
        """Initializes the UI components for Register Management."""
        main_layout = QVBoxLayout()
        #main_layout.setSpacing(30)
        #main_layout.setContentsMargins(40, 40, 40, 40)
        self.setLayout(main_layout)
        self.setStyleSheet("""
            QWidget { 
                font-family: 'Segoe UI', Arial; 
                font-size: 12px; 
                background-color: #FFFFFF; 
                color: #2C3E50;
            }
            QLabel {
                font-weight: 600;
                color: #2C3E50;
                width: 200px;
            }
            QLineEdit {
                padding: 5px;
                border: 1px solid #2C3E50;
                border-radius: 4px;
                background-color: #FFFFFF;
                color: #2C3E50;
                min-width: 200px;
            }
            QPushButton {
                background-color: #2C3E50;  
                color: white;
                padding: 12px 24px;
                border: none;
                border-radius: 4px;
                font-size: 12px;  
            }
            QPushButton:hover {
                background-color: #1A252F;  
            }
            QDoubleSpinBox {
                padding: 5px;
                border: 1px solid #2C3E50;
                border-radius: 4px;
                background-color: #FFFFFF;
                color: #2C3E50;
                min-width: 200px;
            }
            QGroupBox {
                border: 1px solid #2C3E50;
                border-radius: 5px;
                margin-top: 10px;
                background-color: #F9F9F9;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 15px;
                top: -10px;
                padding: 0 5px;
                background-color: #FFFFFF;
            }
            QStatusBar {
                background-color: #F0F0F0;
                color: #2C3E50;
                font-size: 12px;
            }
            QProgressBar {
                border: 1px solid #2C3E50;
                border-radius: 5px;
                text-align: center;
                color: #2C3E50;
                background-color: #FFFFFF;
            }
            QProgressBar::chunk {
                background-color: #2C3E50;
                width: 20px;
            }
        """)

        # Title
        title = QLabel("CASH BOOK", self)
        title.setFont(QFont("Segoe UI", 44, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title)

        # Scroll Area in case of smaller screens
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout()
        scroll_layout.setSpacing(25)
        scroll_widget.setLayout(scroll_layout)
        scroll_area.setWidget(scroll_widget)
        main_layout.addWidget(scroll_area)

        # Group Box for Register Information
        register_group = QGroupBox()
        register_group.setFont(QFont("Segoe UI", 14))
        grid_layout = QVBoxLayout()  # Use a vertical layout for the form

        # Labels and Inputs
        label_font = QFont("Segoe UI", 14)
        input_font = QFont("Segoe UI", 14)

        # Helper method to create label and input
        def add_label_input(row_layout, label_text, widget):
            label = QLabel(label_text)
            label.setFont(label_font)
            label.setFixedWidth(200)  # Fixed width for labels to align them
            row_layout.addWidget(label)
            widget.setFont(input_font)
            widget.setFixedWidth(200)  # Set a fixed width for all input fields
            row_layout.addWidget(widget)

        # Row 0: Register ID and Opening Date
        row_0_layout = QHBoxLayout()
        self.register_id_input = QLineEdit(self)
        self.register_id_input.setReadOnly(True)
        add_label_input(row_0_layout, "Register ID:", self.register_id_input)

        self.opening_date_input = QLineEdit(self)
        self.opening_date_input.setReadOnly(True)
        add_label_input(row_0_layout, "Opening Date:", self.opening_date_input)

        grid_layout.addLayout(row_0_layout)

        # Row 1: Opening Cash and Cash Purchase (Side by Side)
        row_1_layout = QHBoxLayout()
        self.opening_cash_input = QLineEdit(self)
        self.opening_cash_input.setReadOnly(True)
        self.opening_cash_input.setAlignment(Qt.AlignRight)
        

        
        self.expense_display = QLineEdit(self)
        self.expense_display.setReadOnly(True)
        self.expense_display.setAlignment(Qt.AlignRight)

        add_label_input(row_1_layout, "Opening Cash In Hand:", self.opening_cash_input)
        add_label_input(row_1_layout, "Expenses:", self.expense_display)

        grid_layout.addLayout(row_1_layout)

        # Row 2: Cash Sales and Credit Sales (Side by Side)
        row_2_layout = QHBoxLayout()
        self.cash_sales_display = QLineEdit(self)
        self.cash_sales_display.setReadOnly(True)
        self.cash_sales_display.setAlignment(Qt.AlignRight)
        self.credit_sales_display = QLineEdit(self)
        self.credit_sales_display.setReadOnly(True)
        self.credit_sales_display.setAlignment(Qt.AlignRight)

        
      
        add_label_input(row_2_layout, "Cash Sales:", self.cash_sales_display)
        add_label_input(row_2_layout, "Credit Sales:", self.credit_sales_display)

        grid_layout.addLayout(row_2_layout)

       

        # Row 4: Closing Balance and Expenses (Side by Side)
        row_4_layout = QHBoxLayout()
        self.bank_transfer_sales_input = QLineEdit(self)
        self.bank_transfer_sales_input.setReadOnly(True)
        self.bank_transfer_sales_input.setAlignment(Qt.AlignRight)
       

       
        self.total_sales_display = QLineEdit(self)
        self.total_sales_display.setReadOnly(True)
        self.total_sales_display.setAlignment(Qt.AlignRight)

       

        add_label_input(row_4_layout, "Bank Transfer Sales:", self.bank_transfer_sales_input)
        add_label_input(row_4_layout, "Total sales:", self.total_sales_display)

        grid_layout.addLayout(row_4_layout)

       
        # Row 6: Bank Transfer Sales and Salary Paid (Side by Side)
        row_6_layout = QHBoxLayout()
        
        
        self.returns_display = QLineEdit(self)
        self.returns_display.setReadOnly(True)
        self.returns_display.setAlignment(Qt.AlignRight)
       
        
        self.salary_paid_input = QLineEdit(self)
        self.salary_paid_input.setReadOnly(True)
        self.salary_paid_input.setAlignment(Qt.AlignRight)
        add_label_input(row_6_layout, "Return Sales:", self.returns_display)
        add_label_input(row_6_layout, "Salary Paid:", self.salary_paid_input)
        grid_layout.addLayout(row_6_layout)
        
        row_66_layout = QHBoxLayout()
        
        
        self.returns_display_manually = QLineEdit(self)
        self.returns_display_manually.setReadOnly(True)
        self.returns_display_manually.setAlignment(Qt.AlignRight)
       
        
        self.salary_paid_input_banked = QLineEdit(self)
        self.salary_paid_input_banked.setReadOnly(True)
        self.salary_paid_input_banked.setAlignment(Qt.AlignRight)
        add_label_input(row_66_layout, "Manually pay from  banks", self.returns_display_manually)
        add_label_input(row_66_layout, "Manually add  in banks", self.salary_paid_input_banked)
        grid_layout.addLayout(row_66_layout)
        
        row_77_layout = QHBoxLayout()
        self.returns_display_customer = QLineEdit(self)
        self.returns_display_customer.setReadOnly(True)
        self.returns_display_customer.setAlignment(Qt.AlignRight)
       
        
        self.salary_paid_input_customer = QLineEdit(self)
        self.salary_paid_input_customer.setReadOnly(True)
        self.salary_paid_input_customer.setAlignment(Qt.AlignRight)
        add_label_input(row_77_layout, "Credit receive from sale via bank:", self.returns_display_customer)
        add_label_input(row_77_layout, "Credit add Manually:", self.salary_paid_input_customer)
        grid_layout.addLayout(row_77_layout)

        # Row 7: Bank Paid Amount for Purchases and Return Purchases (Side by Side)
        self.bank_transfer_purchase_input = QLineEdit(self)
        self.bank_transfer_purchase_input.setReadOnly(True)
        self.bank_transfer_purchase_input.setAlignment(Qt.AlignRight)
        row_7_layout = QHBoxLayout()
        self.bank_paid_input = QLineEdit(self)
        self.bank_paid_input.setReadOnly(True)
        self.bank_paid_input.setAlignment(Qt.AlignRight)
        
        add_label_input(row_7_layout, "Banks Transfer Salary:", self.bank_transfer_purchase_input)
        add_label_input(row_7_layout, "Banks Total amount:", self.bank_paid_input)
        grid_layout.addLayout(row_7_layout)
        
        row_8_layout =QHBoxLayout()
        self.credit_received_by_customer =QLineEdit()
        self.credit_received_by_customer.setReadOnly(True)
        self.credit_received_by_customer.setAlignment(Qt.AlignRight)
        
        self.hard_cash_received_input = QLineEdit(self)
        self.hard_cash_received_input.setReadOnly(True)
        self.hard_cash_received_input.setAlignment(Qt.AlignRight)
        add_label_input(row_8_layout,"Received via bank From Customer",self.credit_received_by_customer)
        add_label_input(row_8_layout, "Hard Cash Received From Customer", self.hard_cash_received_input)
        grid_layout.addLayout(row_8_layout)
        # Row 8: Total Purchases
       

        row_11layout =QHBoxLayout()
        self.bank_transfer_purchase_=QLineEdit(self)
        self.bank_transfer_purchase_.setReadOnly(True)
        self.bank_transfer_purchase_.setAlignment(Qt.AlignRight)
        add_label_input(row_11layout,"Bank Transfer purchases",self.bank_transfer_purchase_)
       
        self.bank_transfer_purchase_hards=QLineEdit(self)
        self.bank_transfer_purchase_hards.setReadOnly(True)
        self.bank_transfer_purchase_hards.setAlignment(Qt.AlignRight)
        add_label_input(row_11layout,"Hard Cash purchases",self.bank_transfer_purchase_hards)

        grid_layout.addLayout(row_11layout)

        row_12layout =QHBoxLayout()
        self.bank_transfer_purchase_total=QLineEdit(self)
        self.bank_transfer_purchase_total.setReadOnly(True)
        self.bank_transfer_purchase_total.setAlignment(Qt.AlignRight)
        add_label_input(row_12layout,"Total Purchase",self.bank_transfer_purchase_total)
        
        self.bank_transfer_purchase_hards_credit=QLineEdit(self)
        self.bank_transfer_purchase_hards_credit.setReadOnly(True)
        self.bank_transfer_purchase_hards_credit.setAlignment(Qt.AlignRight)
        add_label_input(row_12layout,"Credit Purchases",self.bank_transfer_purchase_hards_credit)

        grid_layout.addLayout(row_12layout)

        row_10_layout = QHBoxLayout()
        self.closing_balance_display = QLineEdit(self)
        self.closing_balance_display.setReadOnly(True)
        self.closing_balance_display.setAlignment(Qt.AlignRight)
        add_label_input(row_10_layout, "Closing balance:", self.closing_balance_display)
        grid_layout.addLayout(row_10_layout)

        # Add the register group layout
        register_group.setLayout(grid_layout)
        scroll_layout.addWidget(register_group)

        # Button Layout
        button_layout = QHBoxLayout()
        button_layout.setSpacing(30)
        button_layout.addStretch()

        # Refresh button (re-load and re-calculate all displayed values)
        self.refresh_register_button = QPushButton("🔄 Refresh", self)
        self.refresh_register_button.setFixedSize(160, 60)
        self.refresh_register_button.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self.refresh_register_button.setToolTip("Refresh and recalculate all register details")
        self.refresh_register_button.clicked.connect(self.refresh_all_details)
        button_layout.addWidget(self.refresh_register_button)

        self.open_register_button = QPushButton("Open Register", self)
        self.open_register_button.setFixedSize(180, 60)
        self.open_register_button.setFont(QFont("Segoe UI", 14, QFont.Bold))
        self.open_register_button.setIcon(QIcon.fromTheme("document-open"))
        self.open_register_button.setToolTip("Click to open the register")
        self.open_register_button.clicked.connect(self.open_register)
        button_layout.addWidget(self.open_register_button)

        self.close_register_button = QPushButton("Close Register", self)
        self.close_register_button.setFixedSize(180, 60)
        self.close_register_button.setFont(QFont("Segoe UI", 14, QFont.Bold))
        self.close_register_button.setIcon(QIcon.fromTheme("document-close"))
        self.close_register_button.setToolTip("Click to close the register")
        self.close_register_button.clicked.connect(self.close_register)
        self.close_register_button.setVisible(False)
        button_layout.addWidget(self.close_register_button)

        button_layout.addStretch()
        scroll_layout.addLayout(button_layout)

        # Status Bar for messages
        self.status_bar = QStatusBar(self)
        self.status_bar.setFont(QFont("Segoe UI", 10))
        main_layout.addWidget(self.status_bar)

        # Progress Bar for report generation
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setFixedHeight(20)
        self.progress_bar.setVisible(False)
        self.progress_bar.setTextVisible(False)
        main_layout.addWidget(self.progress_bar)
        company_details = self.session.query(CompanyDetails).first()
        self.email_sender = "pos@ursoftsolutions.com"  # Replace with your email
        self.email_password = "Usman677!@#$"  # Replace with your password
        self.email_recipient = company_details.email 
        # Set the main window to adjust based on content
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        # Set the main window to adjust based on content
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def closeEvent(self, event):
        """When the CashBook view is closed, refresh once then close."""
        try:
            self.refresh_all_details(show_message=False)
        except Exception:
            pass
        try:
            event.accept()
        except Exception:
            return super().closeEvent(event)

    def refresh_all_details(self, show_message: bool = True):
        """
        Refresh the current register session and recalculate all displayed fields.
        This prevents stale UI and ensures closing/report uses up-to-date totals.
        """
        try:
            # Ensure we see latest data
            try:
                self.session.expire_all()
            except Exception:
                pass

            # Reload open/closed state (also sets current_register_session)
            self.load_register_status()

            # If register is open, re-run all calculations that populate fields
            if self.current_register_session:
                # Sales side
                self.update_cash_sales()
                self.update_credit_sales()
                self.update_bank_transfer_sales()

                # Expenses / salary
                self.update_expenses()
                self.update_salary_paid()
                self.update_bank_transfer_purchase()

                # Customer credit / receipts
                self.update_received_credit_from_customer()
                self.update_hard_cash_received()
                self.update_bank_credit()
                self.update_bank_credit_customer()

                # Purchases side
                self.bank_transfer_purchase()
                self.bank_transfer_purchase_hardss()
                self.bank_transfer_purchase_hardss_credit()
                self.update_bank_paid_for_purchases()
                self.update_totals_purchases()

                # Final balance
                self.update_closing_balance()

            if show_message:
                try:
                    self.status_bar.showMessage("Refreshed register details.", 3000)
                except Exception:
                    pass
        except Exception as e:
            try:
                self.logger.error(f"Failed to refresh register details: {e}")
            except Exception:
                pass
            if show_message:
                QMessageBox.warning(self, "Refresh", "Could not refresh register details. Please try again.")


    def load_register_status(self):
        """Loads the current register status and updates the UI accordingly."""
        try:
            open_register = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            if open_register:
                self.current_register_session = open_register
                self.populate_register_details(open_register)
                self.set_register_open_state()
            else:
                self.set_register_closed_state()
        except Exception as e:
           # self.logger.exception(f"Failed to load register status: {e}")
            QMessageBox.critical(self, "Error", "An error occurred while loading the register status.")

    def populate_register_details(self, register_session):
        """Populates the UI fields with register session details."""
        self.register_id_input.setText(str(register_session.id))
        self.opening_date_input.setText(register_session.opening_time.strftime("%Y-%m-%d %H:%M:%S"))
        self.opening_cash_input.setText(str(register_session.opening_cash))
        

        # Populate fields from the current register session data
        self.returns_display.setText(f"{register_session.return_amount or 0.00:.2f}")
        self.closing_balance_display.setText(f"{register_session.closing_cash or 0.00:.2f}")
        self.salary_paid_input_banked.setText(f"{register_session.manually_add_bnked or 0.00:.2f}")
        self.returns_display_manually.setText(f"{register_session.manually_add_bank or 0.00:.2f}")
        # Populate fields with initial values (if available in the session)
        self.cash_sales_display.setText(f"{register_session.total_cash_sales or 0.00:.2f}")
        self.salary_paid_input_customer.setText(f"{register_session.credit_via_manually or 0.00:.2f}")
        self.returns_display_customer.setText(f"{register_session.credid_from_bank or 0.00:.2f}")
        self.bank_transfer_purchase_hards.setText(f"{register_session.hard_cash_paid_to_vendors or 0.00:.2f}")
        self.bank_transfer_purchase_hards_credit.setText(f"{register_session.credit_purchase or 0.00:.2f}")
        self.bank_transfer_purchase_.setText(f"{register_session.amount_paid_to_vendors or 0.00:.2f}")
        self.bank_transfer_purchase_total.setText(f"{register_session.total_purchases or 0.00:.2f}")
        self.credit_sales_display.setText(f"{register_session.total_credit_sales or 0.00:.2f}")
        self.total_sales_display.setText(f"{register_session.total_sales or 0.00:.2f}")
        self.expense_display.setText(f"{register_session.total_expenses or 0.00:.2f}")
       
        self.bank_transfer_sales_input.setText(f"{register_session.bank_transfer_sales or 0.00:.2f}")
        self.bank_transfer_purchase_input.setText(f"{register_session.bank_transfer_purchase or 0.00:.2f}")
        
        self.salary_paid_input.setText(f"{register_session.salary_paid or 0.00:.2f}")
        self.bank_paid_input.setText(f"{register_session.bank_paid_for_purchases or 0.00:.2f}")
       
        self.credit_received_by_customer.setText(f"{register_session.received_credit_from_customer or 0.00:.2f}")
        self.hard_cash_received_input.setText(f"{register_session.hard_cash_received_from_customer or 0.00:.2f}")
      


    def set_register_open_state(self):
        """Configures the UI for an open register session."""
        self.open_register_button.setEnabled(False)
        self.close_register_button.setVisible(True)
        self.opening_cash_input.setReadOnly(True)
        self.status_bar.showMessage("Register is currently OPEN.", 5000)

    def set_register_closed_state(self):
        """Configures the UI for a closed register session."""
        self.open_register_button.setEnabled(True)
        self.close_register_button.setVisible(False)
        
        # Clear all fields
        self.register_id_input.clear()
        self.opening_date_input.clear()
        self.expense_display.clear()
        self.opening_cash_input.setReadOnly(False)
        self.opening_cash_input.clear()
        self.cash_sales_display.clear()
        self.returns_display_manually.clear()
        self.salary_paid_input_banked.clear()
        self.bank_transfer_purchase_.clear()
        self.returns_display_customer.clear()
        self.bank_transfer_purchase_total.clear()
        self.bank_transfer_purchase_hards_credit.clear()
        self.bank_transfer_purchase_hards.clear()
        self.credit_sales_display.clear()
        self.total_sales_display.clear()
        self.returns_display.clear()
        self.closing_balance_display.clear()

        # Clear newly added fields
       
        self.bank_transfer_purchase_input.clear()
      
        self.salary_paid_input.clear()
        self.salary_paid_input_customer.clear()
    
        self.bank_paid_input.clear()
        self.bank_transfer_sales_input.clear()
     
        self.credit_received_by_customer.clear()
        self.hard_cash_received_input.clear()

        self.status_bar.showMessage("Register is currently CLOSED.", 5000)

    def get_hard_cash_received_customer(self) -> float:
        """Returns the hard cash received from customers of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.hard_cash_received_from_customer or 0.0)
        return 0.0

    def get_hard_cash_paid_vendors(self) -> float:
        """Returns the hard cash paid to vendors of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.hard_cash_paid_to_vendors or 0.0)
        return 0.0

    # Update functions for these fields
    def update_hard_cash_received(self):
        """Updates the Hard Cash Received from Customer field."""
        
        try:
            # Refresh the session to see latest changes from other sessions
            self.session.expire_all()
            
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            transactions_c = self.session.query(CreditTransaction) \
                               .filter(CreditTransaction.register_id == current_register_id) \
                               .filter(CreditTransaction.via == 'hard') \
                               .all()
    
    # Calculate the total credit for the sales
            total_credit_via_c = sum(tx.amount for tx in transactions_c)
            total_credit_via_c= -(total_credit_via_c)
            self.current_register_session.hard_cash_received_from_customer =total_credit_via_c
            self.session.commit()
            self.hard_cash_received_input.setText(f"{total_credit_via_c:.2f}")
            self.update_closing_balance()
        except Exception as e:
            # Handle exceptions if needed
            pass
    def update_bank_credit(self):
        try:
            # Refresh the session to see latest changes from other sessions
            self.session.expire_all()
            
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            transactions_c = self.session.query(CreditTransaction) \
                               .filter(CreditTransaction.register_id == current_register_id) \
                               .filter(CreditTransaction.via == 'bankss') \
                               .all()
    
    # Calculate the total credit for the sales
            total_credit_via_c = sum(tx.amount for tx in transactions_c)
            total_credit_via_c= -(total_credit_via_c)
            self.current_register_session.credid_from_bank =total_credit_via_c
            self.session.commit()
            self.returns_display_customer.setText(f"{total_credit_via_c:.2f}")
        except Exception as e:
            # Handle exceptions if needed
            pass
    def update_bank_credit_customer(self):
        try:
            # Refresh the session to see latest changes from other sessions
            self.session.expire_all()
            
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            transactions_c = self.session.query(CreditTransaction) \
                               .filter(CreditTransaction.register_id == current_register_id) \
                               .filter(CreditTransaction.via == 'customer') \
                               .all()
    
    # Calculate the total credit for the sales
            total_credit_via_c = sum(tx.amount for tx in transactions_c)
            total_credit_via_c= (total_credit_via_c)
            self.current_register_session.credit_via_manually =total_credit_via_c
            self.session.commit()
            self.salary_paid_input_customer.setText(f"{total_credit_via_c:.2f}")
            self.update_closing_balance()
        except Exception as e:
            # Handle exceptions if needed
            pass
    def bank_transfer_purchase(self):
        """Updates the Hard Cash Paid to Vendors field."""
        try:
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            transactions_c = self.session.query(BankTransaction) \
                               .filter(BankTransaction.register_id == current_register_id) \
                               .filter(BankTransaction.via == 'purchase') \
                               .all()
    
    # Calculate the total credit for the sales
            total_credit_via_c = sum(tx.amount for tx in transactions_c)
            total_credit_via_c= -(total_credit_via_c)
            self.current_register_session.amount_paid_to_vendors =total_credit_via_c
            self.session.commit()
            self.bank_transfer_purchase_.setText(f"{total_credit_via_c:.2f}")
            self.update_totals_purchases()
        except Exception as e:
            # Handle exceptions if needed
            pass
    def update_totals_purchases(self):
        try:
           sum_cd=self.current_register_session.hard_cash_paid_to_vendors + self.current_register_session.credit_purchase+ self.current_register_session.amount_paid_to_vendors
           self.current_register_session.total_purchases=sum_cd
           self.session.commit()
           self.bank_transfer_purchase_total.setText(f"{sum_cd:.2f}")
           self.update_closing_balance()

        except Exception as e:
            # Handle exceptions if needed
            pass 
    def bank_transfer_purchase_hardss(self):
        """Updates the Hard Cash Paid to Vendors field."""
        try:
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            transactions_c = self.session.query(PurchaseOrder) \
                               .filter(PurchaseOrder.register_id == current_register_id) \
                               .filter(PurchaseOrder.via == 'cash') \
                               .all()
    
    # Calculate the total credit for the sales
            total_credit_via_c = sum(tx.cash_paid for tx in transactions_c)
            total_credit_via_c= (total_credit_via_c)
            self.current_register_session.hard_cash_paid_to_vendors =total_credit_via_c
            self.session.commit()
            self.bank_transfer_purchase_hards.setText(f"{total_credit_via_c:.2f}")
            self.update_totals_purchases()
        except Exception as e:
            # Handle exceptions if needed
            pass
    def bank_transfer_purchase_hardss_credit(self):
        """Updates the Hard Cash Paid to Vendors field."""
        try:
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            transactions_c = self.session.query(PurchaseOrder) \
                               .filter(PurchaseOrder.register_id == current_register_id) \
                               .filter(PurchaseOrder.via == 'cash') \
                               .all()
    
    # Calculate the total credit for the sales
            total_credit_via_c = sum(tx.cash_paid for tx in transactions_c)
            total_credit_via_c_c = sum(tx.total_cost for tx in transactions_c)
            total_credit_via_c=total_credit_via_c_c - (total_credit_via_c)
            self.current_register_session.credit_purchase =total_credit_via_c
            self.session.commit()
            self.bank_transfer_purchase_hards_credit.setText(f"{total_credit_via_c:.2f}")
            self.update_totals_purchases()
        except Exception as e:
            # Handle exceptions if needed
            pass
        
    # Getter Methods
    def get_closing_balance(self) -> float:
        """Returns the closing balance of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.closing_cash or 0.0)
        return 0.0

    def get_cash_sales(self) -> float:
        """Returns the total cash sales of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.total_cash_sales or 0.0)
        return 0.0
    def get_expense(self):
        if self.current_register_session:
            return float(self.current_register_session.total_expenses or 0.0)
        return 0.0
    def get_credit_sales(self) -> float:
        """Returns the total credit sales of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.total_credit_sales or 0.0)
        return 0.0

    def get_total_sales(self) -> float:
        """Returns the total sales of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.total_sales or 0.0)
        return 0.0

    def get_return_amount(self) -> float:
        """Returns the return amount of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.return_amount or 0.0)
        return 0.0
    # Getter Methods for newly added fields

    def get_cash_purchase(self) -> float:
        """Returns the total cash purchase of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.cash_purchase or 0.0)
        return 0.0

    def get_credit_purchase(self) -> float:
        """Returns the total credit purchase of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.credit_purchase or 0.0)
        return 0.0

    def get_bank_transfer_purchase(self) -> float:
        """Returns the total bank transfer purchase of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.bank_transfer_purchase or 0.0)
        return 0.0
    def get_bank_transfer_sales(self) -> float:
        """Returns the bank transfer sales of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.bank_transfer_sales or 0.0)
        return 0.0

    def get_total_purchases(self) -> float:
        """Returns the total purchases of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.total_purchases or 0.0)
        return 0.0

    def get_return_purchases(self) -> float:
        """Returns the total return purchases of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.return_purchases or 0.0)
        return 0.0

    def get_salary_paid(self) -> float:
        """Returns the total salary paid of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.salary_paid or 0.0)
        return 0.0

    def get_bank_paid_for_purchases(self) -> float:
        """Returns the bank paid for purchases of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.bank_paid_for_purchases or 0.0)
        return 0.0

    
    def get_received_credit_from_customer(self) -> float:
        """Returns the received credit from customer of the current register session."""
        if self.current_register_session:
            return float(self.current_register_session.received_credit_from_customer or 0.0)
        return 0.0

    # Separate Update Functions
    def update_cash_sales(self):
        """Updates the Cash Sales field."""
        try:
            # Refresh the session to see latest changes from other sessions
            self.session.expire_all()
            
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            sales = self.session.query(Sale).filter_by(register_id=current_register_id).all()
            total_sales=sum(sale.received_amount for sale in sales)

            self.current_register_session.total_cash_sales = total_sales
            self.session.commit()
            self.cash_sales_display.setText(f"{ total_sales:.2f}")
               
            self.update_closing_balance()
            self.update_total_sales()
        except Exception as e:
           # self.logger.exception(f"Failed to update cash sales: {e}")
            None
    def update_expenses(self):
        # Refresh the session to see latest changes from other sessions
        self.session.expire_all()
        
        open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()

        current_register_id = open_registers.id  # Adjust as per your actual variable

        # Query to fetch all expenses for the current register_id
        expenses = self.session.query(Expense).filter_by(register_id=current_register_id).all()

        # Display the expenses (for example, you might want to sum them up or display them)
        total_expenses = sum(expense.amount for expense in expenses)
        self.current_register_session.total_expenses=total_expenses
        # Update the display or whatever logic is needed
        self.session.commit()
        self.expense_display.setText(f" {total_expenses:.2f}")
        
        # Call other methods if needed
        self.update_closing_balance()
    # Update the expense display
        


    def update_bank_transfer_sales(self):
        """Updates the Bank Transfer Sales field."""
        try:
            # Refresh the session to see latest changes from other sessions
            self.session.expire_all()
            
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id = open_registers.id
    
    # Query to fetch all bank transactions related to the current register and via 'sale'
            bank_transactions = self.session.query(BankTransaction) \
                                    .filter(BankTransaction.register_id == current_register_id) \
                                    .filter(BankTransaction.via == 'sale') \
                                    .all()
    
    # Calculate the total amount for the bank transactions
            total_bank_transaction_amount = sum(tx.amount for tx in bank_transactions)
            self.current_register_session.bank_transfer_sales = total_bank_transaction_amount
            self.session.commit()
            self.bank_transfer_sales_input.setText(f"{total_bank_transaction_amount:.2f}")
        except Exception as e:
            # self.logger.exception(f"Failed to update bank transfer sales: {e}")
            None
    
    def update_credit_sales(self):
        """Updates the Credit Sales field."""
        try:
            # Refresh the session to see latest changes from other sessions
            self.session.expire_all()
            
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            transactions = self.session.query(CreditTransaction) \
                               .filter(CreditTransaction.register_id == current_register_id) \
                               .filter(CreditTransaction.via == 'sale') \
                               .all()
    
    # Calculate the total credit for the sales
            total_credit = sum(tx.amount for tx in transactions)
           
            self.current_register_session.total_credit_sales = total_credit
            self.session.commit()
            self.credit_sales_display.setText(f"{total_credit:.2f}")
            self.update_total_sales()
        except Exception as e:
           # self.logger.exception(f"Failed to update credit sales: {e}")
            None
    
    def update_total_sales(self):
        """Updates the Total Sales field using the values currently displayed in the UI fields."""
        try:
            cash_sales = self.current_register_session.total_cash_sales
            credit_sales = self.current_register_session.total_credit_sales
            total_sales = cash_sales + credit_sales
            self.current_register_session.total_sales = total_sales
            self.session.commit()
            self.total_sales_display.setText(f"{total_sales:.2f}")
            
        except Exception as e:
           # self.logger.exception(f"Failed to update total sales: {e}")
            None
    def update_return_amount(self, value: float = None):
        """Updates the total return amount in the current register session."""
        try:
            if value is not None:
                self.current_register_session.return_amount = value
                self.session.commit()
                self.returns_display.setText(f"{value:.2f}")
                self.update_closing_balance()

        except Exception as e:
           # self.logger.exception(f"Failed to update return amount: {e}")
            QMessageBox.warning(self, "Update Error", f"An error occurred while updating return amount: {e}")

    def update_closing_balance(self):
        """Updates the Closing Balance field."""
        try:
            if not self.current_register_session:
                return
            
            open_register = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            if not open_register:
                QMessageBox.warning(self, "No Open Register", "There is no open register session to close.")
                return
            cash_sales = self.get_cash_sales()
            returns_total = self.get_return_amount()
            expenses = self.get_expense()
            bank_transfer_sales=self.current_register_session.bank_transfer_sales
            salary_paids=self.current_register_session.salary_paid
            cas_received=self.current_register_session.hard_cash_received_from_customer
            salary_paids=salary_paids - self.current_register_session.bank_transfer_purchase
           
            purchase_by_cash=self.current_register_session.hard_cash_paid_to_vendors
            credit_manually=self.current_register_session.credit_via_manually
            total_last=purchase_by_cash 
            closing_balance = open_register.opening_cash + cas_received + cash_sales - returns_total - expenses -bank_transfer_sales - salary_paids - total_last - credit_manually
            self.current_register_session.closing_cash = closing_balance
            self.session.commit()
            self.closing_balance_display.setText(f"{closing_balance:.2f}")

        except Exception as e:
           # self.logger.exception(f"Failed to update closing balance: {e}")
            QMessageBox.critical(self, "Error", "An error occurred while updating closing balance.")
   

   

    def update_bank_transfer_purchase(self):
        """Updates the Bank Transfer Purchase field."""
        try:
            # Refresh the session to see latest changes from other sessions
            self.session.expire_all()
            
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            bank_transactions_salary = self.session.query(BankTransaction) \
                                    .filter(BankTransaction.register_id == current_register_id) \
                                    .filter(BankTransaction.via == 'salary') \
                                    .all()
            total_bank_transaction_amount_salary = sum(tx.amount for tx in bank_transactions_salary)
            total_bank_transaction_amount_salary= -(total_bank_transaction_amount_salary)
            self.current_register_session.bank_transfer_purchase =total_bank_transaction_amount_salary
            self.session.commit()
            self.bank_transfer_purchase_input.setText(f"{total_bank_transaction_amount_salary:.2f}")
            self.update_closing_balance()
        except Exception as e:
            # self.logger.exception(f"Failed to update bank transfer purchase: {e}")
            None
    def update_bank_manually(self):
        """Updates the Bank Transfer Purchase field."""
        try:
            # Refresh the session to see latest changes from other sessions
            self.session.expire_all()
            
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            bank_transactions_salary = self.session.query(BankTransaction) \
                                    .filter(BankTransaction.register_id == current_register_id) \
                                    .filter(BankTransaction.via == 'add') \
                                    .all()
            total_bank_transaction_amount_salary = sum(tx.amount for tx in bank_transactions_salary)
            total_bank_transaction_amount_salary= (total_bank_transaction_amount_salary)
            self.current_register_session.manually_add_bnked =total_bank_transaction_amount_salary
            self.session.commit()
            self.salary_paid_input_banked.setText(f"{total_bank_transaction_amount_salary:.2f}")
            
        except Exception as e:
            # self.logger.exception(f"Failed to update bank transfer purchase: {e}")
            None
    def update_bank_manually_pau(self):
        """Updates the Bank Transfer Purchase field."""
        try:
            # Refresh the session to see latest changes from other sessions
            self.session.expire_all()
            
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            bank_transactions_salary = self.session.query(BankTransaction) \
                                    .filter(BankTransaction.register_id == current_register_id) \
                                    .filter(BankTransaction.via == 'receive') \
                                    .all()
            total_bank_transaction_amount_salary = sum(tx.amount for tx in bank_transactions_salary)
            total_bank_transaction_amount_salary= -(total_bank_transaction_amount_salary)
            self.current_register_session.manually_add_bank =total_bank_transaction_amount_salary
            self.session.commit()
            self.returns_display_manually.setText(f"{total_bank_transaction_amount_salary:.2f}")
           
        except Exception as e:
            # self.logger.exception(f"Failed to update bank transfer purchase: {e}")
            None
    
     

    def update_salary_paid(self):
        """Updates the Salary Paid field."""
        try:
            # Refresh the session to see latest changes from other sessions
            self.session.expire_all()
            
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            transactions_salary = self.session.query(SalaryPayment) \
                               .filter(SalaryPayment.register_id == current_register_id) \
                               .all()
            total_credit_salary = sum(tx.amount for tx in transactions_salary)
            self.current_register_session.salary_paid = total_credit_salary
            self.session.commit()
            self.salary_paid_input.setText(f"{total_credit_salary:.2f}")
            self.update_closing_balance()
        except Exception as e:
            # self.logger.exception(f"Failed to update salary paid: {e}")
            None

    def update_bank_paid_for_purchases(self):
        """Updates the Bank Paid for Purchases field."""
        try:
            # Refresh the session to see latest changes from other sessions
            self.session.expire_all()
            
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id = open_registers.id
            bank_transactions_bank = self.session.query(BankTransaction) \
                                    .filter(BankTransaction.register_id == current_register_id) \
                                    .all()
    
    # Calculate the total amount for the bank transactions
            total_bank_transaction_amount = sum(tx.amount for tx in bank_transactions_bank)
            self.current_register_session.bank_paid_for_purchases =total_bank_transaction_amount
            self.session.commit()
            self.bank_paid_input.setText(f"{total_bank_transaction_amount:.2f}")
        except Exception as e:
            # self.logger.exception(f"Failed to update bank paid for purchases: {e}")
            None

    
    def update_received_credit_from_customer(self):
        """Updates the Received Credit From Customer field."""
        try:
            # Refresh the session to see latest changes from other sessions
            self.session.expire_all()
            
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id = open_registers.id
            bank_transactions_bank = self.session.query(BankTransaction) \
                                    .filter(BankTransaction.register_id == current_register_id) \
                                    .filter(BankTransaction.via == 'customer') \
                                    .all()
    
    # Calculate the total amount for the bank transactions
            total_bank_transaction_amount = sum(tx.amount for tx in bank_transactions_bank)
           
            self.current_register_session.received_credit_from_customer =total_bank_transaction_amount

            self.session.commit()
            self.credit_received_by_customer.setText(f"{total_bank_transaction_amount:.2f}")
            self.update_closing_balance()
        except Exception as e:
            # self.logger.exception(f"Failed to update received credit from customer: {e}")
            None

    def open_register(self):
        """Handles opening the register and populating initial fields."""
        try:
            # Check if a register session is already open
            if self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first():
                QMessageBox.warning(self, "Register Already Open", "There is already an open register session.")
                return

            # Prompt for opening cash
            opening_cash, ok = self.get_opening_cash()
            if not ok:
                return  # User cancelled

            # Create a new register session
            new_register_session = RegisterSession(
                status=RegisterSessionStatus.open,
                opening_time=datetime.now(),
                opening_cash=opening_cash,
                return_amount=0.0,
                closing_cash =opening_cash, # Initialize return amount
                user_id=self.user.id
            )
            self.session.add(new_register_session)
            self.session.commit()

            self.current_register_session = new_register_session
            # Update UI
            self.populate_register_details(new_register_session)
            self.set_register_open_state()

            # Animation for button feedback
            self.animate_button(self.open_register_button)

           # self.logger.info(f"Register session opened: {new_register_session.id}")
            self.status_bar.showMessage("Register has been successfully opened.", 5000)
            QMessageBox.information(self, "Register Opened", "The register has been successfully opened.")
        except Exception as e:
            self.session.rollback()
           # self.logger.exception(f"Failed to open register session: {e}")
            QMessageBox.critical(self, "Error", "An error occurred while opening the register session.")

    def get_opening_cash(self):
        """Prompts the user to enter the opening cash."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Enter Opening Cash")
        dialog.setWindowIcon(QIcon.fromTheme("cash"))
        layout = QVBoxLayout()
        layout.setSpacing(20)
        layout.setContentsMargins(20, 20, 20, 20)

        label = QLabel("Enter Opening Cash In Hand:")
        label.setFont(QFont("Segoe UI", 12))
        cash_input = QDoubleSpinBox()
        cash_input.setRange(-1000000000.00, 1000000000.00)
        last_closed_register = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.closed).order_by(RegisterSession.closing_time.desc()).first()
        if last_closed_register:
            closing_balance = last_closed_register.closing_cash
           
        else:
             closing_balance=0.0
        cash_input.setDecimals(2)
        cash_input.setValue(closing_balance)
        cash_input.setFont(QFont("Segoe UI", 12))
        cash_input.setFixedWidth(250)

        button_layout = QHBoxLayout()
        button_layout.setSpacing(15)

        ok_button = QPushButton("OK")
        ok_button.setFixedSize(100, 40)
        ok_button.setFont(QFont("Segoe UI", 11))
        ok_button.setIcon(QIcon.fromTheme("dialog-ok-apply"))
        ok_button.setToolTip("Confirm Opening Cash")
        cancel_button = QPushButton("Cancel")
        cancel_button.setFixedSize(100, 40)
        cancel_button.setFont(QFont("Segoe UI", 11))
        cancel_button.setIcon(QIcon.fromTheme("dialog-cancel"))
        cancel_button.setToolTip("Cancel and Close")
        button_layout.addStretch()
        button_layout.addWidget(ok_button)
        button_layout.addWidget(cancel_button)
        button_layout.addStretch()

        layout.addWidget(label, alignment=Qt.AlignCenter)
        layout.addWidget(cash_input, alignment=Qt.AlignCenter)
        layout.addLayout(button_layout)
        dialog.setLayout(layout)
        dialog.setFixedSize(500, 300)

        ok_button.clicked.connect(dialog.accept)
        cancel_button.clicked.connect(dialog.reject)

        result = dialog.exec_()
        if result == QDialog.Accepted:
            return cash_input.value(), True
        else:
            return 0.00, False
    def send_email_with_pdf(self, subject, body, pdf_path):
        """Sends an email with a PDF attachment using SSL encryption."""
        try:
            # Set up the SMTP server and port for SSL
            smtp_server = "smtp.hostinger.com"
            smtp_port = 465  # SSL port

            # Create the email
            message = MIMEMultipart()
            message['From'] = self.email_sender
            message['To'] = self.email_recipient
            message['Subject'] = subject

            # Email body
            message.attach(MIMEText(body, 'plain'))

            # Attach PDF
            with open(pdf_path, "rb") as attachment:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(attachment.read())
                encoders.encode_base64(part)
                part.add_header('Content-Disposition', f'attachment; filename={os.path.basename(pdf_path)}')
                message.attach(part)

            # Connect to SMTP server using SSL
            with smtplib.SMTP_SSL(smtp_server, smtp_port) as server:
                server.login(self.email_sender, self.email_password)
                server.send_message(message)

            return True  # Email sent successfully
        except Exception as e:
            self.logger.error(f"Failed to send email: {e}")
            return False
    
    
    def close_register(self):
        """Handles closing the register, saving information, and generating a report."""
        try:
            # Always refresh before closing so figures + report are up-to-date
            try:
                self.refresh_all_details(show_message=False)
            except Exception:
                pass

            # Get the open register session
            open_register = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            if not open_register:
                QMessageBox.warning(self, "No Open Register", "There is no open register session to close.")
                return

            # Prompt for expenses
            
         
            
            
            
            
            

           
            cash_sales = self.get_cash_sales()
            returns_total = self.get_return_amount()
            expenses = self.get_expense()
            bank_transfer_sales=self.current_register_session.bank_transfer_sales
            salary_paids=self.current_register_session.salary_paid
            cas_received=self.current_register_session.hard_cash_received_from_customer
            salary_paids=salary_paids - self.current_register_session.bank_transfer_purchase
            credit_manually=self.current_register_session.credit_via_manually
            purchase_by_cash=self.current_register_session.hard_cash_paid_to_vendors
            total_last=purchase_by_cash
            closing_balance = open_register.opening_cash + cas_received + cash_sales - returns_total - expenses -bank_transfer_sales - salary_paids -total_last - credit_manually
            # Calculate closing balance
            credit_sales = self.get_credit_sales()
           
            total_sales = cash_sales + credit_sales

            # Update register session
            open_register.status = RegisterSessionStatus.closed
            open_register.closing_time = datetime.now()
            open_register.closing_cash = closing_balance
            open_register.total_cash_sales = cash_sales
            open_register.total_credit_sales = credit_sales
            open_register.total_sales = total_sales
            open_register.total_expenses = expenses
            open_register.return_amount = returns_total
            open_register.net_balance = closing_balance
            self.session.commit()

            # Animate progress bar
            self.show_progress_bar()

            # Generate PDF report
            report_path = self.generate_pdf_report(open_register)

            # Open the PDF report automatically
            if report_path:
                self.open_pdf_report(report_path)
            if not report_path:
                QMessageBox.critical(self, "Error", "Failed to generate the PDF report.")
                return

            # Send the PDF report via email
            subject = "Daily Register Report"
            body = "Please find attached the daily register report."
            if self.send_email_with_pdf(subject, body, report_path):
                QMessageBox.information(self, "Email Sent", "The register report has been emailed successfully.")
            else:
                QMessageBox.warning(self, "Email Failed", "The report was generated but the email failed to send.")
            # Update UI
            self.closing_balance_display.setText(f"{closing_balance:.2f}")
            self.set_register_closed_state()
            self.current_register_session = None

            # Animation for button feedback
            self.animate_button(self.close_register_button)

           # self.logger.info(f"Register session closed: {open_register.id}")
            self.status_bar.showMessage("Register closed and report generated successfully.", 5000)
            QMessageBox.information(self, "Register Closed", "The register has been successfully closed and the report has been generated.")
        except Exception as e:
            self.session.rollback()
           # self.logger.exception(f"Failed to close register session: {e}")
            QMessageBox.critical(self, "Error", "An error occurred while closing the register session.")
    
    def generate_pdf_report(self, register_session):
        """Generates a detailed PDF report for the closed register session."""
        try:
            # Define the directory to save reports
            save_directory = os.path.join(os.path.expanduser("~"), "Documents", "Reports")
            if not os.path.exists(save_directory):
                os.makedirs(save_directory)

            # Generate file path
            file_path = os.path.join(save_directory, f"Register_Report_{register_session.id}.pdf")

            # Create the PDF document
            doc = SimpleDocTemplate(
                file_path,
                pagesize=landscape(A4),
                rightMargin=20,
                leftMargin=20,
                topMargin=20,
                bottomMargin=30
            )

            # Styles
            styles = getSampleStyleSheet()
            styles.add(ParagraphStyle(name='CenterTitle', alignment=1, fontSize=22, textColor=colors.HexColor("#000080")))
            styles.add(ParagraphStyle(name='CenterSubtitle', alignment=1, fontSize=12, italic=True))
            styles.add(ParagraphStyle(name='Heading', fontSize=14, leading=16, spaceAfter=10, textColor=colors.HexColor("#000080")))
            styles.add(ParagraphStyle(name='NormalBold', parent=styles['Normal'], fontName='Helvetica-Bold'))
            styles.add(ParagraphStyle(name='TableHeader', fontName='Helvetica-Bold', fontSize=10, alignment=1, textColor=colors.white))
            styles.add(ParagraphStyle(name='TableCell', fontSize=10, alignment=1))

            # Story is the list of flowables
            story = []

            # Header Section
            company_details = self.session.query(CompanyDetails).first()
            if company_details and company_details.logo_path and os.path.exists(company_details.logo_path):
                logo = Image(company_details.logo_path, width=1*inch, height=1*inch)
                logo.hAlign = 'LEFT'
                story.append(logo)

            story.append(Paragraph(company_details.name if company_details else "Your Company", styles['CenterTitle']))
            story.append(Spacer(1, 20))
            story.append(Paragraph(company_details.address if company_details else "Company Address", styles['CenterSubtitle']))
            story.append(Spacer(1, 10))
            story.append(Paragraph(f"Contact: {company_details.phone if company_details else 'N/A'} | Email: {company_details.email if company_details else 'N/A'}", styles['CenterSubtitle']))
            story.append(Spacer(1, 10))

            # Decorative Line
            line = Table([['']], colWidths=[500])
            line.setStyle(TableStyle([
                ('LINEBELOW', (0,0), (-1,-1), 1, colors.HexColor("#000080"))
            ]))
            story.append(line)
            story.append(Spacer(1, 20))

            # Register Details Section
            story.append(Paragraph("Register Summary:", styles['Heading']))

            def money(v):
                try:
                    return f"RS {float(v or 0.0):.2f}"
                except Exception:
                    return "RS 0.00"

            # Core details
            core_details = [
                ["Register ID:", f"{register_session.id}"],
                ["Opened By:", f"{self.user.username}"],
                ["Opening Time:", register_session.opening_time.strftime('%Y-%m-%d %H:%M:%S')],
                ["Closing Time:", register_session.closing_time.strftime('%Y-%m-%d %H:%M:%S')],
                ["Opening Cash:", money(getattr(register_session, "opening_cash", 0.0))],
                ["Closing Cash In Hand:", money(getattr(register_session, "closing_cash", 0.0))],
            ]
            core_table = Table(core_details, colWidths=[200, 300])
            core_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#d3d3d3")),
                ('TEXTCOLOR', (0,0), (-1,0), colors.black),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('FONTSIZE', (0,0), (-1,-1), 10),
                ('BOTTOMPADDING', (0,0), (-1,0), 6),
                ('BACKGROUND', (0,1), (-1,-1), colors.whitesmoke),
                ('GRID', (0,0), (-1,-1), 0.5, colors.black)
            ]))
            story.append(core_table)
            story.append(Spacer(1, 18))

            # Sales-related summary
            story.append(Paragraph("Sales Summary:", styles['Heading']))

            # Compute cost + profit from sales records (traditional + fast food)
            try:
                sales_net_total = float(
                    (self.session.query(func.coalesce(func.sum(Sale.total_amount), 0.0))
                     .filter(Sale.register_id == register_session.id)
                     .filter(Sale.is_return == False)  # noqa: E712
                     .scalar()) or 0.0
                )
            except Exception:
                sales_net_total = 0.0

            try:
                traditional_sales_cost = float(
                    (self.session.query(func.coalesce(func.sum(SaleItem.total_price * SaleItem.quantity), 0.0))
                     .join(Sale, Sale.id == SaleItem.sale_id)
                     .filter(Sale.register_id == register_session.id)
                     .filter(Sale.is_return == False)  # noqa: E712
                     .filter(SaleItem.is_return == False)  # noqa: E712
                     .scalar()) or 0.0
                )
            except Exception:
                traditional_sales_cost = 0.0

            try:
                fast_food_sales_cost = float(
                    (self.session.query(func.coalesce(func.sum(Sale.cost_amount), 0.0))
                     .filter(Sale.register_id == register_session.id)
                     .filter(Sale.is_return == False)  # noqa: E712
                     .filter(Sale.cost_amount > 0.0)
                     .scalar()) or 0.0
                )
            except Exception:
                fast_food_sales_cost = 0.0

            sales_total_cost = float(traditional_sales_cost + fast_food_sales_cost)
            sales_total_profit = float(sales_net_total - sales_total_cost)

            # Total discount: per sale use sale.discount (fast food) or max(sum(item discounts), sale.discount) (traditional)
            try:
                reg_sales = self.session.query(Sale).filter(
                    Sale.register_id == register_session.id,
                    Sale.is_return == False  # noqa: E712
                ).all()
                total_discount_all = 0.0
                for s in reg_sales:
                    item_d = float(sum((float(si.discount or 0.0) for si in (s.sale_items or []))))
                    sale_d = float(getattr(s, "discount", 0.0) or 0.0)
                    total_discount_all += (sale_d if not s.sale_items else max(item_d, sale_d))
            except Exception:
                total_discount_all = 0.0

            sales_details = [
                ["Cash Sales:", money(getattr(register_session, "total_cash_sales", 0.0))],
                ["Credit Sales:", money(getattr(register_session, "total_credit_sales", 0.0))],
                ["Bank Transfer Sales:", money(abs(float(getattr(register_session, "bank_transfer_sales", 0.0) or 0.0)))],
                ["Total Sales (Register):", money(getattr(register_session, "total_sales", 0.0))],
                ["Net Sales (Sales records):", money(sales_net_total)],
                ["Total Discount:", money(total_discount_all)],
                ["Total Sales Cost:", money(sales_total_cost)],
                ["Total Profit:", money(sales_total_profit)],
                ["Returns (Sales):", money(abs(float(getattr(register_session, "return_amount", 0.0) or 0.0)))],
                ["Credit received from customers (Bank):", money(abs(float(getattr(register_session, "received_credit_from_customer", 0.0) or 0.0)))],
                ["Hard cash received from customers:", money(abs(float(getattr(register_session, "hard_cash_received_from_customer", 0.0) or 0.0)))],
            ]
            sales_table = Table(sales_details, colWidths=[260, 240])
            sales_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#d3d3d3")),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('BACKGROUND', (0,1), (-1,-1), colors.whitesmoke),
                ('GRID', (0,0), (-1,-1), 0.5, colors.black),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('FONTSIZE', (0,0), (-1,-1), 10),
            ]))
            story.append(sales_table)
            story.append(Spacer(1, 18))

            # Purchase-related summary
            story.append(Paragraph("Purchase Summary:", styles['Heading']))
            purchase_details = [
                ["Purchases (Bank paid to vendors):", money(abs(float(getattr(register_session, "amount_paid_to_vendors", 0.0) or 0.0)))],
                ["Purchases (Cash):", money(abs(float(getattr(register_session, "hard_cash_paid_to_vendors", 0.0) or 0.0)))],
                ["Purchases (Credit):", money(abs(float(getattr(register_session, "credit_purchase", 0.0) or 0.0)))],
                ["Total Purchases:", money(abs(float(getattr(register_session, "total_purchases", 0.0) or 0.0)))],
            ]
            purchase_table = Table(purchase_details, colWidths=[260, 240])
            purchase_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#d3d3d3")),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('BACKGROUND', (0,1), (-1,-1), colors.whitesmoke),
                ('GRID', (0,0), (-1,-1), 0.5, colors.black),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('FONTSIZE', (0,0), (-1,-1), 10),
            ]))
            story.append(purchase_table)
            story.append(Spacer(1, 18))

            # Expenses / other
            story.append(Paragraph("Expenses & Other:", styles['Heading']))
            other_details = [
                ["Total Expenses:", money(abs(float(getattr(register_session, "total_expenses", 0.0) or 0.0)))],
                ["Salary Paid (Total):", money(abs(float(getattr(register_session, "salary_paid", 0.0) or 0.0)))],
                ["Salary Paid via Bank:", money(abs(float(getattr(register_session, "bank_transfer_purchase", 0.0) or 0.0)))],
                ["Manual customer credit:", money(abs(float(getattr(register_session, "credit_via_manually", 0.0) or 0.0)))],
                ["Manual bank add:", money(abs(float(getattr(register_session, "manually_add_bnked", 0.0) or 0.0)))],
                ["Manual bank paid:", money(abs(float(getattr(register_session, "manually_add_bank", 0.0) or 0.0)))],
                ["Received credit from bank through sale:", money(abs(float(getattr(register_session, "credid_from_bank", 0.0) or 0.0)))],
            ]
            other_table = Table(other_details, colWidths=[260, 240])
            other_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#d3d3d3")),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('BACKGROUND', (0,1), (-1,-1), colors.whitesmoke),
                ('GRID', (0,0), (-1,-1), 0.5, colors.black),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('FONTSIZE', (0,0), (-1,-1), 10),
            ]))
            story.append(other_table)
            story.append(Spacer(1, 30))

            # Financial Transactions Section
            story.append(Paragraph("Financial Transactions:", styles['Heading']))

            # Credit Received from Customers
            credit_transactions = self.session.query(CreditTransaction).filter_by(register_id=register_session.id).all()
            if credit_transactions:
                story.append(Paragraph("Credit Received from Customers:", styles['Heading']))

                credit_data = [["Transaction ID", "Customer", "Amount", "Date", "Description"]]
                for tx in credit_transactions:
                    credit_data.append([
                        tx.id,
                        tx.customer.name if tx.customer else "Walk-in Customer",
                        f"RS {tx.amount:.2f}",
                        tx.transaction_date.strftime('%Y-%m-%d %H:%M:%S'),
                        tx.description if tx.description else "-"
                    ])

                credit_table = Table(credit_data, colWidths=[80, 150, 80, 120, 150])
                credit_table.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#4682B4")),
                    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                    ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0,0), (-1,-1), 9),
                    ('BOTTOMPADDING', (0,0), (-1,0), 4),
                    ('BACKGROUND', (0,1), (-1,-1), colors.lightblue),
                    ('GRID', (0,0), (-1,-1), 0.3, colors.black),
                ]))
                story.append(credit_table)
                story.append(Spacer(1, 20))
            else:
                story.append(Paragraph("No Credit Transactions Recorded.", styles['Normal']))
                story.append(Spacer(1, 20))

            # Detailed Product Sales Section
            story.append(Paragraph("Detailed Product Sales:", styles['Heading']))

            product_sales = (
                self.session.query(SaleItem)
                .join(Sale, Sale.id == SaleItem.sale_id)
                .filter(Sale.register_id == register_session.id)
                .filter(Sale.is_return == False)  # noqa: E712
                .filter(SaleItem.is_return == False)  # noqa: E712
                .all()
            )

            if product_sales:
                product_sales_data = [["Product Name", "Qty (Packs)", "Qty (Singles)", "Unit Price", "Discount", "Net Sales", "Total Cost", "Profit"]]
                total_product_sales = total_product_discount = total_product_cost = total_product_profit = 0.0

                for item in product_sales:
                    quantity_packs = item.quantity if item.unit_type == UnitTypeEnum.pack else 0.0
                    quantity_singles = item.quantity if item.unit_type == UnitTypeEnum.single else 0.0
                    unit_price = item.unit_price
                    discount = float(item.discount or 0.0)
                    gross_sales = float(item.unit_price or 0.0) * float(item.quantity or 0.0)
                    # NOTE: SaleItem.total_price stores cost-per-unit (pack/single) in this app.
                    total_cost = float(item.total_price or 0.0) * float(item.quantity or 0.0)
                    net_sales = float(gross_sales - discount)
                    profit = float(net_sales - total_cost)

                    product_sales_data.append([
                        item.product.name,
                        f"{quantity_packs:.2f}",
                        f"{quantity_singles:.2f}",
                        f"RS {unit_price:.2f}",
                        f"RS {discount:.2f}",
                        f"RS {net_sales:.2f}",
                        f"RS {total_cost:.2f}",
                        f"RS {profit:.2f}"
                    ])

                    total_product_sales += net_sales
                    total_product_discount += discount
                    total_product_cost += total_cost
                    total_product_profit += profit

                # Add totals row
                product_sales_data.append([
                    "TOTAL",
                    "",
                    "",
                    "",
                    f"RS {total_product_discount:.2f}",
                    f"RS {total_product_sales:.2f}",
                    f"RS {total_product_cost:.2f}",
                    f"RS {total_product_profit:.2f}"
                ])

                # Create Product Sales Table
                product_sales_table = Table(product_sales_data, colWidths=[120, 100, 100, 80, 80, 80, 80, 80])
                product_sales_table.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#008B8B")),
                    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                    ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0,0), (-1,-1), 8),
                    ('BOTTOMPADDING', (0,0), (-1,0), 4),
                    ('BACKGROUND', (0,1), (-1,-1), colors.lightcyan),
                    ('GRID', (0,0), (-1,-1), 0.3, colors.black),
                ]))
                story.append(product_sales_table)
                story.append(Spacer(1, 20))
            else:
                story.append(Paragraph("No Product Sales Recorded.", styles['Normal']))
                story.append(Spacer(1, 20))

            # Expenses Breakdown Section
            story.append(Paragraph("Expenses Breakdown:", styles['Heading']))

            expenses = self.session.query(Expense).filter_by(register_session_id=register_session.id).all()
            if expenses:
                expenses_data = [["Expense ID", "Name", "Amount", "Date", "Type", "Remarks"]]
                for expense in expenses:
                    expenses_data.append([
                        expense.id,
                        expense.name,
                        f"RS {expense.amount:.2f}",
                        expense.date.strftime('%Y-%m-%d %H:%M:%S'),
                        expense.expense_type.value,
                        expense.remarks if expense.remarks else "-"
                    ])

                expenses_table = Table(expenses_data, colWidths=[80, 120, 80, 120, 100, 200])
                expenses_table.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#6A5ACD")),
                    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                    ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0,0), (-1,-1), 9),
                    ('BOTTOMPADDING', (0,0), (-1,0), 4),
                    ('BACKGROUND', (0,1), (-1,-1), colors.lavender),
                    ('GRID', (0,0), (-1,-1), 0.3, colors.black),
                ]))
                story.append(expenses_table)
                story.append(Spacer(1, 20))
            else:
                story.append(Paragraph("No Expenses Recorded.", styles['Normal']))
                story.append(Spacer(1, 20))

            # Bank Transactions Section
            story.append(Paragraph("Bank Transactions:", styles['Heading']))

            bank_transactions = self.session.query(BankTransaction).filter_by(register_id=register_session.id).all()
            if bank_transactions:
                bank_data = [["Transaction ID", "Bank", "Amount", "Date", "Description", "Current Balance", "Remaining Balance"]]
                for tx in bank_transactions:
                    bank_data.append([
                        tx.id,
                        tx.bank.name if tx.bank else "N/A",
                        f"RS {tx.amount:.2f}",
                        tx.transaction_date.strftime('%Y-%m-%d %H:%M:%S'),
                        tx.description if tx.description else "-",
                        f"RS {tx.current_balance:.2f}",
                        f"RS {tx.remaining_balance:.2f}"
                    ])

                bank_table = Table(bank_data, colWidths=[80, 100, 80, 120, 150, 100, 100])
                bank_table.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#2E8B57")),
                    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                    ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0,0), (-1,-1), 8),
                    ('BOTTOMPADDING', (0,0), (-1,0), 4),
                    ('BACKGROUND', (0,1), (-1,-1), colors.lightgreen),
                    ('GRID', (0,0), (-1,-1), 0.3, colors.black),
                ]))
                story.append(bank_table)
                story.append(Spacer(1, 20))
            else:
                story.append(Paragraph("No Bank Transactions Recorded.", styles['Normal']))
                story.append(Spacer(1, 20))

            # Sale History Section (Sales by ID with Order Taker)
            story.append(Paragraph("Sale History:", styles['Heading']))

            sales = self.session.query(Sale).filter_by(register_id=register_session.id).all()
            if sales:
                sales_data = [["Sale ID", "Order #", "Customer", "Order Taker", "Sale Date", "Total Amount", "Discount", "Total Cost", "Profit", "Received", "Return"]]
                total_amount = total_discount = total_received = total_change = 0.0
                total_cost_sum = total_profit_sum = 0.0
                has_pending_payments_count = returns_count = 0

                for sale in sales:
                    customer_name = sale.customer.name if sale.customer else "Walk-in Customer"
                    # Order taker: from FastFoodOrder.waiter_name for fast food; from Sale.cashier for traditional
                    order_taker = "-"
                    order_num = getattr(sale, "fast_food_order_number", None)
                    if order_num:
                        ff_order = self.session.query(FastFoodOrder).filter_by(order_number=order_num).first()
                        if ff_order and getattr(ff_order, "waiter_name", None):
                            order_taker = str(ff_order.waiter_name)
                    elif sale.cashier:
                        order_taker = getattr(sale.cashier, "username", None) or str(sale.cashier)
                    # Traditional cost from sale items + fast food cost from Sale.cost_amount (if any)
                    try:
                        si_cost = float(sum(
                            ((float(si.total_price or 0.0) * float(si.quantity or 0.0)) for si in (sale.sale_items or [])),
                            0.0
                        ))
                    except Exception:
                        si_cost = 0.0
                    ff_cost = float(getattr(sale, "cost_amount", 0.0) or 0.0)
                    sale_cost = float(si_cost + ff_cost)
                    sale_profit = float((float(getattr(sale, "total_amount", 0.0) or 0.0)) - sale_cost)

                    # Discount: for fast food (no sale_items) use sale.discount; for traditional use sum of item discounts or sale-level discount
                    item_disc = float(sum((float(si.discount or 0.0) for si in (sale.sale_items or []))))
                    sale_disc = float(getattr(sale, "discount", 0.0) or 0.0)
                    sale_discount = sale_disc if not (sale.sale_items) else max(item_disc, sale_disc)

                    sales_data.append([
                        sale.id,
                        order_num if order_num else "-",
                        customer_name,
                        order_taker,
                        sale.sale_date.strftime('%Y-%m-%d %H:%M'),
                        f"RS {sale.total_amount:.2f}",
                        f"RS {sale_discount:.2f}",
                        f"RS {sale_cost:.2f}",
                        f"RS {sale_profit:.2f}",
                        f"RS {sale.received_amount:.2f}",
                        "Yes" if sale.is_return else "No"
                    ])

                    total_amount += sale.total_amount
                    total_discount += sale_discount
                    total_received += sale.received_amount
                    total_change += sale.change
                    total_cost_sum += sale_cost
                    total_profit_sum += sale_profit
                    if sale.has_pending_payments:
                        has_pending_payments_count += 1
                    if sale.is_return:
                        returns_count += 1

                # Add totals row
                sales_data.append([
                    "TOTAL",
                    "",
                    "",
                    "",
                    "",
                    f"RS {total_amount:.2f}",
                    f"RS {total_discount:.2f}",
                    f"RS {total_cost_sum:.2f}",
                    f"RS {total_profit_sum:.2f}",
                    f"RS {total_received:.2f}",
                    f"{returns_count}"
                ])

                # Create Sales Table (Sale ID, Order #, Customer, Order Taker, Sale Date, Total, Discount, Cost, Profit, Received, Return)
                sales_table = Table(sales_data, colWidths=[50, 50, 100, 80, 85, 75, 65, 65, 65, 75, 45])
                sales_table.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#FFD700")),  # Gold color for header
                    ('TEXTCOLOR', (0,0), (-1,0), colors.black),
                    ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0,0), (-1,-1), 9),
                    ('BOTTOMPADDING', (0,0), (-1,0), 4),
                    ('BACKGROUND', (0,1), (-1,-1), colors.lightyellow),
                    ('GRID', (0,0), (-1,-1), 0.3, colors.black),
                ]))
                story.append(sales_table)
                story.append(Spacer(1, 20))
            else:
                story.append(Paragraph("No Sales Recorded for this Register Session (Sale History empty).", styles['Normal']))
                story.append(Spacer(1, 20))
            today_purchases = self.session.query(PurchaseOrder).filter(
                PurchaseOrder.register_id == register_session.id).all()
            story.append(Paragraph("Today's Purchases:", styles['Heading']))

            if today_purchases:
                # Create the table for today's purchases
                purchases_data = [["Purchase Order ID", "Vendor", "Amount", "Payment Method", "Purchase Date"]]
                total_purchases = 0.0

                for po in today_purchases:
                    purchases_data.append([
                        po.id,
                        po.customer.name if po.customer else "N/A",
                        f"RS {po.total_cost:.2f}",
                        po.payment_method,
                        po.order_date.strftime('%Y-%m-%d %H:%M:%S')
                    ])
                    total_purchases += po.total_cost

                # Add totals row
                purchases_data.append([
                    "TOTAL", "", f"RS {total_purchases:.2f}", "", ""
                ])

                purchases_table = Table(purchases_data, colWidths=[100, 150, 100, 100, 150])
                purchases_table.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#4682B4")),  # Blue header
                    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                    ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0,0), (-1,-1), 9),
                    ('BOTTOMPADDING', (0,0), (-1,0), 4),
                    ('BACKGROUND', (0,1), (-1,-1), colors.lightblue),
                    ('GRID', (0,0), (-1,-1), 0.3, colors.black),
                ]))
                story.append(purchases_table)
            else:
                story.append(Paragraph("No purchases recorded today.", styles['Normal']))
            story.append(Spacer(1, 20))
                        # Footer Note
            story.append(Paragraph("Product Report:", styles['Heading']))

            products = self.session.query(Product).all()

            if products:
                product_data = [["Product ID", "Product Name", "Stock (Pack)", "Stock (Single)"]]

                for product in products:
                    product_data.append([
                        product.id,
                        product.name,
                        f"{product.stock_pack:.2f}",
                        f"{product.stock_single:.2f}"
                    ])

                # Create Product Table
                product_table = Table(product_data, colWidths=[100, 200, 100, 100])
                product_table.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#4682B4")),
                    ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                    ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                    ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0,0), (-1,-1), 9),
                    ('BOTTOMPADDING', (0,0), (-1,0), 4),
                    ('BACKGROUND', (0,1), (-1,-1), colors.lightblue),
                    ('GRID', (0,0), (-1,-1), 0.3, colors.black),
                ]))
                story.append(product_table)
            else:
                story.append(Paragraph("No Products Available.", styles['Normal']))


                        
            story.append(Spacer(1, 30))
            story.append(Paragraph("Thank you for using our POS System!", styles['CenterSubtitle']))

            # Page Number and Footer
            def add_page_number(canvas, doc):
                page_num = canvas.getPageNumber()
                text = f"Page {page_num}"
                canvas.setFont('Helvetica-Oblique', 10)
                canvas.drawCentredString(landscape(A4)[0]/2, 15, text)

            # Build the PDF
            doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)

            self.status_bar.showMessage(f"Register report has been saved to: {file_path}", 10000)
            return file_path

        except Exception as e:
            QMessageBox.critical(self, "Error", f"An error occurred while generating the PDF report: {str(e)}")
            return None

    def open_pdf_report(self, file_path):
        """Opens the generated PDF report using the default PDF viewer."""
        try:
            if sys.platform == "win32":
                os.startfile(file_path)
            elif sys.platform == "darwin":
                subprocess.call(["open", file_path])
            else:
                subprocess.call(["xdg-open", file_path])
            self.status_bar.showMessage("Report opened successfully.", 5000)
        except Exception as e:
           # self.logger.exception(f"Failed to open PDF report: {e}")
            QMessageBox.warning(self, "Open Report Failed", "Report was generated but failed to open automatically.")

    def show_progress_bar(self):
        """Displays and animates the progress bar during report generation."""
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)

        self.animation = QPropertyAnimation(self.progress_bar, b"value")
        self.animation.setDuration(2000)  # 2 seconds for simulation
        self.animation.setStartValue(0)
        self.animation.setEndValue(100)
        self.animation.setEasingCurve(QEasingCurve.InOutQuad)
        self.animation.start()

        # Hide progress bar after animation
        self.animation.finished.connect(lambda: self.progress_bar.setVisible(False))

    def animate_button(self, button: QPushButton):
        """Applies a simple animation to a button to provide feedback."""
        animation = QPropertyAnimation(button, b"geometry")
        original_rect = button.geometry()
        expanded_rect = QRect(original_rect.x() - 5, original_rect.y() - 5,
                             original_rect.width() + 10, original_rect.height() + 10)
        animation.setDuration(200)
        animation.setStartValue(original_rect)
        animation.setEndValue(expanded_rect)
        animation.setEasingCurve(QEasingCurve.OutBounce)

        animation2 = QPropertyAnimation(button, b"geometry")
        animation2.setDuration(200)
        animation2.setStartValue(expanded_rect)
        animation2.setEndValue(original_rect)
        animation2.setEasingCurve(QEasingCurve.InBounce)

        animation.finished.connect(animation2.start)
        animation2.finished.connect(animation.deleteLater)
        animation.start()


