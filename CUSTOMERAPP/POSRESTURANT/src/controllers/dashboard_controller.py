# controllers/dashboard_controller.py

from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func
from src.models import (
    SessionLocal,
    Sale,
    SaleItem,
    PurchaseOrder,
    PurchaseOrderItem,
    Customer,
    Product,
    CreditTransaction,
)

class DashboardController:
    def __init__(self):
        """
        Initializes the DashboardController with a database session.
        """
        self.session = SessionLocal()

    def get_total_sales(self, start_date: datetime, end_date: datetime) -> float:
        """
        Calculates the total sales amount within a specified date range.

        :param start_date: Start date for the sales calculation.
        :param end_date: End date for the sales calculation.
        :return: Total sales amount.
        """
        total_sales = self.session.query(func.sum(Sale.total_amount)) \
            .filter(Sale.sale_date >= start_date, Sale.sale_date <= end_date) \
            .scalar() or 0.0
        return total_sales

    def get_net_sales_after_returns(self, start_date: datetime, end_date: datetime) -> float:
        """
        Calculates the net sales after returns within a specified date range.
        This is done by summing the SaleItem.total_price values for all sales
        in the timeframe. Returned items should have negative total_price, thus
        automatically reducing the net sales.

        :param start_date: Start date for the calculation.
        :param end_date: End date for the calculation.
        :return: Net sales after returns.
        """
        net_sales = (self.session.query(func.sum(SaleItem.total_price))
                     .join(Sale, SaleItem.sale_id == Sale.id)
                     .filter(Sale.sale_date >= start_date, Sale.sale_date <= end_date)
                     .scalar() or 0.0)
        return net_sales

    def get_total_customers(self) -> int:
        """
        Retrieves the total number of registered customers.

        :return: Total customer count.
        """
        total_customers = self.session.query(func.count(Customer.id)).scalar() or 0
        return total_customers

    def get_low_stock_products(self, threshold: int = 10):
        """
        Retrieves a list of products with stock levels below the specified threshold.

        :param threshold: Stock level threshold to identify low-stock items.
        :return: List of low-stock Product objects.
        """
        # This assumes a field like 'stock_level' exists. Adjust as per your schema.
        low_stock = self.session.query(Product) \
            .filter(Product.stock_level < threshold) \
            .order_by(Product.stock_level.asc()) \
            .all()
        return low_stock

    def get_recent_sales(self, limit: int = 10):
        """
        Retrieves the most recent sales transactions.

        :param limit: Number of recent sales to retrieve.
        :return: List of Sale objects.
        """
        recent_sales = self.session.query(Sale) \
            .order_by(Sale.sale_date.desc()) \
            .limit(limit) \
            .all()
        return recent_sales

    def get_total_credits(self) -> float:
        """
        Calculates the total outstanding customer credits.

        :return: Total outstanding credits.
        """
        total_credits = self.session.query(func.sum(Customer.current_credit)) \
            .scalar() or 0.0
        return total_credits

    def get_total_discounts(self, start_date: datetime, end_date: datetime) -> float:
        """
        Calculates the total discounts given within a specified date range.

        :param start_date: Start date for the discount calculation.
        :param end_date: End date for the discount calculation.
        :return: Total discounts amount.
        """
        total_discounts = self.session.query(func.sum(Sale.discount)) \
            .filter(Sale.sale_date >= start_date, Sale.sale_date <= end_date) \
            .scalar() or 0.0
        return total_discounts

    def get_total_profit(self, start_date: datetime, end_date: datetime) -> float:
        """
        Calculates the total profit within a specified date range.
        Profit is calculated as Total Sales - Total Cost.

        :param start_date: Start date for the profit calculation.
        :param end_date: End date for the profit calculation.
        :return: Total profit amount.
        """
        # Total Sales
        total_sales = self.get_total_sales(start_date, end_date)

        # Total Cost: Sum of purchase prices for all sold items within the date range
        total_cost = self.session.query(func.sum(PurchaseOrderItem.unit_price * PurchaseOrderItem.quantity)) \
            .join(SaleItem, SaleItem.product_id == PurchaseOrderItem.product_id) \
            .join(Sale, Sale.id == SaleItem.sale_id) \
            .filter(Sale.sale_date >= start_date, Sale.sale_date <= end_date) \
            .scalar() or 0.0

        total_profit = total_sales - total_cost
        return total_profit

    def get_sales_by_category(self, start_date: datetime, end_date: datetime):
        """
        Retrieves sales aggregated by product category within a specified date range.

        :param start_date: Start date for the aggregation.
        :param end_date: End date for the aggregation.
        :return: List of tuples containing category and total sales.
        """
        # Adjust Product.category field based on your schema
        sales_by_category = self.session.query(
            Product.category,
            func.sum(SaleItem.total_price).label('total_sales')
        ).join(SaleItem, Product.id == SaleItem.product_id) \
         .join(Sale, SaleItem.sale_id == Sale.id) \
         .filter(Sale.sale_date >= start_date, Sale.sale_date <= end_date) \
         .group_by(Product.category) \
         .all()
        return sales_by_category

    def get_monthly_sales_trend(self, year: int):
        """
        Retrieves monthly sales data for a given year to plot sales trends.

        :param year: The year for which to retrieve monthly sales data.
        :return: List of tuples containing month and total sales.
        """
        monthly_sales = self.session.query(
            func.strftime('%m', Sale.sale_date).label('month'),
            func.sum(Sale.total_amount).label('total_sales')
        ).filter(
            func.strftime('%Y', Sale.sale_date) == str(year)
        ).group_by('month').order_by('month') \
         .all()
        return monthly_sales

    def get_inventory_valuation(self):
        """
        Calculates the total value of current inventory based on purchase prices.

        :return: Total inventory valuation.
        """
        # Adjust the purchase_price_per_item and stock_level fields as per your schema
        inventory_value = self.session.query(
            func.sum(Product.purchase_price_per_item * Product.stock_level)
        ).scalar() or 0.0
        return inventory_value

    def get_recent_purchase_orders(self, limit: int = 10):
        """
        Retrieves the most recent purchase orders.

        :param limit: Number of recent purchase orders to retrieve.
        :return: List of PurchaseOrder objects.
        """
        recent_purchase_orders = self.session.query(PurchaseOrder) \
            .order_by(PurchaseOrder.order_date.desc()) \
            .limit(limit) \
            .all()
        return recent_purchase_orders

    def get_top_selling_products(self, start_date: datetime, end_date: datetime, limit: int = 5):
        """
        Retrieves the top-selling products within a specified date range.

        :param start_date: Start date for the calculation.
        :param end_date: End date for the calculation.
        :param limit: Number of top products to retrieve.
        :return: List of tuples containing Product name and total quantity sold.
        """
        top_products = self.session.query(
            Product.name,
            func.sum(SaleItem.quantity).label('total_quantity')
        ).join(SaleItem, Product.id == SaleItem.product_id) \
         .join(Sale, SaleItem.sale_id == Sale.id) \
         .filter(Sale.sale_date >= start_date, Sale.sale_date <= end_date) \
         .group_by(Product.id) \
         .order_by(func.sum(SaleItem.quantity).desc()) \
         .limit(limit) \
         .all()
        return top_products

    def close_session(self):
        """
        Closes the database session.
        """
        self.session.close()


