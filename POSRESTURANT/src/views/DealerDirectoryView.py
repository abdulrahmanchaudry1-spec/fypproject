from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem, QAbstractItemView,QHeaderView,
    QPushButton, QLabel, QLineEdit, QFormLayout, QGroupBox, QTextEdit, QComboBox, QDialog, QMessageBox
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
from models import DealerDirectory  # Import your model here

class DealerDirectoryView(QWidget):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session
        self.init_ui()

    def init_ui(self):
        """Initialize the Dealer Directory UI."""
        self.setWindowTitle("Dealer Directory")
        self.setMinimumWidth(900)
        self.setStyleSheet("""
            QWidget {
                background-color: #f7f9fc;
                font-family: Arial, sans-serif;
                color: #333;
            }
            QLabel {
                color: #444;
                font-size: 14px;
            }
            QLineEdit, QTextEdit, QComboBox, QDateEdit {
                padding: 10px;
                border: 1px solid #ccc;
                border-radius: 6px;
                background-color: #fff;
                font-size: 14px;
            }
            QPushButton {
                padding: 8px 16px;
                border-radius: 6px;
                background-color: #2C3E50;
                color: white;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #4682B4;
            }
            QTableWidget {
                background-color: #ffffff;
                gridline-color: #dee2e6;
                font-size: 14px;
                border: 1px solid #ccc;
            }
            QHeaderView::section {
                background-color: #343a40;
                color: white;
                padding: 8px;
                font-size: 14px;
                border: 1px solid #ddd;
            }
            QTableWidget::item:selected {
                background-color: #d1ecf1;
                color: #0c5460;
            }
            QGroupBox {
                border: 1px solid #ccc;
                border-radius: 10px;
                margin-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 0 5px;
                font-size: 16px;
                font-weight: bold;
            }
        """)

        layout = QVBoxLayout(self)

        # Header Section
        header_layout = QVBoxLayout()

        # Dealer Directory Info Section
        directory_label = QLabel("Dealer Directory")
        directory_label.setFont(QFont("Arial", 24, QFont.Bold))
        directory_label.setAlignment(Qt.AlignLeft)
        header_layout.addWidget(directory_label)

        layout.addLayout(header_layout)

        # Filter, Add New Entry, and Refresh Button
        filter_group = QGroupBox("Filters")
        filter_layout = QHBoxLayout()

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by name or phone...")
        self.search_input.textChanged.connect(self.filter_directory)

        filter_layout.addWidget(self.search_input)

        add_entry_button = QPushButton("Add Entry")
        add_entry_button.setToolTip("Add a new entry to the directory.")
        add_entry_button.clicked.connect(self.add_entry)
        filter_layout.addWidget(add_entry_button)

        refresh_button = QPushButton("Refresh")
        refresh_button.setToolTip("Refresh the directory data.")
        refresh_button.clicked.connect(self.load_directory)
        filter_layout.addWidget(refresh_button)

        filter_group.setLayout(filter_layout)
        layout.addWidget(filter_group)

        # Dealer Directory Table
        self.directory_table = QTableWidget()
        self.directory_table.setColumnCount(6)
        self.directory_table.setHorizontalHeaderLabels(['Name', 'Phone', 'Dealer Type', 'Location', 'Contact Person', 'Contact Info'])
        self.directory_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.directory_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        self.directory_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.directory_table)

        # Initially load directory data
        self.load_directory()

    def add_entry(self):
        """Open the dialog to add a new dealer entry."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Add New Dealer Entry")
        dialog.setModal(True)
        dialog.setFixedSize(400, 500)
        layout = QVBoxLayout(dialog)

        # Form for Entry Details
        form_group = QGroupBox("Entry Details")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        self.name_input = QLineEdit()
        self.phone_input = QLineEdit()
        self.dealer_type_input = QComboBox()
        self.dealer_type_input.addItems(["Car Dealer", "Truck Dealer", "Parts Supplier", "Other"])
        self.location_input = QLineEdit()
        self.contact_person_input = QLineEdit()
        self.contact_info_input = QLineEdit()

        form_layout.addRow(QLabel("Name:"), self.name_input)
        form_layout.addRow(QLabel("Phone Number:"), self.phone_input)
        form_layout.addRow(QLabel("Dealer Type:"), self.dealer_type_input)
        form_layout.addRow(QLabel("Location:"), self.location_input)
        form_layout.addRow(QLabel("Contact Person:"), self.contact_person_input)
        form_layout.addRow(QLabel("Contact Info:"), self.contact_info_input)

        layout.addWidget(form_group)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("Save")
        btn_save.clicked.connect(lambda: self.save_entry(dialog))
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(dialog.reject)

        btn_layout.addStretch()
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_cancel)

        layout.addLayout(btn_layout)

        dialog.exec_()

    def save_entry(self, dialog):
        """Save the new dealer entry to the database."""
        try:
            name = self.name_input.text().strip()
            phone = self.phone_input.text().strip()
            dealer_type = self.dealer_type_input.currentText()
            location = self.location_input.text().strip()
            contact_person = self.contact_person_input.text().strip()
            contact_info = self.contact_info_input.text().strip()

            if not name or not phone:
                raise ValueError("Name and Phone Number are required.")

            # Create a new dealer entry and save it to the database
            new_dealer = DealerDirectory(
                name=name,
                phone_number=phone,
                dealer_type=dealer_type,
                location=location,
                contact_person=contact_person,
                contact_info=contact_info
            )

            self.session.add(new_dealer)
            self.session.commit()

            QMessageBox.information(self, "Success", "Dealer entry added successfully.")
            dialog.accept()
            self.load_directory()  # Refresh the table after saving the entry

        except ValueError as ve:
            QMessageBox.warning(self, "Input Error", str(ve))
        except Exception as e:
            self.session.rollback()
            QMessageBox.critical(self, "Error", f"An error occurred: {e}")

    def filter_directory(self):
        """Filter entries based on the search input."""
        search_text = self.search_input.text().lower()
        for row in range(self.directory_table.rowCount()):
            match = False
            # Extract data from each row
            name = self.directory_table.item(row, 0).text().lower()
            phone = self.directory_table.item(row, 1).text().lower()
            dealer_type = self.directory_table.item(row, 2).text().lower()
            location = self.directory_table.item(row, 3).text().lower()

            if (search_text in name) or (search_text in phone) or (search_text in dealer_type) or (search_text in location):
                match = True

            self.directory_table.setRowHidden(row, not match)

    def load_directory(self):
        """Load existing dealer entries from the database."""
        try:
            # Query all entries from the dealer_directory table
            entries = self.session.query(DealerDirectory).all()

            self.directory_table.setRowCount(0)  # Clear existing rows in the table

            # Loop through the entries and display them in the table
            for entry in entries:
                row = self.directory_table.rowCount()
                self.directory_table.insertRow(row)
                self.directory_table.setItem(row, 0, QTableWidgetItem(entry.name))
                self.directory_table.setItem(row, 1, QTableWidgetItem(entry.phone_number))
                self.directory_table.setItem(row, 2, QTableWidgetItem(entry.dealer_type))
                self.directory_table.setItem(row, 3, QTableWidgetItem(entry.location if entry.location else ''))
                self.directory_table.setItem(row, 4, QTableWidgetItem(entry.contact_person if entry.contact_person else ''))
                self.directory_table.setItem(row, 5, QTableWidgetItem(entry.contact_info if entry.contact_info else ''))

        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load dealer entries: {e}")
            print(f"Error loading data: {e}")


