# src/controllers/purchase_controller.py

import datetime
import logging
from models import PurchaseOrder, PurchaseOrderItem, PurchaseOrderStatusEnum, UnitTypeEnum, Vendor, Product, VendorCreditTransaction
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

class PurchaseController:
    def __init__(self, session: Session):
        self.session = session
        self.logger = logging.getLogger(__name__)

    def receive_purchase_order(self, purchase_order_id: int):
        """
        Marks a purchase order as received and updates inventory accordingly.

        Args:
            purchase_order_id (int): The ID of the purchase order to receive.

        Raises:
            ValueError: If the purchase order is not found.
            Exception: For any other errors during the process.
        """
        try:
            # Fetch the purchase order
            purchase_order = self.session.query(PurchaseOrder).filter_by(id=purchase_order_id).first()
            if not purchase_order:
                raise ValueError(f"Purchase order with ID {purchase_order_id} not found.")

            # Check if already received
            if purchase_order.status == PurchaseOrderStatusEnum.received:
                self.logger.info(f"Purchase order {purchase_order_id} is already marked as received.")
                return

            # Update the status to 'Received'
            purchase_order.status = PurchaseOrderStatusEnum.received
            self.session.add(purchase_order)

            # Iterate through each item in the purchase order to update inventory
            for item in purchase_order.items:
                product = self.session.query(Product).filter_by(id=item.product_id).first()
                if not product:
                    self.logger.warning(f"Product ID {item.product_id} not found for Purchase Order ID {purchase_order_id}. Skipping inventory update for this item.")
                    continue  # Skip updating inventory for this item
                
                # Update stock based on unit type
                if item.unit_type == UnitTypeEnum.pack:
                    # Update stock_pack and stock_single based on pack_size
                    product.stock_pack += item.quantity_packs
                    product.stock_single += item.quantity_singles
                    self.logger.info(
                        f"Updated Product ID {product.id}: "
                        f"+{item.quantity_packs} packs, +{item.quantity_singles} singles."
                    )
                elif item.unit_type == UnitTypeEnum.single:
                    # If unit type is single, only update stock_single
                    product.stock_single += item.quantity_singles
                    self.logger.info(
                        f"Updated Product ID {product.id}: +{item.quantity_singles} singles."
                    )
                else:
                    self.logger.warning(f"Unknown unit type '{item.unit_type}' for Purchase Order Item ID {item.id}.")

                # Add the updated product to the session
                self.session.add(product)

            # Commit all changes
            self.session.commit()
            self.logger.info(f"Purchase order {purchase_order_id} received and inventory updated successfully.")

        except ValueError as ve:
            self.session.rollback()
            self.logger.error(f"ValueError while receiving purchase order {purchase_order_id}: {ve}")
            raise ve  # Re-raise the exception after logging

        except SQLAlchemyError as sae:
            self.session.rollback()
            self.logger.error(f"Database error while receiving purchase order {purchase_order_id}: {sae}", exc_info=True)
            raise sae  # Re-raise the exception after logging

        except Exception as e:
            self.session.rollback()
            self.logger.error(f"Unexpected error while receiving purchase order {purchase_order_id}: {e}", exc_info=True)
            raise e  # Re-raise the exception after logging

    def create_purchase_order(self, vendor_id: int, payment_method: str, order_date: datetime,
                              expected_delivery_date: datetime, terms: str, items: list, cash_paid: float):
        """
        Creates a new purchase order with the provided details and items.

        Args:
            vendor_id (int): ID of the vendor.
            payment_method (str): Payment method ('Cash' or 'Credit').
            order_date (datetime): Date of the order.
            expected_delivery_date (datetime): Expected delivery date.
            terms (str): Terms and conditions.
            items (list): List of dictionaries containing item details.
            cash_paid (float): Amount of cash paid.

        Raises:
            Exception: For any errors during the process.
        """
        try:
            # Create the PurchaseOrder object
            purchase_order = PurchaseOrder(
                vendor_id=vendor_id,
                payment_method=payment_method,
                order_date=order_date,
                expected_delivery_date=expected_delivery_date,
                status=PurchaseOrderStatusEnum.pending,
                terms_and_conditions=terms,
                total_cost=0.0,  # Will be calculated based on items
                cash_paid=cash_paid
            )
            self.session.add(purchase_order)
            self.session.flush()  # Flush to get the purchase_order.id

            total_cost = 0.0

            for item in items:
                product = self.session.query(Product).filter_by(id=item["product_id"]).first()
                if not product:
                    self.logger.warning(f"Product ID {item['product_id']} not found. Skipping this item.")
                    continue  # Skip this item

                # Calculate total price for the item
                item_total_price = (item["quantity_packs"] * item["purchase_price_pack"]) + \
                                   (item["quantity_singles"] * (item["purchase_price_pack"] / item["pack_size"])) - \
                                   item["discount"]

                # Create PurchaseOrderItem
                purchase_order_item = PurchaseOrderItem(
                    purchase_order_id=purchase_order.id,
                    product_id=item["product_id"],
                    unit_type=UnitTypeEnum.pack if item["quantity_packs"] > 0 else UnitTypeEnum.single,
                    quantity_packs=item["quantity_packs"],
                    quantity_singles=item["quantity_singles"],
                    pack_size=item["pack_size"],
                    purchase_price_pack=item["purchase_price_pack"],
                    sale_price_pack=item["sale_price_pack"],
                    discount=item["discount"],
                    total_price=item_total_price
                )
                self.session.add(purchase_order_item)

                # Update total cost
                total_cost += item_total_price

            # Update the total_cost in PurchaseOrder
            purchase_order.total_cost = total_cost

            # Handle vendor credit if payment method is Credit
            if payment_method.lower() == "credit":
                vendor = self.session.query(Vendor).filter_by(id=vendor_id).first()
                if not vendor:
                    self.logger.warning(f"Vendor ID {vendor_id} not found. Cannot update credit.")
                else:
                    credit_amount = total_cost - cash_paid
                    if vendor.current_credit + credit_amount > vendor.credit_limit:
                        raise ValueError(f"Credit limit exceeded for Vendor ID {vendor_id}.")

                    vendor.current_credit += credit_amount
                    self.session.add(vendor)

                    # Create VendorCreditTransaction
                    credit_transaction = VendorCreditTransaction(
                        vendor_id=vendor_id,
                        transaction_date=datetime.utcnow(),
                        amount=credit_amount,
                        description=f"Credit added from Purchase Order ID {purchase_order.id}"
                    )
                    self.session.add(credit_transaction)

            # Commit all changes
            self.session.commit()
            self.logger.info(f"Purchase order {purchase_order.id} created successfully with total cost RS {total_cost:.2f}.")

            return purchase_order.id  # Return the ID of the created purchase order

        except SQLAlchemyError as sae:
            self.session.rollback()
            self.logger.error(f"Database error while creating purchase order: {sae}", exc_info=True)
            raise sae

        except Exception as e:
            self.session.rollback()
            self.logger.error(f"Unexpected error while creating purchase order: {e}", exc_info=True)
            raise e

    # Additional methods can be added here as needed


