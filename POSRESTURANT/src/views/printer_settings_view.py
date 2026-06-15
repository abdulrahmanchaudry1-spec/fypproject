# src/views/printer_settings_view.py

import os
import json
import logging
from PyQt5.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QLineEdit,
    QPushButton,
    QMessageBox,
    QFormLayout,
    QGroupBox,
    QFileDialog
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QDoubleValidator
from functools import partial

logger = logging.getLogger(__name__)
if not logger.handlers:
    logger.setLevel(logging.DEBUG)
    handler = logging.FileHandler('printer_settings.log')
    formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)


class PrinterSettingView(QDialog):
    """
    Dialog to configure printer settings.
    Allows selection of predefined sizes or custom size.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Printer Settings")
        self.setModal(True)
        self.init_ui()
        self.load_settings()

    def init_ui(self):
        """Initialize UI components."""
        layout = QVBoxLayout()
        self.setLayout(layout)

        # Page Size Selection
        page_size_group = QGroupBox("Select Page Size")
        page_size_layout = QVBoxLayout()
        page_size_group.setLayout(page_size_layout)

        self.page_size_combo = QComboBox()
        self.page_size_combo.addItems([
            "A4 (210mm x 297mm)",
            "58mm Thermal Receipt",
            "75mm Thermal Receipt",
            "Custom Size"
        ])
        self.page_size_combo.currentTextChanged.connect(self.page_size_changed)
        page_size_layout.addWidget(self.page_size_combo)

        layout.addWidget(page_size_group)

        # Custom Size Inputs
        self.custom_size_group = QGroupBox("Custom Size (mm)")
        self.custom_size_group.setEnabled(False)
        custom_size_layout = QFormLayout()
        self.custom_size_group.setLayout(custom_size_layout)

        self.custom_width_input = QLineEdit()
        self.custom_width_input.setPlaceholderText("Width in mm")
        self.custom_width_input.setValidator(QDoubleValidator(0.0, 10000.0, 2, self))
        custom_size_layout.addRow("Width:", self.custom_width_input)

        self.custom_height_input = QLineEdit()
        self.custom_height_input.setPlaceholderText("Height in mm")
        self.custom_height_input.setValidator(QDoubleValidator(0.0, 10000.0, 2, self))
        custom_size_layout.addRow("Height:", self.custom_height_input)

        layout.addWidget(self.custom_size_group)

        # Template Selection (Optional)
        template_group = QGroupBox("Receipt Template")
        template_layout = QVBoxLayout()
        template_group.setLayout(template_layout)

        self.template_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'templates', 'receipt_template.html'))
        if not os.path.exists(self.template_path):
            self.template_path = ""  # Empty path if default template doesn't exist
            logger.warning(f"Default receipt template not found at {self.template_path}.")

        self.template_label = QLabel(f"Current Template: {self.template_path if self.template_path else 'None'}")
        template_layout.addWidget(self.template_label)

        self.change_template_button = QPushButton("Change Template")
        self.change_template_button.clicked.connect(self.change_template)
        template_layout.addWidget(self.change_template_button)

        layout.addWidget(template_group)

        # Buttons
        buttons_layout = QHBoxLayout()
        btn_save = QPushButton("Save")
        btn_cancel = QPushButton("Cancel")
        btn_save.clicked.connect(self.save_settings)
        btn_cancel.clicked.connect(self.reject)
        buttons_layout.addStretch()
        buttons_layout.addWidget(btn_save)
        buttons_layout.addWidget(btn_cancel)
        layout.addLayout(buttons_layout)

    def page_size_changed(self, text):
        """Enable or disable custom size inputs based on selection."""
        if text == "Custom Size":
            self.custom_size_group.setEnabled(True)
        else:
            self.custom_size_group.setEnabled(False)

    def change_template(self):
        """Handle changing the receipt template."""
        try:
            options = QFileDialog.Options()
            options |= QFileDialog.ReadOnly
            file_path, _ = QFileDialog.getOpenFileName(
                self, "Select Receipt Template", "", "HTML Files (*.html);;All Files (*)", options=options
            )
            if file_path:
                self.template_path = file_path
                self.template_label.setText(f"Current Template: {self.template_path}")
                logger.info(f"Receipt template changed to {self.template_path}")
        except Exception as e:
            logger.exception("Failed to change receipt template.")
            QMessageBox.critical(self, "Error", f"Failed to change receipt template: {e}")

    def load_settings(self):
        """Load printer settings from JSON file."""
        try:
            settings_path = self.get_settings_path()
            if os.path.exists(settings_path):
                with open(settings_path, 'r') as f:
                    settings = json.load(f)
                page_size = settings.get('page_size', '75mm Thermal Receipt')
                index = self.page_size_combo.findText(page_size)
                if index != -1:
                    self.page_size_combo.setCurrentIndex(index)
                else:
                    self.page_size_combo.setCurrentIndex(0)

                self.custom_width_input.setText(str(settings.get('custom_width', '')))
                self.custom_height_input.setText(str(settings.get('custom_height', '')))
                self.template_path = settings.get('template_path', self.template_path)
                self.template_label.setText(f"Current Template: {self.template_path if self.template_path else 'None'}")
                logger.info("Printer settings loaded successfully.")
            else:
                logger.info("Printer settings file not found. Using defaults.")
        except json.JSONDecodeError:
            logger.exception("JSON decode error while loading printer settings.")
            QMessageBox.warning(self, "Error", "Printer settings file is corrupted. Using default settings.")
        except Exception as e:
            logger.exception("Failed to load printer settings.")
            QMessageBox.warning(self, "Error", f"Failed to load printer settings: {e}")

    def save_settings(self):
        """Save printer settings to JSON file."""
        try:
            page_size = self.page_size_combo.currentText()
            custom_width = self.custom_width_input.text().strip()
            custom_height = self.custom_height_input.text().strip()

            if page_size == "Custom Size":
                if not custom_width or not custom_height:
                    QMessageBox.warning(self, "Input Error", "Please enter both width and height for custom size.")
                    return
                try:
                    custom_width_val = float(custom_width)
                    custom_height_val = float(custom_height)
                except ValueError:
                    QMessageBox.warning(self, "Input Error", "Custom width and height must be valid numbers.")
                    return
            else:
                custom_width_val = None
                custom_height_val = None

            settings = {
                'page_size': page_size,
                'custom_width': custom_width_val,
                'custom_height': custom_height_val,
                'template_path': self.template_path
            }

            settings_path = self.get_settings_path()
            with open(settings_path, 'w') as f:
                json.dump(settings, f, indent=4)

            logger.info("Printer settings saved successfully.")
            QMessageBox.information(self, "Success", "Printer settings have been saved successfully.")
            self.accept()
        except Exception as e:
            logger.exception("Failed to save printer settings.")
            QMessageBox.critical(self, "Error", f"Failed to save printer settings: {e}")

    def get_settings_path(self):
        """Get the path to the printer_settings.json file."""
        # Define a consistent path for the settings file
        # For example, within the user's home directory
        home_dir = os.path.expanduser("~")
        config_dir = os.path.join(home_dir, '.ur_pos')
        os.makedirs(config_dir, exist_ok=True)
        return os.path.join(config_dir, 'printer_settings.json')


