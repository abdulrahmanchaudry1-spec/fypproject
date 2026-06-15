from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLineEdit, QPushButton,
    QDateEdit, QLabel, QCompleter, QInputDialog, QMessageBox, QFrame
)
from PyQt5.QtCore import QDate, Qt, QSizeF
from PyQt5.QtGui import QFont, QTextDocument
from PyQt5.QtPrintSupport import QPrinter, QPrinterInfo
from googletrans import Translator

from models import Product  # Assuming your models file is correctly set up

class ProductReceiptView(QWidget):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.session = session  # SQLAlchemy session
        
        self.initialize_product_data()  # Load products and setup autocomplete lists
        
        self.setWindowTitle("Product Entry and Receipt Printing")
        self.setStyleSheet(self.load_stylesheet())
        self.resize(500, 350)
        
        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(10)
        
        # Title label
        title_label = QLabel("Product Entry & Receipt Printing", self)
        title_label.setFont(QFont("Arial", 16, QFont.Bold))
        title_label.setAlignment(Qt.AlignCenter)
        main_layout.addWidget(title_label)
        
        # Form layout for inputs
        form_layout = QFormLayout()
        form_layout.setLabelAlignment(Qt.AlignRight)
        form_layout.setFormAlignment(Qt.AlignCenter)
        form_layout.setHorizontalSpacing(20)
        form_layout.setVerticalSpacing(10)
        
        # Product Name (Urdu) input with dropdown suggestions
        self.product_input = CustomLineEditWithDropdown(
            options=self.product_list,
            simple_options=self.simple_product_list,
            parent=self
        )
        self.product_input.setPlaceholderText("Search or type product in Urdu")
        form_layout.addRow("Product Name (Urdu):", self.product_input)
        
        # Manufacturing Date input
        self.mfg_date_input = QDateEdit(self)
        self.mfg_date_input.setDate(QDate.currentDate())
        self.mfg_date_input.setDisplayFormat("dd/MM/yyyy")
        self.mfg_date_input.setCalendarPopup(True)
        form_layout.addRow("Mfg Date:", self.mfg_date_input)
        
        # Expiry Date input
        self.expiry_date_input = QDateEdit(self)
        self.expiry_date_input.setDate(QDate.currentDate())
        self.expiry_date_input.setDisplayFormat("dd/MM/yyyy")
        self.expiry_date_input.setCalendarPopup(True)
        form_layout.addRow("Expiry Date:", self.expiry_date_input)
        
        # Weight input (with basic numeric validation)
        self.weight_input = QLineEdit(self)
        self.weight_input.setPlaceholderText("Enter product weight (kg)")
        form_layout.addRow("Weight (kg):", self.weight_input)
        
        main_layout.addLayout(form_layout)
        
        # Horizontal layout for buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        self.print_button = QPushButton("Print Receipt", self)
        self.print_button.setFont(QFont("Arial", 11, QFont.Bold))
        self.print_button.clicked.connect(self.print_receipt)
        button_layout.addWidget(self.print_button)
        button_layout.addStretch()
        main_layout.addLayout(button_layout)
        
        # Add a footer if desired
        footer = QLabel("© 2025 Your Company Name", self)
        footer.setAlignment(Qt.AlignCenter)
        footer.setStyleSheet("color: gray; font-size: 10pt;")
        main_layout.addWidget(footer)
    
    def load_stylesheet(self):
        """Load custom stylesheet for a modern look."""
        return """
        QWidget {
            background-color: #f8f8f8;
            font-family: Arial;
        }
        QLineEdit, QDateEdit, QComboBox {
            padding: 5px;
            font-size: 11pt;
            border: 1px solid #ccc;
            border-radius: 4px;
        }
        QPushButton {
            background-color: #007ACC;
            color: white;
            padding: 8px 16px;
            border: none;
            border-radius: 4px;
        }
        QPushButton:hover {
            background-color: #005999;
        }
        QLabel {
            font-size: 11pt;
        }
        QFormLayout {
            margin-top: 10px;
        }
        """
    
    def initialize_product_data(self):
        """
        Load all products and prepare display lists.
        The product name (assumed in Urdu) will be used for display.
        """
        self.products = self.session.query(Product).join(Product.formulation, isouter=True).all()
        self.product_dict = {}
        self.product_list = []       # List for completer display (may include additional details)
        self.simple_product_list = []  # Simple product names
        
        for product in self.products:
            display_text = f"{product.name}"
            self.product_dict[display_text] = product
            self.product_list.append(display_text)
            self.simple_product_list.append(product.name)
    
    def print_receipt(self):
        """Generate an HTML receipt and send it to the printer."""
        try:
            product_name = self.product_input.text().strip()
            if not product_name:
                QMessageBox.warning(self, "Input Error", "Please enter/select a product name.")
                return

            # Check and translate product name to Urdu if needed.
            if not self.is_urdu(product_name):
                product_name = self.translate_to_urdu(product_name)
            
            # Validate weight input
            weight = self.weight_input.text().strip()
            if not weight:
                QMessageBox.warning(self, "Input Error", "Please enter the product weight.")
                return
            try:
                weight_value = float(weight)
            except ValueError:
                QMessageBox.warning(self, "Input Error", "Weight must be a number (in kg).")
                return

            mfg_date = self.mfg_date_input.date().toString("dd/MM/yyyy")
            expiry_date = self.expiry_date_input.date().toString("dd/MM/yyyy")
            
            # Build a more professional HTML receipt design
            html = f"""
            <html>
            <head>
                <style>
                    body {{
                        font-family: 'Arial', sans-serif;
                        margin: 0;
                        padding: 10px;
                        color: #333;
                    }}
                    .header {{
                        text-align: center;
                        padding-bottom: 10px;
                        border-bottom: 2px solid #007ACC;
                    }}
                    .header h2 {{
                        margin: 0;
                        font-size: 18pt;
                        color: #007ACC;
                    }}
                    .details {{
                        margin-top: 10px;
                        font-size: 11pt;
                    }}
                    .details p {{
                        margin: 4px 0;
                    }}
                    .footer {{
                        text-align: center;
                        margin-top: 15px;
                        border-top: 1px dashed #ccc;
                        padding-top: 5px;
                        font-size: 9pt;
                        color: #777;
                    }}
                </style>
            </head>
            <body>
                <div class="details">
                    <h2><strong>{product_name}</h2>
                    <p><strong>Mfg Date:</strong> {mfg_date}</p>
                    <p><strong>Expiry Date:</strong> {expiry_date}</p>
                    <p><strong>Weight:</strong> {weight_value:.2f}</p>
                </div>
                <div class="footer">
                    <p>Thank you for using our service!</p>
                </div>
            </body>
            </html>
            """
            
            # Prepare the document for printing
            doc = QTextDocument()
            doc.setHtml(html)
            
            # Set up the printer
            printer = QPrinter(QPrinter.HighResolution)
            printer_info = QPrinterInfo()
            default_printer_name = printer_info.defaultPrinterName()
            
            if not default_printer_name:
                available_printers = [p.printerName() for p in printer_info.availablePrinters()]
                if not available_printers:
                    QMessageBox.critical(self, "Printer Error", "No printers available.")
                    return
                selected_printer, ok = QInputDialog.getItem(self, "Select Printer", "Choose a printer:", available_printers, 0, False)
                if not ok:
                    return
                printer.setPrinterName(selected_printer)
            else:
                printer.setPrinterName(default_printer_name)
            
            # Set a custom receipt size – adjust as needed (here for a small thermal printer receipt)
            width_mm = 80
            height_mm = 250
            width_pt = width_mm / 25.4 * 72  # converting mm to points (1 inch = 25.4 mm, 72 points per inch)
            height_pt = height_mm / 25.4 * 72
            printer.setPageSize(QPrinter.Custom)
            printer.setPaperSize(QSizeF(width_pt, height_pt), QPrinter.Point)
            doc.setPageSize(QSizeF(width_pt, height_pt))
            
            # Configure margins and print
            printer.setPageMargins(5, 5, 5, 5, QPrinter.Point)
            printer.setFullPage(True)
            doc.print_(printer)
            
            QMessageBox.information(self, "Printed", f"Receipt sent to printer '{printer.printerName()}'.")
        
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An error occurred while printing the receipt:\n{e}")
    
    def translate_to_urdu(self, text: str) -> str:
        """Translate English text to Urdu using googletrans."""
        translator = Translator()
        translated = translator.translate(text, src='en', dest='ur')
        return translated.text

    def is_urdu(self, text: str) -> bool:
        """Check if the provided text contains Urdu characters."""
        return any('\u0600' <= c <= '\u06FF' for c in text)


class CustomLineEditWithDropdown(QLineEdit):
    def __init__(self, options=None, simple_options=None, parent=None, mode="Name"):
        super().__init__(parent)
        self.setPlaceholderText("Type or select an option")
        self.options = options if options else []
        self.simple_options = simple_options if simple_options else []
        self.mode = mode  # Can be used to adjust the display if needed
        
        completer = QCompleter(self.options)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        completer.setCompletionMode(QCompleter.PopupCompletion)
        # Adjust popup styling for a nicer look
        popup = completer.popup()
        popup.setFont(QFont("Arial", 9))
        popup.setStyleSheet("QListView { background-color: #ffffff; border: 1px solid #ccc; }")
        self.setCompleter(completer)
    
    def focusInEvent(self, event):
        super().focusInEvent(event)
        if self.text() == "":
            self.clear()
    
    def set_selected_product(self, display_text):
        if display_text in self.options:
            index = self.options.index(display_text)
            self.setText(self.simple_options[index])
        else:
            self.setText(display_text)


