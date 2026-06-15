import logging
import csv
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLineEdit, QLabel, QMessageBox, QFormLayout, QFileDialog, QHeaderView
)
from PyQt5.QtCore import Qt,pyqtSignal
from models import SessionLocal, Shelf

logger = logging.getLogger(__name__)

class ShelfView(QWidget):
    """Enhanced Shelf Management View."""

    def __init__(self, session=None, parent=None):
        super().__init__(parent)
        self.session = session or SessionLocal()
        self.parent = parent

        self.setWindowTitle("Shelf Management")
        self.setMinimumSize(900, 600)
        self.setStyleSheet(self._styles())

        self.init_ui()
        self.load_shelves()

    def _styles(self):
        """Define the application-wide styles."""
        return """
            QWidget {
                background-color: #f4f6f9;
                font-family: Arial, sans-serif;
            }
            QLabel {
                font-size: 16px;
                font-weight: bold;
                color: #333;
            }
            QLineEdit {
                padding: 8px;
                border: 1px solid #ccc;
                border-radius: 4px;
                font-size: 14px;
            }
            QPushButton {
                padding: 8px 12px;
                border-radius: 4px;
                font-size: 14px;
                font-weight: bold;
                color: white;
                background-color: #2C3E50;
            }
            QPushButton:hover {
                background-color: #005a9e;
            }
            QTableWidget {
                background-color: white;
                border: 1px solid #ddd;
                font-size: 14px;
            }
            QHeaderView::section {
                background-color: #2C3E50;
                color: white;
                font-size: 14px;
                padding: 5px;
                border: none;
            }
        """

    def init_ui(self):
        """Initialize the user interface."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        # Header
        header = QLabel("Shelf Management")
        header.setAlignment(Qt.AlignCenter)
        header.setStyleSheet("font-size: 24px; font-weight: bold;")
        layout.addWidget(header)

        # Search Bar
        search_layout = QHBoxLayout()
        search_label = QLabel("Search:")
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Enter shelf location code or description...")
        self.search_input.textChanged.connect(self.search_shelves)
        search_layout.addWidget(search_label)
        search_layout.addWidget(self.search_input)
        layout.addLayout(search_layout)

        # Table for displaying shelves
        self.shelf_table = QTableWidget()
        self.shelf_table.setColumnCount(3)
        self.shelf_table.setHorizontalHeaderLabels(["ID", "Location Code", "Description"])
        self.shelf_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.shelf_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.shelf_table.setSortingEnabled(True)
        self.shelf_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.shelf_table.itemSelectionChanged.connect(self.populate_form)
        layout.addWidget(self.shelf_table)

        # Form for adding/updating shelves
        form_layout = QFormLayout()
        self.location_code_input = QLineEdit()
        self.description_input = QLineEdit()
        form_layout.addRow("Location Code:", self.location_code_input)
        form_layout.addRow("Description:", self.description_input)
        layout.addLayout(form_layout)

        # Buttons for actions
        button_layout = QHBoxLayout()
        self.add_button = QPushButton("Add Shelf")
        self.update_button = QPushButton("Update Shelf")
        self.delete_button = QPushButton("Delete Selected")
        self.import_button = QPushButton("Import from CSV")
        self.export_button = QPushButton("Export to CSV")

        self.add_button.clicked.connect(self.add_shelf)
        self.update_button.clicked.connect(self.update_shelf)
        self.delete_button.clicked.connect(self.delete_shelf)
        self.import_button.clicked.connect(self.import_csv)
        self.export_button.clicked.connect(self.export_csv)

        button_layout.addWidget(self.add_button)
        button_layout.addWidget(self.update_button)
        button_layout.addWidget(self.delete_button)
        button_layout.addStretch()
        button_layout.addWidget(self.import_button)
        button_layout.addWidget(self.export_button)
        layout.addLayout(button_layout)
        data_changed = pyqtSignal()
    def load_shelves(self):
        """Load shelves from the database and display them in the table."""
        try:
            self.shelf_table.setRowCount(0)  # Clear the table
            shelves = self.session.query(Shelf).all()
            for shelf in shelves:
                self.add_shelf_to_table(shelf)
        except Exception as e:
            logger.exception(f"Error loading shelves: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred while loading shelves:\n{e}")

    def add_shelf_to_table(self, shelf):
        """Add a shelf entry to the table."""
        row_position = self.shelf_table.rowCount()
        self.shelf_table.insertRow(row_position)
        self.shelf_table.setItem(row_position, 0, QTableWidgetItem(str(shelf.id)))
        self.shelf_table.setItem(row_position, 1, QTableWidgetItem(shelf.location_code))
        self.shelf_table.setItem(row_position, 2, QTableWidgetItem(shelf.description or ""))

    def search_shelves(self, text):
        """Filter shelves based on search input."""
        for row in range(self.shelf_table.rowCount()):
            location_code_item = self.shelf_table.item(row, 1)  # Location Code column
            description_item = self.shelf_table.item(row, 2)    # Description column
            match = (
                text.lower() in location_code_item.text().lower() or
                text.lower() in description_item.text().lower()
            )
            self.shelf_table.setRowHidden(row, not match)

    def add_shelf(self):
        """Add a new shelf to the database."""
        location_code = self.location_code_input.text().strip()
        description = self.description_input.text().strip()

        if not location_code:
            QMessageBox.warning(self, "Validation Error", "Location Code is required.")
            return

        try:
            existing = self.session.query(Shelf).filter(Shelf.location_code.ilike(location_code)).first()
            if existing:
                QMessageBox.warning(self, "Duplicate Entry", "A shelf with this location code already exists.")
                return

            new_shelf = Shelf(location_code=location_code, description=description)
            self.session.add(new_shelf)
            self.session.commit()

            QMessageBox.information(self, "Success", "Shelf added successfully.")
            self.add_shelf_to_table(new_shelf)
            self.clear_form()
            
        except Exception as e:
            self.session.rollback()
            logger.exception(f"Error adding shelf: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred while adding the shelf:\n{e}")

    def update_shelf(self):
        """Update the selected shelf in the database."""
        selected_row = self.shelf_table.currentRow()
        if selected_row == -1:
            QMessageBox.warning(self, "Selection Error", "Please select a shelf to update.")
            return

        shelf_id = int(self.shelf_table.item(selected_row, 0).text())
        shelf = self.session.query(Shelf).get(shelf_id)
        if not shelf:
            QMessageBox.critical(self, "Error", "Selected shelf does not exist.")
            return

        location_code = self.location_code_input.text().strip()
        description = self.description_input.text().strip()

        if not location_code:
            QMessageBox.warning(self, "Validation Error", "Location Code is required.")
            return

        try:
            existing = self.session.query(Shelf).filter(
                Shelf.location_code.ilike(location_code),
                Shelf.id != shelf_id
            ).first()
            if existing:
                QMessageBox.warning(self, "Duplicate Entry", "Another shelf with this location code already exists.")
                return

            shelf.location_code = location_code
            shelf.description = description
            self.session.commit()

            QMessageBox.information(self, "Success", "Shelf updated successfully.")
            self.load_shelves()
            self.clear_form()
        except Exception as e:
            self.session.rollback()
            logger.exception(f"Error updating shelf: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred while updating the shelf:\n{e}")

    def delete_shelf(self):
        """Delete the selected shelf from the database."""
        selected_row = self.shelf_table.currentRow()
        if selected_row == -1:
            QMessageBox.warning(self, "Selection Error", "Please select a shelf to delete.")
            return

        shelf_id = int(self.shelf_table.item(selected_row, 0).text())
        shelf = self.session.query(Shelf).get(shelf_id)
        if not shelf:
            QMessageBox.critical(self, "Error", "Selected shelf does not exist.")
            return

        confirm = QMessageBox.question(
            self, "Confirm Deletion",
            f"Are you sure you want to delete the shelf '{shelf.location_code}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            try:
                self.session.delete(shelf)
                self.session.commit()

                QMessageBox.information(self, "Success", "Shelf deleted successfully.")
                self.load_shelves()
                self.clear_form()
            except Exception as e:
                self.session.rollback()
                logger.exception(f"Error deleting shelf: {e}")
                QMessageBox.critical(self, "Error", f"An error occurred while deleting the shelf:\n{e}")

    def import_csv(self):
        """Import shelves from a CSV file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Import Shelves from CSV", "", "CSV Files (*.csv)"
        )
        if not file_path:
            return

        try:
            with open(file_path, newline='', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                count = 0
                for row in reader:
                    location_code = row.get('Location Code', '').strip()
                    description = row.get('Description', '').strip()

                    if not location_code:
                        continue

                    existing = self.session.query(Shelf).filter(Shelf.location_code.ilike(location_code)).first()
                    if existing:
                        continue

                    new_shelf = Shelf(location_code=location_code, description=description)
                    self.session.add(new_shelf)
                    count += 1

                self.session.commit()

                QMessageBox.information(
                    self, "Import Successful",
                    f"Successfully imported {count} shelves from the CSV file."
                )
                self.load_shelves()
        except Exception as e:
            self.session.rollback()
            logger.exception(f"Error importing shelves from CSV: {e}")
            QMessageBox.critical(self, "Import Error", f"An error occurred while importing shelves:\n{e}")

    def export_csv(self):
        """Export shelves to a CSV file."""
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Export Shelves to CSV", "", "CSV Files (*.csv)"
        )
        if not file_path:
            return

        try:
            with open(file_path, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['ID', 'Location Code', 'Description']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()

                shelves = self.session.query(Shelf).all()
                for shelf in shelves:
                    writer.writerow({
                        'ID': shelf.id,
                        'Location Code': shelf.location_code,
                        'Description': shelf.description or ""
                    })

            QMessageBox.information(
                self, "Export Successful",
                f"Successfully exported {len(shelves)} shelves to the CSV file."
            )
        except Exception as e:
            logger.exception(f"Error exporting shelves to CSV: {e}")
            QMessageBox.critical(self, "Export Error", f"An error occurred while exporting shelves:\n{e}")

    def populate_form(self):
        """Populate the form with the selected shelf's data."""
        selected_row = self.shelf_table.currentRow()
        if selected_row != -1:
            self.location_code_input.setText(self.shelf_table.item(selected_row, 1).text())
            self.description_input.setText(self.shelf_table.item(selected_row, 2).text())
        else:
            self.clear_form()

    def clear_form(self):
        """Clear the input fields."""
        self.location_code_input.clear()
        self.description_input.clear()
        self.shelf_table.clearSelection()


