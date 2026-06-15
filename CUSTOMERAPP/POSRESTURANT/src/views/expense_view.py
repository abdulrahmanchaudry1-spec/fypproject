from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QDateEdit, QDoubleSpinBox,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QComboBox, QDialog,QCompleter,
    QMessageBox, QFormLayout, QGroupBox, QStyle, QGridLayout
)
from PyQt5.QtCore import Qt, QDate, QStringListModel
from PyQt5.QtGui import QFont
from controllers.expense_controller import ExpenseController
import datetime

from .register_view import RegisterView
class ExpenseFormView(QWidget):
    def __init__(self, session, main_window, user, register_view: RegisterView, parent=None):
        super().__init__(parent)
        self.session = session  # The SQLAlchemy session
        self.main_window = main_window  # Store the reference to main_window
        self.user = user 
        self.register_view=register_view
         # Optional user info if needed
        self.expenses = []  # List to store expense items
        self.controller = ExpenseController(session)  # Initialize the ExpenseController
        self.init_ui()

    def init_ui(self):
        """Initializes the UI components with enhanced styling and layout."""
        self.setWindowTitle("Expense Management")
        self.setMinimumSize(800, 600)
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(main_layout)

        # Set stylesheet for Expense Form View
        self.setStyleSheet("""
            QWidget {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                font-size: 14px;
                color: #333333;
                background-color: #f0f2f5; 
            }
            QLineEdit, QDateEdit, QDoubleSpinBox, QComboBox {
                border: 1px solid #cccccc; 
                border-radius: 4px;
                background-color: #ffffff;
                font-size: 14px;
                padding: 5px;
            }
            QPushButton {
                padding: 10px 20px;
                border-radius: 6px;
                background-color: #5A9;
                color: white;
                font-size: 14px;
                font-weight: bold;
                min-width: 100px;
            }
            QPushButton:hover {
                background-color: #4682B4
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
        """)

        # Title Label
        title_label = QLabel("Expense Management")
        title_label.setFont(QFont("Arial", 24, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title_label)

        # Expense Form Group
        form_group = QGroupBox("Add New Expense")
        form_layout = QFormLayout()
        form_layout.setLabelAlignment(Qt.AlignLeft)
        form_layout.setFormAlignment(Qt.AlignLeft)
        form_layout.setSpacing(10)
        

        expense_names = [
            "Utilities", "Rent", "Salaries", "Office Supplies",
            "Medical Supplies", "Pharmaceuticals", "Equipment Maintenance",
            "Insurance", "Training & Development", "Marketing", "Transportation",
            "IT Services", "Licenses & Permits", "Cleaning Services",
            "Security Services", "Consulting Fees", "Legal Fees",
            "Research & Development", "Waste Disposal", "Other"
        ]

        # Create QLineEdit for user input
        self.expense_name_input = QLineEdit(self)

        # Create the QStringListModel to hold the names
        self.model = QStringListModel(expense_names)
        

        # Create the QCompleter and set it for the QLineEdit

        completer = QCompleter(self.model)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        completer.setCompletionMode(QCompleter.PopupCompletion)

        self.expense_name_input.setCompleter(completer)

        # Add a label for explanation
        label = QLabel("Expense name")
     
        form_layout.addWidget(label)# Add the QLineEdit to the form layout
        form_layout.addWidget(self.expense_name_input)
        # Expense Type (Fixed, Variable, One-Time)
        self.expense_type_input = QComboBox()
        self.expense_type_input.addItems(["Fixed", "Variable", "One-Time"])
        form_layout.addRow("Expense Type:", self.expense_type_input)

        # Amount
        self.amount_input = QLineEdit()
          # Set default value
        self.amount_input.setPlaceholderText("Enter amount")  # Set hint text

        form_layout.addRow("Amount:", self.amount_input)

        # Remarks
        self.remarks_input = QLineEdit()
        self.remarks_input.setPlaceholderText("Enter remarks")
        self.remarks_input.returnPressed.connect(self.add_expense)  # Connect Enter key press to add_expense
        
        form_layout.addRow("Remarks:", self.remarks_input)

        # Date
        self.date_input = QDateEdit()
        self.date_input.setDate(QDate.currentDate())
        self.date_input.setCalendarPopup(True)
        form_layout.addRow("Date:", self.date_input)

        # Add Expense Button

        self.add_expense_button = QPushButton("Add Expense")
        self.add_expense_button.setIcon(self.style().standardIcon(QStyle.SP_DialogApplyButton))
        self.add_expense_button.clicked.connect(self.add_expense)

        # Add button to form layout
        form_layout.addRow("", self.add_expense_button)
        
        
        form_group.setLayout(form_layout)
        main_layout.addWidget(form_group)

        # Expense Table Group
        table_group = QGroupBox("Expenses")
        table_layout = QVBoxLayout()

        # Expense Table (Display all expenses)
        self.expense_table = QTableWidget()
        self.expense_table.setColumnCount(5)
        self.expense_table.setHorizontalHeaderLabels(["ID", "Expense Name", "Amount", "Remarks", "Date"])
        self.expense_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.expense_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.expense_table.setSelectionMode(QTableWidget.SingleSelection)
        self.expense_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.expense_table.setAlternatingRowColors(True)
        table_layout.addWidget(self.expense_table)
        self.expense_table.doubleClicked.connect(self.open_edit_expense_dialog)

        # Buttons under the table
        table_button_layout = QHBoxLayout()
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setIcon(self.style().standardIcon(QStyle.SP_BrowserReload))
        self.refresh_button.clicked.connect(self.refresh_expenses)
        table_button_layout.addWidget(self.refresh_button)

        self.view_history_button = QPushButton("View Expense History")
        self.view_history_button.setIcon(self.style().standardIcon(QStyle.SP_FileDialogContentsView))
        self.view_history_button.clicked.connect(self.view_expense_history)
        table_button_layout.addWidget(self.view_history_button)

        table_button_layout.addStretch()
        table_layout.addLayout(table_button_layout)

        table_group.setLayout(table_layout)
        main_layout.addWidget(table_group)

        # Load expenses initially
        self.refresh_expenses()
    def keyPressEvent(self, event):
        """Handle key press events for navigating between form fields using Up/Down arrows."""
        current_widget = self.focusWidget()

        if event.key() == Qt.Key_Up:
            # Move focus to the previous widget
            self.navigate_focus(current_widget, -1)
        elif event.key() == Qt.Key_Down:
            # Move focus to the next widget
            self.navigate_focus(current_widget, 1)
        else:
            super().keyPressEvent(event)
    def navigate_focus(self, current_widget, direction):
        """Navigate between widgets based on direction (up/down)."""
        widgets = [
            self.expense_name_input,
           
            self.amount_input,
            self.remarks_input,
            
            
        ]
        
        try:
            current_index = widgets.index(current_widget)
            new_index = current_index + direction
            if 0 <= new_index < len(widgets):
                widgets[new_index].setFocus()
        except ValueError:
            pass  # If the widget is not in the list, do nothing
    def add_expense(self):
        """Add a new expense to the database."""
        name = str(self.expense_name_input.text())
  # Fixed expense names
        amount = float(self.amount_input.text().strip())
        remarks = self.remarks_input.text().strip()
        date = self.date_input.date().toString("yyyy-MM-dd")
        expense_type = self.expense_type_input.currentText()
         
        valid_expense_names = [
            "Utilities", "Rent", "Salaries", "Office Supplies",
            "Medical Supplies", "Pharmaceuticals", "Equipment Maintenance",
            "Insurance", "Training & Development", "Marketing", "Transportation",
            "IT Services", "Licenses & Permits", "Cleaning Services",
            "Security Services", "Consulting Fees", "Legal Fees",
            "Research & Development", "Waste Disposal", "Other"
        ]

        # Check if the entered name is in the valid expense names list
        if name not in valid_expense_names:
            QMessageBox.warning(self, "Invalid Expense Name", "Please select a valid expense name from the predefined list.")
            return

        if not name or amount <= 0:
            QMessageBox.warning(self, "Invalid Input", "Please enter a valid expense name and amount.")
            return

        try:
            # Add the expense using the controller
            new_expense = self.controller.add_expense(name, amount, remarks, date, expense_type, user=self.user)
            self.refresh_expenses()
            self.register_view.update_expenses()
            self.clear_inputs()
            QMessageBox.information(self, "Success", "Expense added successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to add expense: {e}")

    def refresh_expenses(self):
        """Refresh the expense table."""
        try:
            self.expenses = self.controller.get_expenses()
            self.expense_table.setRowCount(len(self.expenses))

            for row, expense in enumerate(self.expenses):
                # Check if the expense.date is a datetime object and convert to string
                if isinstance(expense.date, datetime.date):
                    date_str = expense.date.strftime("%Y-%m-%d")  # Convert to string format if datetime.date
                else:
                    date_str = str(expense.date)  # If not, convert it to string directly

                self.expense_table.setItem(row, 0, QTableWidgetItem(str(expense.id)))
                self.expense_table.setItem(row, 1, QTableWidgetItem(expense.name))
                self.expense_table.setItem(row, 2, QTableWidgetItem(f"RS {expense.amount:.2f}"))
                self.expense_table.setItem(row, 3, QTableWidgetItem(expense.remarks))
                self.expense_table.setItem(row, 4, QTableWidgetItem(date_str))  # Set the formatted date here

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to refresh expenses: {e}")
    def open_edit_expense_dialog(self):
        """Open the Edit Expense dialog for the selected expense."""
        selected_items = self.expense_table.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "No Selection", "Please select an expense to edit.")
            return

        # Assuming the first column is ID
        expense_id = int(selected_items[0].text())
        try:
            expense = self.controller.get_expense_by_id(expense_id)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return

        dialog = EditExpenseDialog(self.session, self.controller, expense,self.register_view, self)
        if dialog.exec_() == QDialog.Accepted:
            self.refresh_expenses()
    
    def clear_inputs(self):
        """Clear the inputs after adding an expense."""
        self.expense_name_input.clear()
        self.expense_type_input.setCurrentIndex(0)
        self.amount_input.clear()
        self.amount_input.setPlaceholderText("Enter amount")
        self.remarks_input.clear()
        self.date_input.setDate(QDate.currentDate())

    def view_expense_history(self):
        """Show a dialog to select date range and display expenses for that range."""
        dialog = ExpenseHistoryDialog(self.session, self.controller, self)
        dialog.exec_()


      



class EditExpenseDialog(QDialog):
    def __init__(self, session, controller, expense,register_view: RegisterView, parent=None):
        super().__init__(parent)
        self.session = session
        self.controller = controller
        self.register_view=register_view
        self.expense = expense  # The expense to edit
        self.user = parent.user if parent else None
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle(f"Edit Expense (ID: {self.expense.id})")
        self.setMinimumWidth(500)
        self.setMinimumHeight(400)
        layout = QVBoxLayout()
        layout.setSpacing(20)
        layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(layout)

        # Group Box for Expense Details
        form_group = QGroupBox("Expense Details")
        form_layout = QFormLayout()
        form_layout.setLabelAlignment(Qt.AlignLeft)
        form_layout.setFormAlignment(Qt.AlignLeft)
        form_layout.setSpacing(15)

        # Expense Name
        expense_names = [
            "Utilities", "Rent", "Salaries", "Office Supplies",
            "Medical Supplies", "Pharmaceuticals", "Equipment Maintenance",
            "Insurance", "Training & Development", "Marketing", "Transportation",
            "IT Services", "Licenses & Permits", "Cleaning Services",
            "Security Services", "Consulting Fees", "Legal Fees",
            "Research & Development", "Waste Disposal", "Other"
        ]
       

        # Create QLineEdit for user input
        self.expense_name_input = QLineEdit(self)
        
        # Create the QStringListModel to hold the names
        self.model = QStringListModel(expense_names)
        

        # Create the QCompleter and set it for the QLineEdit

        completer = QCompleter(self.model)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        completer.setCompletionMode(QCompleter.PopupCompletion)

        self.expense_name_input.setCompleter(completer)

        # Add a label for explanation
        label = QLabel("Expense name")
        self.expense_name_input.setText( self.expense.name)
        form_layout.addWidget(label)# Add the QLineEdit to the form layout
        form_layout.addWidget(self.expense_name_input)

        # Expense Type
        self.expense_type_input = QComboBox()
        self.expense_type_input.addItems(["Fixed", "Variable", "One-Time"])
        index = self.expense_type_input.findText(self.expense.expense_type.value, Qt.MatchFixedString)
        if index >= 0:
            self.expense_type_input.setCurrentIndex(index)
        form_layout.addRow("Expense Type:", self.expense_type_input)

        # Amount
        self.amount_input = QLineEdit()
        soexpense=str(self.expense.amount)
        self.amount_input.setText(soexpense)
          # Set hint text

        form_layout.addRow("Amount:", self.amount_input)
        

        # Remarks
        self.remarks_input = QLineEdit()
        self.remarks_input.setPlaceholderText("Enter remarks")
        self.remarks_input.setMaxLength(255)
        self.remarks_input.setText(self.expense.remarks)
        form_layout.addRow("Remarks:", self.remarks_input)
        self.remarks_input.returnPressed.connect(self.save_changes)

        # Date
        self.date_input = QDateEdit()
        self.date_input.setDate(QDate(self.expense.date.year, self.expense.date.month, self.expense.date.day))
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat("yyyy-MM-dd")
        form_layout.addRow("Date:", self.date_input)

        form_group.setLayout(form_layout)
        layout.addWidget(form_group)

        # **Removed "Attach Receipt" Option**
        # Advanced Features (Optional: e.g., Attach Receipt)
        # Commented out or removed the Attach Receipt checkbox
        # advanced_group = QGroupBox("Advanced Features")
        # advanced_layout = QHBoxLayout()
        # advanced_layout.setSpacing(10)

        # self.attach_receipt_checkbox = QCheckBox("Attach Receipt")
        # advanced_layout.addWidget(self.attach_receipt_checkbox)

        # Placeholder for future advanced features
        # advanced_layout.addStretch()

        # advanced_group.setLayout(advanced_layout)
        # layout.addWidget(advanced_group)

        # **Removed Advanced Features Group Box**

        # Buttons Layout
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()

        self.save_button = QPushButton("Save Changes")
        self.save_button.setIcon(self.style().standardIcon(QStyle.SP_DialogOkButton))
        self.save_button.clicked.connect(self.save_changes)
        buttons_layout.addWidget(self.save_button)

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setIcon(self.style().standardIcon(QStyle.SP_DialogCancelButton))
        self.cancel_button.clicked.connect(self.reject)
        buttons_layout.addWidget(self.cancel_button)

        layout.addLayout(buttons_layout)
    def keyPressEvent(self, event):
        """Handle key press events for navigating between form fields using Up/Down arrows."""
        current_widget = self.focusWidget()

        if event.key() == Qt.Key_Up:
            # Move focus to the previous widget
            self.navigate_focus(current_widget, -1)
        elif event.key() == Qt.Key_Down:
            # Move focus to the next widget
            self.navigate_focus(current_widget, 1)
        else:
            super().keyPressEvent(event)
    def navigate_focus(self, current_widget, direction):
        """Navigate between widgets based on direction (up/down)."""
        widgets = [
            self.expense_name_input,
           
            self.amount_input,
            self.remarks_input,
            
            
        ]
        
        try:
            current_index = widgets.index(current_widget)
            new_index = current_index + direction
            if 0 <= new_index < len(widgets):
                widgets[new_index].setFocus()
        except ValueError:
            pass  # If the widget is not in the list, do nothing
    def save_changes(self):
        """Save the edited expense to the database."""
        name = str(self.expense_name_input.text())
        amount = float(self.amount_input.text())
        remarks = self.remarks_input.text().strip()
        date = self.date_input.date().toString("yyyy-MM-dd")
        expense_type = self.expense_type_input.currentText()
        
        valid_expense_names = [
            "Utilities", "Rent", "Salaries", "Office Supplies",
            "Medical Supplies", "Pharmaceuticals", "Equipment Maintenance",
            "Insurance", "Training & Development", "Marketing", "Transportation",
            "IT Services", "Licenses & Permits", "Cleaning Services",
            "Security Services", "Consulting Fees", "Legal Fees",
            "Research & Development", "Waste Disposal", "Other"
        ]

        # Check if the entered name is in the valid expense names list
        if name not in valid_expense_names:
            QMessageBox.warning(self, "Invalid Expense Name", "Please select a valid expense name from the predefined list.")
            return

        if not name or amount <= 0:
            QMessageBox.warning(self, "Invalid Input", "Please enter a valid expense name and amount.")
            return

        try:
            # Edit the expense using the controller
            updated_expense = self.controller.edit_expense(
                expense_id=self.expense.id,
                name=name,
                amount=amount,
                remarks=remarks,
                date=date,
                expense_type=expense_type,
                user=self.user
            )
            QMessageBox.information(self, "Success", "Expense updated successfully.")
            self.register_view.update_expenses()
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to update expense: {e}")


class ExpenseHistoryDialog(QDialog):
    def __init__(self, session, controller, parent=None):
        super().__init__(parent)
        self.session = session
        self.controller = controller
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("Expense History")
        self.setMinimumWidth(900)
        self.setMinimumHeight(600)
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(25, 25, 25, 25)
        self.setLayout(layout)

        # Group Box for Filters
        filter_group = QGroupBox("Filter Expenses")
        filter_layout = QGridLayout()
        filter_layout.setSpacing(15)

        # Filter by Expense Name
        filter_layout.addWidget(QLabel("Expense Name:"), 0, 0)
        self.filter_name_combo = QComboBox()
        self.filter_name_combo.addItem("All")
        self.filter_name_combo.addItems(self.get_expense_names())
        filter_layout.addWidget(self.filter_name_combo, 0, 1)

        # Filter by Expense Type
        filter_layout.addWidget(QLabel("Expense Type:"), 0, 2)
        self.filter_type_combo = QComboBox()
        self.filter_type_combo.addItem("All")
        self.filter_type_combo.addItems(["Fixed", "Variable", "One-Time"])
        filter_layout.addWidget(self.filter_type_combo, 0, 3)

        # Filter by Date Range
        filter_layout.addWidget(QLabel("Start Date:"), 1, 0)
        self.filter_start_date = QDateEdit()
        self.filter_start_date.setDate(QDate.currentDate().addMonths(-6))
        self.filter_start_date.setCalendarPopup(True)
        self.filter_start_date.setDisplayFormat("yyyy-MM-dd")
        filter_layout.addWidget(self.filter_start_date, 1, 1)

        filter_layout.addWidget(QLabel("End Date:"), 1, 2)
        self.filter_end_date = QDateEdit()
        self.filter_end_date.setDate(QDate.currentDate())
        self.filter_end_date.setCalendarPopup(True)
        self.filter_end_date.setDisplayFormat("yyyy-MM-dd")
        filter_layout.addWidget(self.filter_end_date, 1, 3)

        # Apply and Reset Filters Buttons
        self.apply_filter_button = QPushButton("Apply Filters")
        self.apply_filter_button.setIcon(self.style().standardIcon(QStyle.SP_DialogOkButton))
        self.apply_filter_button.clicked.connect(self.apply_filters)
        filter_layout.addWidget(self.apply_filter_button, 2, 3)

        self.reset_filter_button = QPushButton("Reset Filters")
        self.reset_filter_button.setIcon(self.style().standardIcon(QStyle.SP_BrowserReload))
        self.reset_filter_button.clicked.connect(self.reset_filters)
        filter_layout.addWidget(self.reset_filter_button, 2, 2)

        filter_group.setLayout(filter_layout)
        layout.addWidget(filter_group)

        # Expense History Table
        self.history_table = QTableWidget()
        self.history_table.setColumnCount(6)
        self.history_table.setHorizontalHeaderLabels(["ID", "Expense Name", "Amount", "Expense Type", "Remarks", "Date"])
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.history_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.history_table.setSelectionMode(QTableWidget.SingleSelection)
        self.history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.history_table.setAlternatingRowColors(True)
        layout.addWidget(self.history_table)

        # Connect the double-click event to the handler
        self.history_table.cellDoubleClicked.connect(self.handle_history_table_double_click)

        # Total Expenses Label
        self.total_label = QLabel("Total Expenses: RS 0.00")
        self.total_label.setFont(QFont("Segoe UI", 14, QFont.Bold))
        self.total_label.setAlignment(Qt.AlignRight)
        layout.addWidget(self.total_label)

        # Buttons Layout
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()

        self.fetch_expenses_button = QPushButton("Fetch Expenses")
        self.fetch_expenses_button.setIcon(self.style().standardIcon(QStyle.SP_BrowserReload))
        self.fetch_expenses_button.clicked.connect(self.fetch_expenses)
        buttons_layout.addWidget(self.fetch_expenses_button)

        close_button = QPushButton("Close")
        close_button.setIcon(self.style().standardIcon(QStyle.SP_DialogCloseButton))
        close_button.clicked.connect(self.reject)
        buttons_layout.addWidget(close_button)

        layout.addLayout(buttons_layout)

        # Initial Fetch
        self.fetch_expenses()

    def get_expense_names(self):
        """Retrieve a comprehensive list of expense names for a medical store."""
        return [
            "Utilities", "Rent", "Salaries", "Office Supplies",
            "Medical Supplies", "Pharmaceuticals", "Equipment Maintenance",
            "Insurance", "Training & Development", "Marketing", "Transportation",
            "IT Services", "Licenses & Permits", "Cleaning Services",
            "Security Services", "Consulting Fees", "Legal Fees",
            "Research & Development", "Waste Disposal", "Other"
        ]

    def fetch_expenses(self):
        """Fetch and display expenses based on selected filters."""
        name_filter = self.filter_name_combo.currentText()
        type_filter = self.filter_type_combo.currentText()
        start_date = self.filter_start_date.date().toString("yyyy-MM-dd")
        end_date = self.filter_end_date.date().toString("yyyy-MM-dd")

        try:
            expenses = self.controller.get_expenses_with_filters(
                name=name_filter if name_filter != "All" else None,
                expense_type=type_filter if type_filter != "All" else None,
                start_date=start_date,
                end_date=end_date
            )
            self.populate_history_table(expenses)
            total_amount = sum(expense.amount for expense in expenses)
            self.total_label.setText(f"Total Expenses: RS {total_amount:.2f}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to fetch expenses: {e}")

    def populate_history_table(self, expenses):
        """Populate the history table with the given expenses."""
        self.history_table.setRowCount(len(expenses))
        for row, expense in enumerate(expenses):
            # Convert the date to string if it's a datetime object
            date_str = expense.date.strftime("%Y-%m-%d") if isinstance(expense.date, datetime.date) else str(expense.date)

            self.history_table.setItem(row, 0, QTableWidgetItem(str(expense.id)))
            self.history_table.setItem(row, 1, QTableWidgetItem(expense.name))
            self.history_table.setItem(row, 2, QTableWidgetItem(f"RS {expense.amount:.2f}"))
            self.history_table.setItem(row, 3, QTableWidgetItem(expense.expense_type.value))
            self.history_table.setItem(row, 4, QTableWidgetItem(expense.remarks))
            self.history_table.setItem(row, 5, QTableWidgetItem(date_str))

    def apply_filters(self):
        """Apply the selected filters."""
        self.fetch_expenses()

    def reset_filters(self):
        """Reset all filters to default."""
        self.filter_name_combo.setCurrentIndex(0)
        self.filter_type_combo.setCurrentIndex(0)
        self.filter_start_date.setDate(QDate.currentDate().addMonths(-6))
        self.filter_end_date.setDate(QDate.currentDate())
        self.fetch_expenses()

    def handle_history_table_double_click(self, row, column):
        """Handle double-click events on the history table."""
        if column == 4:  # Column index for Remarks
            remark = self.history_table.item(row, column).text()
            QMessageBox.information(self, "Full Remark", remark)


