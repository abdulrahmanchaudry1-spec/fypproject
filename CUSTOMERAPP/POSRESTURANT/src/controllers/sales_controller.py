# controllers/sales_controller.py

from sqlalchemy.orm import Session
from sqlalchemy import func
from models import (
    PendingPayment,
    PendingPaymentProduct,
    SessionLocal,
    SalesOrder,
    SalesOrderItem,
    Customer,
    Product,
    Unit,
)
from sqlalchemy.exc import IntegrityError
import logging
from PyQt5.QtWidgets import QMessageBox

from datetime import datetime
from math import ceil

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SalesController:
    def __init__(self):
        """
        Initializes the SalesController with a database session.
        """
        self.session = SessionLocal()
        self.logger = logger

    def deduct_inventory(self, product: Product, unit_type: str, quantity: float) -> bool:
        """
        Deduct the requested quantity from the product inventory based on unit type.
        If 'unit_type' == "Pack": deduct from product.stock_pack if available.
        If 'unit_type' == "Single": ensure sufficient singles; convert packs to singles if needed.

        Returns True if successful, False otherwise.
        """
        if unit_type == "Pack":
            if product.stock_pack >= quantity:
                product.stock_pack -= quantity
                self.session.commit()
                return True
            else:
                self.logger.warning(f"Not enough packs of '{product.name}'. Needed {quantity}, Available {product.stock_pack}.")
                return False
        else:
            # Single
            if product.stock_single >= quantity:
                product.stock_single -= quantity
                self.session.commit()
                return True
            else:
                # Need to convert packs into singles
                needed = quantity - product.stock_single
                total_singles_available = product.stock_single + (product.stock_pack * product.pack_size)
                if total_singles_available < quantity:
                    self.logger.warning(f"Not enough stock (even after converting packs) for '{product.name}'. Needed {quantity}, Available {total_singles_available}.")
                    return False

                # Convert packs into singles until we have enough
                while product.stock_single < quantity:
                    if product.stock_pack > 0:
                        product.stock_pack -= 1
                        product.stock_single += product.pack_size
                    else:
                        self.logger.warning(f"Cannot convert enough packs for '{product.name}'.")
                        return False

                product.stock_single -= quantity
                self.session.commit()
                return True

    def restore_inventory(self, product: Product, unit_type: str, quantity: float):
        """
        Restore the given quantity of product into inventory.
        If unit_type == "Pack", restore to product.stock_pack.
        If unit_type == "Single", restore to product.stock_single.
        """
        if unit_type == "Pack":
            product.stock_pack += quantity
        else:
            product.stock_single += quantity
        self.session.commit()

    def get_required_singles(self, product, unit_type, quantity):
        """
        Converts the requested quantity to an equivalent number of singles.
        If unit_type is 'Pack', multiplies by product.pack_size.
        If unit_type is 'Single', just returns the quantity.
        """
        if unit_type == "Pack":
            return quantity * product.pack_size
        else:
            return quantity


    def create_sales_order(
        self,
        customer_name: str,
        items: list,  # Each item dict includes 'product_code', 'quantity', 'unit_price', 'unit_type'
        order_date: datetime = None
    ) -> bool:
        """
        Creates a new sales order with pack/single logic.

        :param customer_name: Name of the customer.
        :param items: List of item dicts with keys: 'product_code', 'quantity', 'unit_price', 'unit_type'
        :param order_date: Optional order date.
        """
        try:
            # Retrieve or create customer
            customer = self.session.query(Customer).filter_by(name=customer_name).first()
            if not customer:
                customer = Customer(name=customer_name)
                self.session.add(customer)
                self.session.flush()

            sales_order = SalesOrder(
                customer=customer,
                order_date=order_date or datetime.utcnow(),
                status='Pending'
            )
            self.session.add(sales_order)
            self.session.flush()

            # Deduct inventory and add items
            for item in items:
                product = self.session.query(Product).filter_by(code=item['product_code']).first()
                if not product:
                    self.logger.warning(f"Product with code '{item['product_code']}' does not exist.")
                    self.session.rollback()
                    return False

                unit_type = item.get('unit_type', 'Single')
                quantity = float(item['quantity'])

                # Deduct inventory
                if not self.deduct_inventory(product, unit_type, quantity):
                    self.session.rollback()
                    return False

                # Store as singles internally
                required_singles = self.get_required_singles(product, unit_type, quantity)
                sales_order_item = SalesOrderItem(
                    sales_order=sales_order,
                    product=product,
                    unit=product.unit,
                    quantity=required_singles,
                    unit_price=item['unit_price'],
                    total_price=required_singles * item['unit_price']
                )
                self.session.add(sales_order_item)

            self.session.commit()
            self.logger.info(f"Sales order '{sales_order.id}' created successfully.")
            return True

        except IntegrityError as ie:
            self.session.rollback()
            self.logger.error(f"IntegrityError while creating sales order: {ie}")
            return False
        except Exception as e:
            self.session.rollback()
            self.logger.error(f"Error while creating sales order: {e}")
            return False

    def edit_sales_order(
        self,
        sales_order_id: int,
        customer_name: str = None,
        items: list = None,  # Each item dict includes 'product_code', 'quantity', 'unit_price', 'unit_type'
        status: str = None
    ) -> bool:
        """
        Edits an existing sales order with pack/single logic.

        :param sales_order_id: ID of the sales order to edit.
        :param customer_name: New customer name (optional).
        :param items: New list of items (optional).
        :param status: New status (optional).
        """
        try:
            sales_order = self.session.query(SalesOrder).filter_by(id=sales_order_id).first()
            if not sales_order:
                self.logger.warning(f"Sales order with ID '{sales_order_id}' does not exist.")
                return False

            if customer_name:
                customer = self.session.query(Customer).filter_by(name=customer_name).first()
                if not customer:
                    customer = Customer(name=customer_name)
                    self.session.add(customer)
                    self.session.flush()
                sales_order.customer = customer

            if status:
                sales_order.status = status

            if items is not None:
                # Restore stock from old items
                for ei in sales_order.sales_order_items:
                    product = ei.product
                    # Determine unit type by comparing quantity with pack_size
                    # If quantity is divisible by pack_size and large enough, consider it packs, else singles
                    # For simplicity, let's assume if quantity >= pack_size, it's pack:
                    # Actually we know we stored in singles, we must guess original unit type. 
                    # Let's just restore all as singles. (If you want to restore as original unit type, 
                    # you'd need to store that info somewhere. For now we restore as singles.)
                    # Just restore to singles:
                    product.stock_single += ei.quantity
                    self.session.delete(ei)
                self.session.flush()

                # Now add new items
                for item in items:
                    product = self.session.query(Product).filter_by(code=item['product_code']).first()
                    if not product:
                        self.logger.warning(f"Product with code '{item['product_code']}' does not exist.")
                        self.session.rollback()
                        return False

                    unit_type = item.get('unit_type', 'Single')
                    quantity = float(item['quantity'])

                    # Deduct inventory
                    if not self.deduct_inventory(product, unit_type, quantity):
                        self.session.rollback()
                        return False

                    required_singles = self.get_required_singles(product, unit_type, quantity)
                    sales_order_item = SalesOrderItem(
                        sales_order=sales_order,
                        product=product,
                        unit=product.unit,
                        quantity=required_singles,
                        unit_price=item['unit_price'],
                        total_price=required_singles * item['unit_price']
                    )
                    self.session.add(sales_order_item)

            self.session.commit()
            self.logger.info(f"Sales order '{sales_order_id}' updated successfully.")
            return True

        except IntegrityError as ie:
            self.session.rollback()
            self.logger.error(f"IntegrityError while editing sales order: {ie}")
            return False
        except Exception as e:
            self.session.rollback()
            self.logger.error(f"Error while editing sales order: {e}")
            return False

    def delete_sales_order(self, sales_order_id: int) -> bool:
        """
        Deletes a sales order and restores its stock.
        """
        try:
            sales_order = self.session.query(SalesOrder).filter_by(id=sales_order_id).first()
            if not sales_order:
                self.logger.warning(f"Sales order with ID '{sales_order_id}' does not exist.")
                return False

            # Restore stock
            for item in sales_order.sales_order_items:
                product = item.product
                # item.quantity is stored in singles. Just restore them to singles:
                product.stock_single += item.quantity

            self.session.delete(sales_order)
            self.session.commit()
            self.logger.info(f"Sales order '{sales_order_id}' deleted successfully.")
            return True

        except Exception as e:
            self.session.rollback()
            self.logger.error(f"Error while deleting sales order: {e}")
            return False

    def complete_sales_order(self, sales_order_id: int) -> bool:
        """
        Marks a sales order as completed. By the time we complete it,
        stock is already deducted during creation/edit/edit. So no further stock action needed.
        """
        try:
            sales_order = self.session.query(SalesOrder).filter_by(id=sales_order_id).first()
            if not sales_order:
                self.logger.warning(f"Sales order with ID '{sales_order_id}' does not exist.")
                return False

            if sales_order.status == 'Completed':
                self.logger.warning(f"Sales order '{sales_order_id}' is already completed.")
                return False

            # No extra stock deduction needed, already handled when adding items.
            sales_order.status = 'Completed'
            self.session.commit()
            self.logger.info(f"Sales order '{sales_order_id}' marked as completed.")
            return True

        except Exception as e:
            self.session.rollback()
            self.logger.error(f"Error while completing sales order: {e}")
            return False

    def get_all_sales_orders(self, status: str = None) -> list:
        try:
            query = self.session.query(SalesOrder)
            if status:
                query = query.filter_by(status=status)
            sales_orders = query.order_by(SalesOrder.order_date.desc()).all()
            self.logger.info(f"Retrieved {len(sales_orders)} sales orders.")
            return sales_orders

        except Exception as e:
            self.logger.error(f"Error while retrieving sales orders: {e}")
            return []

    def get_sales_order_by_id(self, sales_order_id: int) -> SalesOrder:
        try:
            sales_order = self.session.query(SalesOrder).filter_by(id=sales_order_id).first()
            if sales_order:
                self.logger.info(f"Sales order '{sales_order_id}' retrieved successfully.")
            else:
                self.logger.warning(f"Sales order '{sales_order_id}' not found.")
            return sales_order

        except Exception as e:
            self.logger.error(f"Error while retrieving sales order by ID: {e}")
            return None

    def get_customer_sales_orders(self, customer_name: str) -> list:
        try:
            customer = self.session.query(Customer).filter_by(name=customer_name).first()
            if not customer:
                self.logger.warning(f"Customer '{customer_name}' does not exist.")
                return []

            sales_orders = self.session.query(SalesOrder).filter_by(customer=customer).order_by(SalesOrder.order_date.desc()).all()
            self.logger.info(f"Retrieved {len(sales_orders)} sales orders for customer '{customer_name}'.")
            return sales_orders

        except Exception as e:
            self.logger.error(f"Error retrieving sales orders for customer '{customer_name}': {e}")
            return []

    def get_sales_order_items(self, sales_order_id: int) -> list:
        try:
            sales_order = self.session.query(SalesOrder).filter_by(id=sales_order_id).first()
            if not sales_order:
                self.logger.warning(f"Sales order '{sales_order_id}' does not exist.")
                return []

            items = sales_order.sales_order_items
            self.logger.info(f"Retrieved {len(items)} items for sales order '{sales_order_id}'.")
            return items

        except Exception as e:
            self.logger.error(f"Error while retrieving items for sales order '{sales_order_id}': {e}")
            return []

    def search_sales_orders(self, search_term: str) -> list:
        try:
            # If numeric, try ID search first
            if search_term.isdigit():
                sales_order = self.session.query(SalesOrder).filter_by(id=int(search_term)).first()
                if sales_order:
                    self.logger.info(f"Found sales order with ID '{search_term}'.")
                    return [sales_order]

            search = f"%{search_term}%"
            sales_orders = self.session.query(SalesOrder).join(Customer).filter(
                Customer.name.ilike(search)
            ).order_by(SalesOrder.order_date.desc()).all()
            self.logger.info(f"Found {len(sales_orders)} sales orders matching '{search_term}'.")
            return sales_orders

        except Exception as e:
            self.logger.error(f"Error while searching for sales orders: {e}")
            return []

    def close_session(self):
        self.session.close()


class PendingPaymentsController:
    def __init__(self, session):
        self.session = session

        # Logger setup
        self.logger = logging.getLogger(self.__class__.__name__)
        self.logger.setLevel(logging.DEBUG)
        handler = logging.StreamHandler()
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)

    def add_pending_payment(self, customer_id, due_date, amount, product_details, remarks=None):
        """
        Adds a new pending payment. For simplicity, we assume product_details are always in singles
        since there's no mention of pack/single logic for pending payments.
        """
        try:
            if isinstance(due_date, str):
                due_date = datetime.strptime(due_date, '%Y-%m-%d %H:%M:%S')

            pending_payment = PendingPayment(
                customer_id=customer_id,
                due_date=due_date,
                amount=amount,
                remarks=remarks,
                status='pending'
            )
            self.session.add(pending_payment)
            self.session.flush()

            for product_id, details in product_details.items():
                product = self.session.query(Product).get(product_id)

                if product:
                    # Check stock in singles:
                    if product.stock_single < details['quantity']:
                        raise ValueError(
                            f"Insufficient stock for product {product.name} (ID: {product.id}). "
                            f"Available: {product.stock_single}, Requested: {details['quantity']}."
                        )

                    # Deduct from singles
                    product.stock_single -= details['quantity']
                    self.session.add(product)

                    pending_payment_product = PendingPaymentProduct(
                        pending_payment_id=pending_payment.id,
                        product_id=product.id,
                        quantity=details['quantity'],
                        sale_price=details['unit_price'],
                        discount_percentage=details.get('discount_percentage', 0.0),
                        total_price=details['quantity'] * details['unit_price'] * (1 - details.get('discount_percentage', 0.0) / 100),
                        product_name=product.name,
                        product_code=product.code
                    )
                    self.session.add(pending_payment_product)
                else:
                    raise ValueError(f"Product with ID {product_id} not found.")

            self.session.commit()
            self.logger.info(f"Pending payment '{pending_payment.id}' created successfully.")
            return pending_payment

        except ValueError as ve:
            self.session.rollback()
            self.logger.error(f"Validation error: {ve}")
            raise ve
        except Exception as e:
            self.session.rollback()
            self.logger.exception(f"Error adding pending payment: {e}")
            return False

    def update_pending_payment_status(self, payment_id, status, view):
        try:
            pending_payment = self.session.query(PendingPayment).get(payment_id)
            if not pending_payment:
                self.logger.error(f"Pending payment with ID {payment_id} not found.")
                QMessageBox.warning(view, "Error", f"Pending Payment with ID {payment_id} not found.")
                return False

            self.logger.debug(f"Current status for payment {payment_id}: {pending_payment.status}")
            pending_payment.status = status
            self.logger.debug(f"Updating payment {payment_id} status to {status}")

            if status == 'Accepted':
                self.session.add(pending_payment)
                self.session.commit()
                self.logger.debug(f"Payment {payment_id} status updated to {status} and committed.")
                QMessageBox.information(view, "Payment Accepted", f"Pending Payment ID {payment_id} has been accepted.")
                self.logger.info(f"Payment '{payment_id}' accepted.")
                return True
            elif status == 'Cancelled':
                success = self.revert_stock_for_cancelled_payment(pending_payment)
                if success:
                    self.session.commit()
                    QMessageBox.information(view, "Payment Cancelled", f"Pending Payment ID {payment_id} has been cancelled.")
                    self.logger.info(f"Payment '{payment_id}' cancelled and stock reverted.")
                    return True
                else:
                    QMessageBox.warning(view, "Cancellation Failed", f"Failed to cancel Pending Payment ID {payment_id}.")
                    return False
            else:
                self.logger.warning(f"Unsupported status change: {status}")
                QMessageBox.warning(view, "Invalid Status", f"The status '{status}' is not supported.")
                return False

        except Exception as e:
            self.session.rollback()
            self.logger.exception(f"Error updating status for payment {payment_id}: {e}")
            QMessageBox.critical(view, "Error", f"An error occurred while updating the payment status: {e}")
            return False

    def revert_stock_for_cancelled_payment(self, pending_payment):
        try:
            for detail in pending_payment.pending_payment_products:
                product = self.session.query(Product).get(detail.product_id)
                if product:
                    product.stock_single += detail.quantity
                    self.session.add(product)
                    self.logger.debug(f"Reverted {detail.quantity} units to stock for Product ID {product.id}.")
                else:
                    self.logger.warning(f"Product with ID {detail.product_id} not found. Skipping stock revert.")

            self.session.commit()
            self.logger.info(f"Stock successfully reverted for Pending Payment ID {pending_payment.id}.")
            return True

        except Exception as e:
            self.session.rollback()
            self.logger.exception(f"Error reverting stock for cancelled payment: {e}")
            return False

    def clean_cart(self, cart):
        cart.clear()

    def get_all_pending_payments(self):
        try:
            pending_payments = self.session.query(PendingPayment).filter(PendingPayment.status == 'pending').all()
            self.logger.info(f"Retrieved {len(pending_payments)} pending payments.")
            return pending_payments
        except Exception as e:
            self.logger.error(f"Error retrieving pending payments: {e}")
            return []

    def load_pending_payment_to_cart(self, customer_id, payment_id, cart, view):
        try:
            pending_payment = self.session.query(PendingPayment).get(payment_id)
            if not pending_payment:
                QMessageBox.warning(view, "Error", f"Pending Payment with ID {payment_id} not found.")
                self.logger.error(f"Pending Payment with ID {payment_id} not found.")
                return

            self.clean_cart(cart)

            if not pending_payment.pending_payment_products:
                QMessageBox.warning(view, "Error", f"No products found in Pending Payment ID {payment_id}.")
                self.logger.error(f"No products found in Pending Payment ID {payment_id}.")
                return

            for product_detail in pending_payment.pending_payment_products:
                product = self.session.query(Product).filter(Product.id == product_detail.product_id).one_or_none()

                if product:
                    sale_price = product.sale_price_single  # Assume singles
                    discount_percentage = product_detail.discount_percentage or 0.0
                    total_price = (product_detail.quantity * sale_price) * (1 - discount_percentage / 100)

                    cart.append({
                        'product': product,
                        'unit_type': 'Single',
                        'sale_price': sale_price,
                        'quantity': product_detail.quantity,
                        'discount_percentage': discount_percentage,
                        'total_price': total_price,
                        'is_return': False
                    })
                else:
                    self.logger.error(f"Product with ID {product_detail.product_id} not found.")
                    QMessageBox.warning(view, "Error", f"Product with ID {product_detail.product_id} not found.")
                    continue

            # After loading into cart, revert the stock
            self.revert_stock_for_cancelled_payment(pending_payment)

            view.update_cart_table()
            view.update_totals()
            QMessageBox.information(view, "Pending Payment Loaded", f"Pending Payment ID {payment_id} loaded into the cart.")
            self.logger.info(f"Pending Payment ID {payment_id} loaded into the cart.")

        except Exception as e:
            self.logger.exception(f"Error loading pending payment into cart: {e}")
            QMessageBox.critical(view, "Error", f"An error occurred while loading the pending payment into the cart. {str(e)}")

    def close_session(self):
        self.session.close()


