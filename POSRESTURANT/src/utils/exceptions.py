# utils/exceptions.py

class ProductNotFoundError(Exception):
    """Raised when a product is not found in the database."""
    pass

class InsufficientStockError(Exception):
    """Raised when there is not enough stock to fulfill a request."""
    pass


