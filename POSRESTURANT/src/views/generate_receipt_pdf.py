#!/usr/bin/env python3
"""
Standalone script to generate PDF receipt for sale ID 6
Uses the same receipt generation code from sales_view.py
"""

import os
import sys
import logging
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from PyQt5.QtWidgets import QApplication
from PyQt5.QtPrintSupport import QPrinter
from PyQt5.QtCore import QSizeF, Qt
from PyQt5.QtGui import QTextDocument

# Add the src directory to the path to import models
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from models import Sale, SaleItem, Customer, CompanyDetails, User
from sales_view import SalesFormView

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_database_session():
    """Create database session"""
    try:
        # Create database engine
        engine = create_engine(os.getenv('DATABASE_URL', 'mysql+pymysql://root:Usman5666!!@localhost:3306/pos_ss'))
        Session = sessionmaker(bind=engine)
        session = Session()
        return session
    except Exception as e:
        logger.error(f"Failed to create database session: {e}")
        return None

def get_sale_data(session, sale_id):
    """Get sale data for the given sale ID"""
    try:
        sale = session.query(Sale).filter_by(id=sale_id).first()
        if not sale:
            logger.error(f"Sale with ID {sale_id} not found")
            return None, None, None
        
        sale_items = session.query(SaleItem).filter_by(sale_id=sale_id).all()
        company_details = session.query(CompanyDetails).first()
        
        return sale, sale_items, company_details
    except Exception as e:
        logger.error(f"Failed to get sale data: {e}")
        return None, None, None

def generate_receipt_html(sale, sale_items, company_details):
    """Generate receipt HTML using the same code from sales_view.py"""
    try:
        company_name = company_details.name or 'Your Store'
        company_address = company_details.address or '1234 Street, City, Country'
        company_phone = company_details.phone or '123-456-7890'
        website = company_details.website or 'Write your footer Note'
        sale_id = sale.id
        sale_date = sale.sale_date.strftime('%Y-%m-%d %H:%M:%S')
        cashier = sale.user.username if sale.user else 'Admin'
        customer = sale.customer.name if sale.customer else 'Walk-in Customer'
        total_amount = float(sale.total_amount)
        total_discount = float(sum(item.discount for item in sale_items))
        phone_number = sale.phone_number if sale.phone_number else "N/A"
        subtotalss = float(sum(item.unit_price * item.quantity for item in sale_items))
        total_payable = subtotalss - total_discount
        received_amount = float(sale.received_amount)
        change = int(sale.change)

        # Beautiful receipt HTML
        html = f"""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <title>Receipt</title>
            <style>
                body {{
                    font-family: Arial, Helvetica, sans-serif;
                    background-color: white;
                }}
                .receipt-container {{
                    width: 320px;
                    background: white;
                    padding: 10px;
                    margin:10px;
                    
                }}
                .header {{
                    text-align: center;
                    border-bottom: 2px dashed #000;
                    padding-bottom: 1px;
                }}
                .header h2 {{
                    font-size: 12px;
                    margin-bottom: 3px;
                    color: #000;
                }}
                .header p {{
                    font-size: 7px;
                    margin: 0;
                    color: #555;
                }}
                .info, .totals {{
                    font-size: 7px;
                    margin: 8px 0;
                }}
                .info-row {{
                    display: flex;
                    justify-content: space-between;
                    margin: 2px 0;
                }}
                .info-left {{
                    text-align: left;
                }}
                .info-right {{
                    text-align: right;
                }}
                .info p, .totals p {{
                    margin: 2px 0;
                }}
                .info strong, .totals strong {{
                    color: #000;
                }}
                table {{
                    width: 100%;
                    border-collapse: collapse;
                    margin-top: 3px;
                    table-layout: fixed;
                    min-width: 100%;
                }}
                th {{
                    font-size: 8px;
                    padding: 2px;
                    text-align: center;
                    border-bottom: 1px dashed #000;
                    background: #dad9db;
                    color: #000;
                    text-align: left;
                }}
                td {{
                    font-size: 7px;
                    padding: 2px;
                    text-align: center;
                    border-bottom: 1px dashed #000;
                    border-left: 1px dashed #000;
                    border-right: 1px dashed #000;
                    word-wrap: break-word;
                    overflow-wrap: break-word;
                    min-width: 0;
                    white-space: nowrap;
                }}
                /* Ensure proper column width distribution */
                th.sr_no {{ width: 8%; min-width: 8%; }}
                th.product {{ width: 32%; min-width: 32%; }}  
                th.qty {{ width: 20%; min-width: 20%; }}
                th.price {{ width: 20%; min-width: 20%; }}
                th.total {{ width: 20%; min-width: 20%; }}
                
                /* Product column specific styling for long names */
                td:nth-child(2) {{
                    text-align: left;
                    padding-left: 4px;
                    padding-right: 4px;
                    white-space: normal;
                    word-wrap: break-word;
                }}
                .footer {{
                    text-align: center;
                    font-size: 6px;
                    margin-top: 2px;
                    border-top: 2px dashed #000;
                    padding-top: 2px;
                }}
                .footer .policy-item {{
                    text-align: left;
                    margin-left: 0;
                }}
                .footer p {{
                    margin: 1px 0;
                }}
                
                /* Ensure empty cells maintain column width */
                td:empty {{
                    min-height: 1em;
                }}
            </style>
        </head>
        <body>
            <div class="receipt-container">
                <div class="header">
                    <h2>{company_name}</h2>
                    <p>{company_address}</p>
                    <p>Phone:{company_phone}</p>
                </div>
                <div class="info">
                    <div class="info-row">
                        <span class="info-left"><strong>Bill No:</strong> {sale_id}</span>
                        <span class="info-right"><strong>Date:</strong> {sale_date}</span>
                    </div>
                    <div class="info-row">
                        <span class="info-left"><strong>Customer:</strong> {customer}</span>
                        <span class="info-right"><strong>Remark:</strong> {phone_number}</span>
                    </div>
                    <div class="info-row">
                        <span class="info-left"><strong>Cashier:</strong> {cashier}</span>
                        <span class="info-right"></span>
                    </div>
                </div>

                <table>
                    <thead>
                        <tr>
                            <th class="sr_no">Sr#</th>
                            <th class="product">Product</th>
                            <th class="qty">Qty</th>
                            <th class="price">Price</th> 
                            <th class="total">Total</th>
                        </tr>
                    </thead>
                    <tbody>
        """
        
        valuesss = 0
        quantitis = 0
        for index, item in enumerate(sale_items, 1):
            product_name = item.product.name
            unit_price = item.unit_price
            quantity = int(item.quantity)
            valuesss = valuesss + 1
            subtotal = abs(unit_price * quantity)
            quantitis = quantitis + quantity

            if item.product.formulation and item.product.formulation.name.lower() == "weighted":
                quantity_display = f"{quantity} kg" if item.unit_type == "Pack" else f"{quantity} g"
            else:
                quantity_display = f"{quantity}"

            html += f"""
                <tr>
                    <td>{index}</td>
                    <td>{product_name}</td>
                    <td>{quantity_display}</td>
                    <td>{unit_price:.1f}</td>
                    <td>{subtotal:.1f}</td>
                </tr>
            """
        
        html += f"""
                <tr>
                    <td></td>
                    <td>Totals</td>
                    <td>{quantitis}</td>
                    <td>Gross Total</td>
                    <td>{subtotalss:.2f}</td>
                </tr>
            """
        html += f"""
                <tr>
                    <td></td>
                    <td>Products</td>
                    <td>{valuesss}</td>
                    <td>Discount</td>
                    <td>{total_discount:.2f}</td>
                </tr>
            """

        html += f"""
                    </tbody>
                </table>
                
                <div class="totals">
                <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Net Total:&nbsp;&nbsp; {total_payable:.2f}</strong></p>
                </div>
            <hr>
                <div class="footer">
        """
        
        # Split the website text into lines, handling both \n and \r\n
        policy_lines = website.replace('\r\n', '\n').split('\n')
        for line in policy_lines:
            if line.strip():  # Avoid empty lines
                html += f'<p class="policy-item">{line.strip()}</p>'

        html += f"""
                <p>Developed by: UR SOFT</p>
                        
                    </div>
                </div>
            </body>
            </html>
            """

        return html
    except Exception as e:
        logger.error(f"Failed to generate receipt HTML: {e}")
        return None

def save_receipt_as_pdf(html_content, output_path):
    """Save the receipt HTML as PDF"""
    try:
        # Create QApplication instance (required for QPrinter)
        app = QApplication([])
        
        # Create printer
        printer = QPrinter(QPrinter.HighResolution)
        printer.setPageSize(QPrinter.A4)
        printer.setOrientation(QPrinter.Portrait)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(output_path)
        
        # Create text document
        document = QTextDocument()
        document.setHtml(html_content)
        
        # Print to PDF
        document.print_(printer)
        
        logger.info(f"Receipt saved as PDF: {output_path}")
        return True
    except Exception as e:
        logger.error(f"Failed to save PDF: {e}")
        return False

def main():
    """Main function to generate receipt PDF for sale ID 6"""
    sale_id = 6
    
    # Get desktop path
    desktop_path = os.path.expanduser("~/Desktop")
    output_filename = f"receipt_sale_{sale_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    output_path = os.path.join(desktop_path, output_filename)
    
    logger.info(f"Generating receipt PDF for sale ID {sale_id}")
    
    # Create database session
    session = create_database_session()
    if not session:
        logger.error("Failed to create database session")
        return
    
    try:
        # Get sale data
        sale, sale_items, company_details = get_sale_data(session, sale_id)
        if not sale:
            logger.error(f"Sale ID {sale_id} not found")
            return
        
        # Generate receipt HTML
        html_content = generate_receipt_html(sale, sale_items, company_details)
        if not html_content:
            logger.error("Failed to generate receipt HTML")
            return
        
        # Save as PDF
        if save_receipt_as_pdf(html_content, output_path):
            logger.info(f"Receipt PDF generated successfully: {output_path}")
        else:
            logger.error("Failed to save receipt as PDF")
    
    except Exception as e:
        logger.error(f"Error generating receipt: {e}")
    
    finally:
        session.close()

if __name__ == "__main__":
    main() 


