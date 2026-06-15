# signals.py

from PyQt5.QtCore import QObject, pyqtSignal

class Signals(QObject):
    # Define signals for inter-module communication
    data_changed = pyqtSignal()  # General signal for data updates
    user_updated = pyqtSignal()  # Signal when a user is updated
    product_updated = pyqtSignal()  # Signal when a product is updated
    sale_completed = pyqtSignal()  # Signal when a sale is completed
    supplier_updated = pyqtSignal()  # Signal when a supplier is updated
    register_opened = pyqtSignal()  # Signal when a register is opened
    register_closed = pyqtSignal()  # Signal when a register is closed

# Create a global instance of the signals
signals = Signals()


