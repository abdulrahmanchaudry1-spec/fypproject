# controllers/product_controller.py

from sqlalchemy.orm import Session
from sqlalchemy import func
from models import (
    SessionLocal,
    Product,
    Supplier,
    Unit,
)
from sqlalchemy.exc import IntegrityError
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ProductController:
    def __init__(self):
        """
        Initializes the ProductController with a database session.
        """
        self.session = SessionLocal()

    def add_product(
        self,
        name: str,
        code: str,
        category: str,
        price_per_box: float,
        items_per_box: int,
        price_per_item: float,
        purchase_price_per_box: float,
        purchase_price_per_item: float,
        profit_per_item: float,
        profit_per_box: float,
        stock_level: int,
        unit_name: str,
        supplier_names: list
    ) -> bool:
        """
        Adds a new product to the inventory.

        :param name: Name of the product.
        :param code: Unique code for the product.
        :param category: Category of the product.
        :param price_per_box: Selling price per box.
        :param items_per_box: Number of items per box.
        :param price_per_item: Selling price per single item.
        :param purchase_price_per_box: Purchase price per box.
        :param purchase_price_per_item: Purchase price per single item.
        :param profit_per_item: Profit per single item.
        :param profit_per_box: Profit per box.
        :param stock_level: Initial stock level.
        :param unit_name: Unit of measurement (e.g., 'Single', 'Box').
        :param supplier_names: List of supplier names associated with the product.
        :return: True if the product was added successfully, False otherwise.
        """
        try:
            # Check if product code already exists
            existing_product = self.session.query(Product).filter_by(code=code).first()
            if existing_product:
                logger.warning(f"Product with code '{code}' already exists.")
                return False

            # Retrieve the unit
            unit = self.session.query(Unit).filter_by(name=unit_name).first()
            if not unit:
                logger.warning(f"Unit '{unit_name}' does not exist. Please add it first.")
                return False

            # Retrieve suppliers
            suppliers = self.session.query(Supplier).filter(Supplier.name.in_(supplier_names)).all()
            if not suppliers:
                logger.warning("No valid suppliers found. Please ensure supplier names are correct.")
                return False

            # Create the new product
            new_product = Product(
                name=name,
                code=code,
                category=category,
                price_per_box=price_per_box,
                items_per_box=items_per_box,
                price_per_item=price_per_item,
                purchase_price_per_box=purchase_price_per_box,
                purchase_price_per_item=purchase_price_per_item,
                profit_per_item=profit_per_item,
                profit_per_box=profit_per_box,
                stock_level=stock_level,
                unit=unit,
                suppliers=suppliers
            )

            self.session.add(new_product)
            self.session.commit()
            logger.info(f"Product '{name}' added successfully.")
            return True

        except IntegrityError as ie:
            self.session.rollback()
            logger.error(f"IntegrityError while adding product: {ie}")
            return False
        except Exception as e:
            self.session.rollback()
            logger.error(f"Error while adding product: {e}")
            return False

    def edit_product(
        self,
        product_id: int,
        name: str = None,
        code: str = None,
        category: str = None,
        price_per_box: float = None,
        items_per_box: int = None,
        price_per_item: float = None,
        purchase_price_per_box: float = None,
        purchase_price_per_item: float = None,
        profit_per_item: float = None,
        profit_per_box: float = None,
        stock_level: int = None,
        unit_name: str = None,
        supplier_names: list = None
    ) -> bool:
        """
        Edits an existing product in the inventory.

        :param product_id: ID of the product to edit.
        :param name: (Optional) New name of the product.
        :param code: (Optional) New unique code for the product.
        :param category: (Optional) New category of the product.
        :param price_per_box: (Optional) New selling price per box.
        :param items_per_box: (Optional) New number of items per box.
        :param price_per_item: (Optional) New selling price per single item.
        :param purchase_price_per_box: (Optional) New purchase price per box.
        :param purchase_price_per_item: (Optional) New purchase price per single item.
        :param profit_per_item: (Optional) New profit per single item.
        :param profit_per_box: (Optional) New profit per box.
        :param stock_level: (Optional) New stock level.
        :param unit_name: (Optional) New unit of measurement.
        :param supplier_names: (Optional) New list of supplier names.
        :return: True if the product was edited successfully, False otherwise.
        """
        try:
            product = self.session.query(Product).filter_by(id=product_id).first()
            if not product:
                logger.warning(f"Product with ID '{product_id}' does not exist.")
                return False

            if code and code != product.code:
                # Check if new code is unique
                if self.session.query(Product).filter_by(code=code).first():
                    logger.warning(f"Product code '{code}' is already in use.")
                    return False
                product.code = code

            if name:
                product.name = name
            if category:
                product.category = category
            if price_per_box is not None:
                product.price_per_box = price_per_box
            if items_per_box is not None:
                product.items_per_box = items_per_box
            if price_per_item is not None:
                product.price_per_item = price_per_item
            if purchase_price_per_box is not None:
                product.purchase_price_per_box = purchase_price_per_box
            if purchase_price_per_item is not None:
                product.purchase_price_per_item = purchase_price_per_item
            if profit_per_item is not None:
                product.profit_per_item = profit_per_item
            if profit_per_box is not None:
                product.profit_per_box = profit_per_box
            if stock_level is not None:
                product.stock_level = stock_level
            if unit_name:
                unit = self.session.query(Unit).filter_by(name=unit_name).first()
                if not unit:
                    logger.warning(f"Unit '{unit_name}' does not exist.")
                    return False
                product.unit = unit
            if supplier_names is not None:
                suppliers = self.session.query(Supplier).filter(Supplier.name.in_(supplier_names)).all()
                if not suppliers:
                    logger.warning("No valid suppliers found. Please ensure supplier names are correct.")
                    return False
                product.suppliers = suppliers

            self.session.commit()
            logger.info(f"Product ID '{product_id}' updated successfully.")
            return True

        except IntegrityError as ie:
            self.session.rollback()
            logger.error(f"IntegrityError while editing product: {ie}")
            return False
        except Exception as e:
            self.session.rollback()
            logger.error(f"Error while editing product: {e}")
            return False

    def delete_product(self, product_id: int) -> bool:
        """
        Deletes a product from the inventory.

        :param product_id: ID of the product to delete.
        :return: True if the product was deleted successfully, False otherwise.
        """
        try:
            product = self.session.query(Product).filter_by(id=product_id).first()
            if not product:
                logger.warning(f"Product with ID '{product_id}' does not exist.")
                return False

            self.session.delete(product)
            self.session.commit()
            logger.info(f"Product ID '{product_id}' deleted successfully.")
            return True

        except Exception as e:
            self.session.rollback()
            logger.error(f"Error while deleting product: {e}")
            return False

    def update_stock_level(self, product_id: int, quantity_change: int) -> bool:
        """
        Updates the stock level of a product.

        :param product_id: ID of the product to update.
        :param quantity_change: The amount to change the stock by (positive to add, negative to subtract).
        :return: True if the stock was updated successfully, False otherwise.
        """
        try:
            product = self.session.query(Product).filter_by(id=product_id).first()
            if not product:
                logger.warning(f"Product with ID '{product_id}' does not exist.")
                return False

            new_stock = product.stock_level + quantity_change
            if new_stock < 0:
                logger.warning(f"Insufficient stock for product ID '{product_id}'.")
                return False

            product.stock_level = new_stock
            self.session.commit()
            logger.info(f"Stock for product ID '{product_id}' updated to {new_stock}.")
            return True

        except Exception as e:
            self.session.rollback()
            logger.error(f"Error while updating stock level: {e}")
            return False

    def get_all_products(self, search_query: str = "") -> list:
        """
        Retrieves all products, optionally filtering by a search query.

        :param search_query: (Optional) Search term to filter products by name or code.
        :return: List of Product objects.
        """
        try:
            query = self.session.query(Product)
            if search_query:
                search = f"%{search_query}%"
                query = query.filter(
                    Product.name.ilike(search) | Product.code.ilike(search)
                )
            products = query.order_by(Product.name.asc()).all()
            logger.info(f"Retrieved {len(products)} products from the inventory.")
            return products

        except Exception as e:
            logger.error(f"Error while retrieving products: {e}")
            return []

    def get_product_by_id(self, product_id: int) -> Product:
        """
        Retrieves a single product by its ID.

        :param product_id: ID of the product to retrieve.
        :return: Product object or None if not found.
        """
        try:
            product = self.session.query(Product).filter_by(id=product_id).first()
            if product:
                logger.info(f"Product ID '{product_id}' retrieved successfully.")
            else:
                logger.warning(f"Product ID '{product_id}' not found.")
            return product

        except Exception as e:
            logger.error(f"Error while retrieving product by ID: {e}")
            return None

    def assign_suppliers_to_product(self, product_id: int, supplier_names: list) -> bool:
        """
        Assigns a list of suppliers to a product.

        :param product_id: ID of the product.
        :param supplier_names: List of supplier names to assign.
        :return: True if suppliers were assigned successfully, False otherwise.
        """
        try:
            product = self.session.query(Product).filter_by(id=product_id).first()
            if not product:
                logger.warning(f"Product with ID '{product_id}' does not exist.")
                return False

            suppliers = self.session.query(Supplier).filter(Supplier.name.in_(supplier_names)).all()
            if not suppliers:
                logger.warning("No valid suppliers found to assign.")
                return False

            product.suppliers = suppliers
            self.session.commit()
            logger.info(f"Assigned {len(suppliers)} suppliers to product ID '{product_id}'.")
            return True

        except Exception as e:
            self.session.rollback()
            logger.error(f"Error while assigning suppliers to product: {e}")
            return False

    def search_products(self, search_term: str) -> list:
        """
        Searches for products based on a search term matching the name or code.

        :param search_term: The term to search for.
        :return: List of matching Product objects.
        """
        try:
            search = f"%{search_term}%"
            products = self.session.query(Product).filter(
                Product.name.ilike(search) | Product.code.ilike(search)
            ).order_by(Product.name.asc()).all()
            logger.info(f"Found {len(products)} products matching '{search_term}'.")
            return products

        except Exception as e:
            logger.error(f"Error while searching for products: {e}")
            return []

    def get_low_stock_products(self, threshold: int = 10) -> list:
        """
        Retrieves products with stock levels below the specified threshold.

        :param threshold: Stock level threshold.
        :return: List of Product objects with low stock.
        """
        try:
            low_stock_products = self.session.query(Product) \
                .filter(Product.stock_level < threshold) \
                .order_by(Product.stock_level.asc()) \
                .all()
            logger.info(f"Found {len(low_stock_products)} products with stock below {threshold}.")
            return low_stock_products

        except Exception as e:
            logger.error(f"Error while retrieving low stock products: {e}")
            return []

    def close_session(self):
        """
        Closes the database session.
        """
        self.session.close()


