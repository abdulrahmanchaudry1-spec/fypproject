#utils/ chart_generator.py
import matplotlib.pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg
from models import Sale, SaleItem ,SalesOrder
import io
import base64
from models import SessionLocal # Import SessionLocal
from sqlalchemy import func

def generate_sales_chart(customer_id=None, start_date=None, end_date=None):
    """Generates a sales chart (bar chart) based on the specified filters."""

    try:
        session = SessionLocal()
        query = session.query(Sale.sale_date, func.sum(Sale.total_amount).label("total_sale_amount"))

        if customer_id:
            query = query.filter(Sale.customer_id == customer_id)
        if start_date:
            query = query.filter(Sale.sale_date >= start_date)
        if end_date:
            query = query.filter(Sale.sale_date <= end_date)

        sales_data = query.group_by(Sale.sale_date).all()

        dates = [sale[0].strftime("%Y-%m-%d") for sale in sales_data]
        amounts = [sale[1] for sale in sales_data]

        # Create the chart
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.bar(dates, amounts)
        ax.set_xlabel("Sale Date")
        ax.set_ylabel("Total Sale Amount")
        ax.set_title("Sales Chart")
        ax.tick_params(axis='x', rotation=45)

        # Convert to base64 for embedding
        canvas = FigureCanvasAgg(fig)
        buf = io.BytesIO()
        canvas.print_figure(buf, format="png")
        data = base64.b64encode(buf.getbuffer()).decode("ascii")

        return f"data:image/png;base64,{data}"

    except Exception as e:
        print(f"Error generating sales chart: {e}")
        return None
    finally:
        session.close()


