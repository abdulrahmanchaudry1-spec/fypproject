# Quick Start Guide - Waiter App

## 🚀 Quick Setup (5 Minutes)

### Step 1: Install Dependencies
```bash
cd WAITERAPP
pip install -r requirements.txt
```

### Step 2: Configure Database
Open `app/__init__.py` and update these lines (around line 15-20):
```python
# MySQL Configuration - CHANGE THESE!
MYSQL_HOST = 'localhost'        # Your MySQL server IP
MYSQL_USER = 'root'             # Your MySQL username  
MYSQL_PASSWORD = 'your_password' # Your MySQL password
MYSQL_DATABASE = 'pos_database'  # Your POS database name
```

### Step 3: Run Migrations
```bash
python migrate_tables.py
```

### Step 4: Start the App
```bash
python run.py
```

The app will start on: **http://localhost:5000**

## 👤 Creating Your First Waiter Account

**Important:** Waiter accounts must be created in the POS Restaurant app!

1. Open **POS Restaurant** application
2. Go to **User Management** (or Users section)
3. Click **Add New User**
4. Fill in:
   - **Username:** `waiter1` (example)
   - **Password:** Choose a secure password
   - **First Name:** `John`
   - **Last Name:** `Doe`
   - **Role:** Select **"Salesperson"** ⚠️ IMPORTANT!
5. Save the user

## 🔐 First Login

1. Open waiter app: `http://localhost:5000`
2. Enter:
   - **Username:** `waiter1` (or whatever you created)
   - **Password:** (the password you set)
3. Click **"Start Shift"**

✅ You should now be logged in!

## 📱 Accessing from Tablet

1. Find your server's IP address:
   ```bash
   # Windows
   ipconfig
   
   # Linux/Mac
   ifconfig
   ```

2. On your tablet browser, navigate to:
   ```
   http://[YOUR-SERVER-IP]:5000
   ```
   Example: `http://192.168.1.100:5000`

3. Login with waiter credentials

## 📲 Installing as an App (PWA Install)

**Important:** Real “Install App” on Android Chrome/Edge requires **HTTPS** (or `localhost`).
If you open the app on `http://192.168.x.x:PORT`, the browser will only offer a **shortcut**.

### Option A (Recommended): HTTPS on Local Network (for Install)
1. Run with HTTPS:

**PowerShell (recommended on Windows):**

```powershell
$env:WAITERAPP_USE_HTTPS="1"
python run.py
```

**CMD:**

```bat
set WAITERAPP_USE_HTTPS=1
python run.py
```

2. Open on your phone using the printed **https://[YOUR-IP]:5050** URL.
3. Tap **Install** (top bar) when it appears.

### If Install still does NOT appear (most common reason)
If you used **adhoc dev cert**, Android Chrome may still block install because the certificate is **not trusted**.
You need a trusted cert on the phone (local CA).

**Recommended (Windows): use `mkcert`**
- Install mkcert (one-time) and generate a cert for your LAN IP / hostname.
- Then run with:
  - `SSL_CERT_FILE` and `SSL_KEY_FILE`

If you tell me your device (**Android Chrome** or **iPhone Safari**) and how you open the app (IP/hostname),
I’ll give you the exact mkcert commands for your case.

### Option B (Best Trust): Use your own cert files
Set these environment variables (paths to your cert/key files):

**PowerShell:**

```powershell
$env:WAITERAPP_USE_HTTPS="1"
$env:SSL_CERT_FILE="path\to\cert.pem"
$env:SSL_KEY_FILE="path\to\key.pem"
python run.py
```

**CMD:**

```bat
set WAITERAPP_USE_HTTPS=1
set SSL_CERT_FILE=path\to\cert.pem
set SSL_KEY_FILE=path\to\key.pem
python run.py
```

## ⚠️ Common Issues

### "Invalid username or password"
- Check username is correct
- Check password is correct
- Verify user exists in POS database

### "Access denied. Only waiters (salespersons) can login"
- User role must be **"salesperson"**
- Go to POS app and change user role

### "Connection error"
- Check MySQL is running
- Verify database credentials in `app/__init__.py`
- Check firewall allows port 3306 (MySQL)

### Cannot access from tablet
- Check server and tablet are on same network
- Check firewall allows port 5000
- Try: `http://[server-ip]:5000` not `localhost`

## 🎯 Quick Test

After login, try:
1. Click **"New Order"**
2. Select a table
3. Add some menu items
4. Submit order
5. Go to **"Orders"** tab
6. View your order
7. Update status to "Preparing"

## 📊 What You Can Do

✅ Take orders
✅ View order status  
✅ Update order status
✅ Add/remove items
✅ View payment status (read-only)
✅ Print orders

❌ Cannot process payments (only in POS app)

## 🔄 Payment Flow

1. **Waiter:** Takes order in Waiter App
2. **Kitchen:** Prepares food
3. **Waiter:** Updates status to "Ready" → "Served"
4. **Cashier:** Processes payment in **POS Restaurant App**
5. **Waiter:** Can see payment status updated to "PAID"

## 📞 Need Help?

1. Check `README.md` for detailed documentation
2. Check `WAITER_APP_AUTHENTICATION_CHANGES.md` for technical details
3. Verify POS Restaurant app is working correctly
4. Check database connection

## 🎉 You're Ready!

Your waiter app is now configured and ready to use. Waiters can login with their POS credentials and start taking orders!
