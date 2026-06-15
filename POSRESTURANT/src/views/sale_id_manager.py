# sale_id_manager.py

import threading
from models import Sale

class SaleIDManager:
    """
    Singleton class to manage unique Sale IDs across multiple SalesFormView instances.
    """
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, session):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(SaleIDManager, cls).__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self, session):
        if self._initialized:
            return
        self.session = session
        self._sale_id_lock = threading.Lock()
        self._next_sale_id = self._fetch_initial_sale_id()
        self._initialized = True

    def _fetch_initial_sale_id(self):
        """Fetch the initial next sale ID from the database."""
        last_sale = self.session.query(Sale).order_by(Sale.id.desc()).first()
        return last_sale.id + 1 if last_sale else 1

    def get_next_sale_id(self):
        """Thread-safe method to get the next unique sale ID."""
        with self._sale_id_lock:
            sale_id = self._next_sale_id
            self._next_sale_id += 1
            return sale_id

    def release_sale_id(self):
        """Optional: Decrement the sale ID if a window is closed without processing."""
        with self._sale_id_lock:
            if self._next_sale_id > 1:
                self._next_sale_id -= 1


