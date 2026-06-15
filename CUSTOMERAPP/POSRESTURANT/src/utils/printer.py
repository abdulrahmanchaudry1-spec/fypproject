# src/utils/printer.py

import logging
from PyQt5.QtPrintSupport import QPrinter, QPrintDialog
from PyQt5.QtGui import QTextDocument
from PyQt5.QtCore import QSizeF, Qt

# Configure logging with RotatingFileHandler
from logging.handlers import RotatingFileHandler

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)
handler = RotatingFileHandler('printer.log', maxBytes=5*1024*1024, backupCount=2)
formatter = logging.Formatter('%(asctime)s %(levelname)s:%(name)s:%(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)


def print_receipt_A4(content):
    """
    Prints the receipt using an A4-sized paper.
    
    :param content: HTML string of the receipt content.
    """
    try:
        logger.info("Starting to print receipt on A4 paper.")
        _print_receipt(content, page_size=QPrinter.A4, orientation=QPrinter.Portrait)
        logger.info("Successfully printed receipt on A4 paper.")
    except Exception as e:
        logger.exception("Failed to print receipt on A4 paper.")
        raise e


def print_receipt_58mm(content):
    """
    Prints the receipt using a 58mm-wide thermal printer.
    
    :param content: HTML string of the receipt content.
    """
    try:
        logger.info("Starting to print receipt on 58mm paper.")
        # Convert 58mm to points (1 inch = 72 points, 1 inch = 25.4 mm)
        width_mm = 58
        width_pt = width_mm * 72 / 25.4
        # Set a large height to accommodate content
        height_pt = 1000  # Adjust as needed
        _print_receipt(content, page_size=None, custom_size=QSizeF(width_pt, height_pt), orientation=QPrinter.Portrait)
        logger.info("Successfully printed receipt on 58mm paper.")
    except Exception as e:
        logger.exception("Failed to print receipt on 58mm paper.")
        raise e


def print_receipt_75mm(content):
    """
    Prints the receipt using a 75mm-wide thermal printer.
    
    :param content: HTML string of the receipt content.
    """
    try:
        logger.info("Starting to print receipt on 75mm thermal paper.")
        # Convert 75mm to points (1 inch = 72 points, 1 inch = 25.4 mm)
        width_mm = 75
        width_pt = width_mm * 72 / 25.4
        # Set a large height to accommodate content
        height_pt = 1000  # Adjust as needed
        _print_receipt(content, page_size=None, custom_size=QSizeF(width_pt, height_pt), orientation=QPrinter.Portrait)
        logger.info("Successfully printed receipt on 75mm thermal paper.")
    except Exception as e:
        logger.exception("Failed to print receipt on 75mm thermal paper.")
        raise e


def print_receipt_custom(content, width_mm, height_mm):
    """
    Prints the receipt using a custom-sized paper.
    
    :param content: HTML string of the receipt content.
    :param width_mm: Width of the paper in millimeters.
    :param height_mm: Height of the paper in millimeters.
    """
    try:
        logger.info(f"Starting to print receipt on custom size paper: {width_mm}mm x {height_mm}mm.")
        width_pt = width_mm * 72 / 25.4
        height_pt = height_mm * 72 / 25.4
        _print_receipt(content, page_size=None, custom_size=QSizeF(width_pt, height_pt), orientation=QPrinter.Portrait)
        logger.info(f"Successfully printed receipt on custom size paper: {width_mm}mm x {height_mm}mm.")
    except Exception as e:
        logger.exception("Failed to print receipt on custom size paper.")
        raise e


def _print_receipt(content, page_size=QPrinter.A4, custom_size=None, orientation=QPrinter.Portrait):
    """
    Generalized receipt printing function.
    
    :param content: HTML string of the receipt content.
    :param page_size: QPrinter predefined page size (e.g., QPrinter.A4). Use None for custom sizes.
    :param custom_size: QSizeF object specifying custom width and height in points. Ignored if page_size is set.
    :param orientation: QPrinter.Orientation, e.g., QPrinter.Portrait or QPrinter.Landscape.
    """
    try:
        # Initialize the printer
        printer = QPrinter(QPrinter.HighResolution)
        printer.setOrientation(orientation)

        if page_size:
            printer.setPaperSize(page_size)
        elif custom_size:
            printer.setPaperSize(custom_size, QPrinter.Point)
        else:
            # Default to A4 if neither is specified
            printer.setPaperSize(QPrinter.A4)

        # Optional: Set margins (in mm)
        printer.setPageMargins(5, 5, 5, 5, QPrinter.Millimeter)

        # Create a QTextDocument to hold the HTML content
        doc = QTextDocument()
        doc.setHtml(content)

        # Optionally, adjust the document's page size to match the printer's
        if not page_size and custom_size:
            doc.setPageSize(custom_size)

        # Create a print dialog (optional). If you want to print directly without dialog, skip this.
        print_dialog = QPrintDialog(printer)
        print_dialog.setWindowTitle("Print Receipt")

        if print_dialog.exec_() == QPrintDialog.Accepted:
            doc.print_(printer)
        else:
            logger.info("Printing was cancelled by the user.")
    except Exception as e:
        logger.exception("An error occurred while printing the receipt.")
        raise e


