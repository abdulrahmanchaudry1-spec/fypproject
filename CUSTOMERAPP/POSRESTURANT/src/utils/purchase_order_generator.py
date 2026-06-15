# purchase_order_generator.py

from models import SessionLocal, PurchaseOrder, PurchaseOrderItem, Product, Unit  # Import models
from datetime import datetime

def generate_purchase_order(supplier_id, order_items, session=None):
    """
    Generates a new PurchaseOrder and its items.

    :param supplier_id: ID of the supplier
    :param order_items: List of dictionaries containing product details
    :param session: SQLAlchemy session (optional)
    :return: PurchaseOrder object
    """

    if not session:
        session = SessionLocal()

    try:
        # Create the PurchaseOrder
        purchase_order = PurchaseOrder(
            supplier_id=supplier_id,
            order_date=datetime.now(),
            status='Pending',  # Set default status
            total_cost=0.0,    # Initialize total cost
            received=False
        )

        session.add(purchase_order)
        session.flush()  # Flush to assign an ID to purchase_order

        # Add PurchaseOrderItems
        for order_item in order_items:
            product = session.query(Product).get(order_item['product_id'])
            if not product:
                raise ValueError(f"Product with ID {order_item['product_id']} not found.")

            # Determine which unit to use based on order_item['unit']
            if order_item['unit'] == 'Unit':
                unit = product.unit
                unit_price = product.purchase_price_per_unit
            elif order_item['unit'] == 'Subunit' and product.subunit:
                unit = product.subunit
                unit_price = product.purchase_price_per_subunit
            else:
                raise ValueError(f"Invalid unit '{order_item['unit']}' for product '{product.name}'.")

            if unit_price is None:
                raise ValueError(f"Purchase price not set for product '{product.name}' in unit '{unit.name}'.")

            total_price = unit_price * order_item['quantity']

            purchase_order_item = PurchaseOrderItem(
                purchase_order_id=purchase_order.id,
                product_id=product.id,
                quantity=order_item['quantity'],
                unit_price=unit_price,
                total_price=total_price,
                unit_id=unit.id  # Assign the correct unit ID
            )
            session.add(purchase_order_item)
            purchase_order.items.append(purchase_order_item)

            # Update total_cost
            purchase_order.total_cost += total_price

        # Commit changes to the database
        session.commit()
        session.refresh(purchase_order)

        return purchase_order

    except ValueError as e:
        session.rollback()
        raise ValueError(f"Error generating purchase order: {e}")
    except Exception as e:
        session.rollback()
        raise  # Re-raise any other exceptions
    finally:
        session.close()


