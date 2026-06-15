# utils/report_generator.py

import pandas as pd
from models import SalesOrder
from models import PurchaseOrder
from models import Product
from sqlalchemy.orm import Session
import logging

logger = logging.getLogger(__name__)

def generate_sales_report(sales_orders: list, file_path: str):
    """
    Generates a sales report and saves it as an Excel file.

    :param sales_orders: List of SalesOrder objects.
    :param file_path: Path to save the Excel file.
    """
    try:
        data = []
        for so in sales_orders:
            for item in so.sales_order_items:
                data.append({
                    "Sales Order ID": so.id,
                    "Customer": so.customer.name,
                    "Order Date": so.order_date,
                    "Product Code": item.product.code,
                    "Product Name": item.product.name,
                    "Quantity": item.quantity,
                    "Unit Price": item.unit_price,
                    "Total Price": item.total_price,
                    "Status": so.status
                })
        df = pd.DataFrame(data)
        df.to_excel(file_path, index=False)
        logger.info(f"Sales report generated at {file_path}")
    except Exception as e:
        logger.exception("Failed to generate sales report.")
        raise

def generate_purchase_report(purchase_orders: list, file_path: str):
    """
    Generates a purchase report and saves it as an Excel file.

    :param purchase_orders: List of PurchaseOrder objects.
    :param file_path: Path to save the Excel file.
    """
    try:
        data = []
        for po in purchase_orders:
            for item in po.purchase_order_items:
                data.append({
                    "Purchase Order ID": po.id,
                    "Supplier": po.supplier.name,
                    "Order Date": po.order_date,
                    "Product Code": item.product.code,
                    "Product Name": item.product.name,
                    "Quantity": item.quantity,
                    "Unit Price": item.unit_price,
                    "Total Price": item.total_price,
                    "Status": po.status
                })
        df = pd.DataFrame(data)
        df.to_excel(file_path, index=False)
        logger.info(f"Purchase report generated at {file_path}")
    except Exception as e:
        logger.exception("Failed to generate purchase report.")
        raise

def generate_inventory_report(products: list, file_path: str):
    """
    Generates an inventory report and saves it as an Excel file.

    :param products: List of Product objects.
    :param file_path: Path to save the Excel file.
    """
    try:
        data = []
        for product in products:
            data.append({
                "Product ID": product.id,
                "Product Code": product.code,
                "Product Name": product.name,
                "Description": product.description,
                "Unit": product.unit.name,
                "Price": product.price,
                "Stock Level": product.stock_level
            })
        df = pd.DataFrame(data)
        df.to_excel(file_path, index=False)
        logger.info(f"Inventory report generated at {file_path}")
    except Exception as e:
        logger.exception("Failed to generate inventory report.")
        raise


