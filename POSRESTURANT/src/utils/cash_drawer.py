# src/utils/cash_drawer.py

from escpos.printer import Usb, Serial, Network
import logging

logger = logging.getLogger(__name__)

def open_cash_drawer():
    """Open the electric cash drawer connected to the receipt printer."""
    try:
        # Configure the printer connection
        # Example for USB printer (replace idVendor and idProduct with your printer's IDs)
        p = Usb(idVendor=0x0416, idProduct=0x5011, timeout=0, interface=0)
        
        # Send the cash drawer open command
        # The exact command may vary based on the printer
        # Common commands:
        p.cashdraw(2)  # 2: Pulse pin 2, which is standard for most cash drawers
        
        p.cut()  # Optional: Cut the receipt after opening the drawer
    except Exception as e:
        logger.exception("Failed to open cash drawer.")
        raise e


