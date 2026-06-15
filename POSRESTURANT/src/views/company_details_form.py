# src/views/company_details_form.py

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton,QCheckBox,
    QFormLayout, QMessageBox, QHBoxLayout, QFileDialog, QSpacerItem, QSizePolicy,
    QGroupBox, QTextEdit
)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QFont, QIcon, QPixmap, QCursor
from models import SessionLocal, CompanyDetails,User
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy import MetaData  # Added import for MetaData
from datetime import datetime    # Added import for datetime
import shutil
import os
import logging

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.FileHandler('company_details_form.log')
handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


class CompanyDetailsForm(QWidget):
    """
    The Company Details Form for viewing and updating company information.
    """

    def __init__(self,user,main_window,session):
        super().__init__()
        self.session = SessionLocal()
        self.setWindowTitle("Company Details")
        self.setMinimumWidth(700)
        self.init_ui()
        self.load_company_details()
        session=SessionLocal
    def init_ui(self):
        """Initialize the Company Details UI."""
        main_layout = QVBoxLayout()  # ✅ Create the layout properly
        self.setLayout(main_layout)

        # Title
        title_label = QLabel("Company Details")
        title_label.setFont(QFont("Arial", 24, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("color: #5A9;")
        main_layout.addWidget(title_label)

        # ✅ Checkbox for Allow Negative Stock
        self.allow_negative_stock_checkbox = QCheckBox("Allow Negative Stock")
        self.allow_negative_stock_checkbox.setChecked(False)  # Default unchecked
        main_layout.addWidget(self.allow_negative_stock_checkbox)
        self.allow_email_checkbox = QCheckBox("Allow Email")
        self.allow_email_checkbox.setChecked(False)  # Default unchecked
        main_layout.addWidget(self.allow_email_checkbox)

        # Form Frame with GroupBox for better organization
        form_group = QGroupBox("Edit Company Information")
        form_layout = QFormLayout()
        form_layout.setSpacing(15)
        form_layout.setContentsMargins(20, 20, 20, 20)
        form_group.setLayout(form_layout)
        main_layout.addWidget(form_group)

        # Company Name
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter Company Name")
        form_layout.addRow(QLabel("Company Name:"), self.name_input)

        # Address
        self.address_input = QTextEdit()
        self.address_input.setPlaceholderText("Enter Company Address")
        self.address_input.setFixedHeight(80)
        form_layout.addRow(QLabel("Address:"), self.address_input)

        # Phone
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("Enter Contact Phone")
        form_layout.addRow(QLabel("Phone:"), self.phone_input)

        # Email
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("Enter Contact Email")
        form_layout.addRow(QLabel("Email:"), self.email_input)

        # Website & Printer Name
        self.pn_input = QLineEdit()
        self.pn_input.setPlaceholderText("Enter printer Name")
        form_layout.addRow(QLabel("Printer Name :"), self.pn_input)
        
        self.website_input = QTextEdit()
        self.website_input.setPlaceholderText("Receipt Footer Note")
        form_layout.addRow(QLabel("Receipt Footer Note :"), self.website_input)

        # Logo Section
        logo_layout = QHBoxLayout()
        self.logo_label = QLabel("No Logo")
        self.logo_label.setObjectName("logoLabel")
        self.logo_label.setAlignment(Qt.AlignCenter)
        self.logo_label.setFixedSize(150, 150)
        self.logo_label.setStyleSheet("""
            QLabel#logoLabel {
                border: 2px dashed #aaa;
                border-radius: 10px;
                background-color: #f0f0f0;
                color: #777;
            }
        """)
        self.logo_pixmap = QPixmap()  # Store the logo image

        btn_browse_logo = QPushButton("Browse")
        btn_browse_logo.setIcon(QIcon.fromTheme("document-open"))
        btn_browse_logo.clicked.connect(self.browse_logo)
        btn_browse_logo.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                color: white;
                padding: 8px 16px;
                border: none;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #218838;
            }
        """)

        logo_layout.addWidget(self.logo_label)
        logo_layout.addWidget(btn_browse_logo)
        logo_layout.addStretch()
        form_layout.addRow(QLabel("Company Logo:"), logo_layout)

        # Save Button
        button_layout = QHBoxLayout()
        button_layout.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Expanding, QSizePolicy.Minimum))

        save_button = QPushButton("Save Changes")
        save_button.setIcon(QIcon.fromTheme("document-save"))
        save_button.clicked.connect(self.save_changes)
        save_button.setMinimumWidth(150)
        save_button.setStyleSheet("""
            QPushButton {
                background-color: #007bff;
                color: white;
                padding: 10px 20px;
                border: none;
                border-radius: 5px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #0069d9;
            }
        """)

        button_layout.addWidget(save_button)
        main_layout.addLayout(button_layout)

        # Additional Options Section
        options_group = QGroupBox("Additional Options")
        options_layout = QHBoxLayout()
        options_group.setLayout(options_layout)
        main_layout.addWidget(options_group)

        # Status Label
        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("font-size: 14px; color: green;")
        main_layout.addWidget(self.status_label)


    def load_company_details(self):
        """Load company details from the database into the form."""
        try:
            company = self.session.query(CompanyDetails).first()
            if company:
                self.name_input.setText(company.name)
                self.address_input.setText(company.address)
                self.phone_input.setText(company.phone if company.phone else "")
                self.email_input.setText(company.email if company.email else "")
                self.website_input.setText(company.website if company.website else "")
                self.pn_input.setText(company.pn if company.pn else "")
                
                # ✅ Load checkbox value
                self.allow_negative_stock_checkbox.setChecked(company.allow_negative_stock if company.allow_negative_stock is not None else False)
                self.allow_email_checkbox.setChecked(company.allow_email if company.allow_email is not None else False)
                
                # Load logo
                self.logo_path = company.logo_path if company.logo_path else ""
                if self.logo_path and os.path.exists(self.logo_path):
                    self.logo_pixmap = QPixmap(self.logo_path).scaled(
                        self.logo_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
                    )
                    self.logo_label.setPixmap(self.logo_pixmap)
                else:
                    self.logo_label.setText("No Logo")
            else:
                # Clear all fields if no company details exist
                self.name_input.clear()
                self.address_input.clear()
                self.phone_input.clear()
                self.email_input.clear()
                self.website_input.clear()
                self.pn_input.clear()
                self.logo_label.setText("No Logo")
                self.logo_pixmap = QPixmap()
                self.allow_negative_stock_checkbox.setChecked(False) 
                self.allow_email_checkbox.setChecked(False) # Default to unchecked
        except SQLAlchemyError as e:
            QMessageBox.critical(self, "Database Error", f"Failed to load company details: {e}")

     

    def browse_logo(self):
        """Open a file dialog to select a company logo."""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select Company Logo", "", "Image Files (*.png *.jpg *.bmp *.jpeg *.gif *.ico);;All Files (*)"
        )
        if file_path:
            if self.validate_image(file_path):
                self.logo_path = file_path
                self.logo_pixmap = QPixmap(self.logo_path).scaled(
                    self.logo_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
                self.logo_label.setPixmap(self.logo_pixmap)
                self.logo_label.setStyleSheet("""
                    QLabel#logoLabel {
                        border: none;
                        background-color: transparent;
                        color: transparent;
                    }
                """)
            else:
                QMessageBox.warning(self, "Invalid Image", "Please select a valid image file (PNG, JPG, BMP, GIF).")

    def validate_image(self, file_path):
        """Validate if the selected file is an image."""
        valid_extensions = ['.png', '.jpg', '.jpeg', '.bmp', '.gif','.ico']
        _, ext = os.path.splitext(file_path.lower())
        return ext in valid_extensions


    def save_changes(self):
        """Save the updated company details to the database."""
        name = self.name_input.text().strip()
        address = self.address_input.toPlainText().strip()
        phone = self.phone_input.text().strip()
        email = self.email_input.text().strip()
        website = self.website_input.toPlainText().strip()
        pn = self.pn_input.text().strip()

        allow_negative_stock = self.allow_negative_stock_checkbox.isChecked()  # Fetch checkbox state
        allow_email= self.allow_email_checkbox.isChecked()
        if not name or not address:
            QMessageBox.warning(self, "Input Error", "Company name and address are required.")
            return

        try:
            company = self.session.query(CompanyDetails).first()
            if not company:
                company = CompanyDetails()
                self.session.add(company)

            company.name = name
            company.address = address
            company.phone = phone
            company.email = email
            company.website = website
            company.pn = pn
            company.allow_negative_stock = allow_negative_stock 
            company.allow_email=allow_email # Save checkbox state

            logo_path = self.logo_path if hasattr(self, 'logo_path') else None
            
            # Only update the logo path if the logo has changed
            if logo_path:
                if company.logo_path != logo_path:
                    logo_dir = os.path.join(os.path.dirname(__file__), '..', 'assets', 'logos')
                    os.makedirs(logo_dir, exist_ok=True)
                    logo_filename = os.path.basename(logo_path)
                    destination = os.path.join(logo_dir, logo_filename)

                    if os.path.exists(destination) and destination != logo_path:
                        base, ext = os.path.splitext(logo_filename)
                        logo_filename = f"{base}_{int(datetime.now().timestamp())}{ext}"
                        destination = os.path.join(logo_dir, logo_filename)

                    shutil.copy(logo_path, destination)
                    company.logo_path = destination
            else:
                company.logo_path = ""

            self.session.commit()
            self.status_label.setText("Company details updated successfully.")
            self.status_label.setStyleSheet("font-size: 14px; color: green;")
            QMessageBox.information(self, "Success", "Company details updated successfully.")
            logger.info("Company details updated successfully.")
        except IntegrityError:
            self.session.rollback()
            QMessageBox.warning(self, "Database Error", "A database integrity error occurred.")
            logger.exception("IntegrityError while saving company details.")
        except SQLAlchemyError as e:
            self.session.rollback()
            logger.exception("SQLAlchemy Error while saving company details.")
            QMessageBox.critical(self, "Database Error", f"An error occurred while saving the company details: {e}")
        except Exception as e:
            self.session.rollback()
            logger.exception("Unexpected error while saving company details.")
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")


