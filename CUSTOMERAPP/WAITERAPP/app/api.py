"""
Waiter App API - REST API for real-time operations
All data flows directly to/from the shared MySQL POS database
"""
from flask import Blueprint, request, jsonify, session
from .models import (
    db, RestaurantTable, FastFoodCategory, FastFoodMenuItem,
    FastFoodSize, FastFoodDeal, FastFoodOrder, FastFoodOrderItem, CompanyDetails,
    User, UserRoleEnum, Customer
)
from datetime import datetime
from sqlalchemy import desc, or_
from sqlalchemy.exc import IntegrityError
from functools import wraps

api_bp = Blueprint('api', __name__)

def _normalize_phone(raw: str) -> str:
    """Normalize phone while keeping leading + if present."""
    s = (raw or "").strip()
    if not s:
        return ""
    keep_plus = s.startswith("+")
    digits = "".join(ch for ch in s if ch.isdigit())
    if keep_plus:
        return "+" + digits
    return digits

def _get_or_create_customer(customer_name: str, customer_phone: str, customer_address: str | None = None) -> Customer:
    """
    Create/attach a customer for billing.
    Strategy:
    - Prefer existing by phone
    - Else create new (ensuring `name` uniqueness if DB enforces it)
    """
    name = (customer_name or "").strip()
    phone = _normalize_phone(customer_phone)
    if not name or not phone:
        raise ValueError("Customer name and phone are required")

    # 1) Try by phone first (best identifier for billing)
    existing = Customer.query.filter(Customer.phone == phone).first()
    if existing:
        # Update address if provided
        addr = (customer_address or "").strip()
        if addr:
            existing.address = addr
            db.session.add(existing)
        return existing

    # 2) Try by exact name; if found and phone missing, update it
    by_name = Customer.query.filter(Customer.name == name).first()
    if by_name and not (by_name.phone or "").strip():
        by_name.phone = phone
        addr = (customer_address or "").strip()
        if addr:
            by_name.address = addr
        db.session.add(by_name)
        return by_name

    # 3) Create new customer; if name collides, append phone to keep unique
    candidate_name = name
    if by_name:
        candidate_name = f"{name} ({phone})"

    cust = Customer(
        name=candidate_name,
        phone=phone,
        category="customer",
        credit_limit=0.0,
        current_credit=0.0,
        opening_balance=0.0,
        address=(customer_address or "").strip() or None,
    )
    db.session.add(cust)
    try:
        db.session.flush()
        return cust
    except IntegrityError:
        db.session.rollback()
        # Last resort: add a timestamp suffix
        suffix = datetime.now().strftime("%H%M%S")
        cust = Customer(
            name=f"{candidate_name}-{suffix}",
            phone=phone,
            category="customer",
            credit_limit=0.0,
            current_credit=0.0,
            opening_balance=0.0,
            address=(customer_address or "").strip() or None,
        )
        db.session.add(cust)
        db.session.flush()
        return cust

def _generate_pos_like_order_number():
    """
    Match POS fast-food order number style:
    POS uses: FFYYYYMMDDHHMMSS (local time, no dashes)
    We also handle collisions (same second) by appending 2 digits.
    """
    now = datetime.now()
    base = f"FF{now.strftime('%Y%m%d%H%M%S')}"
    # Usually unique; if not, append 2-digit suffix
    if not FastFoodOrder.query.filter_by(order_number=base).first():
        return base
    for i in range(1, 100):
        candidate = f"{base}{i:02d}"
        if not FastFoodOrder.query.filter_by(order_number=candidate).first():
            return candidate
    # Fallback (extremely unlikely)
    return f"{base}{now.strftime('%f')[:3]}"

def _auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user_id = session.get("user_id")
        role = session.get("role")
        if not user_id or role != UserRoleEnum.salesperson.value:
            return jsonify({"error": "Unauthorized"}), 401
        return fn(*args, **kwargs)
    return wrapper


def _apply_waiter_order_scope(query):
    """Limit orders to the logged-in waiter (same rules as GET /orders)."""
    waiter_user_id = session.get("user_id")
    waiter_name = session.get("waiter_name")
    if hasattr(FastFoodOrder, "waiter_user_id") and waiter_user_id:
        return query.filter(FastFoodOrder.waiter_user_id == int(waiter_user_id))
    if waiter_name:
        return query.filter(FastFoodOrder.waiter_name == waiter_name)
    return query


# ─── AUTH ─────────────────────────────────────────────────────
@api_bp.route('/auth/login', methods=['POST'])
def auth_login():
    data = request.json or {}
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()

    if not username or not password:
        return jsonify({"success": False, "error": "Username and password are required"}), 400

    user = User.query.filter_by(username=username).first()
    if not user or not user.check_password(password):
        return jsonify({"success": False, "error": "Invalid username or password"}), 401

    if (user.role or "").strip().lower() != UserRoleEnum.salesperson.value:
        return jsonify({"success": False, "error": "Access denied. Only salespersons (waiters) can login."}), 403

    session.clear()
    session["user_id"] = user.id
    session["username"] = user.username
    session["waiter_name"] = user.full_name
    session["role"] = user.role
    return jsonify({"success": True, "user": {"id": user.id, "username": user.username, "name": user.full_name, "role": user.role}})


@api_bp.route('/auth/logout', methods=['POST'])
def auth_logout():
    session.clear()
    return jsonify({"success": True})


@api_bp.route('/auth/check', methods=['GET'])
def auth_check():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"authenticated": False}), 200
    return jsonify({
        "authenticated": True,
        "user": {
            "id": session.get("user_id"),
            "username": session.get("username"),
            "name": session.get("waiter_name"),
            "role": session.get("role"),
        }
    }), 200


@api_bp.route('/auth/salespersons', methods=['GET'])
@_auth_required
def auth_salespersons():
    """Used by POS fast-food module to search/select waiters (salespersons)."""
    search = (request.args.get("search") or "").strip()
    q = User.query.filter(User.role == UserRoleEnum.salesperson.value)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(User.username.ilike(like), User.first_name.ilike(like), User.last_name.ilike(like)))
    users = q.order_by(User.first_name.asc(), User.username.asc()).limit(50).all()
    return jsonify({
        "users": [
            {"id": u.id, "username": u.username, "name": u.full_name, "role": u.role}
            for u in users
        ]
    })


# ─── TABLE MANAGEMENT ─────────────────────────────────────────
@api_bp.route('/tables', methods=['GET'])
@_auth_required
def get_tables():
    """Get all restaurant tables with status"""
    section = request.args.get('section')
    
    query = RestaurantTable.query.filter_by(is_active=True)
    if section and section != 'all':
        query = query.filter_by(section=section)
    
    tables = query.order_by(RestaurantTable.table_number).all()
    
    # Get sections for filter
    sections = db.session.query(RestaurantTable.section).filter(
        RestaurantTable.is_active == True,
        RestaurantTable.section != None
    ).distinct().all()
    sections = sorted(set([s[0] for s in sections if s[0]]))
    
    return jsonify({
        'tables': [t.to_dict() for t in tables],
        'sections': sections
    })


@api_bp.route('/tables/<int:table_id>', methods=['GET'])
@_auth_required
def get_table(table_id):
    """Get single table details"""
    table = RestaurantTable.query.get_or_404(table_id)
    
    # Get current order if occupied
    current_order = None
    if table.current_order_id:
        order = FastFoodOrder.query.get(table.current_order_id)
        if order:
            current_order = order.to_dict()
    
    return jsonify({
        'table': table.to_dict(),
        'current_order': current_order
    })


@api_bp.route('/tables/<int:table_id>/status', methods=['PUT'])
@_auth_required
def update_table_status(table_id):
    """Update table status"""
    table = RestaurantTable.query.get_or_404(table_id)
    data = request.json
    
    new_status = data.get('status', table.status)
    table.status = new_status
    
    if new_status == 'available':
        table.current_order_id = None
        table.occupied_since = None
    elif new_status == 'occupied' and not table.occupied_since:
        table.occupied_since = datetime.utcnow()
    
    db.session.commit()
    return jsonify({'success': True, 'table': table.to_dict()})


def _get_next_table_number():
    existing_numbers = [row[0] for row in db.session.query(RestaurantTable.table_number).all()]
    used_numbers = set()
    for table_number in existing_numbers:
        if isinstance(table_number, str) and table_number.upper().startswith('T'):
            suffix = table_number[1:]
            if suffix.isdigit():
                used_numbers.add(int(suffix))
    next_index = 1
    while next_index in used_numbers:
        next_index += 1
    return f"T{next_index}"


@api_bp.route('/tables', methods=['POST'])
@_auth_required
def add_table():
    """Add a new table"""
    data = request.json or {}
    table_number = (data.get('table_number') or '').strip() or _get_next_table_number()
    table_name = data.get('table_name', table_number)
    
    table = RestaurantTable(
        table_number=table_number,
        table_name=table_name,
        capacity=data.get('capacity', 4),
        section=data.get('section', 'Main Hall'),
        status='available',
        is_active=True
    )
    db.session.add(table)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({'success': False, 'error': 'Table number already exists'}), 409
    return jsonify({'success': True, 'table': table.to_dict()}), 201


@api_bp.route('/tables/<int:table_id>', methods=['DELETE'])
@_auth_required
def delete_table(table_id):
    """Deactivate a table"""
    table = RestaurantTable.query.get_or_404(table_id)
    table.is_active = False
    db.session.commit()
    return jsonify({'success': True})


# ─── MENU ─────────────────────────────────────────────────────
@api_bp.route('/menu/categories', methods=['GET'])
@_auth_required
def get_categories():
    """Get all active menu categories"""
    categories = FastFoodCategory.query.filter_by(is_active=True).order_by(
        FastFoodCategory.display_order
    ).all()
    return jsonify({'categories': [c.to_dict() for c in categories]})


@api_bp.route('/menu/items', methods=['GET'])
@_auth_required
def get_menu_items():
    """Get menu items, optionally filtered by category"""
    category_id = request.args.get('category_id', type=int)
    search = request.args.get('search', '')
    
    query = FastFoodMenuItem.query.filter_by(is_available=True)
    
    if category_id:
        query = query.filter_by(category_id=category_id)
    
    if search:
        like = f"%{search}%"
        query = query.filter(or_(
            FastFoodMenuItem.name.ilike(like),
            FastFoodMenuItem.code.ilike(like),
            FastFoodMenuItem.description.ilike(like)
        ))
    
    items = query.order_by(FastFoodMenuItem.name).all()
    return jsonify({'items': [item.to_dict() for item in items]})


@api_bp.route('/menu/deals', methods=['GET'])
@_auth_required
def get_deals():
    """Get active deals"""
    deals = FastFoodDeal.query.filter_by(is_active=True).all()
    return jsonify({'deals': [d.to_dict() for d in deals]})


# ─── ORDER MANAGEMENT ─────────────────────────────────────────
@api_bp.route('/orders', methods=['GET'])
@_auth_required
def get_orders():
    """Get orders with optional filters"""
    status = request.args.get('status')  # pending, preparing, ready, delivered
    table_id = request.args.get('table_id', type=int)
    today_only = request.args.get('today', 'true') == 'true'
    
    query = _apply_waiter_order_scope(FastFoodOrder.query)

    if status:
        query = query.filter_by(order_status=status)
    else:
        # By default exclude cancelled and old delivered
        query = query.filter(FastFoodOrder.order_status.in_(['pending', 'preparing', 'ready', 'served']))
    
    if table_id:
        query = query.filter_by(table_id=table_id)
    
    if today_only:
        today = datetime.now().date()
        query = query.filter(db.func.date(FastFoodOrder.created_at) == today)
    
    orders = query.order_by(desc(FastFoodOrder.created_at)).all()
    return jsonify({'orders': [o.to_dict() for o in orders]})


@api_bp.route('/orders/<int:order_id>', methods=['GET'])
@_auth_required
def get_order(order_id):
    """Get single order details"""
    order = FastFoodOrder.query.get_or_404(order_id)

    # Ownership check: waiter can only access their own order
    waiter_user_id = session.get("user_id")
    waiter_name = session.get("waiter_name")
    if hasattr(order, "waiter_user_id") and getattr(order, "waiter_user_id", None) is not None and waiter_user_id:
        if int(order.waiter_user_id) != int(waiter_user_id):
            return jsonify({"error": "Forbidden"}), 403
    elif waiter_name and getattr(order, "waiter_name", None) and order.waiter_name != waiter_name:
        return jsonify({"error": "Forbidden"}), 403

    company = CompanyDetails.query.first()
    
    return jsonify({
        'order': order.to_dict(),
        'company': {
            'name': company.name if company else 'Restaurant',
            'address': company.address if company else '',
            'phone': company.phone if company else '',
            'email': company.email if company else '',
        } if company else None
    })


@api_bp.route('/orders', methods=['POST'])
@_auth_required
def create_order():
    """Create a new order"""
    data = request.json
    waiter_name = session.get('waiter_name') or 'Unknown'
    waiter_user_id = session.get('user_id')

    customer_name = (data.get("customer_name") or "").strip()
    customer_phone = (data.get("customer_phone") or "").strip()
    customer_address = (data.get("customer_address") or "").strip()
    save_customer = bool(data.get("save_customer", False))
    if save_customer and (not customer_name or not customer_phone):
        return jsonify({"success": False, "error": "Customer name and phone no are required to save customer"}), 400
    
    # Create a temporary order number, then after flush use a short sequential number like 001, 002...
    tmp_order_number = f"TMP{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    
    # Calculate totals
    items_data = data.get('items', [])
    subtotal = sum(item['unit_price'] * item['quantity'] for item in items_data)
    
    discount_pct = float(data.get('discount_percentage', 0))
    discount_amount = subtotal * (discount_pct / 100)
    tax_amount = float(data.get('tax_amount', 0))
    additional_charges = float(data.get('additional_charges', 0))
    delivery_fee = float(data.get('delivery_fee', 0))
    
    total = subtotal - discount_amount + tax_amount + additional_charges + delivery_fee

    # Attach customer optionally (only when user wants to save it)
    customer = None
    if save_customer:
        try:
            customer = _get_or_create_customer(customer_name, customer_phone, customer_address)
        except Exception as e:
            return jsonify({"success": False, "error": f"Customer info error: {e}"}), 400
    
    # Create order
    order = FastFoodOrder(
        order_number=tmp_order_number,
        customer_id=getattr(customer, "id", None),
        customer_name=customer_name or None,
        customer_phone=_normalize_phone(customer_phone) or None,
        customer_address=customer_address or None,
        table_id=data.get('table_id'),
        order_type=data.get('order_type', 'dine_in'),
        order_status='pending',
        waiter_name=waiter_name,
        waiter_user_id=int(waiter_user_id) if waiter_user_id is not None else None,
        subtotal=subtotal,
        tax_amount=tax_amount,
        discount_percentage=discount_pct,
        discount_amount=discount_amount,
        delivery_fee=delivery_fee,
        additional_charges=additional_charges,
        cost_amount=0.0,
        total_amount=total,
        total_cost=0.0,
        profit_amount=0.0,
        inventory_applied=False,
        stock_deducted=False,
        # Waiter app cannot set/collect payments. POS sets payment method later.
        payment_method='cash',
        payment_status='pending',
        delivery_address=data.get('delivery_address'),
        delivery_phone=data.get('delivery_phone'),
    )
    db.session.add(order)
    db.session.flush()  # Get order ID

    # Short sequential visible order number based on DB id (001, 002, 010, 120, ...)
    try:
        candidate = str(int(order.id)).zfill(3)
        # Extremely defensive: avoid rare collision if DB already has a row with same order_number
        existing = FastFoodOrder.query.filter(FastFoodOrder.order_number == candidate, FastFoodOrder.id != order.id).first()
        if existing:
            candidate = str(int(order.id) + 1).zfill(3)
        order.order_number = candidate
        db.session.flush()
    except Exception:
        # Keep tmp_order_number if anything goes wrong
        pass
    
    # Add order items
    for item_data in items_data:
        order_item = FastFoodOrderItem(
            order_id=order.id,
            fast_food_menu_item_id=item_data.get('menu_item_id'),
            size=item_data.get('size', 'Regular'),
            quantity=item_data['quantity'],
            unit_price=item_data['unit_price'],
            total_price=item_data['unit_price'] * item_data['quantity'],
            custom_instructions=item_data.get('custom_instructions'),
        )
        db.session.add(order_item)
    
    # Update table status if dine-in
    if data.get('table_id'):
        table = RestaurantTable.query.get(data['table_id'])
        if table:
            table.status = 'occupied'
            table.current_order_id = order.id
            table.occupied_since = datetime.now()
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'order': order.to_dict(),
        'message': f'Order {order.order_number} created successfully!'
    }), 201


@api_bp.route('/orders/<int:order_id>', methods=['PUT'])
@_auth_required
def update_order(order_id):
    """
    Waiter app is **view-only** for processing + payments:
    - No order status changes from waiter app (POS only)
    - No payment changes from waiter app (POS only)
    """
    order = FastFoodOrder.query.get_or_404(order_id)
    data = request.json

    if 'order_status' in data:
        return jsonify({'success': False, 'error': 'Order status can only be updated in POS'}), 403

    if 'payment_status' in data or 'payment_method' in data:
        return jsonify({'success': False, 'error': 'Payments can only be processed in POS'}), 403
    
    if 'discount_percentage' in data:
        order.discount_percentage = float(data['discount_percentage'])
        order.discount_amount = order.subtotal * (order.discount_percentage / 100)
        order.total_amount = (order.subtotal - order.discount_amount + 
                             order.tax_amount + order.additional_charges + order.delivery_fee)
    
    if 'additional_charges' in data:
        order.additional_charges = float(data['additional_charges'])
        order.total_amount = (order.subtotal - order.discount_amount + 
                             order.tax_amount + order.additional_charges + order.delivery_fee)
    
    db.session.commit()
    return jsonify({'success': True, 'order': order.to_dict()})


@api_bp.route('/orders/<int:order_id>/items', methods=['POST'])
@_auth_required
def add_order_item(order_id):
    """Add item to existing order"""
    order = FastFoodOrder.query.get_or_404(order_id)
    data = request.json

    # Only allow edits before POS starts processing
    if order.order_status != 'pending':
        return jsonify({'success': False, 'error': 'Order can only be edited while pending'}), 403

    # Ownership check
    waiter_user_id = session.get("user_id")
    waiter_name = session.get("waiter_name")
    if hasattr(order, "waiter_user_id") and getattr(order, "waiter_user_id", None) is not None and waiter_user_id:
        if int(order.waiter_user_id) != int(waiter_user_id):
            return jsonify({"success": False, "error": "Forbidden"}), 403
    elif waiter_name and getattr(order, "waiter_name", None) and order.waiter_name != waiter_name:
        return jsonify({"success": False, "error": "Forbidden"}), 403
    
    item = FastFoodOrderItem(
        order_id=order.id,
        fast_food_menu_item_id=data.get('menu_item_id'),
        size=data.get('size', 'Regular'),
        quantity=data['quantity'],
        unit_price=data['unit_price'],
        total_price=data['unit_price'] * data['quantity'],
        custom_instructions=data.get('custom_instructions'),
    )
    db.session.add(item)
    
    # Recalculate totals
    order.subtotal += item.total_price
    order.discount_amount = order.subtotal * (order.discount_percentage / 100)
    order.total_amount = (order.subtotal - order.discount_amount + 
                         order.tax_amount + order.additional_charges + order.delivery_fee)
    
    db.session.commit()
    return jsonify({'success': True, 'order': order.to_dict()})


@api_bp.route('/orders/<int:order_id>/items/<int:item_id>', methods=['DELETE'])
@_auth_required
def remove_order_item(order_id, item_id):
    """Remove item from order"""
    order = FastFoodOrder.query.get_or_404(order_id)
    item = FastFoodOrderItem.query.get_or_404(item_id)

    # Only allow edits before POS starts processing
    if order.order_status != 'pending':
        return jsonify({'success': False, 'error': 'Order can only be edited while pending'}), 403

    # Ownership check
    waiter_user_id = session.get("user_id")
    waiter_name = session.get("waiter_name")
    if hasattr(order, "waiter_user_id") and getattr(order, "waiter_user_id", None) is not None and waiter_user_id:
        if int(order.waiter_user_id) != int(waiter_user_id):
            return jsonify({"success": False, "error": "Forbidden"}), 403
    elif waiter_name and getattr(order, "waiter_name", None) and order.waiter_name != waiter_name:
        return jsonify({"success": False, "error": "Forbidden"}), 403
    
    if item.order_id != order.id:
        return jsonify({'error': 'Item does not belong to this order'}), 400
    
    # Recalculate totals
    order.subtotal -= item.total_price
    order.discount_amount = order.subtotal * (order.discount_percentage / 100)
    order.total_amount = (order.subtotal - order.discount_amount + 
                         order.tax_amount + order.additional_charges + order.delivery_fee)
    
    db.session.delete(item)
    db.session.commit()
    return jsonify({'success': True, 'order': order.to_dict()})


# ─── BILLING ──────────────────────────────────────────────────
# Payments are POS-only. Endpoint intentionally removed/disabled.
@api_bp.route('/orders/<int:order_id>/bill', methods=['POST'])
@_auth_required
def generate_bill(order_id):
    return jsonify({'success': False, 'error': 'Payments are processed in POS system'}), 403


# ─── STATS ────────────────────────────────────────────────────
@api_bp.route('/stats', methods=['GET'])
@_auth_required
def get_stats():
    """Dashboard statistics (orders/sales scoped to this waiter; tables are restaurant-wide)."""
    # Match GET /orders "today" — local calendar date, not UTC
    today = datetime.now().date()
    today_date = db.func.date(FastFoodOrder.created_at) == today

    # Table counts (all tables — same floor for everyone)
    total_tables = RestaurantTable.query.filter_by(is_active=True).count()
    occupied_tables = RestaurantTable.query.filter_by(status='occupied', is_active=True).count()
    available_tables = RestaurantTable.query.filter_by(status='available', is_active=True).count()

    # This waiter's orders only (same scope as /orders)
    base = _apply_waiter_order_scope(FastFoodOrder.query).filter(today_date)

    today_orders = base.count()
    pending_orders = base.filter(FastFoodOrder.order_status == 'pending').count()
    preparing_orders = base.filter(FastFoodOrder.order_status == 'preparing').count()
    ready_orders = base.filter(FastFoodOrder.order_status == 'ready').count()

    # Sales: gross order value today (pending + paid). Waiter orders stay pending until POS settles payment.
    not_cancelled = ~FastFoodOrder.order_status.in_(['cancelled', 'canceled', 'Cancelled'])
    sales_q = _apply_waiter_order_scope(FastFoodOrder.query).filter(today_date).filter(not_cancelled)
    today_sales_gross = sales_q.with_entities(db.func.sum(FastFoodOrder.total_amount)).scalar()
    today_sales_gross = float(today_sales_gross or 0)

    # Amount already marked paid in POS (optional second line on dashboard)
    paid_q = _apply_waiter_order_scope(FastFoodOrder.query).filter(today_date).filter(
        FastFoodOrder.payment_status == 'paid'
    )
    today_revenue_paid = paid_q.with_entities(db.func.sum(FastFoodOrder.total_amount)).scalar()
    today_revenue_paid = float(today_revenue_paid or 0)

    return jsonify({
        'tables': {
            'total': total_tables,
            'occupied': occupied_tables,
            'available': available_tables,
        },
        'orders': {
            'total_today': today_orders,
            'pending': pending_orders,
            'preparing': preparing_orders,
            'ready': ready_orders,
        },
        'revenue': {
            # Primary "sales" figure for the dashboard — includes unpaid open orders
            'today_gross': round(today_sales_gross, 2),
            'today_paid': round(today_revenue_paid, 2),
            # Back-compat alias
            'today': round(today_sales_gross, 2),
        },
    })

