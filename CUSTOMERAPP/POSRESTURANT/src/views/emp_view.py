import sys
from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QPushButton, QRadioButton, QDialog, QLineEdit, QComboBox, QLabel, QFormLayout, QDialogButtonBox, QMessageBox, QGroupBox, QTextEdit, QHeaderView, QTabWidget, QScrollArea
from PyQt5.QtCore import Qt
from requests import session
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from models import Employee, RegisterSession, RegisterSessionStatus, SalaryPayment, Bank, BankTransaction, SessionLocal  # Replace with your actual models
from sqlalchemy.sql import text

# Setup the database connection
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QDialog, QFormLayout, QLabel,
    QLineEdit, QMessageBox, QDialogButtonBox
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

from .register_view import RegisterView
from utils import logger

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QPushButton, QMessageBox, QAbstractItemView, QToolButton
)
from PyQt5.QtGui import QFont, QColor, QIcon
from PyQt5.QtCore import Qt
from sqlalchemy.sql import text
from functools import partial


from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QDialogButtonBox, QLabel, 
    QMessageBox, QHBoxLayout, QComboBox, QTextEdit
)
from PyQt5.QtGui import QFont
from PyQt5.QtCore import Qt
from models import Employee  # Adjust this import to your model definition

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QDialogButtonBox, QLabel,
    QHBoxLayout, QComboBox, QTextEdit, QDateEdit
)
from PyQt5.QtGui import QFont, QIcon
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtWidgets import QMessageBox
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QTableWidget, QTableWidgetItem, 
    QHeaderView, QPushButton, QHBoxLayout, QDialog, QMessageBox
)
from PyQt5.QtGui import QFont
from PyQt5.QtCore import Qt

from models import EmployeeDailyEarning, EmployeeAttendance


class EmployeeManagementView(QWidget):
    """A visually appealing Employee Management View."""

    def __init__(self, session,register_view: RegisterView, main_window=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.session = session
        self.main_window = main_window
        self.register_view=register_view
        self.init_ui()

    def init_ui(self):
        """Initialize the Employee Management UI."""
        self.setWindowTitle("Employee Management")
        main_layout = QVBoxLayout(self)
        self.setStyleSheet("""
            QWidget {
                background-color: white;
            }
            QPushButton {
                background-color: #2C3E50;
                color: white;
                border-radius: 5px;
                padding: 8px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #34495E;
            }
        """)

        # Title Label
        title_label = QLabel("Employee Management")
        title_label.setFont(QFont("Arial", 24, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("color: #2C3E50;")
        main_layout.addWidget(title_label)

        # Tab widget
        self.tab_widget = QTabWidget()
        main_layout.addWidget(self.tab_widget)

        # Main employee table tab
        employee_tab = QWidget()
        employee_tab_layout = QVBoxLayout(employee_tab)
        # Attendance Management Button
        att_btn_layout = QHBoxLayout()
        self.attendance_btn = QPushButton(QIcon.fromTheme("view-calendar"), "Attendance Management")
        self.attendance_btn.clicked.connect(self.open_attendance_management_view)
        att_btn_layout.addWidget(self.attendance_btn)
        employee_tab_layout.addLayout(att_btn_layout)
        # Table for Employee Data
        self.employee_table = QTableWidget()
        self.employee_table.setColumnCount(6)
        self.employee_table.setHorizontalHeaderLabels(["ID", "Name", "Phone", "Salary", "Hire Date", "Actions"])
        self.employee_table.horizontalHeader().setStretchLastSection(True)
        self.employee_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.employee_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.employee_table.setSelectionMode(QTableWidget.SingleSelection)
        self.employee_table.setStyleSheet("""
            QHeaderView::section {
                background-color: #2C3E50;
            }
        """)
        employee_tab_layout.addWidget(self.employee_table)
        self.tab_widget.addTab(employee_tab, "Employee List")

        # Earning & Attendance History Tab (with scroll area)
        earning_attendance_widget = EmployeeEarningAttendanceHistoryView(self.session)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(earning_attendance_widget)
        self.tab_widget.addTab(scroll, "Earning & Attendance History")

        # Load initial employee data
        self.load_employee_data()

        # Buttons at the bottom
        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)

        add_button = QPushButton("Add Employee")
        add_button.clicked.connect(self.open_add_employee_dialog)
        button_layout.addWidget(add_button)

        edit_button = QPushButton("Edit Employee")
        edit_button.clicked.connect(self.open_edit_employee_dialog)
        button_layout.addWidget(edit_button)

        delete_button = QPushButton("Delete Employee")
        delete_button.clicked.connect(self.delete_employee)
        button_layout.addWidget(delete_button)

        main_layout.addLayout(button_layout)

    from sqlalchemy.sql import text

    def load_employee_data(self):
        """Load employee data into the table."""
        try:
            query = text("""
                SELECT 
                    id, 
                    CONCAT(first_name, ' ', last_name) AS name, 
                    phone, 
                    salary, 
                    hire_date 
                FROM employees 
                ORDER BY id ASC;
            """)
            result = self.session.execute(query)
            rows = result.fetchall()

            self.employee_table.setRowCount(0)  # Clear existing rows

            for row_idx, row in enumerate(rows):
                self.employee_table.insertRow(row_idx)
                for col_idx, value in enumerate(row):
                    item = QTableWidgetItem(str(value))
                    item.setFlags(item.flags() ^ Qt.ItemIsEditable)  # Make cells read-only
                    self.employee_table.setItem(row_idx, col_idx, item)

                # Add action buttons to the Actions column
                action_widget = QWidget()
                action_layout = QHBoxLayout(action_widget)
                action_layout.setContentsMargins(0, 0, 0, 0)
                action_layout.setSpacing(5)

                history_button = QPushButton("History")
                history_button.setStyleSheet(self.get_button_stylesheet("#3498db"))
                history_button.clicked.connect(lambda _, emp_id=row[0]: self.view_employee_history(emp_id))
                action_layout.addWidget(history_button)

                salary_button = QPushButton("Pay Salary")
                salary_button.setStyleSheet(self.get_button_stylesheet("#2ecc71"))
                salary_button.clicked.connect(lambda _, emp_id=row[0]: self.pay_salary(emp_id))

                action_layout.addWidget(salary_button)

                action_layout.addStretch()
                action_widget.setLayout(action_layout)

                self.employee_table.setCellWidget(row_idx, 5, action_widget)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load employee data: {e}")

    def get_button_stylesheet(self, color):
        """Return a stylesheet for buttons with a given background color."""
        return f"""
        QPushButton {{
            background-color: {color};
            color: white;
            border: none;
            padding: 5px 10px;
            border-radius: 5px;
        }}
        QPushButton:hover {{
            background-color: {color}AA;  /* Slightly lighter shade */
        }}
        QPushButton:pressed {{
            background-color: {color}CC;  /* Slightly darker shade */
        }}
        """

    def open_add_employee_dialog(self):
        """Open the Add Employee dialog."""
        dialog = AddEmployeeDialog(self.session, parent=self)
        if dialog.exec_() == QDialog.Accepted:
            self.load_employee_data()  # Refresh the table after adding

    def open_edit_employee_dialog(self):
        """Open the Edit Employee dialog for the selected employee."""
        selected_row = self.employee_table.currentRow()
        if selected_row == -1:
            QMessageBox.warning(self, "No Selection", "Please select an employee to edit.")
            return

        # Get the employee ID from the selected row
        employee_id = self.employee_table.item(selected_row, 0).text()
        dialog = AddEmployeeDialog(self.session, employee_id=employee_id, parent=self)
        if dialog.exec_() == QDialog.Accepted:
            self.load_employee_data()  # Refresh the table after editing

    def delete_employee(self):
        """Delete the selected employee."""
        selected_row = self.employee_table.currentRow()
        if selected_row == -1:
            QMessageBox.warning(self, "No Selection", "Please select an employee to delete.")
            return

        employee_id = self.employee_table.item(selected_row, 0).text()
        confirm = QMessageBox.question(
            self, "Confirm Delete", "Are you sure you want to delete this employee?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            try:
                self.session.execute(f"DELETE FROM employees WHERE id = {employee_id}")
                self.session.commit()
                self.load_employee_data()  # Refresh the table
                QMessageBox.information(self, "Success", "Employee deleted successfully.")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to delete employee: {e}")

    def view_employee_history(self, emp_id):
        """View the employee's history."""
        if self.main_window:
            # Pass the class (not instance) to open_tab
            history_credit=EmployeeHistoryView(emp_id, self.session)
            self.main_window.add_tab(history_credit, f"Employee History - {emp_id}")




    def pay_salary(self, employee_id):
        """Handle the Pay Salary action by opening the SalaryPaymentDialog."""
        # Get the employee object
        employee = self.session.query(Employee).filter_by(id=employee_id).first()
        if employee:
            # Open the salary payment dialog
            dialog = SalaryPaymentDialog(self.session, employee)
            if dialog.exec_() == QDialog.Accepted:
                # Refresh the employee data or take appropriate action after payment
                self.load_employee_data()
                self.register_view.update_bank_transfer_purchase()
                self.register_view.update_salary_paid()
                QMessageBox.information(self, "Success", f"Salary for {employee.first_name} {employee.last_name} has been paid.")
        else:
            QMessageBox.warning(self, "Error", "Employee not found.")

    def open_attendance_management_view(self):
        if self.main_window:
            view = EmployeeAttendanceManagementView(self.session, self.main_window)
            self.main_window.add_tab(view, "Employee Attendance Management")

    def open_earning_attendance_history_view(self):
        self.tab_widget.setCurrentIndex(1)


class AddEmployeeDialog(QDialog):
    """Dialog for adding or editing an employee."""

    def __init__(self, session, employee_id=None, parent=None):
        super().__init__(parent)
        self.session = session
        self.employee_id = employee_id

        self.setWindowTitle("Add Employee" if employee_id is None else "Edit Employee")
        self.setMinimumSize(500, 400)
        self.setStyleSheet("""
            QDialog {
                background-color: #f9f9f9;
                border-radius: 8px;
            }
            QLabel {
                color: #34495e;
                font-size: 12px;
            }
            QLineEdit, QComboBox, QDateEdit {
                background-color: #ffffff;
                border: 1px solid #dcdcdc;
                padding: 8px;
                font-size: 14px;
                border-radius: 4px;
            }
            QDialogButtonBox QPushButton {
                background-color: #3498db;
                color: white;
                padding: 8px 16px;
                font-size: 14px;
                border-radius: 4px;
            }
            QDialogButtonBox QPushButton:hover {
                background-color: #2980b9;
            }
        """)

        self.init_ui()
        if employee_id:
            self.load_employee_data()

    def init_ui(self):
        """Initialize the dialog UI."""
        layout = QVBoxLayout(self)

        # Title Label
        title_label = QLabel("Add New Employee" if self.employee_id is None else "Edit Employee Details")
        title_label.setFont(QFont("Arial", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("color: #2c3e50;")
        layout.addWidget(title_label)

        # Form Layout
        form_layout = QFormLayout()

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter full name")
        form_layout.addRow("Name*:", self.name_input)

        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("Enter phone number")
        form_layout.addRow("Phone Number*:", self.phone_input)

        self.salary_input = QLineEdit()
        self.salary_input.setPlaceholderText("Enter salary amount")
        form_layout.addRow("Salary*:", self.salary_input)

        self.hire_date_input = QDateEdit()
        self.hire_date_input.setCalendarPopup(True)
        self.hire_date_input.setDate(QDate.currentDate())  # Default to today's date
        form_layout.addRow("Hire Date:", self.hire_date_input)

        self.notes_input = QTextEdit()
        self.notes_input.setPlaceholderText("Additional notes (optional)")
        form_layout.addRow("Notes:", self.notes_input)

        layout.addLayout(form_layout)

        # Dialog Buttons
        button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        button_box.accepted.connect(self.save_employee)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def load_employee_data(self):
        """Load employee data for editing."""
        try:
            employee = self.session.query(Employee).filter_by(id=self.employee_id).first()
            if employee:
                self.name_input.setText(employee.first_name)
                self.phone_input.setText(employee.phone)
                self.salary_input.setText(str(employee.salary))
                if employee.hire_date:
                    self.hire_date_input.setDate(employee.hire_date)
                self.notes_input.setPlainText(employee.notes or "")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load employee data: {e}")

    def save_employee(self):
        """Save the employee data."""
        name = self.name_input.text().strip()
        phone = self.phone_input.text().strip()
        salary = self.salary_input.text().strip()
        hire_date = self.hire_date_input.date().toPyDate()
        notes = self.notes_input.toPlainText().strip()

        # Validation for required fields
        if not name or not phone or not salary:
            QMessageBox.warning(self, "Validation Error", "Name, Phone Number, and Salary are required fields.")
            return

        try:
            if self.employee_id:
                # Update existing employee
                employee = self.session.query(Employee).filter_by(id=self.employee_id).first()
                if employee:
                    employee.first_name = name
                    employee.phone = phone
                    employee.salary = float(salary)
                    employee.hire_date = hire_date
                    employee.notes = notes
            else:
                # Add new employee
                new_employee = Employee(
                    first_name=name,
                    phone=phone,
                    salary=float(salary),
                    hire_date=hire_date,
                    notes=notes
                )
                self.session.add(new_employee)

            self.session.commit()
            self.accept()
            QMessageBox.information(self, "Success", "Employee saved successfully.")
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"Failed to save employee: {e}")

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QComboBox, QLineEdit, QLabel,
    QDialogButtonBox, QMessageBox, QRadioButton, QHBoxLayout
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from sqlalchemy.orm import Session
from models import Employee, Bank, BankTransaction, SalaryPayment


class SalaryPaymentDialog(QDialog):
    def __init__(self, session: Session, employee: Employee, parent=None):
        super().__init__(parent)
        self.session = session
        self.employee = employee
        self.selected_payment_method = "Cash"

        self.setWindowTitle(f"Pay Salary - {self.employee.first_name} {self.employee.last_name}")
        self.setMinimumSize(400, 300)

        self.init_ui()

    def init_ui(self):
        """Initialize the UI for salary payment dialog."""
        layout = QVBoxLayout(self)
        self.setStyleSheet("""
            QDialog {
                background-color: #f9f9f9;
                border-radius: 8px;
            }
            QLabel {
                color: #34495e;
                font-size: 12px;
            }
            QLineEdit, QComboBox {
                background-color: #ffffff;
                border: 1px solid #dcdcdc;
                padding: 8px;
                font-size: 14px;
                border-radius: 4px;
            }
            QDialogButtonBox QPushButton {
                background-color: #3498db;
                color: white;
                padding: 8px 16px;
                font-size: 14px;
                border-radius: 4px;
            }
            QDialogButtonBox QPushButton:hover {
                background-color: #2980b9;
            }
            QRadioButton {
                font-size: 14px;
                color: #2C3E50;
            }
        """)

        # Title
        title_label = QLabel(f"Pay Salary for {self.employee.first_name} {self.employee.last_name}")
        title_label.setFont(QFont("Arial", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        # Form Layout
        form_layout = QFormLayout()

        # Payment Method Selection
        self.cash_radio = QRadioButton("Cash")
        self.cash_radio.setChecked(True)
        self.cash_radio.toggled.connect(self.toggle_payment_method)
        self.bank_radio = QRadioButton("From Bank")

        payment_method_layout = QHBoxLayout()
        payment_method_layout.addWidget(self.cash_radio)
        payment_method_layout.addWidget(self.bank_radio)
        form_layout.addRow("Payment Method:", payment_method_layout)

        # Bank Selection ComboBox
        self.bank_combo = QComboBox()
        self.populate_banks()
        self.bank_combo.setEnabled(False)
        form_layout.addRow("Select Bank:", self.bank_combo)

        # Amount Input
        self.amount_input = QLineEdit()
        self.amount_input.setText(str(self.employee.salary))  # Default to employee's salary
        form_layout.addRow("Amount to Pay:", self.amount_input)

        # Description Input
        self.description_input = QLineEdit()
        self.description_input.setPlaceholderText("Optional payment details")
        form_layout.addRow("Description:", self.description_input)

        layout.addLayout(form_layout)

        # Dialog Buttons
        button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        button_box.accepted.connect(self.process_payment)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def populate_banks(self):
        """Populate the bank combo box with available banks."""
        banks = self.session.query(Bank).all()
        for bank in banks:
            self.bank_combo.addItem(f"{bank.name} (Balance: {bank.current_balance:.2f})", userData=bank)

    def toggle_payment_method(self):
        """Enable or disable bank selection based on payment method."""
        if self.bank_radio.isChecked():
            self.bank_combo.setEnabled(True)
        else:
            self.bank_combo.setEnabled(False)

    def process_payment(self):
        """Process the salary payment."""
        try:
            open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id=open_registers.id
            amount = float(self.amount_input.text())
            if amount <= 0:
                raise ValueError("Amount must be greater than 0.")

            description = self.description_input.text()
            payment_method = "Bank Transfer" if self.bank_radio.isChecked() else "Cash"

            if payment_method == "Bank Transfer":
                selected_bank = self.bank_combo.currentData()
                if not selected_bank:
                    QMessageBox.warning(self, "No Bank Selected", "Please select a bank for the transaction.")
                    return

                if selected_bank.current_balance < amount:
                    QMessageBox.warning(self, "Insufficient Balance", f"The selected bank does not have enough balance.")
                    return
                current=selected_bank.current_balance
                # Deduct the amount from the bank
                selected_bank.current_balance -= amount
                open_registers = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
                current_register_id=open_registers.id
                # Create a bank transaction
                bank_transaction = BankTransaction(
                    bank_id=selected_bank.id,
                    amount=-amount,
                    register_id=current_register_id,
                    via="salary",
                    description=description or f"Salary payment for {self.employee.first_name} {self.employee.last_name}",
                    current_balance=current,
                    remaining_balance=selected_bank.current_balance
                )
                self.session.add(bank_transaction)
            
            # Create a salary payment record
            salary_payment = SalaryPayment(
                employee_id=self.employee.id,
                amount=amount,
                register_id=current_register_id,
                payment_method=payment_method,
                bank_id=selected_bank.id if payment_method == "Bank Transfer" else None,
                description=description
                
            )
            self.session.add(salary_payment)

            # Commit changes to the database
            self.session.commit()
            
            QMessageBox.information(self, "Payment Successful", f"Salary of {amount:.2f} paid to {self.employee.first_name} {self.employee.last_name}.")
            self.accept()

        except ValueError as ve:
            QMessageBox.warning(self, "Invalid Amount", str(ve))
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An error occurred during payment: {str(e)}")


from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QHBoxLayout, QLineEdit, QPushButton, QComboBox, QDateEdit, QFormLayout
)
from PyQt5.QtGui import QFont
from PyQt5.QtCore import Qt, QDate
from sqlalchemy.sql import text


class EmployeeHistoryView(QWidget):
    """A detailed view of employee salary and transaction history."""
    def __init__(self, employee_id, session, parent=None):
        super().__init__(parent)
       
        self.employee_id = employee_id 
        self.session = session
        self.init_ui()
   

    def init_ui(self):
        """Initialize the Employee History UI."""
        self.setWindowTitle("Employee History")
        self.setStyleSheet("""
            QWidget {
                background-color: #f4f6f9;
            }
            QLabel {
                color: #2c3e50;
                font-size: 18px;
            }
            QPushButton {
                background-color: #3498db;
                color: white;
                padding: 8px 15px;
                font-size: 14px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #2980b9;
            }
            QTableWidget {
                background-color: #ffffff;
                border: 1px solid #dcdcdc;
                border-radius: 5px;
                font-size: 14px;
                gridline-color: #ecf0f1;
            }
            QTableWidget::item {
                padding: 5px;
            }
            QHeaderView::section {
                background-color: #3498db;
                color: white;
                font-size: 14px;
                font-weight: bold;
                border: none;
                padding: 5px;
            }
        """)

        layout = QVBoxLayout(self)

        # Title
        title_label = QLabel(f"Transaction History - Employee ID: {self.employee_id}")
        title_label.setFont(QFont("Arial", 20, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        # Filters
        filter_layout = QFormLayout()

        self.start_date_filter = QDateEdit()
        self.start_date_filter.setCalendarPopup(True)
        self.start_date_filter.setDate(QDate.currentDate().addMonths(-1))
        filter_layout.addRow("Start Date:", self.start_date_filter)

        self.end_date_filter = QDateEdit()
        self.end_date_filter.setCalendarPopup(True)
        self.end_date_filter.setDate(QDate.currentDate())
        filter_layout.addRow("End Date:", self.end_date_filter)

        self.transaction_type_filter = QComboBox()
        self.transaction_type_filter.addItems(["All", "Cash", "Bank Transfer", "Other"])
        filter_layout.addRow("Transaction Type:", self.transaction_type_filter)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search by remarks...")
        filter_layout.addRow("Search:", self.search_box)

        apply_filter_button = QPushButton("Apply Filter")
        apply_filter_button.clicked.connect(self.apply_filters)
        filter_layout.addRow(apply_filter_button)

        layout.addLayout(filter_layout)

        # Table for Transaction History
        self.history_table = QTableWidget()
        self.history_table.setColumnCount(6)
        self.history_table.setHorizontalHeaderLabels([
            "Transaction ID", "Date", "Type", "Amount", "Remarks", "Status"
        ])
        self.history_table.horizontalHeader().setStretchLastSection(True)
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.history_table.setAlternatingRowColors(True)
        layout.addWidget(self.history_table)

        # Load initial data
        self.load_history_data()

        # Back Button
        back_button = QPushButton("Back to Employee Management")
        back_button.clicked.connect(self.go_back_to_management)
        layout.addWidget(back_button)
    def load_history_data(self):
        """Load salary payment history data for the employee."""
        try:
            query = text("""
                SELECT 
                    id AS payment_id, 
                    payment_date AS date, 
                    payment_method AS type, 
                    amount, 
                    description
                FROM salary_payments 
                WHERE employee_id = :employee_id
                ORDER BY payment_date DESC;
            """)
            result = self.session.execute(query, {"employee_id": self.employee_id})
            rows = result.fetchall()

            self.history_table.setRowCount(0)  # Clear existing rows
            for row_idx, row in enumerate(rows):
                self.history_table.insertRow(row_idx)
                for col_idx, value in enumerate(row):
                    item = QTableWidgetItem(str(value))
                    item.setFlags(item.flags() ^ Qt.ItemIsEditable)  # Make cells read-only
                    self.history_table.setItem(row_idx, col_idx, item)

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load transaction history: {e}")
    def apply_filters(self):
        """Apply filters and reload the table."""
        try:
            start_date = self.start_date_filter.date().toString("yyyy-MM-dd")
            end_date = self.end_date_filter.date().toString("yyyy-MM-dd")
            transaction_type = self.transaction_type_filter.currentText()
            search_text = self.search_box.text()

            query = """
                SELECT 
                    id AS payment_id, 
                    payment_date AS date, 
                    payment_method AS type, 
                    amount, 
                    description
                FROM salary_payments 
                WHERE employee_id = :employee_id
                AND payment_date BETWEEN :start_date AND :end_date
            """
            params = {
                "employee_id": self.employee_id,
                "start_date": start_date,
                "end_date": end_date
            }

            if transaction_type != "All":
                query += " AND payment_method = :type"
                params["type"] = transaction_type

            if search_text:
                query += " AND remarks LIKE :search_text"
                params["search_text"] = f"%{search_text}%"

            query += " ORDER BY payment_date DESC"

            result = self.session.execute(text(query), params)
            rows = result.fetchall()

            self.history_table.setRowCount(0)  # Clear existing rows
            for row_idx, row in enumerate(rows):
                self.history_table.insertRow(row_idx)
                for col_idx, value in enumerate(row):
                    item = QTableWidgetItem(str(value))
                    item.setFlags(item.flags() ^ Qt.ItemIsEditable)  # Make cells read-only
                    self.history_table.setItem(row_idx, col_idx, item)

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to apply filters: {e}")

    def go_back_to_management(self):
        """Go back to the Employee Management view."""
        if self.main_window:
            index = self.main_window.tab_widget.indexOf(self)
            if index != -1:
                self.main_window.tab_widget.removeTab(index)


class EmployeeAttendanceHistoryView(QWidget):
    def __init__(self, employee, session, parent=None):
        super().__init__(parent)
        self.employee = employee
        self.session = session
        self.setWindowTitle(f"Attendance History - {employee.first_name} {employee.last_name}")
        self.setMinimumWidth(500)
        layout = QVBoxLayout(self)
        from models import EmployeeAttendance
        records = self.session.query(EmployeeAttendance).filter_by(employee_id=employee.id).order_by(EmployeeAttendance.date.desc()).all()
        text = QTextEdit()
        text.setReadOnly(True)
        if records:
            text.setText("\n".join([f"{r.date}: {r.status}" for r in records]))
        else:
            text.setText("No attendance records.")
        layout.addWidget(text)


class EmployeeAttendanceManagementView(QWidget):
    def __init__(self, session, main_window=None, parent=None):
        super().__init__(parent)
        self.session = session
        self.main_window = main_window
        self.setWindowTitle("Employee Attendance Management")
        self.setMinimumWidth(700)
        self.setStyleSheet("""
            QWidget {
                background-color: white;
            }
            QPushButton {
                background-color: #2C3E50;
                color: white;
                border-radius: 5px;
                padding: 8px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #34495E;
            }
            QHeaderView::section {
                background-color: #2C3E50;
                color: white;
                font-weight: bold;
                padding: 5px;
                border: 1px solid #ddd;
            }
            QTableWidget {
                border: 1px solid #ddd;
                gridline-color: #ddd;
            }
        """)
        layout = QVBoxLayout(self)
        # Title Label
        title_label = QLabel("Employee Attendance Management")
        title_label.setFont(QFont("Arial", 24, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("color: #2C3E50;")
        layout.addWidget(title_label)
        layout.addSpacing(10)
        employees = self.session.query(Employee).all()
        table = QTableWidget()
        table.setColumnCount(6)
        table.setHorizontalHeaderLabels(["ID", "Name", "Phone", "Mark Attendance", "History", "View Details"])
        table.setRowCount(len(employees))
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        from functools import partial
        for row_idx, emp in enumerate(employees):
            table.setItem(row_idx, 0, QTableWidgetItem(str(emp.id)))
            table.setItem(row_idx, 1, QTableWidgetItem(f"{emp.first_name} {emp.last_name}"))
            table.setItem(row_idx, 2, QTableWidgetItem(emp.phone))
            mark_btn = QPushButton()
            mark_btn.setIcon(QIcon.fromTheme("dialog-ok"))
            mark_btn.setToolTip("Mark Attendance for Today")
            mark_btn.setFixedSize(32, 32)
            mark_btn.clicked.connect(partial(self._mark_attendance_popup, emp))
            table.setCellWidget(row_idx, 3, mark_btn)
            history_btn = QPushButton()
            history_btn.setIcon(QIcon.fromTheme("view-calendar"))
            history_btn.setToolTip("Attendance History")
            history_btn.setFixedSize(32, 32)
            history_btn.clicked.connect(partial(self._open_attendance_history_tab, emp))
            table.setCellWidget(row_idx, 4, history_btn)
            details_btn = QPushButton()
            details_btn.setIcon(QIcon.fromTheme("eye"))
            details_btn.setToolTip("View Details")
            details_btn.setFixedSize(32, 32)
            details_btn.clicked.connect(partial(self._show_employee_details, emp))
            table.setCellWidget(row_idx, 5, details_btn)
            # Add Earning button
            earning_btn = QPushButton()
            earning_btn.setIcon(QIcon.fromTheme("list-add"))
            earning_btn.setToolTip("Add Today's Earning/Benefit")
            earning_btn.setFixedSize(32, 32)
            earning_btn.clicked.connect(partial(self._add_earning_popup, emp))
            # Insert new column for earning
            table.insertColumn(6)
            if row_idx == 0:
                table.setHorizontalHeaderItem(6, QTableWidgetItem("Add Earning"))
            table.setCellWidget(row_idx, 6, earning_btn)
        layout.addWidget(table)
        layout.addStretch()
    def _mark_attendance_popup(self, emp):
        from models import EmployeeAttendance
        today = QDate.currentDate().toPyDate()
        existing = self.session.query(EmployeeAttendance).filter_by(employee_id=emp.id, date=today).first()
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Mark Attendance - {emp.first_name} {emp.last_name}")
        dialog.setMinimumWidth(300)
        vbox = QVBoxLayout(dialog)
        info_label = QLabel(f"Mark attendance for {emp.first_name} {emp.last_name} on {today}:")
        vbox.addWidget(info_label)
        status_combo = QComboBox()
        status_combo.addItems(["present", "absent"])
        vbox.addWidget(status_combo)
        result_label = QLabel("")
        vbox.addWidget(result_label)
        mark_btn = QPushButton(QIcon.fromTheme("dialog-ok"), "Mark Attendance")
        def mark():
            status = status_combo.currentText()
            if self.session.query(EmployeeAttendance).filter_by(employee_id=emp.id, date=today).first():
                result_label.setText(f"Already marked.")
                return
            att = EmployeeAttendance(employee_id=emp.id, date=today, status=status)
            self.session.add(att)
            self.session.commit()
            result_label.setText(f"Attendance marked as {status}.")
            mark_btn.setEnabled(False)
            status_combo.setEnabled(False)
        mark_btn.clicked.connect(mark)
        vbox.addWidget(mark_btn)
        if existing:
            status_combo.setEnabled(False)
            mark_btn.setEnabled(False)
            result_label.setText(f"Already marked as {existing.status}.")
        close_btn = QPushButton(QIcon.fromTheme("window-close"), "Close")
        close_btn.clicked.connect(dialog.accept)
        vbox.addWidget(close_btn)
        dialog.exec_()

    def _add_earning_popup(self, emp):
        from models import EmployeeDailyEarning
        today = QDate.currentDate().toPyDate()
        existing = self.session.query(EmployeeDailyEarning).filter_by(employee_id=emp.id, date=today).first()
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Add Today's Earning/Benefit - {emp.first_name} {emp.last_name}")
        dialog.setMinimumWidth(320)
        vbox = QVBoxLayout(dialog)
        info_label = QLabel(f"Enter earning/benefit for {emp.first_name} {emp.last_name} on {today}:")
        vbox.addWidget(info_label)
        amount_input = QLineEdit()
        amount_input.setPlaceholderText("Amount")
        vbox.addWidget(amount_input)
        desc_input = QLineEdit()
        desc_input.setPlaceholderText("Description (optional)")
        vbox.addWidget(desc_input)
        result_label = QLabel("")
        vbox.addWidget(result_label)
        save_btn = QPushButton(QIcon.fromTheme("dialog-ok"), "Save Earning")
        def save():
            try:
                amount = float(amount_input.text())
                if existing:
                    result_label.setText("Already added for today.")
                    return
                earning = EmployeeDailyEarning(employee_id=emp.id, date=today, amount=amount, description=desc_input.text())
                self.session.add(earning)
                self.session.commit()
                result_label.setText("Earning saved.")
                save_btn.setEnabled(False)
                amount_input.setEnabled(False)
                desc_input.setEnabled(False)
            except Exception as e:
                result_label.setText(f"Error: {e}")
        save_btn.clicked.connect(save)
        vbox.addWidget(save_btn)
        if existing:
            amount_input.setEnabled(False)
            desc_input.setEnabled(False)
            save_btn.setEnabled(False)
            result_label.setText(f"Already added: {existing.amount} ({existing.description})")
        close_btn = QPushButton(QIcon.fromTheme("window-close"), "Close")
        close_btn.clicked.connect(dialog.accept)
        vbox.addWidget(close_btn)
        dialog.exec_()

    def _open_attendance_history_tab(self, emp):
        if self.main_window:
            view = EmployeeAttendanceHistoryView(emp, self.session)
            self.main_window.add_tab(view, f"Attendance - {emp.first_name} {emp.last_name}")

    def _show_employee_details(self, emp):
        if self.main_window:
            view = EmployeeDetailsView(emp, self.session)
            self.main_window.add_tab(view, f"Employee Details - {emp.first_name} {emp.last_name}")


class EmployeeDetailsView(QWidget):
    def __init__(self, emp, session, parent=None):
        super().__init__(parent)
        from models import EmployeeAttendance, SalaryPayment
        from datetime import datetime, timedelta
        self.setWindowTitle(f"Employee Details - {emp.first_name} {emp.last_name}")
        self.setMinimumWidth(600)
        layout = QVBoxLayout(self)
        # Info
        info_group = QGroupBox("Employee Info")
        info_layout = QFormLayout(info_group)
        info_layout.addRow("Name:", QLabel(f"{emp.first_name} {emp.last_name}"))
        info_layout.addRow("Phone:", QLabel(emp.phone))
        info_layout.addRow("Role:", QLabel(str(getattr(emp, 'role', ''))))
        info_layout.addRow("Salary:", QLabel(str(emp.salary)))
        info_layout.addRow("Hire Date:", QLabel(str(emp.hire_date)))
        layout.addWidget(info_group)
        # Attendance Summary
        att_group = QGroupBox("Attendance Summary")
        att_layout = QFormLayout(att_group)
        today = datetime.today().date()
        first_of_month = today.replace(day=1)
        three_months_ago = (today - timedelta(days=90)).replace(day=1)
        # Current month
        att_records_month = session.query(EmployeeAttendance).filter(EmployeeAttendance.employee_id==emp.id, EmployeeAttendance.date>=first_of_month).all()
        present_month = sum(1 for a in att_records_month if a.status == 'present')
        absent_month = sum(1 for a in att_records_month if a.status == 'absent')
        att_layout.addRow("Present (This Month):", QLabel(str(present_month)))
        att_layout.addRow("Absent (This Month):", QLabel(str(absent_month)))
        # Last 3 months
        att_records_3mo = session.query(EmployeeAttendance).filter(EmployeeAttendance.employee_id==emp.id, EmployeeAttendance.date>=three_months_ago).all()
        present_3mo = sum(1 for a in att_records_3mo if a.status == 'present')
        absent_3mo = sum(1 for a in att_records_3mo if a.status == 'absent')
        att_layout.addRow("Present (Last 3 Months):", QLabel(str(present_3mo)))
        att_layout.addRow("Absent (Last 3 Months):", QLabel(str(absent_3mo)))
        layout.addWidget(att_group)
        # Salary Payment History
        salary_group = QGroupBox("Salary Payment History")
        salary_layout = QVBoxLayout(salary_group)
        salary_records = session.query(SalaryPayment).filter(SalaryPayment.employee_id==emp.id).order_by(SalaryPayment.payment_date.desc()).all()
        salary_text = QTextEdit()
        salary_text.setReadOnly(True)
        if salary_records:
            salary_text.setText("\n".join([f"{r.payment_date}: {r.amount} ({r.payment_method})" for r in salary_records]))
        else:
            salary_text.setText("No salary payments.")
        salary_layout.addWidget(salary_text)
        layout.addWidget(salary_group)
        # Daily Earnings Summary
        from models import EmployeeDailyEarning
        earning_group = QGroupBox("Daily Earnings/Benefits")
        earning_layout = QFormLayout(earning_group)
        earnings_month = session.query(EmployeeDailyEarning).filter(EmployeeDailyEarning.employee_id==emp.id, EmployeeDailyEarning.date>=first_of_month).all()
        total_earning_month = sum(e.amount for e in earnings_month)
        earning_layout.addRow("Total (This Month):", QLabel(str(total_earning_month)))
        earnings_3mo = session.query(EmployeeDailyEarning).filter(EmployeeDailyEarning.employee_id==emp.id, EmployeeDailyEarning.date>=three_months_ago).all()
        total_earning_3mo = sum(e.amount for e in earnings_3mo)
        earning_layout.addRow("Total (Last 3 Months):", QLabel(str(total_earning_3mo)))
        layout.addWidget(earning_group)
        # Detailed earning list
        earning_list_group = QGroupBox("Earning/Benefit Records")
        earning_list_layout = QVBoxLayout(earning_list_group)
        earning_text = QTextEdit()
        earning_text.setReadOnly(True)
        all_earnings = session.query(EmployeeDailyEarning).filter(EmployeeDailyEarning.employee_id==emp.id).order_by(EmployeeDailyEarning.date.desc()).all()
        if all_earnings:
            earning_text.setText("\n".join([f"{e.date}: {e.amount} ({e.description or ''})" for e in all_earnings]))
        else:
            earning_text.setText("No earning/benefit records.")
        earning_list_layout.addWidget(earning_text)
        layout.addWidget(earning_list_group)
        # Export/Print Button
        export_btn = QPushButton(QIcon.fromTheme("document-print"), "Export/Print Report")
        def export_report():
            QMessageBox.information(self, "Export", "Report export/print feature coming soon!")
        export_btn.clicked.connect(export_report)
        layout.addWidget(export_btn)
        layout.addStretch()


class EmployeeEarningAttendanceHistoryView(QWidget):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.setWindowTitle("Employee Earning & Attendance History")
        self.setMinimumWidth(800)
        layout = QVBoxLayout(self)

        # Title
        title_label = QLabel("Employee Earning & Attendance History")
        title_label.setFont(QFont("Arial", 20, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        # Filters
        filter_layout = QHBoxLayout()
        self.employee_combo = QComboBox()
        self.employee_combo.setMinimumWidth(200)
        self.employee_combo.addItem("Select Employee", None)
        self.employee_map = {}
        for emp in self.session.query(Employee).all():
            display = f"{emp.first_name} {emp.last_name} (ID: {emp.id})"
            self.employee_combo.addItem(display, emp.id)
            self.employee_map[emp.id] = emp
        filter_layout.addWidget(QLabel("Employee:"))
        filter_layout.addWidget(self.employee_combo)

        self.start_date_filter = QDateEdit()
        self.start_date_filter.setCalendarPopup(True)
        self.start_date_filter.setDate(QDate.currentDate().addMonths(-1))
        filter_layout.addWidget(QLabel("From:"))
        filter_layout.addWidget(self.start_date_filter)

        self.end_date_filter = QDateEdit()
        self.end_date_filter.setCalendarPopup(True)
        self.end_date_filter.setDate(QDate.currentDate())
        filter_layout.addWidget(QLabel("To:"))
        filter_layout.addWidget(self.end_date_filter)

        self.filter_btn = QPushButton("Apply Filter")
        self.filter_btn.clicked.connect(self.apply_filters)
        filter_layout.addWidget(self.filter_btn)
        filter_layout.addStretch()
        layout.addLayout(filter_layout)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Date", "Attendance", "Earning Amount", "Description"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        # Total earnings label
        self.total_label = QLabel("Total Earnings: 0.00")
        self.total_label.setFont(QFont("Arial", 14, QFont.Bold))
        layout.addWidget(self.total_label)

    def apply_filters(self):
        emp_id = self.employee_combo.currentData()
        if not emp_id:
            QMessageBox.warning(self, "Select Employee", "Please select an employee.")
            return
        start_date = self.start_date_filter.date().toPyDate()
        end_date = self.end_date_filter.date().toPyDate()
        # Attendance records
        attendance_records = {r.date: r.status for r in self.session.query(EmployeeAttendance).filter(
            EmployeeAttendance.employee_id == emp_id,
            EmployeeAttendance.date >= start_date,
            EmployeeAttendance.date <= end_date
        ).all()}
        # Earning records
        earning_records = {r.date: r for r in self.session.query(EmployeeDailyEarning).filter(
            EmployeeDailyEarning.employee_id == emp_id,
            EmployeeDailyEarning.date >= start_date,
            EmployeeDailyEarning.date <= end_date
        ).all()}
        # Union of all dates
        all_dates = set(attendance_records.keys()) | set(earning_records.keys())
        all_dates = sorted(all_dates)
        self.table.setRowCount(0)
        total_earning = 0.0
        for idx, date in enumerate(all_dates):
            self.table.insertRow(idx)
            self.table.setItem(idx, 0, QTableWidgetItem(str(date)))
            self.table.setItem(idx, 1, QTableWidgetItem(attendance_records.get(date, "-")))
            earning = earning_records.get(date)
            amount = earning.amount if earning else 0.0
            desc = earning.description if earning else ""
            self.table.setItem(idx, 2, QTableWidgetItem(f"{amount:.2f}"))
            self.table.setItem(idx, 3, QTableWidgetItem(desc))
            total_earning += amount
        self.total_label.setText(f"Total Earnings: {total_earning:.2f}")


