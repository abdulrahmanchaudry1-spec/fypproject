# FYP Project - Restaurant POS System

Integrated restaurant management system with customer ordering, POS backend, and waiter tablet app.

## Project Structure

| Folder | Description |
|--------|-------------|
| `CUSTOMERAPP/` | Customer-facing web app for online ordering |
| `flask_pos/` | Flask-based POS backend and admin dashboard |
| `WAITERAPP/` | Tablet-optimized waiter app for order management |
| `POSRESTURANT/` | Desktop POS restaurant application |
| `logo/` | Brand assets |

## Getting Started

Each app has its own `requirements.txt` and run instructions. See the README inside each folder for setup details.

### Quick Run

```bash
# Customer App
cd CUSTOMERAPP
pip install -r requirements.txt
python run.py

# Flask POS
cd flask_pos
pip install -r requirements.txt
python run.py

# Waiter App
cd WAITERAPP
pip install -r requirements.txt
python run.py
```

## Tech Stack

- **Backend:** Python, Flask
- **Database:** MySQL
- **Frontend:** HTML, CSS, JavaScript
