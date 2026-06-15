# controllers/report_controller.py

from sqlalchemy.orm import Session
from models import Customer, Supplier, SalesOrder, PurchaseOrder  # Import necessary models
from models import SessionLocal
from typing import Optional, Dict
import logging
import pandas as pd

logger = logging.getLogger(__name__)

class ReportController:
    def __init__(self):
        self.session: Session = SessionLocal()

    def generate_sales_report(self, start_date: str, end_date: str) -> Optional[pd.DataFrame]:
        """
        Generates a sales report between start_date and end_date.

        :param start_date: Start date in 'YYYY-MM-DD' format.
        :param end_date: End date in 'YYYY-MM-DD' format.
        :return: pandas DataFrame containing the sales report.
        """
        try:
            sales_orders = self.session.query(SalesOrder).filter(
                SalesOrder.date >= start_date,
                SalesOrder.date <= end_date
            ).all()

            data = []
            for order in sales_orders:
                for item in order.items:
                    data.append({
                        'Order ID': order.id,
                        'Customer': order.customer.name,
                        'Product': item.product.name,
                        'Quantity': item.quantity,
                        'Unit Price': item.unit_price,
                        'Total Price': item.quantity * item.unit_price,
                        'Date': order.date
                    })

            df = pd.DataFrame(data)
            logger.info(f"Sales report generated successfully for period {start_date} to {end_date}.")
            return df
        except Exception as e:
            logger.exception("Error generating sales report.")
            return None

    def generate_purchase_report(self, start_date: str, end_date: str) -> Optional[pd.DataFrame]:
        """
        Generates a purchase report between start_date and end_date.

        :param start_date: Start date in 'YYYY-MM-DD' format.
        :param end_date: End date in 'YYYY-MM-DD' format.
        :return: pandas DataFrame containing the purchase report.
        """
        try:
            purchase_orders = self.session.query(PurchaseOrder).filter(
                PurchaseOrder.date >= start_date,
                PurchaseOrder.date <= end_date
            ).all()

            data = []
            for order in purchase_orders:
                for item in order.items:
                    data.append({
                        'Order ID': order.id,
                        'Supplier': order.supplier.name,
                        'Product': item.product.name,
                        'Quantity': item.quantity,
                        'Unit Cost': item.unit_cost,
                        'Total Cost': item.quantity * item.unit_cost,
                        'Date': order.date
                    })

            df = pd.DataFrame(data)
            logger.info(f"Purchase report generated successfully for period {start_date} to {end_date}.")
            return df
        except Exception as e:
            logger.exception("Error generating purchase report.")
            return None

    def close_session(self):
        """
        Closes the database session.
        """
        self.session.close()


