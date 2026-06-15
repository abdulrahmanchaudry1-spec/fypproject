from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit, QDateEdit,
    QPushButton, QTabWidget, QTableWidget, QTableWidgetItem, QHeaderView,
    QComboBox, QMessageBox, QGroupBox, QDialog, QGridLayout, QFileDialog
)
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QColor, QIcon, QFont, QPixmap, QPalette, QLinearGradient, QGradient
from sqlalchemy import func
from models import Car, CarRental
from sqlalchemy.exc import SQLAlchemyError
import csv
import sys


class CarRentalManagement(QWidget):
    def __init__(self, session, main_window=None, parent=None):
        super().__init__(parent)
        self.session = session  # Store the session for database access
        self.setWindowTitle("Car Rental Management")
        #self.setGeometry(100, 100, 1200, 800)
        self.setWindowIcon(QIcon('icons/car_rental.png'))  # Ensure you have an icon
        self.showMaximized()
        # Main Layout
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(20, 20, 20, 20)  
        self.main_layout.setSpacing(20)

        # Header
        self.header = QLabel("Car Rental Management System")
        self.header.setFont(QFont("Arial", 24, QFont.Bold))
        self.header.setAlignment(Qt.AlignCenter)
        self.header.setStyleSheet("color: #2c3e50; margin-bottom: 10px;")
        self.main_layout.addWidget(self.header)

        # Tabs to switch between different sections
        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.North)
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: none;
            }
            QTabBar::tab {
                background-color: #2980b9; 
                color: white; 
                padding: 12px 20px; 
                font-weight: bold; 
                border-radius: 10px; 
                margin: 5px;
            }
            QTabBar::tab:selected {
                background-color: #2C3E50; 
                color: white;
                margin-top: 2px;
            }
            QTabWidget::tab-bar {
                alignment: center;
            }
        """)
        self.main_layout.addWidget(self.tabs)

        # Initialize Tabs
        self.init_add_car_tab()
        self.init_manage_cars_tab()
        self.init_rent_car_tab()
        self.init_rental_history_tab()
        self.init_reports_tab()

        # Apply modern style with gradients, shadows, and hover effects
        self.setStyleSheet("""
            
            
            /* Buttons */
            QPushButton {
                background-color: #2C3E50;
                color: white;
                font-size: 14px;
                padding: 10px 20px;
                
                border-radius: 10px solid #16a085;
                
            }
            QPushButton:hover {
                background-color: #16a085;
                border: 1px solid #2C3E50;
            }
            QPushButton:pressed {
                background-color: #149174;
            }

            /* Inputs */
            QLineEdit, QComboBox, QDateEdit {
                background-color: #ffffff;
                padding: 8px;
                border-radius: 5px;
                border: 1px solid #ccc;
                font-size: 14px;
            }
            QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
                border: 1px solid #2C3E50;
            }

            /* Labels */
            QLabel {
                font-weight: bold;
                font-size: 14px;
                color: #2c3e50;
            }

            /* Tables */
            QTableWidget {
                border: 1px solid #ccc;
                font-size: 14px;
                color: #2c3e50;
                background-color: #ffffff;
            }
            QTableWidget::item {
               
            }
            QTableWidget::item:selected {
                background-color: #ffff;
                color: black;
            QTableWidget::horizontalHeader {
                background-color: #2C3E50;
                color: white;
                font-weight: bold;
                font-size: 14px;
            }
            QTableWidget::horizontalHeader::section {
                padding: 1px;
                border: none;
            }
            QTableWidget::verticalHeader {
                background-color: #ecf0f1;
                border: none;
            }

            /* Group Boxes */
            QGroupBox {
                border: 2px solid #2C3E50;
                border-radius: 5px;
                margin-top: 20px;
                font-weight: bold;
                background-color: #f7fafa;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
        """)

    # --------------------- Add Car Tab ---------------------
    def init_add_car_tab(self):
        """Tab to Add Cars to Rental System"""
        self.add_car_tab = QWidget()
        layout = QVBoxLayout(self.add_car_tab)

        # Group Box for Form
        form_group = QGroupBox("Add New Car")
        form_layout = QFormLayout()

        self.car_name_input = QLineEdit()
        self.car_name_input.setPlaceholderText("Enter car name here...")
        self.registration_number_input = QLineEdit()
        self.registration_number_input.setPlaceholderText("e.g. ABC-123")
        self.company_input = QLineEdit()
        self.company_input.setPlaceholderText("Company or Brand")
       
        form_layout.addRow(QLabel("Car Name:"), self.car_name_input)
        form_layout.addRow(QLabel("Registration Number:"), self.registration_number_input)
        form_layout.addRow(QLabel("Company:"), self.company_input)
        

        form_group.setLayout(form_layout)
        layout.addWidget(form_group)

        # Add Button
        self.add_car_button = QPushButton("Add Car")
        self.add_car_button.setIcon(QIcon('icons/add.png'))  # Ensure you have an icon
        self.add_car_button.setToolTip("Click to add a new car")
        self.add_car_button.clicked.connect(self.add_car)

        layout.addWidget(self.add_car_button, alignment=Qt.AlignRight)
        layout.addStretch()

        self.tabs.addTab(self.add_car_tab, "Add Car")

    def add_car(self):
        """Add a new car to the database."""
        car_name = self.car_name_input.text().strip()
        registration_number = self.registration_number_input.text().strip()
        company = self.company_input.text().strip()
        

        if not car_name or not registration_number or not company :
            self.show_error_message("All fields are required!")
            return

        # Check if registration number already exists
        existing_car = self.session.query(Car).filter_by(registration_number=registration_number).first()
        if existing_car:
            self.show_error_message("A car with this registration number already exists!")
            return

        # Add car to the database
        try:
            new_car = Car(
                name=car_name,
                registration_number=registration_number,
                company=company,
               
            )
            self.session.add(new_car)
            self.session.commit()
            self.show_info_message("Car added successfully!")
            self.clear_car_form()
            self.refresh_manage_cars_table()
            self.load_available_cars()
            self.load_report_cars()
        except SQLAlchemyError as e:
            self.session.rollback()
            self.show_error_message(f"Error adding car: {str(e)}")

    def clear_car_form(self):
        """Clear the add car form fields."""
        self.car_name_input.clear()
        self.registration_number_input.clear()
        self.company_input.clear()
       

    # --------------------- Manage Cars Tab ---------------------
    def init_manage_cars_tab(self):
        """Tab to Manage Existing Cars"""
        self.manage_cars_tab = QWidget()
        layout = QVBoxLayout(self.manage_cars_tab)

        # Group Box for Car Management
        manage_group = QGroupBox("Car Management")
        manage_group_layout = QVBoxLayout(manage_group)
        layout.addWidget(manage_group, stretch=1)

        # Search Layout
        search_group = QGroupBox("Search Cars")
        search_layout = QHBoxLayout(search_group)
        self.search_car_input = QLineEdit()
        self.search_car_input.setPlaceholderText("Search by Car Name or Registration Number")

        self.search_car_button = QPushButton("Search")
        self.search_car_button.setIcon(QIcon('icons/search.png'))  
        self.search_car_button.setToolTip("Click to search cars")
        self.search_car_button.clicked.connect(self.search_cars)

        self.refresh_cars_button = QPushButton("Refresh")
        self.refresh_cars_button.setIcon(QIcon('icons/refresh.png'))  
        self.refresh_cars_button.setToolTip("Refresh car list")
        self.refresh_cars_button.clicked.connect(self.load_manage_cars_tables)

        search_layout.addWidget(self.search_car_input)
        search_layout.addWidget(self.search_car_button)
        search_layout.addWidget(self.refresh_cars_button)

        # Table for Managing Cars
        self.manage_cars_table = QTableWidget()
        self.manage_cars_table.setColumnCount(5)
        self.manage_cars_table.setHorizontalHeaderLabels(
            ["ID", "Car Name", "Reg. Number", "Company",  "Actions"]
        )
        self.manage_cars_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.manage_cars_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.manage_cars_table.setEditTriggers(QTableWidget.NoEditTriggers)

        # Add to Layouts
        manage_group_layout.addWidget(search_group)
        manage_group_layout.addWidget(self.manage_cars_table)
        layout.addWidget(manage_group)
        layout.addStretch()

        self.load_manage_cars_tables()
        self.tabs.addTab(self.manage_cars_tab, "Manage Cars")
    def load_manage_cars_tables(self):
        """Load cars into the manage cars table."""

        cars = self.session.query(Car).all()

        self.manage_cars_table.setRowCount(0)
        for car in cars:
            row_position = self.manage_cars_table.rowCount()
            self.manage_cars_table.insertRow(row_position)

            self.manage_cars_table.setItem(row_position, 0, QTableWidgetItem(str(car.id)))
            self.manage_cars_table.setItem(row_position, 1, QTableWidgetItem(car.name))
            self.manage_cars_table.setItem(row_position, 2, QTableWidgetItem(car.registration_number))
            self.manage_cars_table.setItem(row_position, 3, QTableWidgetItem(car.company))

            # Create action layout and buttons within a loop for each car
            action_layout = QHBoxLayout()
            action_layout.setContentsMargins(0, 0, 0, 0)
            # Create labels for buttons
            edit_label = QLabel("Edit")
            delete_label = QLabel("Delete")

            # Create buttons with labels
            edit_button = QPushButton("Edit")
            edit_button.setFixedSize(80, 30)
            edit_button.setStyleSheet("background-color: #2C3E50; color: white; border-radius: 5px;")

            edit_button.setToolTip("Edit Car")
            edit_button.clicked.connect(lambda checked, c=car: self.edit_car_dialog(c))
            #edit_button.setDefault(True) 
            #edit_button.setFixedSize(25, 25)  # Set default button style

            delete_button = QPushButton("Delete")
            delete_button.setToolTip("Delete Car")
            delete_button.setStyleSheet("background-color: #e74c3c; color: white; border-radius: 5px;")
            delete_button.setFixedSize(80, 30)
            delete_button.clicked.connect(lambda checked, c=car: self.delete_car(c))
            #delete_button.setFixedSize(25, 25)
            # Add labels to buttons
            edit_button.setText(edit_label.text())
            delete_button.setText(delete_label.text())

            # Add buttons to layout
            action_layout.addWidget(edit_button)
            action_layout.addWidget(delete_button)

            # Center the buttons within the layout
            action_layout.setAlignment(Qt.AlignCenter)

            # Create a widget and set the layout
            action_widget = QWidget()
            action_widget.setLayout(action_layout)

            # Set the widget item in the table
            self.manage_cars_table.setCellWidget(row_position, 4, action_widget)
    def load_manage_cars_table(self, cars=None):
        """Load cars into the manage cars table."""
        if cars is None:
            cars = self.session.query(Car).all()

        self.manage_cars_table.setRowCount(0)
        for car in cars:
            row_position = self.manage_cars_table.rowCount()
            self.manage_cars_table.insertRow(row_position)

            self.manage_cars_table.setItem(row_position, 0, QTableWidgetItem(str(car.id)))
            self.manage_cars_table.setItem(row_position, 1, QTableWidgetItem(car.name))
            self.manage_cars_table.setItem(row_position, 2, QTableWidgetItem(car.registration_number))
            self.manage_cars_table.setItem(row_position, 3, QTableWidgetItem(car.company))
            
            

            # Actions: Edit / Delete
            action_layout = QHBoxLayout()
            edit_button = QPushButton()
            edit_button.setIcon(QIcon('icons/edit.png'))  
            edit_button.setToolTip("Edit Car")
            edit_button.clicked.connect(lambda checked, c=car: self.edit_car_dialog(c))

            delete_button = QPushButton()
            delete_button.setIcon(QIcon('icons/delete.png'))  
            delete_button.setToolTip("Delete Car")
            delete_button.clicked.connect(lambda checked, c=car: self.delete_car(c))

            action_layout.addWidget(edit_button)
            action_layout.addWidget(delete_button)
            action_layout.setAlignment(Qt.AlignCenter)

            action_widget = QWidget()
            action_widget.setLayout(action_layout)
            self.manage_cars_table.setCellWidget(row_position, 5, action_widget)

    def search_cars(self):
        """Search cars based on user input."""
        query = self.search_car_input.text().strip()
        if not query:
            self.show_error_message("Please enter a search query!")
            return

        cars = self.session.query(Car).filter(
            (Car.name.ilike(f"%{query}%")) |
            (Car.registration_number.ilike(f"%{query}%"))
        ).all()

        if not cars:
            self.show_info_message("No cars found matching the search criteria.")
        self.load_manage_cars_table(cars)

    def edit_car_dialog(self, car):
        """Open a dialog to edit car details."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Edit Car")
        dialog.setModal(True)
        dialog.setFixedSize(400, 300)

        layout = QVBoxLayout(dialog)
        form_layout = QFormLayout()

        car_name_input = QLineEdit(car.name)
        registration_number_input = QLineEdit(car.registration_number)
        company_input = QLineEdit(car.company)

        

        form_layout.addRow(QLabel("Car Name:"), car_name_input)
        form_layout.addRow(QLabel("Registration Number:"), registration_number_input)
        form_layout.addRow(QLabel("Company:"), company_input)
        

        layout.addLayout(form_layout)

        # Buttons
        button_layout = QHBoxLayout()
        save_button = QPushButton("Save")
        save_button.setIcon(QIcon('icons/save.png'))  
        save_button.clicked.connect(lambda: self.save_car_changes(
            car, car_name_input, registration_number_input, company_input,dialog
        ))
        cancel_button = QPushButton("Cancel")
        cancel_button.setIcon(QIcon('icons/cancel.png'))  
        cancel_button.clicked.connect(dialog.reject)

        button_layout.addStretch()
        button_layout.addWidget(save_button)
        button_layout.addWidget(cancel_button)
        layout.addLayout(button_layout)

        dialog.exec_()

    def save_car_changes(self, car, name_input, reg_input, company_input,  dialog):
        """Save changes made to a car."""
        name = name_input.text().strip()
        reg_number = reg_input.text().strip()
        company = company_input.text().strip()
       

        if not name or not reg_number or not company :
            self.show_error_message("All fields are required!")
            return

        # Check if registration number is being changed to one that already exists
        existing_car = self.session.query(Car).filter(
            Car.registration_number == reg_number, Car.id != car.id
        ).first()
        if existing_car:
            self.show_error_message("Another car with this registration number already exists!")
            return

        try:
            car.name = name
            car.registration_number = reg_number
            car.company = company
            
            self.session.commit()
            self.show_info_message("Car details updated successfully!")
            dialog.accept()
            self.refresh_manage_cars_table()
            self.load_available_cars()
            self.load_report_cars()
        except SQLAlchemyError as e:
            self.session.rollback()
            self.show_error_message(f"Error updating car: {str(e)}")

    def delete_car(self, car):
        """Delete a car from the database."""
        reply = QMessageBox.question(
            self, 'Confirm Deletion',
            f"Are you sure you want to delete the car '{car.name}'?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            try:
                # Check if the car is currently rented
                

                self.session.delete(car)
                self.session.commit()
                self.show_info_message("Car deleted successfully!")
                self.refresh_manage_cars_table()
                self.load_available_cars()
                self.load_report_cars()
            except SQLAlchemyError as e:
                self.session.rollback()
                self.show_error_message(f"Error deleting car: {str(e)}")

    def refresh_manage_cars_table(self):
        """Refresh the manage cars table with all cars."""
        self.load_manage_cars_tables()

    # --------------------- Rent Car Tab ---------------------
    def init_rent_car_tab(self):
        """Tab to Add Rent Transactions"""
        self.rent_car_tab = QWidget()
        layout = QVBoxLayout(self.rent_car_tab)

        # Group Box for Form
        form_group = QGroupBox("Rent a Car")
        form_layout = QFormLayout()

        # Car Selection and Refresh Button
        car_selection_layout = QHBoxLayout()
        self.rent_car_select = QComboBox()
        self.load_available_cars()  # Load cars initially
        self.refresh_available_cars_btn = QPushButton("Refresh Available Cars")
        self.refresh_available_cars_btn.setIcon(QIcon('icons/refresh.png'))
        self.refresh_available_cars_btn.setToolTip("Refresh the list of available cars")
        self.refresh_available_cars_btn.clicked.connect(self.load_available_cars)

        car_selection_layout.addWidget(self.rent_car_select)
        car_selection_layout.addWidget(self.refresh_available_cars_btn)

        self.rent_customer_name_input = QLineEdit()
        self.rent_customer_name_input.setPlaceholderText("Full name of the customer")
        self.rent_location_from_input = QLineEdit()
        self.rent_location_from_input.setPlaceholderText("Pickup location")
        self.rent_location_to_input = QLineEdit()
        self.rent_location_to_input.setPlaceholderText("Destination location")
        self.rent_customer_id_input = QLineEdit()
        self.rent_customer_id_input.setPlaceholderText("e.g. CNIC / License Number")

        self.rent_start_date_input = QDateEdit(QDate.currentDate())
        self.rent_start_date_input.setCalendarPopup(True)
        self.rent_end_date_input = QDateEdit(QDate.currentDate())
        self.rent_end_date_input.setCalendarPopup(True)

        # Make profit field editable so user can override the auto-calculation
        self.rent_profit_input = QLineEdit()
        self.rent_profit_input.setPlaceholderText("Auto-calculated, can be overridden")

        

        # Add rows to form
        form_layout.addRow(QLabel("Select Car:"), car_selection_layout)
        form_layout.addRow(QLabel("Customer Name:"), self.rent_customer_name_input)
        form_layout.addRow(QLabel("From Location:"), self.rent_location_from_input)
        form_layout.addRow(QLabel("To Location:"), self.rent_location_to_input)
        form_layout.addRow(QLabel("Customer ID:"), self.rent_customer_id_input)
        form_layout.addRow(QLabel("Rental Start Date:"), self.rent_start_date_input)
        form_layout.addRow(QLabel("Rental End Date:"), self.rent_end_date_input)
        form_layout.addRow(QLabel("Profit Earned:"), self.rent_profit_input)

        form_group.setLayout(form_layout)
        layout.addWidget(form_group)

        # Add Rental Button
        self.add_rental_button = QPushButton("Add Rental")
        self.add_rental_button.setIcon(QIcon('icons/rent.png'))  
        self.add_rental_button.setToolTip("Confirm the rental transaction")
        self.add_rental_button.clicked.connect(self.add_rental)
        layout.addWidget(self.add_rental_button, alignment=Qt.AlignRight)

        layout.addStretch()
        self.tabs.addTab(self.rent_car_tab, "Rent Car")

    def load_available_cars(self):
        """Load available cars into the rent car dropdown."""
        self.rent_car_select.clear()
        available_cars = self.session.query(Car).all()
        if not available_cars:
            self.rent_car_select.addItem("No cars available", -1)
        else:
            for car in available_cars:
                self.rent_car_select.addItem(f"{car.name} ({car.registration_number})", car.id)

    
    def add_rental(self):
        """Add a new rental transaction."""
        car_id = self.rent_car_select.currentData()
        if car_id == -1:
            self.show_error_message("No available cars to rent.")
            return

        customer_name = self.rent_customer_name_input.text().strip()
        location_from = self.rent_location_from_input.text().strip()
        location_to = self.rent_location_to_input.text().strip()
        customer_id = self.rent_customer_id_input.text().strip()
        rental_start_date = self.rent_start_date_input.date().toPyDate()
        rental_end_date = self.rent_end_date_input.date().toPyDate()
        profit = self.rent_profit_input.text().strip()

        if not customer_name or not location_from or not location_to or not customer_id or not profit:
            self.show_error_message("All fields are required!")
            return

        if rental_end_date < rental_start_date:
            self.show_error_message("Rental end date cannot be before start date!")
            return

        try:
            profit = float(profit)
        except ValueError:
            self.show_error_message("Profit must be a valid number!")
            return

        # Fetch the selected car
        car = self.session.query(Car).get(car_id)
        if not car:
            self.show_error_message("Selected car does not exist!")
            return


        # Create rental transaction
        try:
            rental = CarRental(
                car_id=car_id,
                customer_name=customer_name,
                location_from=location_from,
                location_to=location_to,
                customer_id_card_number=customer_id,
                rental_start_date=rental_start_date,
                rental_end_date=rental_end_date,
                profit_earned=profit,
               
            )
            self.session.add(rental)

           
            

            self.session.commit()
            self.show_info_message("Car rented successfully!")
            self.clear_rental_form()
            self.load_available_cars()
            self.refresh_rental_history_table()
            self.refresh_manage_cars_table()
            self.load_report_cars()
        except SQLAlchemyError as e:
            self.session.rollback()
            self.show_error_message(f"Error adding rental: {str(e)}")

    def clear_rental_form(self):
        """Clear the add rental form fields."""
        self.rent_car_select.setCurrentIndex(0)
        self.rent_customer_name_input.clear()
        self.rent_location_from_input.clear()
        self.rent_location_to_input.clear()
        self.rent_customer_id_input.clear()
        self.rent_start_date_input.setDate(QDate.currentDate())
        self.rent_end_date_input.setDate(QDate.currentDate())
        self.rent_profit_input.clear()

    # --------------------- Rental History Tab ---------------------
    def init_rental_history_tab(self):
        """Tab to View Rental History"""
        self.rental_history_tab = QWidget()
        layout = QVBoxLayout(self.rental_history_tab)

        # Search and Filter Layout
        filter_layout = QHBoxLayout()
        self.history_filter_car = QComboBox()
        self.history_filter_car.addItem("All Cars", -1)
        cars = self.session.query(Car).all()
        for car in cars:
            self.history_filter_car.addItem(f"{car.name} ({car.registration_number})", car.id)

        self.history_filter_start_date = QDateEdit(QDate.currentDate().addMonths(-1))
        self.history_filter_start_date.setCalendarPopup(True)
        self.history_filter_end_date = QDateEdit(QDate.currentDate())
        self.history_filter_end_date.setCalendarPopup(True)

        self.history_filter_button = QPushButton("Apply Filter")
        self.history_filter_button.setIcon(QIcon('icons/filter.png'))  
        self.history_filter_button.setToolTip("Filter rental history by car and date range")
        self.history_filter_button.clicked.connect(self.filter_rental_history)

        self.export_csv_button = QPushButton("Export to CSV")
        self.export_csv_button.setIcon(QIcon('icons/export.png'))  
        self.export_csv_button.setToolTip("Export current rental history to CSV")
        self.export_csv_button.clicked.connect(self.export_rental_history_csv)

        filter_layout.addWidget(QLabel("Car:"))
        filter_layout.addWidget(self.history_filter_car)
        filter_layout.addWidget(QLabel("Start Date:"))
        filter_layout.addWidget(self.history_filter_start_date)
        filter_layout.addWidget(QLabel("End Date:"))
        filter_layout.addWidget(self.history_filter_end_date)
        filter_layout.addWidget(self.history_filter_button)
        filter_layout.addWidget(self.export_csv_button)

        layout.addLayout(filter_layout)

        # Table for Rental History
        self.rental_history_table = QTableWidget()
        self.rental_history_table.setColumnCount(6)
        self.rental_history_table.setHorizontalHeaderLabels(
            ["ID", "Car Name", "Customer Name", "Start Date", "End Date", "Profit Earned"]
        )
        self.rental_history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.rental_history_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.rental_history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.rental_history_table.setSortingEnabled(True)
        layout.addWidget(self.rental_history_table)

        # Load data
        self.load_rental_history_table()
        layout.addStretch()

        self.tabs.addTab(self.rental_history_tab, "Rental History")

    def load_rental_history_table(self, rentals=None):
        """Load rental history into the table."""
        if rentals is None:
            rentals = self.session.query(CarRental).order_by(CarRental.rental_start_date.desc()).all()

        self.rental_history_table.setRowCount(0)
        for rental in rentals:
            row_position = self.rental_history_table.rowCount()
            self.rental_history_table.insertRow(row_position)
            car = self.session.query(Car).filter_by(id=rental.car_id).first()
            self.rental_history_table.setItem(row_position, 0, QTableWidgetItem(str(rental.id)))
            self.rental_history_table.setItem(row_position, 1, QTableWidgetItem(car.name))
            self.rental_history_table.setItem(row_position, 2, QTableWidgetItem(rental.customer_name))
            self.rental_history_table.setItem(
                row_position, 3,
                QTableWidgetItem(rental.rental_start_date.strftime("%Y-%m-%d"))
            )
            end_date = rental.rental_end_date.strftime("%Y-%m-%d") if rental.rental_end_date else "N/A"
            self.rental_history_table.setItem(row_position, 4, QTableWidgetItem(end_date))

            profit_str = f"{rental.profit_earned:.2f}" if rental.profit_earned else "0.00"
            self.rental_history_table.setItem(row_position, 5, QTableWidgetItem(profit_str))
           

    def filter_rental_history(self):
        """Filter rental history based on selected criteria."""
        car_id = self.history_filter_car.currentData()
        start_date = self.history_filter_start_date.date().toPyDate()
        end_date = self.history_filter_end_date.date().toPyDate()

        query = self.session.query(CarRental).filter(
            CarRental.rental_start_date >= start_date,
            CarRental.rental_end_date <= end_date
        )

        if car_id != -1:
            query = query.filter(CarRental.car_id == car_id)

        rentals = query.order_by(CarRental.rental_start_date.desc()).all()
        self.load_rental_history_table(rentals)

    def export_rental_history_csv(self):
        """Export rental history to a CSV file."""
        path, _ = QFileDialog.getSaveFileName(self, "Save CSV", "", "CSV Files (*.csv)")
        if not path:
            return

        try:
            with open(path, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                headers = ["ID", "Car Name", "Customer Name", "Start Date", "End Date", "Profit Earned"]
                writer.writerow(headers)

                for row in range(self.rental_history_table.rowCount()):
                    row_data = []
                    for column in range(self.rental_history_table.columnCount()):
                        item = self.rental_history_table.item(row, column)
                        row_data.append(item.text() if item else "")
                    writer.writerow(row_data)

            self.show_info_message("Rental history exported successfully!")
        except Exception as e:
            self.show_error_message(f"Error exporting CSV: {str(e)}")

    def refresh_rental_history_table(self):
        """Refresh the rental history table."""
        self.load_rental_history_table()

    # --------------------- Reports Tab ---------------------
    def init_reports_tab(self):
        """Tab to Generate Reports"""
        self.reports_tab = QWidget()
        layout = QVBoxLayout(self.reports_tab)

        # Group Box for Report Filters
        filter_group = QGroupBox("Generate Profit Report")
        filter_layout = QFormLayout()

        self.report_car_select = QComboBox()
        self.load_report_cars()

        self.report_start_date = QDateEdit(QDate.currentDate().addMonths(-1))
        self.report_start_date.setCalendarPopup(True)
        self.report_end_date = QDateEdit(QDate.currentDate())
        self.report_end_date.setCalendarPopup(True)

        filter_layout.addRow(QLabel("Select Car:"), self.report_car_select)
        filter_layout.addRow(QLabel("Start Date:"), self.report_start_date)
        filter_layout.addRow(QLabel("End Date:"), self.report_end_date)

        filter_group.setLayout(filter_layout)
        layout.addWidget(filter_group)

        # Generate Report Button
        self.generate_report_button = QPushButton("Generate Report")
        self.generate_report_button.setIcon(QIcon('icons/report.png'))  
        self.generate_report_button.setToolTip("Generate profit report for selected criteria")
        self.generate_report_button.clicked.connect(self.generate_profit_report)
        layout.addWidget(self.generate_report_button, alignment=Qt.AlignRight)

        # Report Display Area
        self.report_display = QTableWidget()
        self.report_display.setColumnCount(4)
        self.report_display.setHorizontalHeaderLabels(
            ["Car Name", "Total Rentals", "Total Profit", "Average Profit per Rental"]
        )
        self.report_display.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.report_display.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.report_display)

        layout.addStretch()
        self.tabs.addTab(self.reports_tab, "Reports")

    def load_report_cars(self):
        """Load cars into the report car dropdown."""
        self.report_car_select.clear()
        self.report_car_select.addItem("All Cars", -1)
        cars = self.session.query(Car).all()
        for car in cars:
            self.report_car_select.addItem(f"{car.name} ({car.registration_number})", car.id)

    def generate_profit_report(self):
        """Generate profit report based on selected criteria."""
        car_id = self.report_car_select.currentData()
        start_date = self.report_start_date.date().toPyDate()
        end_date = self.report_end_date.date().toPyDate()

        query = self.session.query(
            Car.name,
            func.count(CarRental.id).label('total_rentals'),
            func.sum(CarRental.profit_earned).label('total_profit'),
            func.avg(CarRental.profit_earned).label('avg_profit')
        ).join(CarRental, Car.id == CarRental.car_id).filter(
            CarRental.rental_start_date >= start_date,
            CarRental.rental_end_date <= end_date
        )

        if car_id != -1:
            query = query.filter(Car.id == car_id)

        query = query.group_by(Car.name)
        results = query.all()

        self.report_display.setRowCount(0)
        for result in results:
            row_position = self.report_display.rowCount()
            self.report_display.insertRow(row_position)

            self.report_display.setItem(row_position, 0, QTableWidgetItem(result[0]))
            self.report_display.setItem(row_position, 1, QTableWidgetItem(str(result[1])))

            total_profit = f"{result[2]:.2f}" if result[2] else "0.00"
            avg_profit = f"{result[3]:.2f}" if result[3] else "0.00"
            self.report_display.setItem(row_position, 2, QTableWidgetItem(total_profit))
            self.report_display.setItem(row_position, 3, QTableWidgetItem(avg_profit))

        if not results:
            self.show_info_message("No data found for the selected criteria.")

    # --------------------- Utility Methods ---------------------
    def show_info_message(self, message):
        """Show a success message box."""
        QMessageBox.information(self, "Information", message)

    def show_error_message(self, message):
        """Show an error message box."""
        QMessageBox.critical(self, "Error", message)

    # --------------------- Override Close Event ---------------------
    def closeEvent(self, event):
        """Handle the close event to ensure session is closed."""
        self.session.close()
        event.accept()


