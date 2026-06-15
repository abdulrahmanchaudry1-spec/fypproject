# receipt_printer_thread.py

import logging
from PyQt5.QtCore import QThread, pyqtSignal
from PyQt5.QtGui import QTextDocument
from PyQt5.QtPrintSupport import QPrinter, QPrinterInfo
from PyQt5.QtCore import QSizeF
from models import Sale, SaleItem, CompanyDetails

logger = logging.getLogger(__name__)

PRINTER_NAME = "Black Coper 85 AC"  # اپنے اصل پرنٹر کے نام سے تبدیل کریں

class ReceiptPrinterThread(QThread):
    """Thread to handle receipt printing to prevent UI blocking."""
    print_finished = pyqtSignal(bool, str)

    def __init__(self, sale_id, session, user, receipt_size='80mm', parent=None):
        super().__init__(parent)
        self.sale_id = sale_id
        self.receipt_size = receipt_size
        self.session = session
        self.user = user

    def run(self):
        try:
            sale = self.session.query(Sale).get(self.sale_id)
            if not sale:
                self.print_finished.emit(False, "Sale record not found.")
                return

            sale_items = self.session.query(SaleItem).filter_by(sale_id=self.sale_id).all()
            company_details = self.session.query(CompanyDetails).first()
            html = self.generate_receipt_html_builtin(sale, sale_items, company_details)

            if not html:
                self.print_finished.emit(False, "Failed to generate receipt HTML.")
                return

            doc = QTextDocument()
            doc.setHtml(html)

            printer = QPrinter(QPrinter.HighResolution)
            printer_info = QPrinterInfo()
            available_printers = printer_info.availablePrinters()
            target_printer = None

            for p in available_printers:
                if p.printerName() == PRINTER_NAME:
                    target_printer = p
                    break

            if not target_printer:
                self.print_finished.emit(False, f"Printer '{PRINTER_NAME}' not found.")
                return

            printer.setPrinterName(PRINTER_NAME)

            # Use 75mm thermal printer size for receipts
            # Set custom size for 75mm thermal printer (75mm = 2.95 inches = 212.6 points)
            width_pt = 75 * 72 / 25.4  # Convert mm to points
            height_pt = 300 * 72 / 25.4  # 300mm height for adequate content
            custom_size = QSizeF(width_pt, height_pt)
            doc.setPageSize(custom_size)
            printer.setPageSize(QPrinter.Custom)
            printer.setPaperSize(custom_size, QPrinter.Point)

            printer.setPageMargins(0, 0, 0, 0, QPrinter.Point)
            printer.setFullPage(True)
            doc.print_(printer)

            self.print_finished.emit(True, f"Receipt for Sale ID {self.sale_id} printed successfully.")
            logger.info(f"Receipt for Sale ID {self.sale_id} printed successfully.")
        except Exception as e:
            logger.exception(f"Error in ReceiptPrinterThread: {e}")
            self.print_finished.emit(False, f"Error printing receipt: {e}")

    def generate_receipt_html_builtin(self, sale, sale_items, company_details):
        """Generate HTML for the receipt."""
        try:
            company_name = company_details.name or 'Your Company Name'
            company_address = company_details.address or '1234 Main Street, City, Country'
            company_phone = company_details.phone or '123-456-7890'
            logo_path = company_details.logo_path or ''

            sale_id = sale.id
            sale_date = sale.sale_date.strftime('%Y-%m-%d %H:%M:%S')
            cashier = self.user.username if self.user else 'Admin'
            customer = sale.customer.name if sale.customer else 'Walk-in Customer'
            total_amount = sale.total_amount
            total_discount = sum(item.discount for item in sale_items)
            # Assuming Sale model has tax_amount attribute
            global_tax_rate = (sale.tax_amount / sale.total_amount * 100) if sale.total_amount != 0 else 0.0
            total_tax = sale.tax_amount
            total_payable = sale.total_amount + sale.tax_amount
            received_amount = sale.received_amount
            change = sale.change

            html = f"""
            <!DOCTYPE html>
            <html lang="en">
            <head>
                <meta charset="UTF-8">
                <title>Receipt</title>
                <style>
                    body {{
                        font-family: 'Arial', sans-serif;
                        font-size: 5pt;
                        margin: 0;
                        padding: 0;
                        line-height: 1.0;
                    }}
                    .header, .footer {{
                        text-align: center;
                    }}
                    .header h3, .header p, .footer p {{
                        margin: 0;
                        padding: 0;
                    }}
                    .logo-container {{
                        display: flex;
                        flex-direction: column;
                        align-items: center;
                        justify-content: center;
                        margin: 0;
                        padding: 5px 0; /* Reduced padding */
                        width: 100%;
                        height: 40px; /* Reduced height for logo container */
                    }}

                    .logo {{
                        width: 50px !important; /* Fixed width with !important */
                        height: 50px !important; /* Fixed height with !important */
                        max-width: 50px !important; /* Maximum width constraint */
                        max-height: 50px !important; /* Maximum height constraint */
                        object-fit: contain; /* Maintains aspect ratio */
                        object-position: center; /* Centers the image */
                        margin: 0 auto; /* Center horizontally */
                        display: block; /* Block display for proper centering */
                        vertical-align: middle; /* Vertical alignment */
                    }}
                    hr {{
                        border: 0;
                        border-top: 1px dashed #000;
                        margin: 2px 0;
                    }}
                    .content {{
                        text-align: left;
                        padding-left: 0;
                    }}
                    .info-row {{
                        display: flex;
                        justify-content: space-between;
                        margin: 2px 0;
                    }}
                    .info-row span {{
                        flex: 1;
                    }}
                    table {{
                        width: 100%;
                        border-collapse: collapse;
                        margin-top: 2px;
                        text-align: left;
                    }}
                    th, td {{
                        font-size: 5pt;
                        padding: 4px;
                        text-align: left;
                        border-bottom: 1px dashed #000;
                    }}
                    .totals p {{
                        margin: 0;
                        padding: 0;
                        text-align: left;
                    }}
                </style>
            </head>
            <body>
                <div class="header">
                   <div class="logo-container">
                    {'<img src="' + logo_path + '" alt="Company Logo" class="logo" style="width: 50px !important; height: 50px !important; max-width: 50px !important; max-height: 50px !important; object-fit: contain; object-position: center; margin: 0 auto; display: block; vertical-align: middle;">' if logo_path else ''}
                </div>
                    <h3>{company_name}</h3>
                    <p>{company_address}</p>
                    <p>Phone: {company_phone}</p>
                </div>
                <hr>
                <div class="content">
                    <div class="info-row">
                        <span><strong>Receipt ID:</strong> {sale_id}</span>
                        <span><strong>Date:</strong> {sale_date}</span>
                    </div>
                    <div class="info-row">
                        <span><strong>Customer:</strong> {customer}</span>
                        <span><strong>Cashier:</strong> {cashier}</span>
                    </div>
                    <table>
                        <thead>
                            <tr>
                                <th>Product</th>
                                <th>Unit</th>
                                <th>Price</th>
                                <th>Qty</th>
                                <th>Sub Total</th>
                            </tr>
                        </thead>
                        <tbody>
            """
            for item in sale_items:
                product_name = item.product.name
                unit_label = "Pack" if item.quantity >= item.product.pack_size else "Single"
                unit_price = item.unit_price
                quantity = abs(item.quantity / item.product.pack_size) if unit_label == "Pack" else abs(item.quantity)
                subtotal = abs(item.total_price)
                html += f"""
                            <tr>
                                <td>{product_name}</td>
                                <td>{unit_label}</td>
                                <td>{unit_price:.2f}</td>
                                <td>{quantity}</td>
                                <td>{subtotal:.2f}</td>
                            </tr>
                """
            html += f"""
                        </tbody>
                    </table>
                    <div class="totals">
                        <p>Subtotal: RS {total_amount:.2f}</p>
                        <p>Discount: RS {total_discount:.2f}</p>
                        <p>Tax ({global_tax_rate:.2f}%): RS {total_tax:.2f}</p>
                        <p>Total Payable: RS {total_payable:.2f}</p>
                        <p>Received Amount: RS {received_amount:.2f}</p>
                        <p>Change: RS {change:.2f}</p>
                    </div>
                </div>
                <hr>
                <div class="footer">
                    <p>Developer: UR SOFT</p>
                    <p>Contact: www.ursoft.online</p>
                </div>
            </body>
            </html>
            """

            return html
        except Exception as e:
            logger.exception(f"Error generating receipt HTML: {e}")
            return ""


