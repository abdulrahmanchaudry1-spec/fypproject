# src/utils/receipt_generator.py

import json
from models import SessionLocal, Sale, SaleItem, CompanyDetails  # Ensure Company is correctly imported
from utils. printer import print_receipt_A4, print_receipt_58mm, print_receipt_75mm  # Import corresponding printer functions
import logging
import os

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = logging.FileHandler('receipt_generator.log')
handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


def generate_receipt(sale_id, session=None):
    """Generates a receipt for the specified sale based on printer settings."""

    if not session:
        session = SessionLocal()

    try:
        sale = session.query(Sale).get(sale_id)
        if not sale:
            raise ValueError(f"Sale with ID {sale_id} not found.")

        # Fetch company details
        company = session.query(CompanyDetails).first()
        if not company:
            raise ValueError("Company details not found. Please add company details.")

        # Load printer settings
        settings = load_printer_settings()
        page_size = settings.get('page_size', "75mm Thermal Receipt")
        template_path = settings.get('template_path', 
            os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'views', 'templates', 'receipt_template.html'))
        )

        # Validate template path
        if not os.path.exists(template_path):
            raise ValueError(f"Receipt template not found at {template_path}.")

        # Always generate receipt content for A4 page, but with 75mm thermal style
        receipt_content = generate_receipt_content(sale, CompanyDetails, size='A4', template_path=template_path)
        print_receipt_A4(receipt_content)

        logger.info(f"Receipt generated for Sale ID {sale_id} with page size {page_size}.")
        return receipt_content

    except ValueError as e:
        logger.error(f"ValueError: {e}")
        raise ValueError(f"Error generating receipt: {e}")
    except Exception as e:
        logger.exception(f"Unexpected error generating receipt for Sale ID {sale_id}.")
        raise  # Re-raise any other exceptions
    finally:
        if session:
            session.close()


def load_printer_settings():
    """Loads printer settings from the configuration file."""
    settings_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'views', 'printer_settings.json'))
    if os.path.exists(settings_path):
        with open(settings_path, 'r') as f:
            return json.load(f)
    else:
        # Return default settings if config file does not exist
        return {
            'page_size': "A4 (210mm x 297mm)",  # Always use A4 for receipts
            'custom_width': 75,  # Content width remains 75mm thermal style
            'custom_height': 300,  # Content height for adequate content
            'template_path': os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'views', 'templates', 'receipt_template.html'))
        }


def generate_receipt_content(sale, company, size='75mm', custom_width=None, custom_height=None, template_path=None):
    """Generates receipt content based on size and template."""
    # Load the HTML template
    with open(template_path, 'r') as f:
        template = f.read()

    # Prepare receipt data
    receipt_data = {
        'company_name': CompanyDetails.name,
        'company_phone': CompanyDetails.phone_number,
        'sale_id': Sale.id,
        'customer_name': Sale.Customer.name,
        'sale_date': Sale.sale_date.strftime("%Y-%m-%d %H:%M:%S"),
        'items': [
            {
                'product_name': item.product.name,
                'quantity': item.quantity,
                'unit': item.unit,
                'total_price': f"{item.total_price:.2f}"
            }
            for item in sale.sale_items
        ],
        'total_amount': f"{sale.total_amount:.2f}"
    }

    # Render the template with receipt data
    # This is a simple replacement; for more complex templates, consider using a templating engine like Jinja2
    receipt_content = template.format(**receipt_data)

    # Add page size specific formatting if necessary
    if size == 'A4':
        # For A4, you might want to include more detailed information or different styling
        pass  # Implement as needed
    elif size == '58mm':
        # Adjust styling for smaller receipt
        receipt_content = adjust_receipt_for_size(receipt_content, width=58, height=custom_height)
    elif size == '75mm':
        # Standard 75mm thermal receipt formatting
        pass  # Implement as needed
    elif size == 'Custom':
        receipt_content = adjust_receipt_for_size(receipt_content, width=custom_width, height=custom_height)

    return receipt_content


def adjust_receipt_for_size(content, width, height):
    """Adjusts the receipt content for specific sizes."""
    # Implement size-specific adjustments, such as font sizes, margins, etc.
    # This is a placeholder for actual implementation
    adjusted_content = content.replace("<BIG>", f"<span style='font-size:{width}mm;'>").replace("</BIG>", "</span>")
    return adjusted_content


def print_receipt_custom(content, width, height):
    """Prints the receipt with custom size settings."""
    # Implement the logic to send the receipt to a printer with custom dimensions
    # This could involve configuring the printer driver or using a printing library
    # Placeholder implementation
    logger.info(f"Printing receipt with custom size: {width}mm x {height}mm")
    # Actual printing code goes here


