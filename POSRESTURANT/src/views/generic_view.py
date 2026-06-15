# src/views/formulation_view.py

import logging
import csv
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLineEdit, QLabel, QMessageBox, QFormLayout, QFileDialog,
    QHeaderView, QGroupBox, QSpacerItem, QSizePolicy, QStyle, QDialog
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon
from models import SessionLocal, Formulation

# Define primary color used throughout the application
COLOR_PRIMARY = "#2C3E50"

# Define secondary color
COLOR_SECONDARY = "#2ecc71"

# Define accent color
COLOR_ACCENT = "#9b59b6"

# Define background color for the application
COLOR_BACKGROUND = "#ecf0f1"

# Define text color
COLOR_TEXT = "#2c3e50"

logger = logging.getLogger(__name__)


class FormulationView(QWidget):
    """View for managing formulations in the POS system."""

    def __init__(self, session=None, parent=None):
        """
        Initialize the FormulationView.

        :param session: SQLAlchemy session object.
        :param parent: Parent widget, typically MainWindow.
        """
        super().__init__(parent)
        self.session = session or SessionLocal()
        self.parent = parent
        self.setWindowIcon(QIcon('src/views/pics/ur.ico'))
        self.setWindowTitle("Formulation Management")
        self.setMinimumSize(900, 600)
        self.init_ui()
        self.load_formulations()

    def init_ui(self):
        """Initialize the user interface."""
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {COLOR_BACKGROUND};
                color: {COLOR_TEXT};
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            }}
            QLabel {{
                color: {COLOR_TEXT};
            }}
            QLineEdit {{
                padding: 8px;
                border: 1px solid {COLOR_PRIMARY};
                border-radius: 4px;
                background-color: #FFFFFF;
            }}
            QPushButton {{
                padding: 8px 16px;
                border: none;
                border-radius: 4px;
                background-color: {COLOR_PRIMARY};
                color: #FFFFFF;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {COLOR_SECONDARY};
            }}
            QTableWidget {{
                background-color: #FFFFFF;
                gridline-color: {COLOR_PRIMARY};
                border: 1px solid {COLOR_PRIMARY};
            }}
            QHeaderView::section {{
                background-color: {COLOR_PRIMARY};
                color: #FFFFFF;
                padding: 8px;
                font-size: 14px;
                border: 1px solid #FFFFFF;
            }}
            QTableWidget::item:selected {{
                background-color: {COLOR_SECONDARY};
                color: #FFFFFF;
            }}
            QGroupBox {{
                border: 1px solid {COLOR_PRIMARY};
                border-radius: 6px;
                margin-top: 20px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 0 5px;
                color: {COLOR_PRIMARY};
                font-size: 16px;
                font-weight: bold;
            }}
        """)

        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        # Header
        header = QLabel("Formulation Management")
        header.setFont(QFont("Arial", 24, QFont.Bold))
        header.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(header)

        # Search and Filter Layout
        search_filter_layout = QHBoxLayout()

        # Search Bar
        search_label = QLabel("Search:")
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Enter formulation name...")
        self.search_input.textChanged.connect(self.search_formulations)
        search_filter_layout.addWidget(search_label)
        search_filter_layout.addWidget(self.search_input)

        # Spacer
        search_filter_layout.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        # Action Buttons
        action_buttons_layout = QHBoxLayout()

        self.import_button = QPushButton("Import CSV")
        self.import_button.setIcon(QIcon.fromTheme("document-import"))
        self.import_button.clicked.connect(self.import_csv)
        action_buttons_layout.addWidget(self.import_button)

        self.export_button = QPushButton("Export CSV")
        self.export_button.setIcon(QIcon.fromTheme("document-export"))
        self.export_button.clicked.connect(self.export_csv)
        action_buttons_layout.addWidget(self.export_button)

        search_filter_layout.addLayout(action_buttons_layout)
        main_layout.addLayout(search_filter_layout)

        # Table for displaying formulations
        self.formulation_table = QTableWidget()
        self.formulation_table.setColumnCount(3)
        self.formulation_table.setHorizontalHeaderLabels(["ID", "Name", "Description"])
        self.formulation_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.formulation_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.formulation_table.setSortingEnabled(True)
        self.formulation_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.formulation_table.itemSelectionChanged.connect(self.populate_form)
        main_layout.addWidget(self.formulation_table)

        # Form for adding/updating formulations
        form_group = QGroupBox("Formulation Details")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        self.name_input = QLineEdit()
        self.description_input = QLineEdit()
        form_layout.addRow("Name:", self.name_input)
        form_layout.addRow("Description:", self.description_input)

        main_layout.addWidget(form_group)

        # Buttons for actions
        button_layout = QHBoxLayout()

        self.add_button = QPushButton("Add Formulation")
        self.add_button.setIcon(self.style().standardIcon(QStyle.SP_FileDialogNewFolder))
        self.add_button.clicked.connect(self.add_formulation)
        button_layout.addWidget(self.add_button)

        self.update_button = QPushButton("Update Formulation")
        self.update_button.setIcon(self.style().standardIcon(QStyle.SP_DialogApplyButton))
        self.update_button.clicked.connect(self.update_formulation)
        button_layout.addWidget(self.update_button)

        self.delete_button = QPushButton("Delete Selected")
        self.delete_button.setIcon(self.style().standardIcon(QStyle.SP_TrashIcon))
        self.delete_button.clicked.connect(self.delete_formulation)
        button_layout.addWidget(self.delete_button)

        # Spacer to push buttons to the left
        button_layout.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        main_layout.addLayout(button_layout)

    def load_formulations(self):
        """Load formulations from the database and display them in the table."""
        try:
            self.formulation_table.setRowCount(0)  # Clear the table
            formulations = self.session.query(Formulation).order_by(Formulation.id.desc()).all()
            for formulation in formulations:
                self.add_formulation_to_table(formulation)
            logger.info("Formulations loaded successfully.")
        except Exception as e:
            logger.exception(f"Error loading formulations: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred while loading formulations:\n{e}")

    def add_formulation_to_table(self, formulation):
        """Add a formulation entry to the table."""
        row_position = self.formulation_table.rowCount()
        self.formulation_table.insertRow(row_position)
        self.formulation_table.setItem(row_position, 0, QTableWidgetItem(str(formulation.id)))
        self.formulation_table.setItem(row_position, 1, QTableWidgetItem(formulation.name))
        self.formulation_table.setItem(row_position, 2, QTableWidgetItem(formulation.description or ""))

    def search_formulations(self, text):
        """Filter formulations based on search input."""
        for row in range(self.formulation_table.rowCount()):
            item = self.formulation_table.item(row, 1)  # Name column
            if text.lower() in item.text().lower():
                self.formulation_table.setRowHidden(row, False)
            else:
                self.formulation_table.setRowHidden(row, True)

    def add_formulation(self):
        """Add a new formulation to the database."""
        name = self.name_input.text().strip()
        description = self.description_input.text().strip()

        if not name:
            QMessageBox.warning(self, "Validation Error", "Formulation name is required.")
            return

        try:
            # Check for duplicate names
            existing = self.session.query(Formulation).filter(Formulation.name.ilike(name)).first()
            if existing:
                QMessageBox.warning(self, "Duplicate Entry", "A formulation with this name already exists.")
                return

            new_formulation = Formulation(name=name, description=description)
            self.session.add(new_formulation)
            self.session.commit()
            logger.info(f"Added new formulation: {new_formulation}")

            QMessageBox.information(self, "Success", "Formulation added successfully.")
            self.add_formulation_to_table(new_formulation)
            self.clear_form()
            if hasattr(self.parent, 'data_changed'):
                self.parent.data_changed.emit()  # Notify other views if necessary
        except Exception as e:
            self.session.rollback()
            logger.exception(f"Error adding formulation: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred while adding the formulation:\n{e}")

    def update_formulation(self):
        """Update the selected formulation in the database."""
        selected_row = self.formulation_table.currentRow()
        if selected_row == -1:
            QMessageBox.warning(self, "Selection Error", "Please select a formulation to update.")
            return

        formulation_id = int(self.formulation_table.item(selected_row, 0).text())
        formulation = self.session.query(Formulation).get(formulation_id)
        if not formulation:
            QMessageBox.critical(self, "Error", "Selected formulation does not exist.")
            return

        name = self.name_input.text().strip()
        description = self.description_input.text().strip()

        if not name:
            QMessageBox.warning(self, "Validation Error", "Formulation name is required.")
            return

        try:
            # Check for duplicate names excluding the current formulation
            existing = self.session.query(Formulation).filter(
                Formulation.name.ilike(name),
                Formulation.id != formulation_id
            ).first()
            if existing:
                QMessageBox.warning(self, "Duplicate Entry", "Another formulation with this name already exists.")
                return

            formulation.name = name
            formulation.description = description
            self.session.commit()
            logger.info(f"Updated formulation ID {formulation_id} to {formulation}")

            QMessageBox.information(self, "Success", "Formulation updated successfully.")
            self.load_formulations()
            self.clear_form()
            if hasattr(self.parent, 'data_changed'):
                self.parent.data_changed.emit()  # Notify other views if necessary
        except Exception as e:
            self.session.rollback()
            logger.exception(f"Error updating formulation: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred while updating the formulation:\n{e}")

    def delete_formulation(self):
        """Delete the selected formulation from the database."""
        selected_row = self.formulation_table.currentRow()
        if selected_row == -1:
            QMessageBox.warning(self, "Selection Error", "Please select a formulation to delete.")
            return

        formulation_id = int(self.formulation_table.item(selected_row, 0).text())
        formulation = self.session.query(Formulation).get(formulation_id)
        if not formulation:
            QMessageBox.critical(self, "Error", "Selected formulation does not exist.")
            return

        confirm = QMessageBox.question(
            self, "Confirm Deletion",
            f"Are you sure you want to delete the formulation '{formulation.name}'?\nThis action cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            try:
                self.session.delete(formulation)
                self.session.commit()
                logger.info(f"Deleted formulation ID {formulation_id}")

                QMessageBox.information(self, "Success", "Formulation deleted successfully.")
                self.load_formulations()
                self.clear_form()
                if hasattr(self.parent, 'data_changed'):
                    self.parent.data_changed.emit()  # Notify other views if necessary
            except Exception as e:
                self.session.rollback()
                logger.exception(f"Error deleting formulation: {e}")
                QMessageBox.critical(self, "Error", f"An error occurred while deleting the formulation:\n{e}")

    def import_csv(self):
        """Import formulations from a CSV file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Import Formulations from CSV", "", "CSV Files (*.csv)"
        )
        if not file_path:
            return  # User canceled

        try:
            with open(file_path, newline='', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                count = 0
                for row in reader:
                    name = row.get('Name', '').strip()
                    description = row.get('Description', '').strip()

                    if not name:
                        continue  # Skip entries without a name

                    # Check for duplicate names
                    existing = self.session.query(Formulation).filter(Formulation.name.ilike(name)).first()
                    if existing:
                        logger.warning(f"Duplicate formulation name skipped during import: {name}")
                        continue

                    new_formulation = Formulation(name=name, description=description)
                    self.session.add(new_formulation)
                    count += 1

                self.session.commit()
                logger.info(f"Imported {count} formulations from {file_path}")

                QMessageBox.information(
                    self, "Import Successful",
                    f"Successfully imported {count} formulations from the CSV file."
                )
                self.load_formulations()
                if hasattr(self.parent, 'data_changed'):
                    self.parent.data_changed.emit()  # Notify other views if necessary
        except Exception as e:
            self.session.rollback()
            logger.exception(f"Error importing formulations from CSV: {e}")
            QMessageBox.critical(self, "Import Error", f"An error occurred while importing formulations:\n{e}")

    def export_csv(self):
        """Export formulations to a CSV file."""
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Export Formulations to CSV", "", "CSV Files (*.csv)"
        )
        if not file_path:
            return  # User canceled

        # Ensure the file has a .csv extension
        if not file_path.lower().endswith('.csv'):
            file_path += '.csv'

        try:
            with open(file_path, 'w', newline='', encoding='utf-8') as csvfile:
                fieldnames = ['ID', 'Name', 'Description']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                writer.writeheader()

                formulations = self.session.query(Formulation).all()
                for formulation in formulations:
                    writer.writerow({
                        'ID': formulation.id,
                        'Name': formulation.name,
                        'Description': formulation.description or ""
                    })

            logger.info(f"Exported {len(formulations)} formulations to {file_path}")
            QMessageBox.information(
                self, "Export Successful",
                f"Successfully exported {len(formulations)} formulations to the CSV file."
            )
        except Exception as e:
            logger.exception(f"Error exporting formulations to CSV: {e}")
            QMessageBox.critical(self, "Export Error", f"An error occurred while exporting formulations:\n{e}")

    def populate_form(self):
        """Populate the form with the selected formulation's data."""
        selected_row = self.formulation_table.currentRow()
        if selected_row != -1:
            self.name_input.setText(self.formulation_table.item(selected_row, 1).text())
            self.description_input.setText(self.formulation_table.item(selected_row, 2).text())
        else:
            self.clear_form()

    def clear_form(self):
        """Clear the input fields."""
        self.name_input.clear()
        self.description_input.clear()
        self.formulation_table.clearSelection()


