# Quick Integration Test - Waiter App ↔ POS

## ✅ Verification Steps

### Step 1: Start Both Applications

**Terminal 1 - Start Waiter App:**
```bash
cd e:\last lasdy\ur resturant\RESTURANT\WAITERAPP
python run.py
```
Access at: `http://localhost:5000`

**Terminal 2 - Start POS App:**
```bash
cd e:\last lasdy\ur resturant\RESTURANT\POSRESTURANT
python src/main.py
```

### Step 2: Create Test Order in Waiter App

1. **Login to Waiter App:**
   - Username: `sale` (the user you just created)
   - Password: (whatever you set)

2. **Create New Order:**
   - Click "New Order"
   - Select Table T1
   - Add some menu items
   - Submit order
   - **Note the order number** (e.g., ORD-20260209-0001)

### Step 3: Verify in POS App

1. **Open POS Restaurant App**
2. **Go to "Fast Food Orders" tab**
3. **Look for your order:**
   - Should see order number: ORD-20260209-0001
   - Should see waiter name: "sale" or full name
   - Should see status: "Pending"
   - Should see table: "T1"

### Step 4: Update Status in Waiter App

1. **In Waiter App:**
   - Go to "Orders" tab
   - Click on your order
   - Click "Start Preparing"
   - Status changes to "Preparing"

2. **In POS App:**
   - Refresh or switch tabs
   - Order status should now show "Preparing"

### Step 5: Process Payment in POS

1. **In POS App:**
   - Find your order
   - Process payment (mark as paid)
   - Select payment method (Cash/Card)

2. **In Waiter App:**
   - Go to order details
   - Refresh page
   - Payment status should show "PAID"
   - Should show payment method

## Expected Results

| Action | Waiter App | POS App |
|--------|-----------|---------|
| Create Order | ✅ Order created | ✅ Order appears in list |
| Update Status | ✅ Status updated | ✅ Status synced |
| Process Payment | ❌ Cannot process | ✅ Payment processed |
| View Payment | ✅ Can view status | ✅ Can view & edit |

## Database Verification

If you want to verify directly in MySQL:

```sql
-- Check recent orders
SELECT 
    order_number,
    waiter_name,
    order_status,
    payment_status,
    total_amount,
    created_at
FROM fast_food_orders
ORDER BY created_at DESC
LIMIT 5;

-- Check order items
SELECT 
    o.order_number,
    i.item_name,
    oi.size,
    oi.quantity,
    oi.total_price
FROM fast_food_orders o
JOIN fast_food_order_items oi ON o.id = oi.order_id
JOIN fast_food_menu_items i ON oi.fast_food_menu_item_id = i.id
WHERE o.order_number = 'ORD-20260209-0001';
```

## Troubleshooting

### Orders not showing in POS?
```bash
# Check database connection in both apps
# Verify same database name in:
# - WAITERAPP/app/__init__.py
# - POSRESTURANT/src/models/__init__.py
```

### Status not syncing?
- Click refresh in POS
- Switch tabs and come back
- Check MySQL server is running

### Payment not syncing to Waiter App?
- Refresh the order detail page
- Check database connection
- Verify payment was saved in POS

## Success Criteria

✅ Order created in Waiter App appears in POS
✅ Waiter name is visible in POS
✅ Status updates sync between apps
✅ Payment processed in POS shows in Waiter App
✅ Cannot process payment in Waiter App
✅ Both apps show same order data

## Notes

- Both apps use the **same MySQL database**
- Orders sync **automatically** (no manual sync needed)
- Refresh views to see latest changes
- Waiter App is **read-only for payments**
- POS App has **full control** over orders and payments
