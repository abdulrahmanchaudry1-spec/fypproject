from flask import Blueprint, render_template, request, session, redirect, url_for, flash, send_file
from .models import db, Category, MenuItem, User, Order, OrderItem, Favorite, ItemSize
from flask_login import login_user, logout_user, login_required, current_user
import os

main_bp = Blueprint('main', __name__)

# --- CONFIGURATION (Kept from original) ---
COMPANY_NAME = "RMS(OT)"
USER_TITLE = "RMS(OT)"
PRIMARY_COLOR = "#0056b3"
GRADIENT_END = "#0088ff"

@main_bp.context_processor
def inject_conf():
    return dict(
        company_name=COMPANY_NAME,
        user_title=USER_TITLE,
        primary_color=PRIMARY_COLOR,
        gradient_end=GRADIENT_END,
        cart_count=get_cart_count()
    )


def _shared_pic_path(name: str) -> str:
    # CUSTOMERAPP/app/routes.py -> CUSTOMERAPP/app -> CUSTOMERAPP -> D:/abdul rehman
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    return os.path.join(root, 'POSRESTURANT', 'src', 'views', 'pics', name)


def _brand_master_path() -> str:
    """Single source of truth for ALL branding assets (logo/logo.jpg or logo.jpeg)."""
    d = os.path.dirname(os.path.abspath(__file__))
    for _ in range(8):
        logo_dir = os.path.join(d, 'logo')
        if os.path.isdir(logo_dir):
            for name in ('logo.jpg', 'logo.jpeg', 'logo.JPG', 'logo.JPEG'):
                p = os.path.join(logo_dir, name)
                if os.path.isfile(p):
                    return p
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    return os.path.join(root, 'logo', 'logo.jpeg')


def _brand_image_mimetype(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    return 'image/jpeg' if ext in ('.jpg', '.jpeg') else 'image/png'


@main_bp.route('/favicon.ico')
def favicon():
    p = _brand_master_path()
    try:
        from PIL import Image
        import io

        im = Image.open(p).convert('RGBA')
        buf = io.BytesIO()
        im.save(buf, format='ICO', sizes=[(16, 16), (32, 32), (48, 48)])
        buf.seek(0)
        return send_file(buf, mimetype='image/x-icon', max_age=86400)
    except Exception:
        return send_file(p, mimetype=_brand_image_mimetype(p), max_age=86400)


@main_bp.route('/icons/logo.png')
def logo_png():
    p = _brand_master_path()
    return send_file(p, mimetype=_brand_image_mimetype(p), max_age=86400)


@main_bp.route('/icons/icon-192.png')
def icon_192():
    p = _brand_master_path()
    try:
        from PIL import Image
        import io
        im = Image.open(p).convert('RGBA').resize((192, 192), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format='PNG', optimize=True)
        buf.seek(0)
        return send_file(buf, mimetype='image/png', max_age=86400)
    except Exception:
        return send_file(p, mimetype=_brand_image_mimetype(p), max_age=86400)


@main_bp.route('/icons/icon-512.png')
def icon_512():
    p = _brand_master_path()
    try:
        from PIL import Image
        import io
        im = Image.open(p).convert('RGBA').resize((512, 512), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format='PNG', optimize=True)
        buf.seek(0)
        return send_file(buf, mimetype='image/png', max_age=86400)
    except Exception:
        return send_file(p, mimetype=_brand_image_mimetype(p), max_age=86400)

def get_cart_count():
    cart = session.get('cart', {})
    count = 0
    for item in cart.values():
        if isinstance(item, dict):
            count += item.get('quantity', 0)
        else:
            # Fallback for old cart structure
            count += item
    return count

@main_bp.route('/checkout', methods=['POST'])
@login_required
def checkout():
    cart = session.get('cart', {})
    if not cart:
        flash("Your cart is empty")
        return redirect(url_for('main.cart'))
    
    total_amount = 0
    order_items = []
    address = request.form.get('address', 'No Address Provided')
    message_lines = [f"New Order from {current_user.username}", f"Phone: {current_user.phone}", f"Address: {address}", "", "Items:"]
    
    try:
        # Create Order
        address = request.form.get('address')
        
        # Save address to user profile if changed/new
        if address and address != current_user.address:
            current_user.address = address
            db.session.add(current_user)
            
        new_order = Order(user_id=current_user.id, total_amount=0, status='Pending', address=address)
        db.session.add(new_order)
        db.session.flush() # Get ID
        
        for item_key, details in cart.items():
            if isinstance(details, dict):
                item_id = details['item_id']
                quantity = details['quantity']
            else:
                item_id = int(item_key)
                quantity = details
                details = {} # fallback for logic below

            item = MenuItem.query.get(int(item_id))
            if item:
                if 'size_id' in details:
                    size = ItemSize.query.get(details['size_id'])
                    if size:
                        line_total = size.price * details['quantity']
                        total_amount += line_total
                        
                        # Add to DB
                        order_item = OrderItem(
                            order_id=new_order.id, 
                            menu_item_id=item.id, 
                            quantity=details['quantity'], 
                            price=size.price
                        )
                        db.session.add(order_item)
                        
                        # Message
                        message_lines.append(f"{details['quantity']}x {item.name} ({size.name}) - Rs.{line_total}")
                else:
                    line_total = item.price * quantity
                    total_amount += line_total
                    
                    # Add to DB
                    order_item = OrderItem(order_id=new_order.id, menu_item_id=item.id, quantity=quantity, price=item.price)
                    db.session.add(order_item)
                    
                    # Message
                    message_lines.append(f"{quantity}x {item.name} - Rs.{line_total}")
        
        new_order.total_amount = total_amount
        db.session.commit()
        
        # Finalize Message
        message_lines.append("")
        message_lines.append(f"Total: Rs.{total_amount}")
        
        # Build WhatsApp message FIRST before clearing cart
        from urllib.parse import quote
        full_message = "\n".join(message_lines)
        encoded_message = quote(full_message)
        whatsapp_url = f"https://wa.me/923127572557?text={encoded_message}"
        
        # Clear Cart AFTER building message
        session.pop('cart', None)
        session.modified = True
        
        # Direct redirect to WhatsApp
        return redirect(whatsapp_url)
        
    except Exception as e:
        db.session.rollback()
        flash(f"Error processing order: {e}")
        return redirect(url_for('main.view_cart'))

@main_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('main.index'))
        flash('Invalid username or password')
    return render_template('login.html')

@main_bp.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        phone = request.form.get('phone')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user:
            flash('Username already exists')
            return redirect(url_for('main.signup'))
        
        new_user = User(username=username, email=email, phone=phone)
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()
        
        login_user(new_user)
        return redirect(url_for('main.index'))
    return render_template('signup.html')

@main_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('main.index'))

@main_bp.route('/')
def index():
    # Fetch random or all items, or categorized
    from sqlalchemy.orm import joinedload
    menu_items = MenuItem.query.options(joinedload(MenuItem.sizes)).all()
    categories = Category.query.all()
    
    # Get user's favorites if logged in
    favorite_ids = []
    if current_user.is_authenticated:
        favorites = Favorite.query.filter_by(user_id=current_user.id).all()
        favorite_ids = [f.menu_item_id for f in favorites]
    
    return render_template('index.html', menu=menu_items, categories=categories, favorite_ids=favorite_ids)

@main_bp.route('/cart')
def view_cart():
    cart = session.get('cart', {})
    cart_items = []
    total = 0
    
    if cart:
        for key, details in cart.items():
            item = MenuItem.query.get(details['item_id'])
            if item:
                qty = details['quantity']
                price = item.price
                size_name = None
                
                if 'size_id' in details and details['size_id']:
                    size = ItemSize.query.get(details['size_id'])
                    if size:
                        price = size.price
                        size_name = size.name
                
                subtotal = price * qty
                total += subtotal
                cart_items.append({
                    'key': key,
                    'item': item,
                    'quantity': qty,
                    'price': price,
                    'subtotal': subtotal,
                    'size_name': size_name
                })
            
            
    return render_template('cart.html', cart_items=cart_items, total=total)

@main_bp.route('/add-to-cart/<int:item_id>', methods=['POST'])
def add_to_cart(item_id):
    cart = session.get('cart', {})
    size_id = request.form.get('size_id', type=int)
    
    # Cart Key: item_id if no size, else item_id_size_id
    cart_key = str(item_id)
    if size_id:
        cart_key = f"{item_id}_{size_id}"
    
    if cart_key in cart:
        cart[cart_key]['quantity'] += 1
    else:
        cart[cart_key] = {
            'item_id': item_id,
            'quantity': 1,
            'size_id': size_id
        }
        
    session['cart'] = cart
    return redirect(request.referrer or url_for('main.index'))

@main_bp.route('/update-cart/<string:cart_key>/<action>')
def update_cart(cart_key, action):
    cart = session.get('cart', {})
    
    if cart_key in cart:
        if action == 'add':
            cart[cart_key]['quantity'] += 1
        elif action == 'remove':
            cart[cart_key]['quantity'] -= 1
            if cart[cart_key]['quantity'] <= 0:
                del cart[cart_key]
        elif action == 'delete':
            del cart[cart_key]
            
    session['cart'] = cart
    return redirect(url_for('main.view_cart'))

@main_bp.route('/favorites')
@login_required
def favorites():
    from sqlalchemy.orm import joinedload
    favorites_list = Favorite.query.filter_by(user_id=current_user.id).all()
    # Extract menu items with sizes eagerly loaded
    items = [f.menu_item for f in favorites_list]
    # Manually load sizes for each item
    for item in items:
        _ = item.sizes  # Trigger lazy load
    return render_template('favorites.html', menu_items=items)

@main_bp.route('/toggle-favorite/<int:item_id>')
@login_required
def toggle_favorite(item_id):
    fav = Favorite.query.filter_by(user_id=current_user.id, menu_item_id=item_id).first()
    if fav:
        db.session.delete(fav)
        flash('Removed from favorites')
    else:
        new_fav = Favorite(user_id=current_user.id, menu_item_id=item_id)
        db.session.add(new_fav)
        flash('Added to favorites')
    db.session.commit()
    return redirect(request.referrer or url_for('main.index'))

@main_bp.route('/settings')
@login_required
def settings():
    return render_template('settings.html', orders=current_user.orders)
