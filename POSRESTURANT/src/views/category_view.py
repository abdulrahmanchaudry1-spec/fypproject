# src/views/category_view.py

import logging
import csv
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLineEdit, QLabel, QMessageBox, QFormLayout, QFileDialog,
    QHeaderView, QGroupBox, QSpacerItem, QSizePolicy, QStyle, QDialog
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon
from models import SessionLocal, Category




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


class CategoryView(QWidget):
    """View for managing product categories in the POS system."""

    def __init__(self, session=None, parent=None):
        """
        Initialize the CategoryView.

        :param session: SQLAlchemy session object.
        :param parent: Parent widget, typically MainWindow.
        """
        super().__init__(parent)
        self.session = session or SessionLocal()
        self.parent = parent

        self.setWindowTitle("Category Management")
        self.setMinimumSize(900, 600)
        self.init_ui()
        self.load_categories()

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
        header = QLabel("Category Management")
        header.setFont(QFont("Arial", 24, QFont.Bold))
        header.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(header)

        # Search and Filter Layout
        search_filter_layout = QHBoxLayout()

        # Search Bar
        search_label = QLabel("Search:")
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Enter category name...")
        self.search_input.textChanged.connect(self.search_categories)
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

        # Table for displaying categories
        self.category_table = QTableWidget()
        self.category_table.setColumnCount(3)
        self.category_table.setHorizontalHeaderLabels(["ID", "Name", "Description"])
        self.category_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.category_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.category_table.setSortingEnabled(True)
        self.category_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.category_table.itemSelectionChanged.connect(self.populate_form)
        main_layout.addWidget(self.category_table)

        # Form for adding/updating categories
        form_group = QGroupBox("Category Details")
        form_layout = QFormLayout()
        form_group.setLayout(form_layout)

        self.name_input = QLineEdit()
        self.description_input = QLineEdit()
        form_layout.addRow("Name:", self.name_input)
        form_layout.addRow("Description:", self.description_input)

        main_layout.addWidget(form_group)

        # Buttons for actions
        button_layout = QHBoxLayout()

        self.add_button = QPushButton("Add Category")
        self.add_button.setIcon(self.style().standardIcon(QStyle.SP_FileDialogNewFolder))
        self.add_button.clicked.connect(self.add_category)
        button_layout.addWidget(self.add_button)

        self.update_button = QPushButton("Update Category")
        self.update_button.setIcon(self.style().standardIcon(QStyle.SP_DialogApplyButton))
        self.update_button.clicked.connect(self.update_category)
        button_layout.addWidget(self.update_button)

        self.delete_button = QPushButton("Delete Selected")
        self.delete_button.setIcon(self.style().standardIcon(QStyle.SP_TrashIcon))
        self.delete_button.clicked.connect(self.delete_category)
        button_layout.addWidget(self.delete_button)

        # Spacer to push buttons to the left
        button_layout.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        main_layout.addLayout(button_layout)

    def load_categories(self):
        """Load categories from the database and display them in the table."""
        try:
            self.category_table.setRowCount(0)  # Clear the table
            categories = self.session.query(Category).order_by(Category.id.desc()).all()
            for category in categories:
                self.add_category_to_table(category)
            logger.info("Categories loaded successfully.")
        except Exception as e:
            logger.exception(f"Error loading categories: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred while loading categories:\n{e}")

    def add_category_to_table(self, category):
        """Add a category entry to the table."""
        row_position = self.category_table.rowCount()
        self.category_table.insertRow(row_position)
        self.category_table.setItem(row_position, 0, QTableWidgetItem(str(category.id)))
        self.category_table.setItem(row_position, 1, QTableWidgetItem(category.name))
        self.category_table.setItem(row_position, 2, QTableWidgetItem(category.description or ""))

    def search_categories(self, text):
        """Filter categories based on search input."""
        for row in range(self.category_table.rowCount()):
            item = self.category_table.item(row, 1)  # Name column
            if text.lower() in item.text().lower():
                self.category_table.setRowHidden(row, False)
            else:
                self.category_table.setRowHidden(row, True)

    def add_category(self):
        """Add a new category to the database."""
        name = self.name_input.text().strip()
        description = self.description_input.text().strip()

        if not name:
            QMessageBox.warning(self, "Validation Error", "Category name is required.")
            return

        try:
            # Check for duplicate names
            existing = self.session.query(Category).filter(Category.name.ilike(name)).first()
            if existing:
                QMessageBox.warning(self, "Duplicate Entry", "A category with this name already exists.")
                return

            new_category = Category(name=name, description=description)
            self.session.add(new_category)
            self.session.commit()
            logger.info(f"Added new category: {new_category}")

            QMessageBox.information(self, "Success", "Category added successfully.")
            self.add_category_to_table(new_category)
            self.clear_form()
            if hasattr(self.parent, 'data_changed'):
                self.parent.data_changed.emit()  # Notify other views if necessary
        except Exception as e:
            self.session.rollback()
            logger.exception(f"Error adding category: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred while adding the category:\n{e}")

    def update_category(self):
        """Update the selected category in the database."""
        selected_row = self.category_table.currentRow()
        if selected_row == -1:
            QMessageBox.warning(self, "Selection Error", "Please select a category to update.")
            return

        category_id = int(self.category_table.item(selected_row, 0).text())
        category = self.session.query(Category).get(category_id)
        if not category:
            QMessageBox.critical(self, "Error", "Selected category does not exist.")
            return

        name = self.name_input.text().strip()
        description = self.description_input.text().strip()

        if not name:
            QMessageBox.warning(self, "Validation Error", "Category name is required.")
            return

        try:
            # Check for duplicate names excluding the current category
            existing = self.session.query(Category).filter(
                Category.name.ilike(name),
                Category.id != category_id
            ).first()
            if existing:
                QMessageBox.warning(self, "Duplicate Entry", "Another category with this name already exists.")
                return

            category.name = name
            category.description = description
            self.session.commit()
            logger.info(f"Updated category ID {category_id} to {category}")

            QMessageBox.information(self, "Success", "Category updated successfully.")
            self.load_categories()
            self.clear_form()
            if hasattr(self.parent, 'data_changed'):
                self.parent.data_changed.emit()  # Notify other views if necessary
        except Exception as e:
            self.session.rollback()
            logger.exception(f"Error updating category: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred while updating the category:\n{e}")

    def delete_category(self):
        """Delete the selected category from the database."""
        selected_row = self.category_table.currentRow()
        if selected_row == -1:
            QMessageBox.warning(self, "Selection Error", "Please select a category to delete.")
            return

        category_id = int(self.category_table.item(selected_row, 0).text())
        category = self.session.query(Category).get(category_id)
        if not category:
            QMessageBox.critical(self, "Error", "Selected category does not exist.")
            return

        confirm = QMessageBox.question(
            self, "Confirm Deletion",
            f"Are you sure you want to delete the category '{category.name}'?\nThis action cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            try:
                self.session.delete(category)
                self.session.commit()
                logger.info(f"Deleted category ID {category_id}")

                QMessageBox.information(self, "Success", "Category deleted successfully.")
                self.load_categories()
                self.clear_form()
                if hasattr(self.parent, 'data_changed'):
                    self.parent.data_changed.emit()  # Notify other views if necessary
            except Exception as e:
                self.session.rollback()
                logger.exception(f"Error deleting category: {e}")
                QMessageBox.critical(self, "Error", f"An error occurred while deleting the category:\n{e}")

    def import_csv(self):
        """Import categories from a CSV file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Import Categories from CSV", "", "CSV Files (*.csv)"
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
                    existing = self.session.query(Category).filter(Category.name.ilike(name)).first()
                    if existing:
                        logger.warning(f"Duplicate category name skipped during import: {name}")
                        continue

                    new_category = Category(name=name, description=description)
                    self.session.add(new_category)
                    count += 1

                self.session.commit()
                logger.info(f"Imported {count} categories from {file_path}")

                QMessageBox.information(
                    self, "Import Successful",
                    f"Successfully imported {count} categories from the CSV file."
                )
                self.load_categories()
                if hasattr(self.parent, 'data_changed'):
                    self.parent.data_changed.emit()  # Notify other views if necessary
        except Exception as e:
            self.session.rollback()
            logger.exception(f"Error importing categories from CSV: {e}")
            QMessageBox.critical(self, "Import Error", f"An error occurred while importing categories:\n{e}")

    def export_csv(self):
        """Export categories to a CSV file."""
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Export Categories to CSV", "", "CSV Files (*.csv)"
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

                categories = self.session.query(Category).all()
                for category in categories:
                    writer.writerow({
                        'ID': category.id,
                        'Name': category.name,
                        'Description': category.description or ""
                    })

            logger.info(f"Exported {len(categories)} categories to {file_path}")
            QMessageBox.information(
                self, "Export Successful",
                f"Successfully exported {len(categories)} categories to the CSV file."
            )
        except Exception as e:
            logger.exception(f"Error exporting categories to CSV: {e}")
            QMessageBox.critical(self, "Export Error", f"An error occurred while exporting categories:\n{e}")

    def populate_form(self):
        """Populate the form with the selected category's data."""
        selected_row = self.category_table.currentRow()
        if selected_row != -1:
            self.name_input.setText(self.category_table.item(selected_row, 1).text())
            self.description_input.setText(self.category_table.item(selected_row, 2).text())
        else:
            self.clear_form()

    def clear_form(self):
        """Clear the input fields."""
        self.name_input.clear()
        self.description_input.clear()
        self.category_table.clearSelection()


