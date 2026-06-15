def generate_payment_receipt_content(self, order):
        """Generate payment receipt content - EXACTLY like kitchen receipt but WITH prices"""
        try:
            logger.info(f"Generating payment receipt for order #{order.order_number}")
            
            # Get order items using the relationship
            order_items = order.order_items
            logger.info(f"Found {len(order_items)} order items")
            
            # Debug: Print order details
            logger.info(f"Order ID: {order.id}, Order Number: {order.order_number}")
            logger.info(f"Order Total: {order.total_amount}")
            
            # If no items found, try direct query as fallback
            if not order_items:
                logger.warning("No items found in relationship, trying direct query")
                order_items = self.session.query(FastFoodOrderItem).filter_by(order_id=order.id).all()
                logger.info(f"Direct query found {len(order_items)} items")
            
            # Build items HTML
           
            
            # Create HTML receipt EXACTLY like kitchen receipt but with prices
            receipt_html = f"""
            <html>
            <head>
                <style>
                    * {{
                        margin: 0 !important;
                        padding: 0 !important;
                        box-sizing: border-box !important;
                    }}
                    body {{
                        font-family: 'Courier New', monospace;
                        font-size: 20px;
                        margin: 0 !important;
                        padding: 0 !important;
                        width: 100% !important;
                        max-width: 100% !important;
                        min-width: 100% !important;
                        text-align: left;
                        overflow-wrap: break-word;
                        word-wrap: break-word;
                        box-sizing: border-box;
                        position: absolute;
                        left: 0;
                        top: 0;
                        right: 0;
                    }}
                    .header {{
                        text-align: center !important;
                        font-size: 28px !important;
                        font-weight: bold !important;
                        margin: 8px 0 !important;
                        padding: 8px 0 !important;
                        border-bottom: 2px solid #000 !important;
                    }}
                    .subheader {{
                        text-align: center !important;
                        font-size: 24px !important;
                        font-weight: bold !important;
                        margin: 6px 0 !important;
                        padding: 6px 0 !important;
                    }}
                    .order-info {{
                        font-size: 20px !important;
                        margin: 6px 0 !important;
                        padding: 4px 0 !important;
                        text-align: left !important;
                    }}
                    .items-table {{
                        width: 100% !important;
                        border-collapse: collapse !important;
                        margin: 8px 0 !important;
                    }}
                    .items-table th {{
                        font-size: 20px !important;
                        font-weight: bold !important;
                        padding: 6px 8px !important;
                        text-align: left !important;
                        border-bottom: 1px solid #000 !important;
                    }}
                    .items-table td {{
                        font-size: 18px !important;
                        padding: 4px 8px !important;
                    }}
                    .summary {{
                        font-size: 22px !important;
                        font-weight: bold !important;
                        margin: 8px 0 !important;
                        padding: 6px 0 !important;
                        border-top: 2px solid #000 !important;
                    }}
                    .cut-instruction {{
                        text-align: center !important;
                        font-size: 24px !important;
                        font-weight: bold !important;
                        color: #ff0000 !important;
                        margin: 10px 0 !important;
                        padding: 8px 0 !important;
                        border: 2px dashed #ff0000 !important;
                    }}
                    .footer {{
                        font-size: 18px !important;
                        margin: 8px 0 !important;
                        padding: 6px 0 !important;
                        text-align: center !important;
                    }}
                    .tagline {{
                        font-size: 16px !important;
                        margin: 10px 0 !important;
                        padding: 8px 0 !important;
                        text-align: center !important;
                        font-style: italic !important;
                        color: #666 !important;
                        border-top: 1px solid #ccc !important;
                    }}
                </style>
            </head>
            <body>
                 <div class="company-header">
                     <div class="company-name">PIZZA CONNECT</div>
                     <div class="company-address">Main Burewala Rd Near Fruit Mandi,Mashiwal</div>
                     <div class="company-contact">Phone: 0312-7572557|0329-0072557</div>
                 </div>
                <div class="header">💳 PAYMENT RECEIPT</div>
                <div class="subheader">Fast Food Order - Customer Copy</div>
                
                <div class="order-info">
                    <strong>Order #:</strong> {order.order_number}<br>
                    <strong>Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}<br>
                    <strong>Customer:</strong> {order.customer.name if order.customer else 'Walk-in Customer'}<br>
                    <strong>Status:</strong> {order.order_status.upper()}<br>
                    <strong>Type:</strong> {order.order_type.upper()}
                </div>
                
                <table class="items-table">
                    <thead>
                        <tr>
                            <th>Item</th>
                            <th>Size</th>
                            <th>Qty</th>
                            <th>Price</th>
                            <th>Total</th>
                        </tr>
                    </thead>
                    <tbody>
                        {items_html}
                    </tbody>
                </table>
                
                <div class="summary">
                    <strong>Subtotal:</strong> {order.subtotal:.2f}<br>
                    {f'<strong>Tax (15%):</strong> {order.tax_amount:.2f}<br>' if order.tax_amount > 0 else ''}
                    {f'<strong>Discount ({order.discount_percentage:.1f}%):</strong> {order.discount_amount:.2f}<br>' if order.discount_amount > 0 else ''}
                    {f'<strong>Delivery Fee:</strong> {order.delivery_fee:.2f}<br>' if order.delivery_fee > 0 else ''}
                    <strong>Total:</strong> {order.total_amount:.2f}
                </div>
                
                <div class="cut-instruction">
                    ✂️ CUT HERE ✂️
                </div>
                
                <div class="footer">
                    Thank you for your order!<br>
                    Please keep this receipt.
                </div>
                
                <div class="tagline">
                    🍕 Fresh Food, Fast Service, Great Taste! 🍔
                </div>
            </body>
            </html>
            """
            
            logger.info(f"Generated receipt HTML length: {len(receipt_html)}")
            
            # Save to debug file
            try:
                with open("debug_payment_receipt.html", "w", encoding="utf-8") as f:
                    f.write(receipt_html)
                logger.info("Saved payment receipt HTML to debug_payment_receipt.html")
            except Exception as e:
                logger.error(f"Failed to save debug HTML: {e}")
            
            return receipt_html
            
        except Exception as e:
            logger.error(f"Error generating payment receipt content: {e}")
            return f"<html><body>Error generating receipt: {e}</body></html>"
     


