from venv import logger

from src.models import FastFoodMenuItem, FastFoodOrderItem


def generate_payment_receipt_content(self, order):
        try:
            
            order_items = order.order_items
            if not order_items:
                logger.warning("No items found in relationship, trying direct query")
                order_items = self.session.query(FastFoodOrderItem).filter_by(order_id=order.id).all()
                logger.info(f"Direct query found {len(order_items)} items")
           
                # Fallback to order total if no items found
            subtotal = order.subtotal
            tax_amount = order.tax_amount
            discount_amount = order.discount_amount
            total_amount = order.total_amount
            logger.warning(f"Using fallback totals - Subtotal: {subtotal}, Tax: {tax_amount}, Discount: {discount_amount}, Total: {total_amount}")
            
            logger.info(f"Calculated totals - Subtotal: {subtotal}, Tax: {tax_amount}, Discount: {discount_amount}, Total: {total_amount}")
            items_html = ""
            if order_items:
                for item in order_items:
                    logger.info(f"Processing item: {item}")
                    if item.fast_food_menu_item_id:
                        # Regular menu item
                        menu_item = self.session.query(FastFoodMenuItem).get(item.fast_food_menu_item_id)
                        item_name = menu_item.name if menu_item else "Unknown Item"
                        logger.info(f"Menu item: {item_name}")
                    else:
                        # Deal item
                        item_name = "Deal Package"
                        logger.info(f"Deal item: {item_name}")
                    
                    items_html += f"""
                        <tr>
                            <td style="font-size: 18px; padding: 4px 8px;">{item_name}</td>
                            <td style="font-size: 18px; padding: 4px 8px;">{item.size}</td>
                            <td style="font-size: 18px; padding: 4px 8px; text-align: center;">{item.quantity}</td>
                            <td style="font-size: 18px; padding: 4px 8px; text-align: right;">{item.unit_price:.2f}</td>
                            <td style="font-size: 18px; padding: 4px 8px; text-align: right;">{item.total_price:.2f}</td>
                        </tr>
                    """
                    
                    # Add custom instructions if any
                    if item.custom_instructions:
                        items_html += f"""
                        <tr>
                            <td colspan="5" style="font-size: 16px; padding: 2px 0; color: #666; font-style: italic;">
                                📝 {item.custom_instructions}
                            </td>
                        </tr>
                        """
            else:
                # Fallback if no items found
                items_html = f"""
                    <tr>
                        <td colspan="5" style="text-align: center; font-style: italic; color: #666;">
                            Order Total: Rs. {order.total_amount:.2f}
                        </td>
                    </tr>
                """
                logger.warning("No items found, using fallback items table")
            

            # Beautiful receipt HTML
            html = f"""
            <!DOCTYPE html>
            <html lang="en">
            <head>
                <meta charset="UTF-8">
                <title>Receipt</title>
                <style>
                    body {{
                        font-family: Arial, Helvetica, sans-serif;
                        margin: 0px;
                        padding: 0px;
                        background-color: white;
                    }}
                    .receipt-container {{
                        width: 320px;
                        background: white;
                        padding: 0px;
                        margin: 0px;
                        
                    }}
                    .header {{
                        text-align: center;
                        border-bottom: 0px solid #000;
                        padding-bottom: 0px;
                        margin: 0px;
                    }}
                    .header h2 {{
                        font-size: 11px;
                        margin: 0px;
                        padding: 0px;
                        color: #000;
                    }}
                    .header p {{
                        font-size: 8px;
                        margin: 0px;
                        padding: 0px;
                        color: #000;
                    }}
                    .info, .totals {{
                        font-size: 8px;
                        margin: 0px;
                        padding: 0px;
                    }}
                    .info p {{
                        margin: 0px;
                        padding: 0px;
                        line-height: 1;
                    }}
                    .info-row {{
                        display: block;
                        margin: 0px;
                        padding: 0px;
                        width: 100%;
                        overflow: hidden;
                    }}
                    .info-row span {{
                        display: inline-block;
                        float: left;
                    }}
                    .info-row span.right-align {{
                        float: right;
                        text-align: right;
                    }}
                    .info p, .totals p {{
                        margin: 0px;
                        padding: 0px;
                    }}
                    .info strong, .totals strong {{
                        color: #000;
                    }}
                    table {{
                        width: 100%;
                        border-collapse: collapse;
                        margin: 0px;
                        padding: 0px;
                        table-layout: fixed;  /* Ensures fixed column widths */
                        border-bottom: 1px solid #000; /* Complete table border */
                        border-spacing: 0px;
                    }}
                    th {{
                        font-size: 8px;
                        padding: 2px 0px 2px 0px;
                        margin: 0px;
                        text-align: center;
                        background: white;
                        border-bottom: 1px solid #000; /* Complete border for header cells */
                        line-height: 1;
                        vertical-align: top;
                    }}
                     td {{
                        font-size: 7px;
                        padding: 2px 0px 2px 0px;
                        margin: 0px;
                        text-align: center;
                        border-bottom: 1px solid #000; /* Complete border for all cells */
                        line-height: 1;
                        vertical-align: top;
                    }}
                    .logo-container {{
                        display: flex;
                        flex-direction: column;
                        align-items: center;
                        margin: 0; /* Remove any default margins */
                        padding: 0; /* Remove any default padding */
                    
                    }}

                    .logo {{
                        max-height: 50px; /* Reduced from 50px, adjust based on your logo */
                        margin-bottom: 0px; /* Further reduced space, adjust as needed */
                        vertical-align: middle;
                                        }}
                    th {{
                        background: #dad9db;
                        color: #000;
                        text-align: left;
                        margin: 0px;
                        padding: 0px;
                    }}
                    /* Ensure proper column width distribution */
                    th.product {{ width: 40%; }}  
                    th.price, th.qty, th.total {{ width: 20%; }}
                    
                    tr {{
                        margin: 0px;
                        padding: 0px;
                        line-height: 1;
                    }}  

                    .footer {{
                        text-align: center;
                        font-size: 8px;
                        margin: 0px;
                        border-top: 0px solid #000;
                        padding: 0px;
                    }}
                    .footer .policy-item {{
                        text-align: left; /* Ensure left alignment for policy items */
                        margin: 0px; /* Reset margin to start from the left edge */
                        padding: 0px;
                    }}
                    .website-text {{
                        font-style: italic;
                        color: #555;
                        text-decoration: underline;
                    }}
                    .footer p {{
                        margin: 0px;
                        padding: 0px;
                    }}
                </style>
            </head>
            <body>
                <div class="receipt-container">
                    <div class="header">
                       
                        <h2PIZZA CONNECT</h2>
                        <p>Main Burewala Rd Near Fruit Mandi,Mashiwal</p>
                        <p><strong>Phone: 0312-7572557|0329-0072557</strong></p>
                         <hr>
                    </div>
                    <div class="info" style="margin: 0px; padding: 0px;">
                        <p style="margin: 0px; padding: 0px;">Order #:</strong> {order.order_number}</p>
                        <p style="margin: 0px; padding: 0px;">Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}</p>
                        <p style="margin: 0px; padding: 0px;">Customer:</strong> {order.customer.name if order.customer else 'Walk-in Customer'}</p>
                        <p style="margin: 0px; padding: 0px;">Status:</strong> {order.order_status.upper()}</p>
                        <p style="margin: 0px; padding: 0px;">Type:</strong> {order.order_type.upper()}</p>
                        
                    </div>

                    <table>
                        <thead>
                            <tr>
                                
                                <th class="product">Item</th>
                                <th class="size">Size</th>
                                <th class="qty">Qty</th> 
                                <th class="price">Price</th>
                                <th class="total">Total</th>
                            </tr>
                        </thead>
                        <tbody>
                        <tbody>
                        {items_html}
                     </tbody>
                    </table>
                     """
            discount=order.discount_amount if order.discount_amount else 0
            total_tax=order.tax_amount if order.tax_amount else 0
            total_amount=order.total_amount if order.total_amount else 0
            delivery_fee=order.delivery_fee if order.delivery_fee else 0
            html += f"""
                        
                    
                    <div class="totals">
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Sub Total:&nbsp;&nbsp; {order.subtotal:.2f}</strong></p>

                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Discount:&nbsp;&nbsp; {discount:.2f}</strong></p>
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total Tax:&nbsp;&nbsp; {total_tax:.2f}</strong></p>
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Delivery Fee:&nbsp;&nbsp; {delivery_fee:.2f}</strong></p>
                    <p><strong>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Total:&nbsp;&nbsp; {total_payable:.2f}</strong></p>
                    </div>
               
               """
            
           
            html += f"""
             <hr>
                    <div class="footer">
                        <p>Thank you for your order!</p>
                        <p>Please keep this receipt.</p>
                        <p class="website-text">🍕 Fresh Food, Fast Service, Great Taste! 🍔</p>
                        <br>
                        <div class="policy-item" style="font-size: 7px; text-align: center;">
                            <p>** Goods once sold will not be taken back or exchanged.**</p>
                            <p>** Subject to Mashiwal Jurisdiction only.**</p>
                            <br>
                    <p>Developed by:</p>
                    <p> UR SOFT VEHARI ,03196958176</p>
                            
                        </div>
                    </div>
                </body>
                </html>
                """

            return html
        except Exception as e:
            return ""








