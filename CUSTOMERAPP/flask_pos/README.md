# RMS(OT) - Flask Web App

Web version of the restaurant POS system with the same views, panels, and styling as the PyQt desktop application.

## Features

- **Same panel order and layout**: Sidebar navigation matches the original (Main, Records, Fast Food, Finance, Management, System)
- **Dashboard**: KPIs, sales chart, top products, top customers, recent sales/purchases
- **Login**: RMS(OT) branding
- **CashBook**: Register open/close
- **Fast Food Orders, Menu, Ingredients, Accounts, Sales History**, etc.

## Setup

1. **Install dependencies**:
   ```
   pip install -r requirements.txt
   ```

2. **Database**: Uses the same MySQL database as the PyQt POS (`pos_ss`). Set `DATABASE_URL` if needed:
   ```
   set DATABASE_URL=mysql+pymysql://user:pass@localhost:3306/pos_ss
   ```

3. **Run the app**:
   ```
   python run.py
   ```

4. Open http://127.0.0.1:5000 in your browser.

### Default administrator (fresh database)

On first database initialization, a user is created if no row with username `admin` exists:

- **Username:** `admin`
- **Password:** `admin123`
- **Role:** admin

Change the password after first login. Existing databases that already have other users will still get an `admin` account if that username is not taken.

## Project Structure

```
flask_pos/
├── app/
│   ├── __init__.py      # App factory, Flask-Login
│   ├── models.py        # User adapter (uses POSRESTURANT models)
│   ├── routes/
│   │   ├── auth.py      # Login/logout
│   │   └── main.py     # Dashboard, orders, cashbook, etc.
│   ├── templates/
│   └── static/
│       ├── css/style.css
│       └── js/main.js
├── config.py
├── requirements.txt
└── run.py
```

## Notes

- The Flask app shares the same database and models with `POSRESTURANT`. User accounts are the same store.
- Register must be open (via CashBook) to access Fast Food Orders, Menu, Ingredients, and Accounts where enforced.
- Some panels show placeholder content; full functionality can be added incrementally.
