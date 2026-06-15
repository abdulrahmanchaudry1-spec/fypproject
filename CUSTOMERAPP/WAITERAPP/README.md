# Waiter App - POS Restaurant System

## Overview
The Waiter App is a tablet-optimized web application for restaurant waiters to take and manage orders. It connects to the same MySQL database as the POS Restaurant system.

## Key Features

### ✅ What Waiters CAN Do:
- **Login with POS credentials** (salesperson role only)
- **Take new orders** for dine-in, takeaway, or delivery
- **View all orders** and their status
- **Update order status** (pending → preparing → ready → served)
- **Add/remove items** from pending orders
- **View payment status** (read-only)
- **Print orders** for kitchen or customer

### ❌ What Waiters CANNOT Do:
- **Process payments** (only in POS app)
- **Mark orders as paid**
- **Change payment methods**
- **View or modify pricing/discounts**

## Authentication

### Login Requirements:
1. Must have a user account in the POS system
2. User role must be **"salesperson"**
3. Username and password are verified against POS database

### Creating Waiter Accounts:
Waiter accounts must be created in the **POS Restaurant App**:
1. Open POS Restaurant application
2. Go to User Management
3. Create new user with:
   - Username
   - Password
   - First Name / Last Name
   - **Role: Salesperson**
4. Waiter can now login to Waiter App with these credentials

## Installation & Setup

### Prerequisites:
- Python 3.8+
- MySQL database (shared with POS Restaurant)
- Network access to MySQL server

### Installation Steps:

1. **Install Dependencies:**
```bash
cd WAITERAPP
pip install -r requirements.txt
```

2. **Configure Database:**
Edit `app/__init__.py` and update MySQL connection settings:
```python
MYSQL_HOST = 'localhost'  # or your MySQL server IP
MYSQL_USER = 'your_user'
MYSQL_PASSWORD = 'your_password'
MYSQL_DATABASE = 'your_database'
```

3. **Run Database Migrations:**
```bash
python migrate_tables.py
```

4. **Start the Application:**
```bash
python run.py
```

5. **Access the App:**
- Open browser and navigate to: `http://localhost:5000`
- Or from tablet: `http://[server-ip]:5000`

## Usage Guide

### 1. Login
- Enter your POS username and password
- Only salesperson accounts can login
- You'll be redirected to the dashboard

### 2. Taking Orders
1. Click "New Order" or select a table
2. Choose order type (Dine In / Takeaway / Delivery)
3. Select items from menu
4. Choose size (if applicable)
5. Add special instructions (optional)
6. Review and submit order

### 3. Managing Orders
- View all active orders in "Orders" tab
- Click on an order to view details
- Update status as order progresses:
  - **Pending** → Order just placed
  - **Preparing** → Kitchen is preparing
  - **Ready** → Food is ready
  - **Served** → Delivered to customer

### 4. Table Management
- View all tables and their status
- Available / Occupied / Cleaning
- Assign orders to tables
- Free tables when customers leave

## Payment Processing

**Important:** Payments are NOT processed in the Waiter App!

- Waiters can only VIEW payment status
- All payments must be processed in the **POS Restaurant App**
- Payment status will automatically sync to Waiter App
- Waiters will see: "Payments are processed in POS system"

## API Endpoints

### Authentication:
- `POST /api/auth/login` - Login with POS credentials
- `POST /api/auth/logout` - Logout
- `GET /api/auth/check` - Check authentication status
- `GET /api/auth/salespersons` - List all salespersons

### Orders:
- `GET /api/orders` - Get all orders
- `GET /api/orders/<id>` - Get order details
- `POST /api/orders` - Create new order
- `PUT /api/orders/<id>` - Update order status (NO PAYMENT UPDATES)
- `POST /api/orders/<id>/items` - Add item to order
- `DELETE /api/orders/<id>/items/<item_id>` - Remove item

### Menu:
- `GET /api/menu/categories` - Get categories
- `GET /api/menu/items` - Get menu items
- `GET /api/menu/deals` - Get deals

### Tables:
- `GET /api/tables` - Get all tables
- `GET /api/tables/<id>` - Get table details
- `PUT /api/tables/<id>/status` - Update table status

## Troubleshooting

### Cannot Login:
- Verify user exists in POS system
- Check user role is "salesperson"
- Verify password is correct
- Check database connection

### Orders Not Showing:
- Check database connection
- Verify orders exist in POS database
- Refresh the page

### Payment Status Not Updating:
- Payments must be processed in POS app
- Check database sync
- Refresh order details

## Security Notes

- Passwords are hashed using bcrypt
- Session-based authentication
- Only salesperson role can access
- No payment processing capabilities
- All sensitive operations require POS app

## Support

For issues or questions:
1. Check POS Restaurant system documentation
2. Verify database connection
3. Check user permissions
4. Review application logs

## Version Information

- **Version:** 2.0
- **Last Updated:** 2026-02-09
- **Authentication:** POS Integration
- **Payment Processing:** POS Only
