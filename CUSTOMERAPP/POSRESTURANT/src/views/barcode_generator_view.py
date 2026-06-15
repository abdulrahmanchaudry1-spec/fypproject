# src/views/barcode_generator_view.py

import os
import io
import logging
import re
import sys
import subprocess
import json
from functools import partial

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QTableWidget,QLineEdit,
    QTableWidgetItem, QMessageBox, QHeaderView, QComboBox, QFileDialog,QFormLayout,
    QSpinBox, QProgressBar, QAbstractItemView, QCheckBox, QGroupBox, QGridLayout,
    QFrame, QSizePolicy, QColorDialog, QFontDialog, QTabWidget, QScrollArea
)
from PyQt5.QtGui import QIcon, QFont, QPixmap, QCursor, QColor, QImage
from PyQt5.QtCore import Qt, QSize, QThread, pyqtSignal

from sqlalchemy.orm import Session
from models import Product  # Ensure Product model is defined in models.py

import barcode
from barcode.writer import ImageWriter
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4, letter, landscape

# Configure logging
logger = logging.getLogger(__name__)
if not logger.handlers:
    logger.setLevel(logging.DEBUG)
    handler = logging.FileHandler('barcode_generator_view.log')
    handler.setLevel(logging.DEBUG)
    formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)


class BarcodeGeneratorThread(QThread):
    """Thread to handle barcode generation."""
    progress = pyqtSignal(int)
    finished = pyqtSignal(str)  # Emit the path of the saved file

    def __init__(self, session: Session, main_window, parent=None):
        super().__init__(parent)
        self.session = session
        self.main_window = main_window

        # Default label_settings from previous code...
        self.label_settings = {
            'barcode_type': 'code128',  # Default barcode type
            'barcode_module_height': 15.0,
            'barcode_font_size': 10,
            'barcode_text_distance': 1,
            'barcode_write_text': False,
            'barcode_scaling_factor': 1.5,
            'barcode_x_margin': 10,
            'barcode_y_margin': 10,
            'font_path': os.path.join(os.path.dirname(__file__), 'fonts', 'Arial.ttf'),
            'font_size': 24,
            'text_color': 'black',
            'background_color': 'white',
            'text_margin': 10,
            'text_spacing': 4,
            'labels_per_row': 2,
            'labels_per_column': 5,
            'page_x_margin': 10,
            'page_y_margin': 10,
            'page_x_spacing': 5,
            'page_y_spacing': 5,
            'width_mm': 50,
            'height_mm': 30,
            'dpi': 300,
            'page_size': 'A4'
        }

        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(main_layout)

        # Title
        title_label = QLabel("Advanced Barcode Generator")
        title_label.setFont(QFont("Segoe UI", 24, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title_label)

        # Instructions
        instructions = QLabel("Select products to generate barcodes. Customize label settings and layout as needed.")
        instructions.setFont(QFont("Segoe UI", 12))
        instructions.setAlignment(Qt.AlignCenter)
        instructions.setWordWrap(True)
        main_layout.addWidget(instructions)

        tabs = QTabWidget()
        main_layout.addWidget(tabs, 1)

        # Products Tab
        products_tab = QWidget()
        products_layout = QVBoxLayout(products_tab)
        tabs.addTab(products_tab, "Products")

        select_all_layout = QHBoxLayout()
        self.select_all_checkbox = QCheckBox("Select All")
        self.select_all_checkbox.setFont(QFont("Segoe UI", 12))
        self.select_all_checkbox.stateChanged.connect(self.select_all_products)
        select_all_layout.addWidget(self.select_all_checkbox)
        select_all_layout.addStretch()
        products_layout.addLayout(select_all_layout)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)

        self.product_table = QTableWidget(0, 5)
        self.product_table.setHorizontalHeaderLabels(["Select", "Product Name", "Product Code", "Price (RS)", "Stock"])
        self.product_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.product_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.product_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.product_table.setStyleSheet("""
            QTableWidget {
                background-color: #ffffff;
                border: 1px solid #ddd;
                border-radius: 5px;
            }
            QHeaderView::section {
                background-color: #34495E;
                color: white;
                font-weight: bold;
                padding: 10px;
                border: none;
            }
            QTableWidget::item {
                padding: 5px;
            }
            QCheckBox {
                margin-left: 10px;
            }
        """)

        scroll_layout.addWidget(self.product_table)
        scroll_content.setLayout(scroll_layout)
        scroll_area.setWidget(scroll_content)
        products_layout.addWidget(scroll_area)
        self.load_products()

        # Settings Tab
        settings_tab = QWidget()
        settings_layout = QVBoxLayout(settings_tab)
        tabs.addTab(settings_tab, "Settings")

        # We'll use group boxes to organize settings
        barcode_settings_group = QGroupBox("Barcode Settings")
        barcode_settings_layout = QFormLayout(barcode_settings_group)
        barcode_settings_layout.setLabelAlignment(Qt.AlignRight)

        self.barcode_type_combo = QComboBox()
        self.barcode_type_combo.addItems(["Code128", "EAN13", "EAN8", "UPC", "QR Code"])
        self.barcode_type_combo.currentTextChanged.connect(self.update_barcode_type)
        barcode_settings_layout.addRow("Barcode Type:", self.barcode_type_combo)

        self.font_button = QPushButton("Choose Font")
        self.font_button.clicked.connect(self.choose_font)
        barcode_settings_layout.addRow("Label Font:", self.font_button)

        self.text_color_button = QPushButton()
        self.text_color_button.setStyleSheet(f"background-color: {self.label_settings['text_color']}")
        self.text_color_button.setFixedSize(50, 25)
        self.text_color_button.clicked.connect(self.choose_text_color)
        barcode_settings_layout.addRow("Text Color:", self.text_color_button)

        self.bg_color_button = QPushButton()
        self.bg_color_button.setStyleSheet(f"background-color: {self.label_settings['background_color']}")
        self.bg_color_button.setFixedSize(50, 25)
        self.bg_color_button.clicked.connect(self.choose_bg_color)
        barcode_settings_layout.addRow("Background Color:", self.bg_color_button)

        self.dpi_spin = QSpinBox()
        self.dpi_spin.setRange(72, 1200)
        self.dpi_spin.setValue(self.label_settings['dpi'])
        self.dpi_spin.valueChanged.connect(self.update_dpi)
        barcode_settings_layout.addRow("DPI:", self.dpi_spin)

        self.width_spin = QSpinBox()
        self.width_spin.setRange(10, 500)
        self.width_spin.setValue(self.label_settings['width_mm'])
        self.width_spin.valueChanged.connect(self.update_label_dimensions)
        barcode_settings_layout.addRow("Label Width (mm):", self.width_spin)

        self.height_spin = QSpinBox()
        self.height_spin.setRange(10, 500)
        self.height_spin.setValue(self.label_settings['height_mm'])
        self.height_spin.valueChanged.connect(self.update_label_dimensions)
        barcode_settings_layout.addRow("Label Height (mm):", self.height_spin)

        self.page_size_combo = QComboBox()
        self.page_size_combo.addItems([
            "A4", "Letter", "Landscape A4",
            '2" x 1" (50mm x 25mm)',
            '3" x 2" (75mm x 50mm)',
            '4" x 6" (100mm x 150mm)'
        ])
        self.page_size_combo.currentTextChanged.connect(self.update_page_size)
        barcode_settings_layout.addRow("Page Size:", self.page_size_combo)

        # Template Buttons
        template_layout = QHBoxLayout()
        template_save_btn = QPushButton("Save Template")
        template_save_btn.clicked.connect(self.save_template)
        template_load_btn = QPushButton("Load Template")
        template_load_btn.clicked.connect(self.load_template)
        template_layout.addWidget(template_save_btn)
        template_layout.addWidget(template_load_btn)
        barcode_settings_layout.addRow(template_layout)

        # Layout Settings Group
        layout_settings_group = QGroupBox("Layout Settings")
        layout_settings_form = QFormLayout(layout_settings_group)
        layout_settings_form.setLabelAlignment(Qt.AlignRight)

        self.labels_per_row_spin = QSpinBox()
        self.labels_per_row_spin.setRange(1, 10)
        self.labels_per_row_spin.setValue(self.label_settings['labels_per_row'])
        self.labels_per_row_spin.valueChanged.connect(self.update_label_layout)
        layout_settings_form.addRow("Labels Per Row:", self.labels_per_row_spin)

        self.labels_per_column_spin = QSpinBox()
        self.labels_per_column_spin.setRange(1, 10)
        self.labels_per_column_spin.setValue(self.label_settings['labels_per_column'])
        self.labels_per_column_spin.valueChanged.connect(self.update_label_layout)
        layout_settings_form.addRow("Labels Per Column:", self.labels_per_column_spin)

        # Page Settings Group
        page_settings_group = QGroupBox("Page Settings")
        page_form = QFormLayout(page_settings_group)
        page_form.setLabelAlignment(Qt.AlignRight)

        self.page_x_margin_spin = QSpinBox()
        self.page_x_margin_spin.setRange(0, 50)
        self.page_x_margin_spin.setValue(self.label_settings['page_x_margin'])
        self.page_x_margin_spin.valueChanged.connect(self.update_printer_margins)
        page_form.addRow("Page X Margin (mm):", self.page_x_margin_spin)

        self.page_y_margin_spin = QSpinBox()
        self.page_y_margin_spin.setRange(0, 50)
        self.page_y_margin_spin.setValue(self.label_settings['page_y_margin'])
        self.page_y_margin_spin.valueChanged.connect(self.update_printer_margins)
        page_form.addRow("Page Y Margin (mm):", self.page_y_margin_spin)

        self.page_x_spacing_spin = QSpinBox()
        self.page_x_spacing_spin.setRange(0, 50)
        self.page_x_spacing_spin.setValue(self.label_settings['page_x_spacing'])
        self.page_x_spacing_spin.valueChanged.connect(self.update_printer_spacing)
        page_form.addRow("Page X Spacing (mm):", self.page_x_spacing_spin)

        self.page_y_spacing_spin = QSpinBox()
        self.page_y_spacing_spin.setRange(0, 50)
        self.page_y_spacing_spin.setValue(self.label_settings['page_y_spacing'])
        self.page_y_spacing_spin.valueChanged.connect(self.update_printer_spacing)
        page_form.addRow("Page Y Spacing (mm):", self.page_y_spacing_spin)

        # Add groups to settings_layout
        settings_layout.addWidget(barcode_settings_group)
        settings_layout.addWidget(layout_settings_group)
        settings_layout.addWidget(page_settings_group)
        settings_layout.addStretch()

        # Output Tab
        output_tab = QWidget()
        output_layout = QFormLayout(output_tab)
        output_layout.setLabelAlignment(Qt.AlignRight)
        tabs.addTab(output_tab, "Output")

        self.format_combo = QComboBox()
        self.format_combo.addItems(["PDF", "PNG", "SVG"])
        output_layout.addRow("Output Format:", self.format_combo)

        self.copies_spin = QSpinBox()
        self.copies_spin.setRange(1, 100)
        self.copies_spin.setValue(1)
        output_layout.addRow("Number of Copies:", self.copies_spin)

        self.labels_per_page_spin = QSpinBox()
        self.labels_per_page_spin.setRange(1, 100)
        self.labels_per_page_spin.setValue(1)
        output_layout.addRow("Labels Per Page:", self.labels_per_page_spin)

        # Actions Tab
        actions_tab = QWidget()
        actions_layout = QVBoxLayout(actions_tab)
        tabs.addTab(actions_tab, "Actions")

        # Action Buttons
        action_buttons_layout = QHBoxLayout()
        self.generate_btn = QPushButton("Generate Barcodes")
        self.generate_btn.setFont(QFont("Segoe UI", 12, QFont.Bold))
       # self.generate_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.generate_btn.clicked.connect(self.generate_barcodes)
        action_buttons_layout.addWidget(self.generate_btn)

        self.save_btn = QPushButton("Save as PDF/PNG/SVG")
        self.save_btn.setFont(QFont("Segoe UI", 12, QFont.Bold))
       # self.save_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.save_btn.clicked.connect(self.save_barcodes)
        self.save_btn.setEnabled(False)
        action_buttons_layout.addWidget(self.save_btn)

        self.print_btn = QPushButton("Print Labels")
        self.print_btn.setFont(QFont("Segoe UI", 12, QFont.Bold))
      #  self.print_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.print_btn.clicked.connect(self.print_labels)
        self.print_btn.setEnabled(False)
        action_buttons_layout.addWidget(self.print_btn)
        action_buttons_layout.addStretch()

        actions_layout.addLayout(action_buttons_layout)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        actions_layout.addWidget(self.progress_bar)

        # Preview Section
        preview_group = QGroupBox("Label Preview")
        preview_layout = QVBoxLayout(preview_group)
        main_layout.addWidget(preview_group)

        self.preview_label = QLabel("No preview available.")
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setFrameShape(QFrame.Box)
        self.preview_label.setFixedHeight(300)
        preview_layout.addWidget(self.preview_label)

        self.text_input = QLineEdit(self)
        self.text_input.setPlaceholderText("Enter sample text for preview")
        self.text_input.textChanged.connect(self.update_preview)
        preview_layout.addWidget(self.text_input)
        '''
        preview_form = QFormLayout()
        self.row_spin = QSpinBox(self)
        self.row_spin.setRange(1, 10)
        self.row_spin.setValue(2)
        self.row_spin.valueChanged.connect(self.update_preview)

        self.column_spin = QSpinBox(self)
        self.column_spin.setRange(1, 10)
        self.column_spin.setValue(2)
        self.column_spin.valueChanged.connect(self.update_preview)'''

       # preview_form.addRow("Preview Rows:", self.row_spin)
       # preview_form.addRow("Preview Columns:", self.column_spin)
       # preview_layout.addLayout(preview_form)

        # Call update_preview at end
        self.update_preview()

    def run(self):
        try:
            total = len(self.products)
            for idx, product in enumerate(self.products, 1):
                self.progress.emit(int((idx / total) * 100))
                self.generate_label(product)
            if self.output_format == "PDF":
                self.create_pdf()
            self.finished.emit(self.save_path)
        except Exception as e:
            logger.exception(f"Error during barcode generation: {e}")
            self.finished.emit("")

    @staticmethod
    def sanitize_filename(name):
        """Sanitize the product name to create a valid filename."""
        return re.sub(r'[\\/*?:"<>|]', "", name)

    def generate_label(self, product):
        """Generates a single barcode label for a product."""
        try:
            # Generate barcode using selected barcode type
            barcode_type = self.label_settings.get('barcode_type', 'code128')
            if barcode_type == 'qrcode':
                # Placeholder: Implement QR Code generation if needed
                # For simplicity, default to code128
                barcode_type = 'code128'

            barcode_class = barcode.get_barcode_class(barcode_type)
            product_code_value = product.code if product.code else "UNKNOWN"
            barcode_obj = barcode_class(product_code_value, writer=ImageWriter())
            barcode_io = io.BytesIO()
            barcode_options = {
                "module_height": self.label_settings.get('barcode_module_height', 15.0),
                "font_size": self.label_settings.get('barcode_font_size', 10),
                "text_distance": self.label_settings.get('barcode_text_distance', 1),
                "write_text": self.label_settings.get('barcode_write_text', False)  # Disable default text
            }
            barcode_obj.write(barcode_io, options=barcode_options)
            barcode_image = Image.open(barcode_io).convert("RGBA")

            # Convert label size from mm to pixels (DPI from settings)
            dpi = self.label_settings.get('dpi', 300)
            width_mm = self.label_settings.get('width_mm', 50)
            height_mm = self.label_settings.get('height_mm', 30)
            width_px = int((width_mm / 25.4) * dpi)
            height_px = int((height_mm / 25.4) * dpi)
            label_image = Image.new('RGBA', (width_px, height_px), self.label_settings.get('background_color', 'white'))
            draw = ImageDraw.Draw(label_image)

            # Resample filter
            resample = Image.Resampling.LANCZOS if hasattr(Image, 'Resampling') else Image.LANCZOS

            # Paste barcode at specified position
            barcode_width, barcode_height = barcode_image.size
            # Calculate the scaling factor to fit the barcode within the label
            max_barcode_width = width_px - 2 * self.label_settings.get('barcode_x_margin', 10)
            max_barcode_height = height_px / 3  # Allow space for text
            barcode_ratio = min(max_barcode_width / barcode_width, max_barcode_height / barcode_height)
            barcode_new_size = (
                int(barcode_width * barcode_ratio),
                int(barcode_height * barcode_ratio)
            )
            barcode_image = barcode_image.resize(barcode_new_size, resample)
            barcode_x = self.label_settings.get('barcode_x_margin', 10)  # Margin from left
            barcode_y = self.label_settings.get('barcode_y_margin', 10)  # Margin from top
            label_image.paste(barcode_image, (barcode_x, barcode_y), barcode_image)

            # Add product name and price below the barcode
            font_path = self.label_settings.get('font_path', os.path.join(os.path.dirname(__file__), 'fonts', 'Arial.ttf'))
            if os.path.exists(font_path):
                try:
                    font = ImageFont.truetype(font_path, size=self.label_settings.get('font_size', 24))
                except Exception as e:
                    logger.exception(f"Error loading font: {e}. Using default font.")
                    font = ImageFont.load_default()
            else:
                font = ImageFont.load_default()
                logger.warning(f"Font file not found at {font_path}. Using default font.")

            price_text = f"RS {product.sale_price_single:.2f}"
            text = f"{product.name}\n{price_text}"
            text_color = self.label_settings.get('text_color', 'black')

            # Calculate text size using textbbox
            bbox = draw.textbbox((0, 0), text, font=font, spacing=self.label_settings.get('text_spacing', 4))
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            # Center the text below the barcode
            text_x = (width_px - text_width) // 2
            text_y = barcode_y + barcode_new_size[1] + self.label_settings.get('text_margin', 10)
            draw.multiline_text(
                (text_x, text_y),
                text,
                fill=text_color,
                font=font,
                align='center',
                spacing=self.label_settings.get('text_spacing', 4)
            )

            # Save label image
            labels_dir = os.path.join(self.save_path, 'labels')
            os.makedirs(labels_dir, exist_ok=True)
            sanitized_name = self.sanitize_filename(product.name)
            label_filename = f"{sanitized_name}_{product.sale_price_single:.2f}.png"
            label_path = os.path.join(labels_dir, label_filename)
            label_image.save(label_path, format='PNG')
            logger.info(f"Generated barcode label for product {product.code} at {label_path}")
        except:
            return None
    def create_pdf(self):
            """Creates a PDF containing all barcode labels."""
            try:
                pdf_path = os.path.join(self.save_path, "barcode_labels.pdf")
                page_size = self.label_settings.get('page_size', 'A4')
                if page_size == 'A4':
                    c = canvas.Canvas(pdf_path, pagesize=A4)
                    page_width, page_height = A4
                elif page_size == 'Letter':
                    c = canvas.Canvas(pdf_path, pagesize=letter)
                    page_width, page_height = letter
                elif page_size == 'Landscape A4':
                    c = canvas.Canvas(pdf_path, pagesize=landscape(A4))
                    page_width, page_height = landscape(A4)
                else:
                    c = canvas.Canvas(pdf_path, pagesize=A4)
                    page_width, page_height = A4
                    logger.warning(f"Unsupported page size '{page_size}'. Defaulting to A4.")

                labels_dir = os.path.join(self.save_path, 'labels')
                if not os.path.exists(labels_dir):
                    logger.error(f"Labels directory not found at {labels_dir}.")
                    return

                label_files = sorted([
                    os.path.join(labels_dir, f) for f in os.listdir(labels_dir)
                    if f.endswith('.png')
                ])

                if not label_files:
                    logger.warning("No label images found to include in PDF.")
                    return

                labels_per_row = self.label_settings.get('labels_per_row', 2)
                labels_per_column = self.label_settings.get('labels_per_column', 5)
                label_width_mm = self.label_settings.get('width_mm', 50)
                label_height_mm = self.label_settings.get('height_mm', 30)

                # Convert mm to points (1 mm = 2.83465 points)
                label_width_pt = label_width_mm * 2.83465
                label_height_pt = label_height_mm * 2.83465

                x_margin_pt = self.label_settings.get('page_x_margin', 10) * 2.83465
                y_margin_pt = self.label_settings.get('page_y_margin', 10) * 2.83465
                x_spacing_pt = self.label_settings.get('page_x_spacing', 5) * 2.83465
                y_spacing_pt = self.label_settings.get('page_y_spacing', 5) * 2.83465

                for idx, label_path in enumerate(label_files):
                    row = (idx // labels_per_row) % labels_per_column
                    col = idx % labels_per_row

                    if row >= labels_per_column:
                        c.showPage()
                        row = 0
                        col = 0

                    x_position = x_margin_pt + col * (label_width_pt + x_spacing_pt)
                    y_position = page_height - y_margin_pt - (row + 1) * (label_height_pt + y_spacing_pt)

                    try:
                        c.drawImage(label_path, x_position, y_position, width=label_width_pt, height=label_height_pt)
                    except Exception as e:
                        logger.exception(f"Error adding label {label_path} to PDF: {e}")

                c.save()
                logger.info(f"Generated PDF with barcode labels at {pdf_path}")

            except Exception as e:
                logger.exception(f"Error creating PDF: {e}")



class BarcodeGeneratorView(QWidget):
    def __init__(self, session: Session, main_window, parent=None):
        super().__init__(parent)
        self.session = session
        self.main_window = main_window
        self.generated_path = None
        self.output_format = None
        self.label_settings = {
            'barcode_type': 'code128',  # Default barcode type
            'barcode_module_height': 15.0,
            'barcode_font_size': 10,
            'barcode_text_distance': 1,
            'barcode_write_text': False,  # Disable default text
            'barcode_scaling_factor': 1.5,
            'barcode_x_margin': 10,  # mm
            'barcode_y_margin': 10,  # mm
            'font_path': os.path.join(os.path.dirname(__file__), 'fonts', 'Arial.ttf'),
            'font_size': 24,
            'text_color': 'black',
            'background_color': 'white',
            'text_margin': 10,  # mm
            'text_spacing': 4,
            'labels_per_row': 2,
            'labels_per_column': 5,
            'page_x_margin': 10,  # mm
            'page_y_margin': 10,  # mm
            'page_x_spacing': 5,  # mm
            'page_y_spacing': 5,  # mm
            'width_mm': 50,  # Default label width in mm
            'height_mm': 30,  # Default label height in mm
            'dpi': 300,
            'page_size': 'A4'  # Options: 'A4', 'Letter', 'Landscape A4'
        }
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)
        self.setLayout(layout)

        # Title Section
        title_label = QLabel("Advanced Barcode Generator")
        title_label.setFont(QFont("Segoe UI", 24, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        # Instructions
        instructions = QLabel("Select products to generate barcodes. Customize label settings and layout as needed.")
        instructions.setFont(QFont("Segoe UI", 12))
        instructions.setAlignment(Qt.AlignCenter)
        instructions.setWordWrap(True)
        layout.addWidget(instructions)

        # Tabs for Organization
        tabs = QTabWidget()
        layout.addWidget(tabs)

        # Products Tab
        products_tab = QWidget()
        products_layout = QVBoxLayout()
        products_tab.setLayout(products_layout)
        tabs.addTab(products_tab, "Products")

        # Select All Checkbox
        select_all_layout = QHBoxLayout()
        self.select_all_checkbox = QCheckBox("Select All")
        self.select_all_checkbox.setFont(QFont("Segoe UI", 12))
        self.select_all_checkbox.stateChanged.connect(self.select_all_products)
        select_all_layout.addWidget(self.select_all_checkbox)
        select_all_layout.addStretch()
        products_layout.addLayout(select_all_layout)

        # Products Table within a Scroll Area
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_content = QWidget()
        self.product_table = QTableWidget(0, 5)
        self.product_table.setHorizontalHeaderLabels(["Select", "Product Name", "Product Code", "Price (RS)", "Stock"])
        self.product_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.product_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.product_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.product_table.setStyleSheet("""
            QTableWidget {
                background-color: #ffffff;
                border: 1px solid #ddd;
                border-radius: 5px;
            }
            QHeaderView::section {
                background-color: #34495E;
                color: white;
                font-weight: bold;
                padding: 10px;
                border: none;
            }
            QTableWidget::item {
                padding: 5px;
            }
            QCheckBox {
                margin-left: 10px;
            }
        """)
        table_layout = QVBoxLayout()
        table_layout.addWidget(self.product_table)
        scroll_content.setLayout(table_layout)
        scroll_area.setWidget(scroll_content)
        products_layout.addWidget(scroll_area)

        self.load_products()

        # Settings Tab
        settings_tab = QWidget()
        settings_layout = QGridLayout()
        settings_tab.setLayout(settings_layout)
        tabs.addTab(settings_tab, "Settings")

        # Barcode Type Selection
        barcode_type_label = QLabel("Barcode Type:")
        barcode_type_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(barcode_type_label, 0, 0, Qt.AlignRight)

        self.barcode_type_combo = QComboBox()
        self.barcode_type_combo.setFont(QFont("Segoe UI", 12))
        self.barcode_type_combo.addItems(["Code128", "EAN13", "EAN8", "UPC", "QR Code"])
        self.barcode_type_combo.currentTextChanged.connect(self.update_barcode_type)
        settings_layout.addWidget(self.barcode_type_combo, 0, 1)

        # Font Selection
        font_label = QLabel("Label Font:")
        font_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(font_label, 1, 0, Qt.AlignRight)

        self.font_button = QPushButton("Choose Font")
        self.font_button.setFont(QFont("Segoe UI", 12))
        self.font_button.clicked.connect(self.choose_font)
        settings_layout.addWidget(self.font_button, 1, 1)

        # Text Color Selection
        text_color_label = QLabel("Text Color:")
        text_color_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(text_color_label, 2, 0, Qt.AlignRight)

        self.text_color_button = QPushButton()
        self.text_color_button.setStyleSheet(f"background-color: {self.label_settings['text_color']}")
        self.text_color_button.setFixedSize(50, 25)
        self.text_color_button.clicked.connect(self.choose_text_color)
        settings_layout.addWidget(self.text_color_button, 2, 1, Qt.AlignLeft)

        # Background Color Selection
        bg_color_label = QLabel("Background Color:")
        bg_color_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(bg_color_label, 3, 0, Qt.AlignRight)

        self.bg_color_button = QPushButton()
        self.bg_color_button.setStyleSheet(f"background-color: {self.label_settings['background_color']}")
        self.bg_color_button.setFixedSize(50, 25)
        self.bg_color_button.clicked.connect(self.choose_bg_color)
        settings_layout.addWidget(self.bg_color_button, 3, 1, Qt.AlignLeft)

        # DPI Selection
        dpi_label = QLabel("DPI:")
        dpi_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(dpi_label, 4, 0, Qt.AlignRight)

        self.dpi_spin = QSpinBox()
        self.dpi_spin.setRange(72, 1200)
        self.dpi_spin.setValue(self.label_settings['dpi'])
        self.dpi_spin.setFont(QFont("Segoe UI", 12))
        self.dpi_spin.valueChanged.connect(self.update_dpi)
        settings_layout.addWidget(self.dpi_spin, 4, 1)

        # Label Dimensions
        width_label = QLabel("Label Width (mm):")
        width_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(width_label, 5, 0, Qt.AlignRight)

        self.width_spin = QSpinBox()
        self.width_spin.setRange(10, 500)
        self.width_spin.setValue(self.label_settings['width_mm'])
        self.width_spin.setFont(QFont("Segoe UI", 12))
        self.width_spin.valueChanged.connect(self.update_label_dimensions)
        settings_layout.addWidget(self.width_spin, 5, 1)

        height_label = QLabel("Label Height (mm):")
        height_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(height_label, 6, 0, Qt.AlignRight)

        self.height_spin = QSpinBox()
        self.height_spin.setRange(10, 500)
        self.height_spin.setValue(self.label_settings['height_mm'])
        self.height_spin.setFont(QFont("Segoe UI", 12))
        self.height_spin.valueChanged.connect(self.update_label_dimensions)
        settings_layout.addWidget(self.height_spin, 6, 1)

        # Page Size Selection (Including Thermal Label Sizes)
        page_size_label = QLabel("Page Size:")
        page_size_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(page_size_label, 7, 0, Qt.AlignRight)

        self.page_size_combo = QComboBox()
        self.page_size_combo.setFont(QFont("Segoe UI", 12))
        # Common thermal label sizes in mm
        self.page_size_combo.addItems([
            "A4", "Letter", "Landscape A4",
            "2\" x 1\" (50mm x 25mm)",
            "3\" x 2\" (75mm x 50mm)",
            "4\" x 6\" (100mm x 150mm)"
        ])
        self.page_size_combo.currentTextChanged.connect(self.update_page_size)
        settings_layout.addWidget(self.page_size_combo, 7, 1)

        # Save/Load Template Buttons
        template_save_btn = QPushButton("Save Template")
        template_save_btn.setFont(QFont("Segoe UI", 12))
        template_save_btn.clicked.connect(self.save_template)
        settings_layout.addWidget(template_save_btn, 8, 0)

        template_load_btn = QPushButton("Load Template")
        template_load_btn.setFont(QFont("Segoe UI", 12))
        template_load_btn.clicked.connect(self.load_template)
        settings_layout.addWidget(template_load_btn, 8, 1)

        # Label Layout Settings
        labels_per_row_label = QLabel("Labels Per Row:")
        labels_per_row_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(labels_per_row_label, 9, 0, Qt.AlignRight)

        self.labels_per_row_spin = QSpinBox()
        self.labels_per_row_spin.setRange(1, 10)
        self.labels_per_row_spin.setValue(self.label_settings['labels_per_row'])
        self.labels_per_row_spin.setFont(QFont("Segoe UI", 12))
        self.labels_per_row_spin.valueChanged.connect(self.update_label_layout)
        settings_layout.addWidget(self.labels_per_row_spin, 9, 1)

        labels_per_column_label = QLabel("Labels Per Column:")
        labels_per_column_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(labels_per_column_label, 10, 0, Qt.AlignRight)

        self.labels_per_column_spin = QSpinBox()
        self.labels_per_column_spin.setRange(1, 10)
        self.labels_per_column_spin.setValue(self.label_settings['labels_per_column'])
        self.labels_per_column_spin.setFont(QFont("Segoe UI", 12))
        self.labels_per_column_spin.valueChanged.connect(self.update_label_layout)
        settings_layout.addWidget(self.labels_per_column_spin, 10, 1)

        # Printer Margins
        page_x_margin_label = QLabel("Page X Margin (mm):")
        page_x_margin_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(page_x_margin_label, 11, 0, Qt.AlignRight)

        self.page_x_margin_spin = QSpinBox()
        self.page_x_margin_spin.setRange(0, 50)
        self.page_x_margin_spin.setValue(self.label_settings['page_x_margin'])
        self.page_x_margin_spin.setFont(QFont("Segoe UI", 12))
        self.page_x_margin_spin.valueChanged.connect(self.update_printer_margins)
        settings_layout.addWidget(self.page_x_margin_spin, 11, 1)

        page_y_margin_label = QLabel("Page Y Margin (mm):")
        page_y_margin_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(page_y_margin_label, 12, 0, Qt.AlignRight)

        self.page_y_margin_spin = QSpinBox()
        self.page_y_margin_spin.setRange(0, 50)
        self.page_y_margin_spin.setValue(self.label_settings['page_y_margin'])
        self.page_y_margin_spin.setFont(QFont("Segoe UI", 12))
        self.page_y_margin_spin.valueChanged.connect(self.update_printer_margins)
        settings_layout.addWidget(self.page_y_margin_spin, 12, 1, Qt.AlignLeft)

        # Printer Spacing
        page_x_spacing_label = QLabel("Page X Spacing (mm):")
        page_x_spacing_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(page_x_spacing_label, 13, 0, Qt.AlignRight)

        self.page_x_spacing_spin = QSpinBox()
        self.page_x_spacing_spin.setRange(0, 50)
        self.page_x_spacing_spin.setValue(self.label_settings['page_x_spacing'])
        self.page_x_spacing_spin.setFont(QFont("Segoe UI", 12))
        self.page_x_spacing_spin.valueChanged.connect(self.update_printer_spacing)
        settings_layout.addWidget(self.page_x_spacing_spin, 13, 1)

        page_y_spacing_label = QLabel("Page Y Spacing (mm):")
        page_y_spacing_label.setFont(QFont("Segoe UI", 12))
        settings_layout.addWidget(page_y_spacing_label, 14, 0, Qt.AlignRight)

        self.page_y_spacing_spin = QSpinBox()
        self.page_y_spacing_spin.setRange(0, 50)
        self.page_y_spacing_spin.setValue(self.label_settings['page_y_spacing'])
        self.page_y_spacing_spin.setFont(QFont("Segoe UI", 12))
        self.page_y_spacing_spin.valueChanged.connect(self.update_printer_spacing)
        settings_layout.addWidget(self.page_y_spacing_spin, 14, 1, Qt.AlignLeft)

        # Output Format Tab
        output_tab = QWidget()
        output_layout = QGridLayout()
        output_tab.setLayout(output_layout)
        tabs.addTab(output_tab, "Output")

        # Output Format Selection
        output_format_label = QLabel("Output Format:")
        output_format_label.setFont(QFont("Segoe UI", 12))
        output_layout.addWidget(output_format_label, 0, 0, Qt.AlignRight)

        self.format_combo = QComboBox()
        self.format_combo.setFont(QFont("Segoe UI", 12))
        self.format_combo.addItems(["PDF", "PNG", "SVG"])
        output_layout.addWidget(self.format_combo, 0, 1)

        # Number of Copies
        copies_label = QLabel("Number of Copies:")
        copies_label.setFont(QFont("Segoe UI", 12))
        output_layout.addWidget(copies_label, 1, 0, Qt.AlignRight)

        self.copies_spin = QSpinBox()
        self.copies_spin.setRange(1, 100)
        self.copies_spin.setValue(1)
        self.copies_spin.setFont(QFont("Segoe UI", 12))
        output_layout.addWidget(self.copies_spin, 1, 1)

        # Labels per Page
        labels_per_page_label = QLabel("Labels Per Page:")
        labels_per_page_label.setFont(QFont("Segoe UI", 12))
        output_layout.addWidget(labels_per_page_label, 2, 0, Qt.AlignRight)

        self.labels_per_page_spin = QSpinBox()
        self.labels_per_page_spin.setRange(1, 100)
        self.labels_per_page_spin.setValue(1)
        self.labels_per_page_spin.setFont(QFont("Segoe UI", 12))
        output_layout.addWidget(self.labels_per_page_spin, 2, 1)

        # Actions Tab
        actions_tab = QWidget()
        actions_layout = QVBoxLayout()
        actions_tab.setLayout(actions_layout)
        tabs.addTab(actions_tab, "Actions")

        # Action Buttons Group
        button_group = QGroupBox("Actions")
        button_layout = QHBoxLayout()
        button_group.setLayout(button_layout)
        actions_layout.addWidget(button_group)

        self.generate_btn = QPushButton("Generate Barcodes")
        self.generate_btn.setFont(QFont("Segoe UI", 12, QFont.Bold))
      #  self.generate_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.generate_btn.clicked.connect(self.generate_barcodes)
        button_layout.addWidget(self.generate_btn)

        self.save_btn = QPushButton("Save as PDF/PNG/SVG")
        self.save_btn.setFont(QFont("Segoe UI", 12, QFont.Bold))
       # self.save_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.save_btn.clicked.connect(self.save_barcodes)
        self.save_btn.setEnabled(False)
        button_layout.addWidget(self.save_btn)

        self.print_btn = QPushButton("Print Labels")
        self.print_btn.setFont(QFont("Segoe UI", 12, QFont.Bold))
       # self.print_btn.setCursor(QCursor(Qt.PointingHandCursor))
        self.print_btn.clicked.connect(self.print_labels)
        self.print_btn.setEnabled(False)
        button_layout.addWidget(self.print_btn)

        button_layout.addStretch()

        # Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        actions_layout.addWidget(self.progress_bar)

        # Preview Section
        preview_group = QGroupBox("Label Preview")
        preview_layout = QVBoxLayout()
        preview_group.setLayout(preview_layout)
        layout.addWidget(preview_group)

        self.preview_label = QLabel("No preview available.")
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setFrameShape(QFrame.Box)
        self.preview_label.setFixedHeight(400)
        preview_layout.addWidget(self.preview_label)

        # Connect signals for dynamic preview
        self.barcode_type_combo.currentTextChanged.connect(self.update_preview)
        self.text_color_button.clicked.connect(self.update_preview)
        self.bg_color_button.clicked.connect(self.update_preview)
        self.font_button.clicked.connect(self.update_preview)
        self.text_input = QLineEdit(self)
        self.text_input.setPlaceholderText("Enter sample text for preview")
        self.text_input.textChanged.connect(self.update_preview)
        preview_layout.addWidget(self.text_input)
        '''
        self.row_spin = QSpinBox(self)
        self.row_spin.setRange(1, 10)
        self.row_spin.setValue(2)
        self.row_spin.valueChanged.connect(self.update_preview)
        preview_layout.addWidget(QLabel("Preview Rows:"))
        preview_layout.addWidget(self.row_spin)

        self.column_spin = QSpinBox(self)
        self.column_spin.setRange(1, 10)
        self.column_spin.setValue(2)
        self.column_spin.valueChanged.connect(self.update_preview)
        preview_layout.addWidget(QLabel("Preview Columns:"))
        preview_layout.addWidget(self.column_spin)
            '''
        self.update_preview()

    def load_products(self):
        """Loads products from the DB into the table."""
        try:
            products = self.session.query(Product).order_by(Product.name).all()
            self.product_table.setRowCount(0)
            for product in products:
                row_position = self.product_table.rowCount()
                self.product_table.insertRow(row_position)

                # Checkbox for selection
                checkbox = QCheckBox()
               # checkbox.setCursor(QCursor(Qt.PointingHandCursor))
                checkbox.setStyleSheet("QCheckBox::indicator { width: 20px; height: 20px; }")
                checkbox.stateChanged.connect(self.update_preview)
                self.product_table.setCellWidget(row_position, 0, checkbox)

                # Product Name
                name_item = QTableWidgetItem(product.name)
                name_item.setFont(QFont("Segoe UI", 12))
                self.product_table.setItem(row_position, 1, name_item)

                # Product Code
                code_item = QTableWidgetItem(product.code)
                code_item.setFont(QFont("Segoe UI", 12))
                self.product_table.setItem(row_position, 2, code_item)

                # Price
                price_item = QTableWidgetItem(f"{product.sale_price_single:.2f}")
                price_item.setFont(QFont("Segoe UI", 12))
                price_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.product_table.setItem(row_position, 3, price_item)

                # Stock
                stock_item = QTableWidgetItem(str(product.stock))
                stock_item.setFont(QFont("Segoe UI", 12))
                stock_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.product_table.setItem(row_position, 4, stock_item)

            logger.info("Loaded products into barcode generator table.")
        except Exception as e:
            logger.exception(f"Error loading products: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load products: {e}")

    def select_all_products(self, state):
        try:
            for row in range(self.product_table.rowCount()):
                checkbox = self.product_table.cellWidget(row, 0)
                if checkbox:
                    checkbox.blockSignals(True)  # Prevent triggering update_preview multiple times
                    checkbox.setChecked(state == Qt.Checked)
                    checkbox.blockSignals(False)
            self.update_preview()
        except Exception as e:
            logger.exception(f"Error selecting all products: {e}")
            QMessageBox.critical(self, "Error", f"Failed to select/deselect all: {e}")

    def update_barcode_type(self, text):
        self.label_settings['barcode_type'] = text.lower()
        self.update_preview()

    def choose_font(self):
        font, ok = QFontDialog.getFont(QFont("Arial", self.label_settings['font_size']), self, "Choose Font")
        if ok:
            # Update font settings
            selected_font_family = font.family()
            font_path = os.path.join(os.path.dirname(__file__), 'fonts', f"{selected_font_family}.ttf")
            if os.path.exists(font_path):
                self.label_settings['font_path'] = font_path
                self.font_button.setText(selected_font_family)
            else:
                # If custom font not found, notify user and use default font
                QMessageBox.warning(self, "Font Not Found",
                                    f"Font file for {selected_font_family} not found. Using default font.")
                self.label_settings['font_path'] = ""  # Use default font
                self.font_button.setText("Default Font")
            self.label_settings['font_size'] = font.pointSize()
            self.update_preview()

    def choose_text_color(self):
        color = QColorDialog.getColor(QColor(self.label_settings['text_color']), self, "Choose Text Color")
        if color.isValid():
            self.label_settings['text_color'] = color.name()
            self.text_color_button.setStyleSheet(f"background-color: {color.name()}")
            self.update_preview()

    def choose_bg_color(self):
        color = QColorDialog.getColor(QColor(self.label_settings['background_color']), self, "Choose Background Color")
        if color.isValid():
            self.label_settings['background_color'] = color.name()
            self.bg_color_button.setStyleSheet(f"background-color: {color.name()}")
            self.update_preview()

    def update_dpi(self, value):
        self.label_settings['dpi'] = value
        self.update_preview()

    def update_label_dimensions(self):
        self.label_settings['width_mm'] = self.width_spin.value()
        self.label_settings['height_mm'] = self.height_spin.value()
        self.update_preview()

    def update_page_size(self, text):
        # Adjust label dimensions based on selected page size
        if text == "2\" x 1\" (50mm x 25mm)":
            self.width_spin.setValue(50)
            self.height_spin.setValue(25)
        elif text == "3\" x 2\" (75mm x 50mm)":
            self.width_spin.setValue(75)
            self.height_spin.setValue(50)
        elif text == "4\" x 6\" (100mm x 150mm)":
            self.width_spin.setValue(100)
            self.height_spin.setValue(150)
        elif text == "Landscape A4":
            # Typically, A4 landscape has the same dimensions but rotated
            pass  # No change needed here
        elif text == "A4" or text == "Letter":
            # Standard sizes, no label dimensions adjustment
            pass
        self.label_settings['page_size'] = text
        self.update_preview()

    def update_label_layout(self):
        self.label_settings['labels_per_row'] = self.labels_per_row_spin.value()
        self.label_settings['labels_per_column'] = self.labels_per_column_spin.value()
        self.update_preview()

    def update_printer_margins(self):
        self.label_settings['page_x_margin'] = self.page_x_margin_spin.value()
        self.label_settings['page_y_margin'] = self.page_y_margin_spin.value()
        self.update_preview()

    def update_printer_spacing(self):
        self.label_settings['page_x_spacing'] = self.page_x_spacing_spin.value()
        self.label_settings['page_y_spacing'] = self.page_y_spacing_spin.value()
        self.update_preview()

    def save_template(self):
        template_path, _ = QFileDialog.getSaveFileName(self, "Save Template", "", "JSON Files (*.json)")
        if not template_path:
            return
        try:
            with open(template_path, 'w') as f:
                json.dump(self.label_settings, f, indent=4)
            QMessageBox.information(self, "Success", f"Template saved successfully at:\n{template_path}")
            logger.info(f"Saved template at {template_path}")
        except Exception as e:
            logger.exception(f"Error saving template: {e}")
            QMessageBox.critical(self, "Error", f"Failed to save template: {e}")

    def load_template(self):
        template_path, _ = QFileDialog.getOpenFileName(self, "Load Template", "", "JSON Files (*.json)")
        if not template_path:
            return
        try:
            with open(template_path, 'r') as f:
                loaded_settings = json.load(f)
            # Update label_settings with loaded settings
            self.label_settings.update(loaded_settings)
            # Update UI elements to reflect loaded settings
            barcode_type = loaded_settings.get('barcode_type', 'code128').upper()
            index = self.barcode_type_combo.findText(barcode_type)
            if index != -1:
                self.barcode_type_combo.setCurrentIndex(index)
            else:
                self.barcode_type_combo.setCurrentText("Code128")  # Default value if not found

            # Update Font
            font_path = self.label_settings.get('font_path', "")
            if font_path and os.path.exists(font_path):
                font_family = os.path.splitext(os.path.basename(font_path))[0]
                self.font_button.setText(font_family)
            else:
                self.font_button.setText("Default Font")

            self.text_color_button.setStyleSheet(f"background-color: {self.label_settings.get('text_color', 'black')}")
            self.bg_color_button.setStyleSheet(f"background-color: {self.label_settings.get('background_color', 'white')}")
            self.dpi_spin.setValue(self.label_settings.get('dpi', 300))
            self.width_spin.setValue(self.label_settings.get('width_mm', 50))
            self.height_spin.setValue(self.label_settings.get('height_mm', 30))
            self.page_size_combo.setCurrentText(self.label_settings.get('page_size', 'A4'))
            self.labels_per_row_spin.setValue(self.label_settings.get('labels_per_row', 2))
            self.labels_per_column_spin.setValue(self.label_settings.get('labels_per_column', 5))
            self.page_x_margin_spin.setValue(self.label_settings.get('page_x_margin', 10))
            self.page_y_margin_spin.setValue(self.label_settings.get('page_y_margin', 10))
            self.page_x_spacing_spin.setValue(self.label_settings.get('page_x_spacing', 5))
            self.page_y_spacing_spin.setValue(self.label_settings.get('page_y_spacing', 5))
            self.update_preview()
            QMessageBox.information(self, "Success", f"Template loaded successfully from:\n{template_path}")
            logger.info(f"Loaded template from {template_path}")
        except Exception as e:
            logger.exception(f"Error loading template: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load template: {e}")

    def get_selected_products(self):
        selected_products = []
        try:
            for row in range(self.product_table.rowCount()):
                checkbox = self.product_table.cellWidget(row, 0)
                if checkbox and checkbox.isChecked():
                    product_code = self.product_table.item(row, 2).text()
                    product = self.session.query(Product).filter_by(code=product_code).first()
                    if product:
                        selected_products.append(product)
            return selected_products
        except Exception as e:
            logger.exception(f"Error retrieving selected products: {e}")
            QMessageBox.critical(self, "Error", f"Failed to retrieve selected products: {e}")
            return []

    def generate_barcodes(self):
        self.selected_products = self.get_selected_products()
        if not self.selected_products:
            QMessageBox.warning(self, "No Selection", "Select at least one product.")
            return

        output_format = self.format_combo.currentText()
        copies = self.copies_spin.value()
        labels_per_page = self.labels_per_page_spin.value()

        save_dir = QFileDialog.getExistingDirectory(self, "Select Save Directory")
        if not save_dir:
            return

        # Adjust save path based on output format
        if output_format in ["PNG", "SVG"]:
            save_path = os.path.join(save_dir, 'barcode_labels')
            os.makedirs(save_path, exist_ok=True)
        else:
            save_path = save_dir

        # Disable buttons to prevent multiple operations
        self.generate_btn.setEnabled(False)
        self.save_btn.setEnabled(False)
        self.print_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)

        # Update label settings with current layout
        self.label_settings['labels_per_row'] = self.labels_per_row_spin.value()
        self.label_settings['labels_per_column'] = self.labels_per_column_spin.value()

        # Start barcode generation thread
        self.barcode_thread = BarcodeGeneratorThread(
            products=self.selected_products,
            label_settings=self.label_settings,
            save_path=save_path,
            output_format=output_format
        )
        self.barcode_thread.progress.connect(self.update_progress)
        self.barcode_thread.finished.connect(partial(self.barcode_generation_finished, output_format=output_format))
        self.barcode_thread.start()

    def update_progress(self, value):
        self.progress_bar.setValue(value)

    def barcode_generation_finished(self, path, output_format):
        self.generate_btn.setEnabled(True)
        self.save_btn.setEnabled(True)
        self.print_btn.setEnabled(True)
        self.progress_bar.setVisible(False)

        if path:
            if output_format == "PDF":
                pdf_path = os.path.join(path, 'barcode_labels.pdf')
                QMessageBox.information(self, "Success", f"Barcodes generated and saved as PDF at:\n{pdf_path}")
                self.generated_path = pdf_path
                self.output_format = output_format
            elif output_format == "PNG":
                QMessageBox.information(self, "Success", f"Barcodes generated and saved as PNGs in:\n{path}")
                self.generated_path = path
                self.output_format = output_format
            elif output_format == "SVG":
                QMessageBox.information(self, "Success", f"Barcodes generated and saved as SVGs in:\n{path}")
                self.generated_path = path
                self.output_format = output_format
        else:
            QMessageBox.critical(self, "Error", "Failed to generate barcodes.")
            self.generated_path = None

    def save_barcodes(self):
        if not self.generated_path:
            QMessageBox.warning(self, "No Barcodes", "No barcodes generated.")
            return

        QMessageBox.information(self, "Save Successful", f"Barcodes saved at:\n{self.generated_path}")
        logger.info(f"Barcodes saved at {self.generated_path}")

    def print_labels(self):
        if not self.generated_path:
            QMessageBox.warning(self, "No Barcodes", "No barcodes generated.")
            return

        try:
            output_format = self.output_format
            if output_format == "PDF":
                self.print_pdf(self.generated_path)
            elif output_format in ["PNG", "SVG"]:
                files = sorted([
                    os.path.join(self.generated_path, f) for f in os.listdir(self.generated_path)
                    if f.endswith(f'.{output_format.lower()}')
                ])
                if files:
                    for file_path in files:
                        self.print_file(file_path)
                else:
                    QMessageBox.warning(self, f"No {output_format} Files", f"No {output_format} files found to print.")
        except Exception as e:
            logger.exception(f"Error printing barcodes: {e}")
            QMessageBox.critical(self, "Error", f"Failed to print barcodes: {e}")

    def print_pdf(self, pdf_path):
        try:
            if sys.platform == "win32":
                os.startfile(pdf_path, "print")
            elif sys.platform == "darwin":
                subprocess.run(["open", "-a", "Preview", pdf_path, "-g"])
            else:
                subprocess.run(["lp", pdf_path])
            QMessageBox.information(self, "Print", "PDF sent to the printer successfully.")
            logger.info(f"Printed PDF at {pdf_path}")
        except Exception as e:
            logger.exception(f"Error printing PDF: {e}")
            QMessageBox.critical(self, "Error", f"Failed to print PDF: {e}")

    def print_file(self, file_path):
        try:
            if sys.platform == "win32":
                os.startfile(file_path, "print")
            elif sys.platform == "darwin":
                subprocess.run(["open", "-a", "Preview", file_path, "-g"])
            else:
                subprocess.run(["lp", file_path])
            QMessageBox.information(self, "Print", f"Printed {os.path.basename(file_path)} successfully.")
            logger.info(f"Printed file at {file_path}")
        except Exception as e:
            logger.exception(f"Error printing file {file_path}: {e}")
            QMessageBox.critical(self, "Error", f"Failed to print {os.path.basename(file_path)}: {e}")

    def update_preview(self):
        selected_products = self.get_selected_products()
        if not selected_products:
            self.preview_label.setText("No preview available.")
            self.preview_label.setPixmap(QPixmap())
            return

        # Define grid dimensions
        labels_per_row = self.label_settings.get('labels_per_row', 2)
        labels_per_column = self.label_settings.get('labels_per_column', 5)
        total_labels = labels_per_row * labels_per_column

        # Take only up to total_labels products
        products_to_preview = selected_products[:total_labels]
        # If no text is entered, use product name as default
        sample_text = self.text_input.text() or (products_to_preview[0].name if products_to_preview else "")

        # Define label dimensions
        label_width_mm = self.label_settings.get('width_mm', 50)
        label_height_mm = self.label_settings.get('height_mm', 30)
        dpi = self.label_settings.get('dpi', 300)

        label_width_px = int((label_width_mm / 25.4) * dpi)
        label_height_px = int((label_height_mm / 25.4) * dpi)

        # Create a blank grid image
        spacing_px = 10  # Spacing between labels
        grid_width_px = labels_per_row * label_width_px + (labels_per_row + 1) * spacing_px
        grid_height_px = labels_per_column * label_height_px + (labels_per_column + 1) * spacing_px

        grid_image = Image.new('RGBA', (grid_width_px, grid_height_px), self.label_settings.get('background_color', 'white'))
        draw = ImageDraw.Draw(grid_image)

        # Load font
        font_path = self.label_settings.get('font_path', "")
        if font_path and os.path.exists(font_path):
            try:
                font = ImageFont.truetype(font_path, size=self.label_settings.get('font_size', 24))
            except Exception as e:
                logger.exception(f"Error loading font: {e}. Using default font.")
                font = ImageFont.load_default()
        else:
            font = ImageFont.load_default()
            if font_path:
                logger.warning(f"Font file not found at {font_path}. Using default font.")

        # Iterate over products and place their labels on the grid
        for idx, product in enumerate(products_to_preview):
            row = idx // labels_per_row
            col = idx % labels_per_row

            # Calculate position
            x_offset = spacing_px + col * (label_width_px + spacing_px)
            y_offset = spacing_px + row * (label_height_px + spacing_px)

            # Generate barcode image
            barcode_type = self.label_settings.get('barcode_type', 'code128')
            if barcode_type == 'qrcode':
                # Placeholder: Implement QR Code generation if needed
                # For simplicity, default to code128
                barcode_type = 'code128'

            try:
                barcode_class = barcode.get_barcode_class(barcode_type)
                product_code_value = product.code if product.code else "UNKNOWN"
                barcode_obj = barcode_class(product_code_value, writer=ImageWriter())
                barcode_io = io.BytesIO()
                barcode_options = {
                    "module_height": self.label_settings.get('barcode_module_height', 15.0),
                    "font_size": self.label_settings.get('barcode_font_size', 10),
                    "text_distance": self.label_settings.get('barcode_text_distance', 1),
                    "write_text": self.label_settings.get('barcode_write_text', False)  # Disable default text
                }
                barcode_obj.write(barcode_io, options=barcode_options)
                barcode_image = Image.open(barcode_io).convert("RGBA")

                # Resize barcode to fit within label
                max_barcode_width = label_width_px - 2 * self.label_settings.get('barcode_x_margin', 10)
                max_barcode_height = label_height_px / 3  # Allow space for text
                barcode_ratio = min(max_barcode_width / barcode_image.width, max_barcode_height / barcode_image.height)
                barcode_new_size = (
                    int(barcode_image.width * barcode_ratio),
                    int(barcode_image.height * barcode_ratio)
                )
                barcode_image = barcode_image.resize(barcode_new_size, Image.LANCZOS)

                # Paste barcode onto grid
                grid_image.paste(barcode_image, (x_offset + self.label_settings.get('barcode_x_margin', 10),
                                                 y_offset + self.label_settings.get('barcode_y_margin', 10)), barcode_image)

                # Add product name and price
                text = f"{product.name}\nRS {product.sale_price_single:.2f}"
                text_color = self.label_settings.get('text_color', 'black')

                # Calculate text size using textbbox
                bbox = draw.textbbox((0, 0), text, font=font, spacing=self.label_settings.get('text_spacing', 4))
                text_width = bbox[2] - bbox[0]
                text_height = bbox[3] - bbox[1]

                # Center the text below the barcode
                text_x = x_offset + (label_width_px - text_width) // 2
                text_y = y_offset + barcode_new_size[1] + self.label_settings.get('text_margin', 10)

                draw.multiline_text(
                    (text_x, text_y),
                    text,
                    fill=text_color,
                    font=font,
                    align='center',
                    spacing=self.label_settings.get('text_spacing', 4)
                )
            except Exception as e:
                logger.exception(f"Error generating barcode for product {product.code}: {e}")

        # Convert grid image to QPixmap
        try:
            qimage = QImage(grid_image.tobytes("raw", "RGBA"), grid_image.width, grid_image.height, grid_image.width * 4, QImage.Format_RGBA8888)
            pixmap = QPixmap.fromImage(qimage)
            if pixmap.isNull():
                self.preview_label.setText("Failed to generate preview.")
                logger.error("QPixmap is null after generating preview.")
            else:
                # Scale pixmap to fit the preview label
                scaled_pixmap = pixmap.scaled(self.preview_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.preview_label.setPixmap(scaled_pixmap)
        except Exception as e:
            logger.exception(f"Error converting image to QPixmap: {e}")
            self.preview_label.setText("Error generating preview.")

    @staticmethod
    def pil2pixmap(image):
        """Convert PIL Image to QPixmap."""
        image = image.convert("RGBA")
        data = image.tobytes("raw", "RGBA")
        qimage = QImage(data, image.width, image.height, QImage.Format_RGBA8888)
        return QPixmap.fromImage(qimage)


