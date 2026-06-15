# utils/barcode_generator.py

import barcode
from barcode.writer import ImageWriter
import os
import logging

# Configure logging for barcode_generator
logging.basicConfig(
    filename='barcode_generator.log',
    level=logging.INFO,
    format='%(asctime)s %(levelname)s:%(name)s:%(message)s'
)
logger = logging.getLogger(__name__)

def generate_barcode(code):
    """
    Generates a Code 128 barcode image for the given code.
    Returns the path to the generated barcode image.
    """
    try:
        CODE128 = barcode.get_barcode_class('code128')
        if not code:
            logger.warning("No code provided for barcode generation.")
            return None
        barcode_obj = CODE128(code, writer=ImageWriter())  # Removed add_checksum=False
        barcode_dir = 'barcodes'
        if not os.path.exists(barcode_dir):
            os.makedirs(barcode_dir)
        barcode_path = os.path.join(barcode_dir, f"{code}.png")
        barcode_obj.save(barcode_path)
        logger.info(f"Barcode generated successfully for code '{code}'. Path: {barcode_path}")
        return barcode_path
    except Exception as e:
        logger.exception(f"Failed to generate barcode for code '{code}': {e}")
        return None


