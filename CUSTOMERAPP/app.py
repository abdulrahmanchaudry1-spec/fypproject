import os
from flask import Flask, render_template_string

app = Flask(__name__)

# --- CONFIGURATION ---
COMPANY_NAME = "RMS(OT)"
USER_TITLE = "RMS(OT)"
PRIMARY_COLOR = "#0056b3"
GRADIENT_END = "#0088ff"

# --- DATA ---
menu_items = [
    {"id": 1, "name": "Beef Burger", "price": 1200, "category": "Burgers", "image": "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=500&q=80", "desc": "Juicy beef patty."},
    {"id": 2, "name": "Zinger Supreme", "price": 950, "category": "Burgers", "image": "https://images.unsplash.com/photo-1615557960916-5f4791effe9d?w=500&q=80", "desc": "Crispy chicken fillet."},
    {"id": 3, "name": "Fajita Pizza", "price": 1800, "category": "Pizza", "image": "https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=500&q=80", "desc": "Grilled chicken."},
    {"id": 4, "name": "Mint Margarita", "price": 450, "category": "Drinks", "image": "https://images.unsplash.com/photo-1513558161293-cdaf765ed2fd?w=500&q=80", "desc": "Refreshing mint."},
    {"id": 5, "name": "Club Sandwich", "price": 850, "category": "Sandwich", "image": "https://images.unsplash.com/photo-1528735602780-2552fd46c7af?w=500&q=80", "desc": "Triple layer toasted."},
    {"id": 6, "name": "Pasta Alfredo", "price": 1100, "category": "Pasta", "image": "https://images.unsplash.com/photo-1626844131082-256783844137?w=500&q=80", "desc": "Creamy white sauce."},
    {"id": 7, "name": "Chicken Wings", "price": 600, "category": "Starters", "image": "https://images.unsplash.com/photo-1567620832903-9fc6debc209f?w=500&q=80", "desc": "Spicy buffalo wings."},
    {"id": 8, "name": "Ice Cream", "price": 300, "category": "Dessert", "image": "https://images.unsplash.com/photo-1497034825429-c343d7c6a68f?w=500&q=80", "desc": "Vanilla bean scoop."},
]

# --- TEMPLATE ---
html_template = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ company_name }} App</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css">
    
    <style>
        :root { --primary: {{ primary_color }}; }
        
        body { 
            background-color: #f8f9fa; 
            font-family: 'Segoe UI', sans-serif; 
            padding-bottom: 90px; /* Space for bottom nav */
        }

        /* --- FIXED MODERN HEADER --- */
        .modern-header {
            background: linear-gradient(135deg, {{ primary_color }} 0%, {{ gradient_end }} 100%);
            padding: 20px 25px 60px 25px; 
            border-radius: 0 0 35px 35px;
            color: white;
            position: fixed; /* Fixes header to top */
            top: 0;
            left: 0;
            width: 100%;
            z-index: 1050; /* Ensures it stays above everything */
            box-shadow: 0 5px 20px rgba(0, 86, 179, 0.2);
        }

        .header-content {
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .profile-btn {
            width: 42px; height: 42px;
            background: rgba(255, 255, 255, 0.25);
            backdrop-filter: blur(5px);
            border-radius: 12px;
            display: flex; align-items: center; justify-content: center;
            color: white; border: 1px solid rgba(255,255,255,0.3);
        }

        /* Floating Search Bar */
        .search-container {
            position: absolute;
            bottom: -25px; 
            left: 25px; right: 25px;
            z-index: 1060;
        }

        .search-box {
            background: white;
            border-radius: 15px;
            padding: 12px 20px;
            box-shadow: 0 8px 25px rgba(0,0,0,0.1);
            display: flex; align-items: center;
        }

        .search-box input {
            border: none; outline: none; width: 100%; margin-left: 12px;
            font-size: 0.95rem; color: #444;
        }

        /* --- CONTENT SPACING --- */
        /* Important: Adds space so content isn't hidden behind the fixed header */
        .main-content { 
            margin-top: 170px; 
            padding: 0 15px;
        }

        /* Cards */
        .card { 
            border: none; border-radius: 18px; overflow: hidden; 
            box-shadow: 0 4px 15px rgba(0,0,0,0.03); 
            transition: 0.2s; background: white;
            height: 100%;
        }
        .card:active { transform: scale(0.98); }
        .card-img-top { height: 120px; object-fit: cover; }
        .card-body { padding: 10px 12px; }
        .price { color: var(--primary); font-weight: 800; font-size: 0.9rem; }
        
        .btn-add { 
            background: var(--primary); color: white; 
            width: 32px; height: 32px; border-radius: 10px; 
            display: flex; align-items: center; justify-content: center;
            border: none; box-shadow: 0 4px 10px rgba(0, 86, 179, 0.3);
        }

        /* Bottom Nav */
        .bottom-nav {
            position: fixed; bottom: 0; left: 0; width: 100%; background: white;
            box-shadow: 0 -5px 20px rgba(0,0,0,0.05);
            display: flex; justify-content: space-around; padding: 15px 0;
            z-index: 1050; border-top-left-radius: 20px; border-top-right-radius: 20px;
        }
        .nav-item { text-align: center; color: #b0b0b0; font-size: 1.3rem; }
        .nav-item.active { color: var(--primary); }
    </style>
</head>
<body>

    <div class="modern-header">
        <div class="header-content">
            <div>
                <div style="display:flex; align-items:center; gap:5px; opacity:0.9; margin-bottom:2px;">
                    <i class="fas fa-map-marker-alt" style="font-size:0.8rem;"></i>
                    <small>Vehari, Punjab</small>
                </div>
                <h4 style="font-weight: 800; margin:0; letter-spacing: -0.5px;">{{ user_title }}</h4>
            </div>
            <div class="profile-btn">
                <i class="fas fa-user"></i>
            </div>
        </div>

        <div class="search-container">
            <div class="search-box">
                <i class="fas fa-search" style="color:#bbb;"></i>
                <input type="text" placeholder="What are you craving?">
                <i class="fas fa-sliders-h" style="color:var(--primary);"></i>
            </div>
        </div>
    </div>

    <div class="main-content">
        <div class="d-flex justify-content-between align-items-center mb-3 px-1">
            <h6 style="font-weight: 700; color:#333; margin:0;">Popular Now</h6>
            <small style="color:var(--primary); font-weight:600;">See all</small>
        </div>

        <div class="row g-3">
            {% for item in menu %}
            <div class="col-6 col-md-4">
                <div class="card">
                    <img src="{{ item.image }}" class="card-img-top" alt="{{ item.name }}">
                    <div class="card-body d-flex flex-column">
                        <h6 class="card-title" style="font-weight:700; font-size:0.9rem; margin-bottom: 5px;">{{ item.name }}</h6>
                        <small class="text-muted mb-2" style="font-size:0.7rem;">{{ item.category }}</small>
                        <div class="d-flex justify-content-between align-items-center mt-auto">
                            <span class="price">Rs.{{ item.price }}</span>
                            <button class="btn-add"><i class="fas fa-plus" style="font-size: 0.8rem;"></i></button>
                        </div>
                    </div>
                </div>
            </div>
            {% endfor %}
        </div>
    </div>

    <div class="bottom-nav">
        <div class="nav-item active"><i class="fas fa-home"></i></div>
        <div class="nav-item"><i class="fas fa-heart"></i></div>
        <div class="nav-item position-relative">
            <i class="fas fa-shopping-bag"></i>
            <span class="position-absolute top-0 start-100 translate-middle badge rounded-pill bg-danger" style="font-size:0.5rem; border:2px solid white;">2</span>
        </div>
        <div class="nav-item"><i class="fas fa-cog"></i></div>
    </div>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>
"""

@app.route('/')
def home():
    return render_template_string(
        html_template, 
        menu=menu_items,
        company_name=COMPANY_NAME,
        user_title=USER_TITLE,
        primary_color=PRIMARY_COLOR,
        gradient_end=GRADIENT_END
    )

if __name__ == '__main__':
    port = int(os.environ.get('PORT', '5500'))
    app.run(host='0.0.0.0', port=port, debug=True)