"""Main application routes - Dashboard and all POS panels"""
from flask import Blueprint, render_template, redirect, url_for, flash, request, send_file
from flask_login import login_required, current_user
import sys
import os

pos_src = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), '..', '..', 'POSRESTURANT', 'src')
pos_src = os.path.abspath(pos_src)
if pos_src not in sys.path:
    sys.path.insert(0, pos_src)

from app.models import is_register_open
from sqlalchemy import func, cast, Date, literal
from datetime import datetime, timedelta, time as dt_time
from flask import jsonify, current_app
from werkzeug.utils import secure_filename
from dateutil.relativedelta import relativedelta
from collections import defaultdict
import subprocess
import shutil
import re

main_bp = Blueprint('main', __name__)

def _shared_pic_path(name: str) -> str:
    # flask_pos/app/routes/main.py -> flask_pos/app/routes -> flask_pos/app -> flask_pos -> D:/abdul rehman
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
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
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
    return os.path.join(root, 'logo', 'logo.jpeg')


def _brand_image_mimetype(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    return 'image/jpeg' if ext in ('.jpg', '.jpeg') else 'image/png'


def _serve_brand_png(size: int | None = None):
    """
    Serve the single master logo (optionally resized).
    No additional files are created; resizing happens in memory.
    """
    p = _brand_master_path()
    if not size:
        return send_file(p, mimetype=_brand_image_mimetype(p), max_age=86400)
    try:
        from PIL import Image
        import io

        im = Image.open(p).convert('RGBA')
        im = im.resize((size, size), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format='PNG', optimize=True)
        buf.seek(0)
        return send_file(buf, mimetype='image/png', max_age=86400)
    except Exception:
        return send_file(p, mimetype=_brand_image_mimetype(p), max_age=86400)


def _serve_brand_ico():
    """Generate favicon.ico from the single master logo."""
    p = _brand_master_path()
    try:
        from PIL import Image
        import io

        im = Image.open(p).convert('RGBA')
        # Standard favicon sizes
        sizes = [(16, 16), (32, 32), (48, 48)]
        buf = io.BytesIO()
        im.save(buf, format='ICO', sizes=sizes)
        buf.seek(0)
        return send_file(buf, mimetype='image/x-icon', max_age=86400)
    except Exception:
        # Fallback: browsers accept the master image as icon too
        return send_file(p, mimetype=_brand_image_mimetype(p), max_age=86400)


@main_bp.route('/favicon.ico')
def favicon():
    return _serve_brand_ico()


@main_bp.route('/brand-logo.png')
@main_bp.route('/logo.png')
def brand_logo():
    return _serve_brand_png()


@main_bp.route('/brand-icon-192.png')
def brand_icon_192():
    return _serve_brand_png(192)


@main_bp.route('/brand-icon-512.png')
def brand_icon_512():
    return _serve_brand_png(512)


# ---- Fast food menu item image uploads (management) ----
MENU_UPLOAD_DIR = os.path.join(os.path.dirname(__file__), '..', 'static', 'uploads', 'menu')
DEAL_UPLOAD_DIR = os.path.join(os.path.dirname(__file__), '..', 'static', 'uploads', 'deals')


@main_bp.route('/api/menu-management/image', methods=['POST'])
@login_required
def api_menu_management_image_upload():
    """
    Upload an image file and return image_path that works with api_ff_image.
    The UI saves this into FastFoodMenuItem.image_path.
    """
    try:
        f = request.files.get('file')
        if not f or not f.filename:
            return jsonify({'ok': False, 'error': 'No file'}), 400
        ext = os.path.splitext(f.filename)[1].lower()
        if ext not in ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp'):
            return jsonify({'ok': False, 'error': 'Invalid image type'}), 400
        os.makedirs(MENU_UPLOAD_DIR, exist_ok=True)
        fn = secure_filename('menu_' + datetime.now().strftime('%Y%m%d_%H%M%S') + ext)
        path = os.path.join(MENU_UPLOAD_DIR, fn)
        f.save(path)
        rel = 'uploads/menu/' + fn
        # Optional: assign directly to an existing menu item (edit flow)
        item_id = request.form.get('item_id')
        if item_id:
            try:
                from models import SessionLocal, FastFoodMenuItem
                sid = SessionLocal()
                try:
                    m = sid.query(FastFoodMenuItem).filter_by(id=int(item_id)).first()
                    if m:
                        m.image_path = rel
                        sid.commit()
                finally:
                    sid.close()
            except Exception:
                pass
        return jsonify({'ok': True, 'image_path': rel, 'image_url': url_for('static', filename=rel)})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/deals-management/image', methods=['POST'])
@login_required
def api_deals_management_image_upload():
    """Upload a deal image and return image_path usable by api_deal_management_image."""
    try:
        f = request.files.get('file')
        if not f or not f.filename:
            return jsonify({'ok': False, 'error': 'No file'}), 400
        ext = os.path.splitext(f.filename)[1].lower()
        if ext not in ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp'):
            return jsonify({'ok': False, 'error': 'Invalid image type'}), 400
        os.makedirs(DEAL_UPLOAD_DIR, exist_ok=True)
        fn = secure_filename('deal_' + datetime.now().strftime('%Y%m%d_%H%M%S') + ext)
        path = os.path.join(DEAL_UPLOAD_DIR, fn)
        f.save(path)
        rel = 'uploads/deals/' + fn
        deal_id = request.form.get('deal_id')
        if deal_id:
            try:
                from models import SessionLocal, FastFoodDeal
                sid = SessionLocal()
                try:
                    d = sid.query(FastFoodDeal).filter_by(id=int(deal_id)).first()
                    if d:
                        d.image_path = rel
                        sid.commit()
                finally:
                    sid.close()
            except Exception:
                pass
        return jsonify({'ok': True, 'image_path': rel, 'image_url': url_for('static', filename=rel)})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


# ---- Payments (Bank + Customer) ----
@main_bp.route('/api/payments/options', methods=['GET'])
@login_required
def api_payments_options():
    try:
        from models import SessionLocal, Bank, Customer
        session = SessionLocal()
        try:
            banks = session.query(Bank).order_by(Bank.name).all()
            customers = session.query(Customer).order_by(Customer.name).limit(5000).all()
            return jsonify({
                'ok': True,
                'register_open': is_register_open(),
                'banks': [{'id': b.id, 'name': b.name, 'balance': float(b.current_balance or 0)} for b in banks],
                'customers': [{'id': c.id, 'name': c.name, 'credit': float(c.current_credit or 0)} for c in customers],
            })
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/payments/bank', methods=['POST'])
@login_required
def api_payments_bank_txn():
    """Bank Payment / Add Balance (via receive/add) like desktop BankPaymentDialog."""
    try:
        from models import SessionLocal, Bank, BankTransaction, RegisterSession, RegisterSessionStatus, get_local_time
        data = request.get_json() or {}
        bank_id = int(data.get('bank_id') or 0)
        action = (data.get('action') or '').strip().lower()  # pay/add
        desc = (data.get('description') or '').strip() or None
        try:
            amount = float(data.get('amount') or 0)
        except (TypeError, ValueError):
            amount = 0
        if bank_id <= 0:
            return jsonify({'ok': False, 'error': 'Select a bank.'}), 400
        if amount <= 0:
            return jsonify({'ok': False, 'error': 'Amount must be greater than 0.'}), 400
        if action not in ('pay', 'add'):
            return jsonify({'ok': False, 'error': 'Invalid action.'}), 400

        session = SessionLocal()
        try:
            reg = session.query(RegisterSession).filter(RegisterSession.status == RegisterSessionStatus.open).first()
            if not reg:
                return jsonify({'ok': False, 'error': 'No open register session. Open CashBook first.'}), 400
            bank = session.query(Bank).filter_by(id=bank_id).first()
            if not bank:
                return jsonify({'ok': False, 'error': 'Bank not found.'}), 404
            vias = 'receive' if action == 'pay' else 'add'
            delta = -amount if action == 'pay' else amount
            prev = float(bank.current_balance or 0)
            new_bal = prev + delta
            if action == 'pay' and new_bal < 0:
                return jsonify({'ok': False, 'error': 'Insufficient bank balance.'}), 400
            bank.current_balance = new_bal
            session.add(bank)
            session.add(BankTransaction(
                bank_id=bank.id,
                transaction_date=get_local_time(),
                register_id=reg.id,
                via=vias,
                amount=delta,
                description=desc,
                current_balance=prev,
                remaining_balance=new_bal,
            ))
            session.commit()
            return jsonify({'ok': True, 'balance': new_bal})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/payments/customer', methods=['POST'])
@login_required
def api_payments_customer_txn():
    """Customer / Add Balance like desktop CustomerPaymentDialog (via hard/bank)."""
    try:
        from models import (
            SessionLocal, Customer, Bank, CreditTransaction, BankTransaction,
            RegisterSession, RegisterSessionStatus, get_local_time
        )
        data = request.get_json() or {}
        customer_id = int(data.get('customer_id') or 0)
        method = (data.get('method') or '').strip().lower()  # hard/bank
        desc = (data.get('description') or '').strip() or None
        try:
            amount = float(data.get('amount') or 0)
        except (TypeError, ValueError):
            amount = 0
        if customer_id <= 0:
            return jsonify({'ok': False, 'error': 'Select a customer.'}), 400
        if amount <= 0:
            return jsonify({'ok': False, 'error': 'Amount must be greater than 0.'}), 400
        if method not in ('hard', 'bank'):
            return jsonify({'ok': False, 'error': 'Invalid method.'}), 400

        bank_id = int(data.get('bank_id') or 0) if method == 'bank' else None

        session = SessionLocal()
        try:
            reg = session.query(RegisterSession).filter(RegisterSession.status == RegisterSessionStatus.open).first()
            if not reg:
                return jsonify({'ok': False, 'error': 'No open register session. Open CashBook first.'}), 400
            cust = session.query(Customer).filter_by(id=customer_id).first()
            if not cust:
                return jsonify({'ok': False, 'error': 'Customer not found.'}), 404

            # Customer paying: reduces their current_credit (same sign style used elsewhere in app)
            prev_credit = float(cust.current_credit or 0)
            cust.current_credit = prev_credit - amount
            session.add(cust)

            ct = CreditTransaction(
                customer_id=cust.id,
                register_id=reg.id,
                via='hard' if method == 'hard' else 'bankss',
                amount=amount,
                description=desc or 'Customer payment',
                current_credit=prev_credit,
                remaining_credit=float(cust.current_credit or 0),
                transaction_date=get_local_time(),
                bank_id=bank_id,
            )
            session.add(ct)

            # If paid via bank, mirror a bank transaction for cashflow tracking (via='customer')
            if method == 'bank':
                if not bank_id:
                    return jsonify({'ok': False, 'error': 'Select a bank.'}), 400
                bank = session.query(Bank).filter_by(id=bank_id).first()
                if not bank:
                    return jsonify({'ok': False, 'error': 'Bank not found.'}), 404
                prev = float(bank.current_balance or 0)
                bank.current_balance = prev + amount
                session.add(bank)
                session.add(BankTransaction(
                    bank_id=bank.id,
                    register_id=reg.id,
                    via='customer',
                    amount=amount,
                    description=desc or 'Customer payment via bank',
                    current_balance=prev,
                    remaining_balance=float(bank.current_balance or 0),
                    transaction_date=get_local_time(),
                ))

            session.commit()
            return jsonify({'ok': True, 'customer_credit': float(cust.current_credit or 0)})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


# ---- Daily profits (TransactionHistorysss) ----
@main_bp.route('/api/profits', methods=['GET'])
@login_required
def api_profits_list():
    try:
        from models import SessionLocal, TransactionHistorysss
        session = SessionLocal()
        try:
            df = (request.args.get('date_from') or '').strip()
            dt = (request.args.get('date_to') or '').strip()
            q = session.query(TransactionHistorysss)
            if df:
                try:
                    d0 = datetime.strptime(df[:10], '%Y-%m-%d').date()
                    q = q.filter(func.date(TransactionHistorysss.transaction_date) >= d0)
                except ValueError:
                    pass
            if dt:
                try:
                    d1 = datetime.strptime(dt[:10], '%Y-%m-%d').date()
                    q = q.filter(func.date(TransactionHistorysss.transaction_date) <= d1)
                except ValueError:
                    pass
            rows = q.order_by(TransactionHistorysss.transaction_date.desc(), TransactionHistorysss.id.desc()).limit(2000).all()
            out = []
            total_profit = 0.0
            for r in rows:
                total_profit += float(r.profit or 0)
                out.append({
                    'id': r.id,
                    'purchase_amount': float(r.purchase_amount or 0),
                    'sale_amount': float(r.sale_amount or 0),
                    'profit': float(r.profit or 0),
                    'description': r.description or '',
                    'date': r.transaction_date.strftime('%Y-%m-%d') if r.transaction_date else '',
                })
            return jsonify({'ok': True, 'rows': out, 'total_profit': total_profit})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e), 'rows': []}), 500


@main_bp.route('/api/profits', methods=['POST'])
@login_required
def api_profits_create():
    try:
        from models import SessionLocal, TransactionHistorysss
        data = request.get_json() or {}
        try:
            purchase_amount = float(data.get('purchase_amount') or 0)
            sale_amount = float(data.get('sale_amount') or 0)
        except (TypeError, ValueError):
            return jsonify({'ok': False, 'error': 'Invalid amounts.'}), 400
        if purchase_amount <= 0 or sale_amount <= 0:
            return jsonify({'ok': False, 'error': 'Purchase and sale amounts must be positive.'}), 400
        profit = float(sale_amount - purchase_amount)
        desc = (data.get('description') or '').strip() or None
        date_s = (data.get('date') or '').strip()
        if date_s:
            try:
                d0 = datetime.strptime(date_s[:10], '%Y-%m-%d').date()
                txn_dt = datetime(d0.year, d0.month, d0.day, 0, 0, 0)
            except ValueError:
                return jsonify({'ok': False, 'error': 'Invalid date.'}), 400
        else:
            txn_dt = datetime.now()

        session = SessionLocal()
        try:
            row = TransactionHistorysss(
                purchase_amount=purchase_amount,
                sale_amount=sale_amount,
                profit=profit,
                description=desc,
                transaction_date=txn_dt,
            )
            session.add(row)
            session.commit()
            return jsonify({'ok': True, 'id': row.id})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


def _schedule_customer_menu_sync():
    """Push menu to CUSTOMERAPP after edits (non-blocking)."""
    try:
        from app.customer_app_sync import trigger_customer_sync_async

        trigger_customer_sync_async()
    except Exception:
        pass


# Same predefined names as POSRESTURANT expense_view.ExpenseFormView
VALID_EXPENSE_NAMES = (
    "Utilities", "Rent", "Salaries", "Office Supplies",
    "Medical Supplies", "Pharmaceuticals", "Equipment Maintenance",
    "Insurance", "Training & Development", "Marketing", "Transportation",
    "IT Services", "Licenses & Permits", "Cleaning Services",
    "Security Services", "Consulting Fees", "Legal Fees",
    "Research & Development", "Waste Disposal", "Other",
)


def _normalize_ff_order_type(raw):
    s = (raw or 'dine_in').strip().lower()
    if s in ('take away', 'takeaway', 'take_away'):
        return 'takeaway'
    return s


def _ff_extract_deal_id(custom_instructions):
    if not custom_instructions or 'DEAL_ID:' not in custom_instructions:
        return None
    try:
        m = re.search(r'DEAL_ID:(\d+)', custom_instructions)
        return int(m.group(1)) if m else None
    except Exception:
        return None


def _ff_get_recipe_requirements(session, menu_item_id, size_name):
    """Returns (cost_per_unit, requirements dict ingredient_id -> qty per unit)."""
    from models import FastFoodIngredient, FastFoodSize, Ingredient
    from sqlalchemy.orm import joinedload

    requirements = {}
    cost_per_unit = 0.0
    size_obj = None
    try:
        s = (size_name or '').strip()
        if s and s.lower() not in ('standard', 'deal package'):
            size_obj = (
                session.query(FastFoodSize)
                .filter_by(fast_food_menu_item_id=menu_item_id, size_name=s)
                .first()
            )
    except Exception:
        size_obj = None

    q = (
        session.query(FastFoodIngredient)
        .options(joinedload(FastFoodIngredient.ingredient))
        .filter(FastFoodIngredient.fast_food_menu_item_id == menu_item_id)
    )
    if size_obj is not None:
        mappings = q.filter(FastFoodIngredient.fast_food_size_id == size_obj.id).all()
        if not mappings:
            mappings = q.filter(FastFoodIngredient.fast_food_size_id.is_(None)).all()
    else:
        mappings = q.filter(FastFoodIngredient.fast_food_size_id.is_(None)).all()

    for m in mappings:
        qty = float(m.quantity or 0.0)
        if not m.ingredient_id or qty <= 0:
            continue
        requirements[m.ingredient_id] = requirements.get(m.ingredient_id, 0.0) + qty
        price = float(getattr(m.ingredient, 'purchase_price_per_unit', 0.0) or 0.0) if m.ingredient else 0.0
        cost_per_unit += qty * price
    return cost_per_unit, requirements


def _ff_compute_order_costs(session, order):
    """Sets order.cost_amount, total_cost, profit_amount. Returns requirements_total for stock."""
    from models import FastFoodOrderItem, FastFoodDealItem, Ingredient

    requirements_total = {}
    total_cost = 0.0

    items = session.query(FastFoodOrderItem).filter_by(order_id=order.id).all()

    for oi in items:
        cost_per_unit = 0.0
        req = {}

        if oi.fast_food_menu_item_id:
            cost_per_unit, req = _ff_get_recipe_requirements(session, oi.fast_food_menu_item_id, getattr(oi, 'size', None))
        else:
            deal_id = _ff_extract_deal_id(getattr(oi, 'custom_instructions', None))
            if deal_id:
                deal_items = session.query(FastFoodDealItem).filter_by(deal_id=deal_id).all()
                for di in deal_items:
                    di_qty = float(getattr(di, 'quantity', 0) or 0.0)
                    if di_qty <= 0:
                        continue
                    if di.fast_food_menu_item_id:
                        sub_cost, sub_req = _ff_get_recipe_requirements(
                            session, di.fast_food_menu_item_id, getattr(di, 'size', None)
                        )
                        cost_per_unit += sub_cost * di_qty
                        for ing_id, q in sub_req.items():
                            req[ing_id] = req.get(ing_id, 0.0) + (q * di_qty)
                    elif di.ingredient_id:
                        ing = session.query(Ingredient).filter_by(id=di.ingredient_id).first()
                        price = float(getattr(ing, 'purchase_price_per_unit', 0.0) or 0.0) if ing else 0.0
                        cost_per_unit += di_qty * price
                        req[di.ingredient_id] = req.get(di.ingredient_id, 0.0) + di_qty

        qty_ordered = float(getattr(oi, 'quantity', 0) or 0.0)
        total_cost += float(cost_per_unit or 0.0) * qty_ordered

        for ing_id, per_unit_qty in req.items():
            requirements_total[ing_id] = requirements_total.get(ing_id, 0.0) + (float(per_unit_qty) * qty_ordered)

    order.cost_amount = float(total_cost or 0.0)
    order.total_cost = float(total_cost or 0.0)
    order.profit_amount = float((float(getattr(order, 'total_amount', 0.0) or 0.0) - float(order.cost_amount or 0.0)))
    return requirements_total


def _ff_deduct_ingredient_stock(session, requirements_total):
    from models import Ingredient, CompanyDetails

    if not requirements_total:
        return

    company = session.query(CompanyDetails).first()
    raw_allow = getattr(company, 'allow_negative_stock', False) if company else False
    if isinstance(raw_allow, str):
        allow_negative = raw_allow.strip().lower() in ('1', 'true', 'yes', 'y', 'on')
    else:
        allow_negative = bool(raw_allow)

    if not allow_negative:
        shortages = []
        for ing_id, needed in requirements_total.items():
            ing = session.query(Ingredient).filter_by(id=ing_id).first()
            current = float(getattr(ing, 'current_stock', 0.0) or 0.0) if ing else 0.0
            if ing and current < float(needed or 0.0):
                shortages.append(f"{ing.name}: need {needed:.3f} {ing.unit}, have {current:.3f} {ing.unit}")
        if shortages:
            raise ValueError('Not enough ingredient stock:\n' + '\n'.join(shortages))

    for ing_id, needed in requirements_total.items():
        ing = session.query(Ingredient).filter_by(id=ing_id).first()
        if not ing:
            continue
        ing.current_stock = float(getattr(ing, 'current_stock', 0.0) or 0.0) - float(needed or 0.0)
        session.add(ing)


def _ff_update_table(session, table_id, new_status, order_id=None):
    from models import RestaurantTable, get_local_time
    from datetime import datetime

    table = session.query(RestaurantTable).filter_by(id=table_id).first()
    if not table:
        return
    table.status = new_status
    if new_status == 'occupied':
        table.current_order_id = order_id
        try:
            table.occupied_since = get_local_time()
        except Exception:
            table.occupied_since = datetime.now()
    elif new_status == 'available':
        table.current_order_id = None
        table.occupied_since = None
    session.add(table)


def _ff_create_sale_record(order, cashier_id, register_id):
    """Mirror POS: Sale row + optional CreditTransaction. Uses a fresh session to avoid nested issues."""
    from models import SessionLocal, Sale, Customer, CreditTransaction, get_local_time

    order_num = getattr(order, 'order_number', None)
    if not order_num:
        return

    sales_session = SessionLocal()
    try:
        existing = sales_session.query(Sale).filter(Sale.fast_food_order_number == order_num).first()
        if existing:
            return

        if order.payment_method == 'credit':
            received_amount = 0.0
            credit_amount = float(order.total_amount or 0.0)
        else:
            received_amount = float(order.total_amount or 0.0)
            credit_amount = 0.0

        phone_number = None
        customer = None
        if getattr(order, 'customer_id', None):
            customer = sales_session.query(Customer).filter_by(id=order.customer_id).first()
            phone_number = (getattr(customer, 'phone', '') or '').strip() or None

        sale = Sale(
            customer_id=order.customer_id,
            phone_number=phone_number,
            total_amount=float(order.total_amount or 0.0),
            cost_amount=float(getattr(order, 'cost_amount', None) or getattr(order, 'total_cost', 0.0) or 0.0),
            fast_food_order_number=order_num,
            discount=float(order.discount_amount or 0.0),
            delivery_fee=float(order.delivery_fee or 0.0),
            additional_charges=float(order.additional_charges or 0.0),
            tax_amount=float(order.tax_amount or 0.0),
            payment_method=order.payment_method or 'cash',
            cashier_id=cashier_id or 1,
            received_amount=received_amount,
            change=0.0,
            sale_date=getattr(order, 'created_at', None) or get_local_time(),
            register_id=register_id or 0,
            register_session_id=register_id if register_id else None,
            has_pending_payments=False,
            is_return=False,
        )
        sales_session.add(sale)
        sales_session.flush()

        if order.payment_method == 'credit' and order.customer_id and customer:
            credit_transaction = CreditTransaction(
                customer_id=order.customer_id,
                register_id=register_id,
                transaction_date=order.created_at,
                amount=credit_amount,
                description=f'Fast Food Order #{order_num}',
                via='sale',
                current_credit=customer.current_credit,
                remaining_credit=customer.current_credit + credit_amount,
                bank_id=None,
            )
            sales_session.add(credit_transaction)
            customer.current_credit = customer.current_credit + credit_amount

        sales_session.commit()
    except Exception:
        sales_session.rollback()
        raise
    finally:
        sales_session.close()


def _serialize_ff_order(session, order, include_items=True):
    from models import FastFoodOrderItem, FastFoodMenuItem

    row = {
        'id': order.id,
        'order_number': order.order_number,
        'customer_id': order.customer_id,
        'customer_name': getattr(order, 'customer_name', None),
        'customer_phone': getattr(order, 'customer_phone', None),
        'customer_address': getattr(order, 'customer_address', None),
        'table_id': order.table_id,
        'order_type': order.order_type,
        'order_status': order.order_status,
        'waiter_name': getattr(order, 'waiter_name', None),
        'delivery_boy_phone': getattr(order, 'delivery_boy_phone', None),
        'subtotal': float(order.subtotal or 0),
        'tax_amount': float(order.tax_amount or 0),
        'discount_percentage': float(order.discount_percentage or 0),
        'discount_amount': float(order.discount_amount or 0),
        'delivery_fee': float(order.delivery_fee or 0),
        'additional_charges': float(order.additional_charges or 0),
        'total_amount': float(order.total_amount or 0),
        'cost_amount': float(getattr(order, 'cost_amount', 0) or 0),
        'payment_method': order.payment_method,
        'payment_status': order.payment_status,
        'created_at': order.created_at.isoformat() if getattr(order, 'created_at', None) else None,
    }
    if not include_items:
        return row
    items = session.query(FastFoodOrderItem).filter_by(order_id=order.id).all()
    out_items = []
    for oi in items:
        name = None
        if oi.fast_food_menu_item_id:
            mi = session.query(FastFoodMenuItem).filter_by(id=oi.fast_food_menu_item_id).first()
            name = mi.name if mi else 'Item'
        else:
            name = 'Deal Package'
        deal_id = _ff_extract_deal_id(getattr(oi, 'custom_instructions', None))
        out_items.append({
            'menu_item_id': oi.fast_food_menu_item_id,
            'size': oi.size,
            'quantity': oi.quantity,
            'unit_price': float(oi.unit_price or 0),
            'total_price': float(oi.total_price or 0),
            'custom_instructions': (oi.custom_instructions or '') or '',
            'is_deal': oi.fast_food_menu_item_id is None,
            'deal_id': deal_id,
            'name': name,
        })
    row['items'] = out_items
    return row


def _sh_discount_amount(sale, ff):
    """Match PyQt sale_history_form discount logic for table column."""
    try:
        if ff:
            disc_amt = float(getattr(ff, 'discount_amount', 0.0) or 0.0)
            if disc_amt == 0.0 and (getattr(ff, 'discount_percentage', 0) or 0):
                subtotal = float(getattr(ff, 'subtotal', 0.0) or 0.0)
                disc_amt = (subtotal * float(getattr(ff, 'discount_percentage', 0) or 0)) / 100.0
            if disc_amt == 0.0:
                subtotal = float(getattr(ff, 'subtotal', 0.0) or 0.0)
                tax_amt = float(getattr(ff, 'tax_amount', 0.0) or 0.0)
                total_amt = float(getattr(ff, 'total_amount', 0.0) or 0.0)
                delivery = float(getattr(ff, 'delivery_fee', 0.0) or 0.0)
                additional = float(getattr(ff, 'additional_charges', 0.0) or 0.0)
                implied = (subtotal + tax_amt + delivery + additional) - total_amt
                if implied > 0.01:
                    disc_amt = implied
            return disc_amt
        sale_d = float(getattr(sale, 'discount', 0.0) or 0.0)
        items = getattr(sale, 'sale_items', None) or []
        item_d = sum(float(si.discount or 0.0) for si in items)
        return max(item_d, sale_d) if items else sale_d
    except Exception:
        return 0.0


def _sh_status_display(ff):
    if not ff:
        return 'Completed'
    st = (getattr(ff, 'order_status', '') or '').lower()
    if st == 'completed':
        return 'Completed'
    if st == 'ready':
        return 'Ready'
    if st == 'delivered':
        return 'Delivered'
    if st:
        return str(ff.order_status).replace('_', ' ').title()
    return '—'


def _sh_items_text_sale(sale, max_items=5):
    """Short summary for sales history Items column (retail Sale rows)."""
    sis = list(getattr(sale, 'sale_items', None) or [])
    lines = []
    for si in sis[:max_items]:
        try:
            pname = si.product.name if getattr(si, 'product', None) else 'Product'
        except Exception:
            pname = 'Product'
        q = float(si.quantity or 0)
        lines.append(f"{q:g}× {pname}")
    if len(sis) > max_items:
        lines.append(f"... +{len(sis) - max_items} more")
    return ', '.join(lines) if lines else '—'


def _sh_serialize_row(session, ff, sale):
    """
    One list row: ff+sale (linked), ff-only (orphan POS order), or sale-only (retail).
    Transaction ID matches PyQt: FastFoodOrder.id for fast food, Sale.id for retail.
    """
    if ff:
        cust_name = ff.customer.name if getattr(ff, 'customer', None) else (
            (ff.customer_name or '').strip() or 'Walk-in Customer'
        )
        items = list(getattr(ff, 'order_items', None) or [])
        n_items = len(items)
        customer_text = f'{cust_name} 🛍️ {n_items} items'
        dt = ff.created_at
        total = float(ff.total_amount or 0)
        disc = _sh_discount_amount(None, ff)
        status = _sh_status_display(ff)
        return {
            'transaction_id': ff.id,
            'type': 'fast_food',
            'type_label': '🍕 Fast Food',
            'customer': customer_text,
            'items': _oh_items_text(ff),
            'date': dt.isoformat() if dt else None,
            'total_amount': total,
            'discount': disc,
            'status': status,
            'view_fast_food_id': ff.id,
            'view_sale_id': sale.id if sale else None,
        }

    if sale:
        cust_name = sale.customer.name if getattr(sale, 'customer', None) else 'Walk-in Customer'
        items = list(getattr(sale, 'sale_items', None) or [])
        n_items = len(items)
        customer_text = f'{cust_name} {n_items} items'
        dt = sale.sale_date
        total = float(sale.total_amount or 0)
        disc = _sh_discount_amount(sale, None)
        return {
            'transaction_id': sale.id,
            'type': 'sale',
            'type_label': '🛒 Sale',
            'customer': customer_text,
            'items': _sh_items_text_sale(sale),
            'date': dt.isoformat() if dt else None,
            'total_amount': total,
            'discount': disc,
            'status': 'Completed',
            'view_fast_food_id': None,
            'view_sale_id': sale.id,
        }
    return None


def _sh_ff_eager_options():
    from sqlalchemy.orm import joinedload
    from models import FastFoodOrder, FastFoodOrderItem

    return (
        joinedload(FastFoodOrder.customer),
        joinedload(FastFoodOrder.order_items).joinedload(FastFoodOrderItem.fast_food_menu_item),
    )


def _sh_batch_sales_for_orders(session, orders):
    """One query for linked Sale rows — avoids N+1 per order."""
    from models import Sale

    nums = [o.order_number for o in orders if getattr(o, 'order_number', None)]
    if not nums:
        return {}
    rows = session.query(Sale).filter(Sale.fast_food_order_number.in_(nums)).all()
    return {s.fast_food_order_number: s for s in rows if s.fast_food_order_number}


def _sh_fetch_page(session, page, per_page):
    """
    PyQt SaleHistoryForm parity: completed/ready fast food orders, newest first.
    DB-level count + page slice (does not load thousands of rows per request).
    """
    from models import FastFoodOrder

    ff_ok = ['completed', 'ready']
    base = session.query(FastFoodOrder).filter(FastFoodOrder.order_status.in_(ff_ok))
    total = base.count()
    total_pages = max(1, (total + per_page - 1) // per_page) if total else 1
    page = min(max(1, page), total_pages)

    orders = (
        base.options(*_sh_ff_eager_options())
        .order_by(FastFoodOrder.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    sales_map = _sh_batch_sales_for_orders(session, orders)
    merged = [(o, sales_map.get(o.order_number)) for o in orders]
    return merged, total, page, total_pages


def _sh_search_transactions(session, term, page=1, per_page=100):
    """PyQt SaleHistoryForm.search_sale: FF order ID or customer name (paginated)."""
    from models import FastFoodOrder, Customer

    term = (term or '').strip()
    if not term:
        return [], 0, 1, 1
    ff_ok = ['completed', 'ready']

    if term.isdigit():
        n = int(term)
        ff = (
            session.query(FastFoodOrder)
            .options(*_sh_ff_eager_options())
            .filter(FastFoodOrder.id == n, FastFoodOrder.order_status.in_(ff_ok))
            .first()
        )
        if not ff:
            return [], 0, 1, 1
        sales_map = _sh_batch_sales_for_orders(session, [ff])
        return [(ff, sales_map.get(ff.order_number))], 1, 1, 1

    like = f'%{term}%'
    base = (
        session.query(FastFoodOrder)
        .join(Customer, FastFoodOrder.customer_id == Customer.id)
        .filter(Customer.name.ilike(like), FastFoodOrder.order_status.in_(ff_ok))
    )
    total = base.count()
    total_pages = max(1, (total + per_page - 1) // per_page) if total else 1
    page = min(max(1, page), total_pages)

    ff_name = (
        base.options(*_sh_ff_eager_options())
        .order_by(FastFoodOrder.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    sales_map = _sh_batch_sales_for_orders(session, ff_name)
    merged = [(f, sales_map.get(f.order_number)) for f in ff_name]
    return merged, total, page, total_pages


def get_nav_categories():
    """Same order and structure as PyQt main_window"""
    return {
        "Main": ["Dashboard", "Fast Food Orders", "CashBook", "Accounts"],
        "Records": ["Sales History", "CashBook History"],
        "Fast Food": ["Menu Management", "Ingredients & Stock"],
        "Finance": ["Payments", "Dilay Profits", "Banks", "Expense"],
        "Management": ["User Management", "Business Details", "Employee Management", "Backup Settings", "Expirary", "Purchase Orders", "Reports"],
        "System": ["Logout"],
    }


def get_nav_icon_map():
    """Emoji icons per nav label (sidebar presentation)."""
    return {
        "Dashboard": "📊",
        "Fast Food Orders": "🍔",
        "CashBook": "📒",
        "Accounts": "👥",
        "Sales History": "📈",
        "CashBook History": "📑",
        "Menu Management": "🥗",
        "Ingredients & Stock": "🥬",
        "Payments": "💳",
        "Dilay Profits": "📉",
        "Banks": "🏦",
        "Expense": "🧾",
        "User Management": "👤",
        "Business Details": "🏢",
        "Employee Management": "👔",
        "Backup Settings": "💾",
        "Expirary": "📅",
        "Purchase Orders": "📦",
        "Reports": "📋",
        "Logout": "🚪",
    }


def get_nav_url_map():
    """Map display names to route endpoints"""
    return {
        "Dashboard": "main.dashboard",
        "Fast Food Orders": "main.orders",
        "CashBook": "main.cashbook",
        "Accounts": "main.customers",
        "Sales History": "main.sales_history",
        "CashBook History": "main.cashbook_history",
        "Menu Management": "main.menu",
        "Ingredients & Stock": "main.ingredients",
        "Payments": "main.payments",
        "Dilay Profits": "main.profits",
        "Banks": "main.banks",
        "Expense": "main.expense",
        "User Management": "main.users",
        "Business Details": "main.company",
        "Employee Management": "main.employees",
        "Backup Settings": "main.backup",
        "Expirary": "main.expirary",
        "Purchase Orders": "main.purchase_orders",
        "Reports": "main.reports",
    }


def inject_nav():
    """Context processor - only add nav when we have a request (avoids errors on 404 etc)"""
    try:
        return {
            'nav_categories': get_nav_categories(),
            'nav_url_map': get_nav_url_map(),
            'nav_icon_map': get_nav_icon_map(),
        }
    except Exception:
        return {'nav_categories': {}, 'nav_url_map': {}, 'nav_icon_map': {}}


def get_register_required_views():
    return {"Fast Food Orders", "Menu Management", "Ingredients & Stock", "Accounts", "Payments", "Expense", "Purchase Orders", "Employee Management"}


def _dashboard_period_bounds(tf):
    """
    Local calendar date range (Asia/Karachi) + wide end date for clock skew.

    Uses DATE comparisons in SQL (cast) so MySQL DATETIME vs Python timezone-aware
    mismatch does not drop rows (common cause of an all-zero dashboard).
    """
    from models import LOCAL_TIMEZONE
    from datetime import date as date_cls

    today = datetime.now(LOCAL_TIMEZONE).date()
    # Allow rows dated up to ~1 year in the future (bad PC clock / test data)
    future_cap = today + timedelta(days=365)

    def extend_end(d):
        return max(d, future_cap)

    if tf == '0':
        start_d = today
        end_d = extend_end(today)
    elif tf in ('2', '3', '4', '7'):
        days = int(tf)
        start_d = today - timedelta(days=days - 1)
        end_d = extend_end(today)
    elif tf == 'month':
        start_d = today.replace(day=1)
        end_d = extend_end(today)
    elif tf == '3m':
        start_d = today - timedelta(days=90)
        end_d = extend_end(today)
    elif tf == '6m':
        start_d = today - timedelta(days=180)
        end_d = extend_end(today)
    elif tf == 'year':
        start_d = date_cls(today.year, 1, 1)
        end_d = extend_end(today)
    else:
        start_d = today - timedelta(days=6)
        end_d = extend_end(today)

    # Keep naive datetimes for recent_sales / display (local wall time)
    start_dt = datetime.combine(start_d, dt_time.min)
    end_dt = datetime.combine(end_d, dt_time(23, 59, 59, 999999))
    return start_d, end_d, start_dt, end_dt


def _dashboard_recent_rows(session, start_d, end_d, limit=8):
    """Recent activity: retail Sale rows plus FastFoodOrder rows that have no linked Sale (deduped)."""
    from sqlalchemy.orm import joinedload
    from models import FastFoodOrder, Sale

    sale_rows = (
        session.query(Sale)
        .options(joinedload(Sale.customer))
        .filter(Sale.sale_date.isnot(None))
        .filter(cast(Sale.sale_date, Date).between(start_d, end_d))
        .order_by(Sale.sale_date.desc())
        .limit(limit * 2)
        .all()
    )
    linked = {s.fast_food_order_number for s in sale_rows if s.fast_food_order_number}
    ff_q = (
        session.query(FastFoodOrder)
        .options(joinedload(FastFoodOrder.customer))
        .filter(
            cast(FastFoodOrder.created_at, Date).between(start_d, end_d),
            FastFoodOrder.order_status != 'cancelled',
        )
    )
    if linked:
        ff_q = ff_q.filter(~FastFoodOrder.order_number.in_(linked))
    ff_rows = ff_q.order_by(FastFoodOrder.created_at.desc()).limit(limit * 2).all()
    merged = []
    for s in sale_rows:
        cust = s.customer.name if s.customer else 'Walk-in'
        merged.append(
            (
                s.sale_date,
                {
                    'id': s.id,
                    'customer': cust,
                    'amount': f"RS {s.total_amount:,.2f}",
                    'date': s.sale_date.strftime('%Y-%m-%d %H:%M'),
                },
            )
        )
    for o in ff_rows:
        cust = o.customer.name if o.customer else ((o.customer_name or '').strip() or 'Walk-in')
        merged.append(
            (
                o.created_at,
                {
                    'id': o.id,
                    'customer': cust,
                    'amount': f"RS {o.total_amount:,.2f}",
                    'date': o.created_at.strftime('%Y-%m-%d %H:%M'),
                },
            )
        )
    merged.sort(key=lambda x: x[0], reverse=True)
    return [x[1] for x in merged[:limit]]


def _dashboard_ff_period_filter(start_d, end_d):
    """Date-bounded fast food orders (non-cancelled) — same basis as Fast Food Orders view."""
    from models import FastFoodOrder

    return (
        cast(FastFoodOrder.created_at, Date).between(start_d, end_d),
        FastFoodOrder.order_status != 'cancelled',
    )


def _dashboard_top_selling_items(session, start_d, end_d, limit=10):
    """
    Top sellers from fast food order line items (menu + deals/custom bucket).
    Matches how the restaurant actually sells via Fast Food Orders.
    """
    from models import FastFoodOrder, FastFoodOrderItem, FastFoodMenuItem

    ff_dates, ff_open = _dashboard_ff_period_filter(start_d, end_d)
    item_name = func.coalesce(FastFoodMenuItem.name, literal('Combo / Deal'))
    rows = (
        session.query(
            item_name.label('product_name'),
            func.sum(FastFoodOrderItem.quantity).label('qty'),
            func.sum(FastFoodOrderItem.total_price).label('tot'),
        )
        .join(FastFoodOrder, FastFoodOrderItem.order_id == FastFoodOrder.id)
        .outerjoin(FastFoodMenuItem, FastFoodOrderItem.fast_food_menu_item_id == FastFoodMenuItem.id)
        .filter(ff_dates, ff_open)
        .group_by(item_name)
        .order_by(func.sum(FastFoodOrderItem.quantity).desc())
        .limit(limit)
        .all()
    )
    return [
        {
            'product_name': r[0],
            'quantity_sold': int(r[1] or 0),
            'total_sales': f"RS {float(r[2] or 0):,.2f}",
        }
        for r in rows
    ]


def _dashboard_sales_chart(session, start_d, end_d, tf):
    """
    Daily fast-food sales chart (FastFoodOrder totals).
    Fills missing days with zero so the line always spans the selected period.
    """
    from models import FastFoodOrder, LOCAL_TIMEZONE

    ff_dates, ff_open = _dashboard_ff_period_filter(start_d, end_d)
    by_day = defaultdict(float)
    chart_ff = (
        session.query(
            func.date_format(FastFoodOrder.created_at, '%Y-%m-%d'),
            func.sum(FastFoodOrder.total_amount),
        )
        .filter(ff_dates, ff_open)
        .group_by(func.date_format(FastFoodOrder.created_at, '%Y-%m-%d'))
        .all()
    )
    for d, v in chart_ff:
        if d:
            by_day[str(d)] += float(v or 0)

    today = datetime.now(LOCAL_TIMEZONE).date()
    fill_end = min(end_d, today)
    cur = start_d
    while cur <= fill_end:
        by_day.setdefault(cur.isoformat(), 0.0)
        cur += timedelta(days=1)

    chart_labels = sorted(by_day.keys())
    chart_values = [by_day[k] for k in chart_labels]
    return chart_labels, chart_values


@main_bp.route('/api/dashboard')
@login_required
def api_dashboard():
    """JSON API for dashboard KPIs and charts"""
    try:
        from models import Sale, SaleItem, PurchaseOrder, Product, Customer, FastFoodOrder, FastFoodMenuItem
        session = __import__('models').SessionLocal()
        try:
            tf = request.args.get('timeframe', '7')
            start_d, end_d, _start_dt, _end_dt = _dashboard_period_bounds(tf)

            def _sale_in_period():
                return cast(Sale.sale_date, Date).between(start_d, end_d)

            def _ff_in_period():
                return cast(FastFoodOrder.created_at, Date).between(start_d, end_d)

            def _po_in_period():
                return cast(PurchaseOrder.order_date, Date).between(start_d, end_d)

            # Traditional sales
            trad_sales = session.query(func.sum(Sale.total_amount)).filter(
                _sale_in_period(), Sale.fast_food_order_number.is_(None)
            ).scalar() or 0
            # Fast food sales
            ff_sales = session.query(func.sum(FastFoodOrder.total_amount)).filter(
                _ff_in_period(),
                FastFoodOrder.order_status != 'cancelled',
            ).scalar() or 0
            total_sales = float(trad_sales) + float(ff_sales)

            total_purchases = float(session.query(func.sum(PurchaseOrder.total_cost)).filter(
                _po_in_period()
            ).scalar() or 0)
            n_prod = session.query(func.count(Product.id)).scalar() or 0
            n_menu = session.query(func.count(FastFoodMenuItem.id)).scalar() or 0
            total_products = int(n_prod + n_menu)

            trad_disc = session.query(func.sum(Sale.discount)).filter(
                _sale_in_period(), Sale.fast_food_order_number.is_(None)
            ).scalar() or 0
            ff_disc = session.query(func.sum(FastFoodOrder.discount_amount)).filter(
                _ff_in_period(),
                FastFoodOrder.order_status != 'cancelled',
            ).scalar() or 0
            total_discounts = float(trad_disc) + float(ff_disc)

            # Top sellers: fast food menu line items (primary POS flow)
            top_products = _dashboard_top_selling_items(session, start_d, end_d, limit=10)

            # Top customers
            top_cust = session.query(Customer.name, func.sum(Sale.total_amount), func.count(Sale.id)).join(
                Sale, Sale.customer_id == Customer.id
            ).filter(_sale_in_period()).group_by(Customer.id).order_by(
                func.sum(Sale.total_amount).desc()
            ).limit(10).all()
            top_customers = [{'customer_name': c[0], 'total_purchases': f"RS {float(c[1] or 0):,.2f}", 'number_of_purchases': c[2]} for c in top_cust]

            recent_sales = _dashboard_recent_rows(session, start_d, end_d, limit=8)

            # Recent purchases
            recent_po = session.query(PurchaseOrder).filter(_po_in_period()).order_by(
                PurchaseOrder.order_date.desc()
            ).limit(8).all()
            recent_purchases = [{'id': p.id, 'vendor': (p.customer.name if p.customer else 'N/A'), 'cost': f"RS {p.total_cost:,.2f}", 'date': p.order_date.strftime('%Y-%m-%d %H:%M')} for p in recent_po]

            # Chart: fast food order totals by day (aligned with Fast Food Orders view)
            chart_labels, chart_values = _dashboard_sales_chart(session, start_d, end_d, tf)

            return jsonify({
                'total_sales': total_sales, 'total_purchases': total_purchases,
                'total_products': total_products, 'total_discounts': total_discounts,
                'top_products': top_products, 'top_customers': top_customers,
                'recent_sales': recent_sales, 'recent_purchases': recent_purchases,
                'chart_labels': chart_labels, 'chart_values': chart_values
            })
        finally:
            session.close()
    except Exception as e:
        return jsonify({'error': str(e), 'total_sales': 0, 'total_purchases': 0, 'total_products': 0, 'total_discounts': 0,
                        'top_products': [], 'top_customers': [], 'recent_sales': [], 'recent_purchases': [], 'chart_labels': [], 'chart_values': []})


@main_bp.route('/api/register-status')
@login_required
def api_register_status():
    """Whether the register is open; optional session summary + suggested opening float (last close)."""
    try:
        from models import RegisterSession, RegisterSessionStatus, SessionLocal
        session = SessionLocal()
        try:
            reg = session.query(RegisterSession).filter(
                RegisterSession.status == RegisterSessionStatus.open
            ).first()
            if not reg:
                last = (
                    session.query(RegisterSession)
                    .filter(RegisterSession.status == RegisterSessionStatus.closed)
                    .order_by(RegisterSession.closing_time.desc())
                    .first()
                )
                sug = float(last.closing_cash or 0) if last else 0.0
                return jsonify({
                    'ok': True,
                    'open': False,
                    'session': None,
                    'suggested_opening_cash': sug,
                })
            return jsonify({
                'ok': True,
                'open': True,
                'session': {
                    'id': reg.id,
                    'opening_cash': float(reg.opening_cash or 0),
                    'opening_time': reg.opening_time.isoformat() if reg.opening_time else None,
                },
                'suggested_opening_cash': float(reg.opening_cash or 0),
            })
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'open': is_register_open(), 'error': str(e)})


def _sale_matches_register_session(rid):
    """Match sales linked to register session (ORM + legacy register_id)."""
    from models import Sale
    from sqlalchemy import or_, and_

    return or_(
        Sale.register_session_id == rid,
        and_(Sale.register_session_id.is_(None), Sale.register_id == rid),
    )


def _sync_register_session_desktop(session, reg):
    """
    Recompute register_sessions columns like POS RegisterView.refresh_all_details
    (cash sales = sum Sale.received_amount, credit via CreditTransaction, purchases, bank tx, etc.).
    """
    from models import (
        Sale,
        Expense,
        CreditTransaction,
        BankTransaction,
        SalaryPayment,
        PurchaseOrder,
    )
    from sqlalchemy import func, or_

    rid = reg.id
    sale_for_reg = _sale_matches_register_session(rid)

    sales = session.query(Sale).filter(sale_for_reg).all()
    reg.total_cash_sales = sum(float(s.received_amount or 0) for s in sales)

    ct_sale = (
        session.query(CreditTransaction)
        .filter(CreditTransaction.register_id == rid, CreditTransaction.via == 'sale')
        .all()
    )
    reg.total_credit_sales = sum(float(x.amount or 0) for x in ct_sale)
    reg.total_sales = float(reg.total_cash_sales or 0) + float(reg.total_credit_sales or 0)

    bt_sale = (
        session.query(BankTransaction)
        .filter(BankTransaction.register_id == rid, BankTransaction.via == 'sale')
        .all()
    )
    reg.bank_transfer_sales = sum(float(x.amount or 0) for x in bt_sale)

    ex_rows = (
        session.query(Expense)
        .filter(or_(Expense.register_id == rid, Expense.register_session_id == rid))
        .all()
    )
    reg.total_expenses = sum(float(x.amount or 0) for x in ex_rows)

    ret_sum = (
        session.query(func.coalesce(func.sum(Sale.total_amount), 0))
        .filter(sale_for_reg, Sale.is_return == True)  # noqa: E712
        .scalar()
        or 0
    )
    reg.return_amount = abs(float(ret_sum))

    sp = session.query(SalaryPayment).filter(SalaryPayment.register_id == rid).all()
    reg.salary_paid = sum(float(x.amount or 0) for x in sp)

    bt_sal = (
        session.query(BankTransaction)
        .filter(BankTransaction.register_id == rid, BankTransaction.via == 'salary')
        .all()
    )
    reg.bank_transfer_purchase = -sum(float(x.amount or 0) for x in bt_sal)

    ct_hard = (
        session.query(CreditTransaction)
        .filter(CreditTransaction.register_id == rid, CreditTransaction.via == 'hard')
        .all()
    )
    reg.hard_cash_received_from_customer = -sum(float(x.amount or 0) for x in ct_hard)

    ct_bs = (
        session.query(CreditTransaction)
        .filter(CreditTransaction.register_id == rid, CreditTransaction.via == 'bankss')
        .all()
    )
    reg.credid_from_bank = -sum(float(x.amount or 0) for x in ct_bs)

    ct_cu = (
        session.query(CreditTransaction)
        .filter(CreditTransaction.register_id == rid, CreditTransaction.via == 'customer')
        .all()
    )
    reg.credit_via_manually = sum(float(x.amount or 0) for x in ct_cu)

    bt_po = (
        session.query(BankTransaction)
        .filter(BankTransaction.register_id == rid, BankTransaction.via == 'purchase')
        .all()
    )
    reg.amount_paid_to_vendors = -sum(float(x.amount or 0) for x in bt_po)

    pos_cash = (
        session.query(PurchaseOrder)
        .filter(PurchaseOrder.register_id == rid, PurchaseOrder.via == 'cash')
        .all()
    )
    reg.hard_cash_paid_to_vendors = sum(float(x.cash_paid or 0) for x in pos_cash)
    total_cost_c = sum(float(x.total_cost or 0) for x in pos_cash)
    total_paid_c = sum(float(x.cash_paid or 0) for x in pos_cash)
    reg.credit_purchase = total_cost_c - total_paid_c

    reg.total_purchases = (
        float(reg.hard_cash_paid_to_vendors or 0)
        + float(reg.credit_purchase or 0)
        + float(reg.amount_paid_to_vendors or 0)
    )

    bt_all = session.query(BankTransaction).filter(BankTransaction.register_id == rid).all()
    reg.bank_paid_for_purchases = sum(float(x.amount or 0) for x in bt_all)

    btc = (
        session.query(BankTransaction)
        .filter(BankTransaction.register_id == rid, BankTransaction.via == 'customer')
        .all()
    )
    reg.received_credit_from_customer = sum(float(x.amount or 0) for x in btc)

    bt_add = (
        session.query(BankTransaction)
        .filter(BankTransaction.register_id == rid, BankTransaction.via == 'add')
        .all()
    )
    reg.manually_add_bnked = sum(float(x.amount or 0) for x in bt_add)

    bt_recv = (
        session.query(BankTransaction)
        .filter(BankTransaction.register_id == rid, BankTransaction.via == 'receive')
        .all()
    )
    reg.manually_add_bank = -sum(float(x.amount or 0) for x in bt_recv)

    opening = float(reg.opening_cash or 0)
    cash_sales = float(reg.total_cash_sales or 0)
    returns_total = float(reg.return_amount or 0)
    expenses = float(reg.total_expenses or 0)
    bank_transfer_sales = float(reg.bank_transfer_sales or 0)
    salary_paids = float(reg.salary_paid or 0) - float(reg.bank_transfer_purchase or 0)
    cas_received = float(reg.hard_cash_received_from_customer or 0)
    credit_manually = float(reg.credit_via_manually or 0)
    purchase_by_cash = float(reg.hard_cash_paid_to_vendors or 0)
    total_last = purchase_by_cash
    reg.closing_cash = (
        opening
        + cas_received
        + cash_sales
        - returns_total
        - expenses
        - bank_transfer_sales
        - salary_paids
        - total_last
        - credit_manually
    )
    session.add(reg)


def _register_detail_dict(reg):
    """JSON shape for CashBook UI (desktop field names)."""
    return {
        'register_id': reg.id,
        'opening_date': reg.opening_time.strftime('%Y-%m-%d %H:%M:%S') if reg.opening_time else '',
        'opening_cash': float(reg.opening_cash or 0),
        'expenses': float(reg.total_expenses or 0),
        'cash_sales': float(reg.total_cash_sales or 0),
        'credit_sales': float(reg.total_credit_sales or 0),
        'bank_transfer_sales': float(reg.bank_transfer_sales or 0),
        'total_sales': float(reg.total_sales or 0),
        'return_sales': float(reg.return_amount or 0),
        'salary_paid': float(reg.salary_paid or 0),
        'manually_pay_from_banks': float(reg.manually_add_bank or 0),
        'manually_add_in_banks': float(reg.manually_add_bnked or 0),
        'credit_receive_sale_via_bank': float(reg.credid_from_bank or 0),
        'credit_add_manually': float(reg.credit_via_manually or 0),
        'banks_transfer_salary': float(reg.bank_transfer_purchase or 0),
        'banks_total_amount': float(reg.bank_paid_for_purchases or 0),
        'received_via_bank_from_customer': float(reg.received_credit_from_customer or 0),
        'hard_cash_received_from_customer': float(reg.hard_cash_received_from_customer or 0),
        'bank_transfer_purchases': float(reg.amount_paid_to_vendors or 0),
        'hard_cash_purchases': float(reg.hard_cash_paid_to_vendors or 0),
        'total_purchase': float(reg.total_purchases or 0),
        'credit_purchases': float(reg.credit_purchase or 0),
        'closing_balance': float(reg.closing_cash or 0),
    }


def _aggregate_register_close(session, reg):
    """Persist desktop-parity totals; register row is fully updated by _sync_register_session_desktop."""
    _sync_register_session_desktop(session, reg)
    session.flush()
    return {
        'total_cash_sales': float(reg.total_cash_sales or 0),
        'total_credit_sales': float(reg.total_credit_sales or 0),
        'total_sales': float(reg.total_sales or 0),
        'total_expenses': float(reg.total_expenses or 0),
        'return_amount': float(reg.return_amount or 0),
        'closing_cash': float(reg.closing_cash or 0),
        'net_balance': float(reg.closing_cash or 0),
    }


@main_bp.route('/api/register/open', methods=['POST'])
@login_required
def api_register_open():
    """Open a new register session (same rules as desktop CashBook)."""
    try:
        from models import RegisterSession, RegisterSessionStatus, SessionLocal, get_local_time
        data = request.get_json() or {}
        try:
            opening_cash = float(data.get('opening_cash', 0))
        except (TypeError, ValueError):
            return jsonify({'ok': False, 'error': 'Invalid opening cash amount.'}), 400

        session = SessionLocal()
        try:
            if session.query(RegisterSession).filter(
                RegisterSession.status == RegisterSessionStatus.open
            ).first():
                return jsonify({'ok': False, 'error': 'A register session is already open.'}), 400

            now = get_local_time()
            reg = RegisterSession(
                status=RegisterSessionStatus.open,
                opening_time=now,
                opening_cash=opening_cash,
                closing_cash=opening_cash,
                return_amount=0.0,
                user_id=current_user.id,
            )
            session.add(reg)
            session.commit()
            session.refresh(reg)
            return jsonify({
                'ok': True,
                'session': {
                    'id': reg.id,
                    'opening_cash': float(reg.opening_cash or 0),
                    'opening_time': reg.opening_time.isoformat() if reg.opening_time else None,
                },
            })
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/register/close', methods=['POST'])
@login_required
def api_register_close():
    """Close the current open register session and persist aggregates (no PDF in web)."""
    try:
        from models import RegisterSession, RegisterSessionStatus, SessionLocal, get_local_time
        session = SessionLocal()
        try:
            reg = session.query(RegisterSession).filter(
                RegisterSession.status == RegisterSessionStatus.open
            ).first()
            if not reg:
                return jsonify({'ok': False, 'error': 'No open register session to close.'}), 400

            totals = _aggregate_register_close(session, reg)
            reg.status = RegisterSessionStatus.closed
            reg.closing_time = get_local_time()
            reg.closing_cash = totals['closing_cash']
            reg.total_cash_sales = totals['total_cash_sales']
            reg.total_credit_sales = totals['total_credit_sales']
            reg.total_sales = totals['total_sales']
            reg.total_expenses = totals['total_expenses']
            reg.return_amount = totals['return_amount']
            reg.net_balance = totals['net_balance']
            detail_snapshot = _register_detail_dict(reg)
            session.commit()
            return jsonify({
                'ok': True,
                'totals': totals,
                'detail': detail_snapshot,
                'register_id': reg.id,
            })
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/register/detail')
@login_required
def api_register_detail():
    """Full CashBook figures (POS RegisterView parity); recalculates and persists aggregates for open session."""
    try:
        from models import RegisterSession, RegisterSessionStatus, SessionLocal
        session = SessionLocal()
        try:
            reg = (
                session.query(RegisterSession)
                .filter(RegisterSession.status == RegisterSessionStatus.open)
                .first()
            )
            if not reg:
                return jsonify({'ok': True, 'open': False, 'detail': None})
            _sync_register_session_desktop(session, reg)
            session.commit()
            session.refresh(reg)
            return jsonify(
                {'ok': True, 'open': True, 'detail': _register_detail_dict(reg)}
            )
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/')
def index():
    featured_items = []
    try:
        from models import FastFoodMenuItem, SessionLocal
        session = SessionLocal()
        items = session.query(FastFoodMenuItem).filter_by(is_available=True).limit(6).all()
        for m in items:
            has_img = bool((getattr(m, 'image_path', None) or getattr(m, 'thumbnail_path', None) or '').strip())
            featured_items.append({
                'id': m.id,
                'name': m.name,
                'description': getattr(m, 'description', '') or '',
                'price': float(m.base_price),
                'image_url': url_for('main.api_ff_image', item_id=m.id) if has_img else None
            })
        session.close()
    except Exception as e:
        pass
    return render_template('index.html', featured_items=featured_items)


@main_bp.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')


@main_bp.route('/orders')
@login_required
def orders():
    if not is_register_open():
        flash('The cash register must be open to access Fast Food Orders.', 'warning')
        return redirect(url_for('main.dashboard'))
    return render_template('orders.html')


# ---- Fast Food Order APIs (same data as POS Restaurant) ----
@main_bp.route('/api/fast-food/categories')
@login_required
def api_ff_categories():
    try:
        from models import FastFoodCategory, SessionLocal
        session = SessionLocal()
        cats = session.query(FastFoodCategory).order_by(FastFoodCategory.name).all()
        data = [{'id': c.id, 'name': c.name} for c in cats]
        session.close()
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@main_bp.route('/api/fast-food/menu')
@login_required
def api_ff_menu():
    try:
        from models import FastFoodMenuItem, FastFoodSize, FastFoodCategory, SessionLocal
        from sqlalchemy import or_
        session = SessionLocal()
        search = request.args.get('search', '').strip()
        category_id = request.args.get('category_id', type=int) or None
        page = max(1, request.args.get('page', 1, type=int))
        per_page = min(50, max(20, request.args.get('per_page', 50, type=int)))
        offset = (page - 1) * per_page

        q = session.query(FastFoodMenuItem).filter_by(is_available=True)
        if category_id:
            q = q.filter(FastFoodMenuItem.category_id == category_id)
        if search:
            like = f'%{search}%'
            if hasattr(FastFoodMenuItem, 'description'):
                q = q.filter(or_(FastFoodMenuItem.name.ilike(like), FastFoodMenuItem.description.ilike(like)))
            else:
                q = q.filter(FastFoodMenuItem.name.ilike(like))

        total = q.count()
        items = q.order_by(FastFoodMenuItem.id.asc()).offset(offset).limit(per_page).all()

        result = []
        for m in items:
            sizes_q = session.query(FastFoodSize).filter_by(fast_food_menu_item_id=m.id)
            if hasattr(FastFoodSize, 'is_available'):
                sizes_q = sizes_q.filter_by(is_available=True)
            sizes = sizes_q.all()
            if sizes:
                size_list = [{'id': s.id, 'name': s.size_name, 'price': float(s.base_price)} for s in sizes]
            else:
                size_list = [{'id': None, 'name': 'Standard', 'price': float(m.base_price)}]
            has_img = bool((getattr(m, 'image_path', None) or getattr(m, 'thumbnail_path', None) or '').strip())
            result.append({
                'id': m.id, 'name': m.name, 'description': getattr(m, 'description', '') or '',
                'base_price': float(m.base_price), 'sizes': size_list,
                'category': m.category.name if m.category else '',
                'not_discounted': bool(getattr(m, 'not_discounted', False)),
                'image_url': url_for('main.api_ff_image', item_id=m.id) if has_img else ''
            })
        session.close()
        return jsonify({'items': result, 'total': total, 'page': page, 'per_page': per_page})
    except Exception as e:
        return jsonify({'error': str(e), 'items': [], 'total': 0}), 500


@main_bp.route('/api/fast-food/image/<int:item_id>')
@login_required
def api_ff_image(item_id):
    """Serve menu item image - resolves path from DB and serves file if it exists"""
    try:
        from models import FastFoodMenuItem, SessionLocal
        session = SessionLocal()
        item = session.query(FastFoodMenuItem).filter_by(id=item_id).first()
        session.close()
        if not item:
            return '', 404
        img_path = (getattr(item, 'image_path', None) or getattr(item, 'thumbnail_path', None) or '').strip()
        if not img_path:
            return '', 404
        # Support both:
        # - web uploads under flask_pos/app/static/uploads/...
        # - legacy absolute paths
        # - legacy relative paths under POSRESTURANT/
        if img_path.startswith('uploads/'):
            full_path = os.path.join(current_app.root_path, 'static', img_path)
        elif img_path.startswith('static/'):
            full_path = os.path.join(current_app.root_path, img_path)
        elif os.path.isabs(img_path):
            full_path = img_path
        else:
            pos_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'POSRESTURANT'))
            full_path = os.path.normpath(os.path.join(pos_root, img_path))
        if os.path.isfile(full_path):
            ext = os.path.splitext(full_path)[1].lower()
            mime = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.gif': 'image/gif', '.webp': 'image/webp'}.get(ext, 'image/jpeg')
            return send_file(full_path, mimetype=mime)
        return '', 404
    except Exception:
        return '', 404


@main_bp.route('/api/fast-food/deals')
@login_required
def api_ff_deals():
    try:
        from models import FastFoodDeal, FastFoodDealItem, FastFoodMenuItem, SessionLocal
        session = SessionLocal()
        deals = session.query(FastFoodDeal).filter(FastFoodDeal.is_active == True).order_by(FastFoodDeal.name).all()
        data = []
        for d in deals:
            items = session.query(FastFoodDealItem).filter_by(deal_id=d.id).all()
            item_names = []
            for di in items:
                if di.fast_food_menu_item:
                    item_names.append(f"{di.quantity}x {di.fast_food_menu_item.name}")
            data.append({
                'id': d.id, 'name': d.name, 'deal_price': float(getattr(d, 'deal_price', d.original_price or 0)),
                'original_price': float(getattr(d, 'original_price', 0)),
                'discount_percentage': float(getattr(d, 'discount_percentage', 0)),
                'items': item_names
            })
        session.close()
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def _deal_image_url(deal_id):
    """URL to serve deal thumbnail if present."""
    return url_for('main.api_deal_management_image', deal_id=deal_id)


@main_bp.route('/api/deals-management/deal-image/<int:deal_id>')
@login_required
def api_deal_management_image(deal_id):
    try:
        from models import FastFoodDeal, SessionLocal
        session = SessionLocal()
        try:
            d = session.query(FastFoodDeal).filter_by(id=deal_id).first()
            if not d:
                return '', 404
            img_path = (getattr(d, 'thumbnail_path', None) or getattr(d, 'image_path', None) or '').strip()
            if not img_path:
                return '', 404
            if img_path.startswith('uploads/'):
                full_path = os.path.join(current_app.root_path, 'static', img_path)
            elif img_path.startswith('static/'):
                full_path = os.path.join(current_app.root_path, img_path)
            elif os.path.isabs(img_path):
                full_path = img_path
            else:
                pos_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'POSRESTURANT'))
                full_path = os.path.normpath(os.path.join(pos_root, img_path))
            if os.path.isfile(full_path):
                ext = os.path.splitext(full_path)[1].lower()
                mime = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.gif': 'image/gif', '.webp': 'image/webp'}.get(ext, 'image/jpeg')
                return send_file(full_path, mimetype=mime)
            return '', 404
        finally:
            session.close()
    except Exception:
        return '', 404


@main_bp.route('/api/deals-management/deals', methods=['GET'])
@login_required
def api_dm_deals_list():
    """All deals (active + inactive) for management grid."""
    try:
        from models import FastFoodDeal, FastFoodDealItem, FastFoodMenuItem, SessionLocal
        from sqlalchemy.orm import joinedload
        session = SessionLocal()
        try:
            deals = (
                session.query(FastFoodDeal)
                .options(joinedload(FastFoodDeal.deal_items).joinedload(FastFoodDealItem.fast_food_menu_item))
                .order_by(FastFoodDeal.id.desc())
                .all()
            )
            out = []
            for d in deals:
                parts = []
                for di in d.deal_items or []:
                    mn = di.fast_food_menu_item.name if di.fast_food_menu_item else 'Item'
                    parts.append(f"{di.quantity}x {mn} ({di.size or 'Std'})")
                has_img = bool((getattr(d, 'image_path', None) or getattr(d, 'thumbnail_path', None) or '').strip())
                out.append({
                    'id': d.id,
                    'name': d.name,
                    'description': (d.description or '')[:500],
                    'original_price': float(d.original_price or 0),
                    'deal_price': float(d.deal_price or 0),
                    'discount_percentage': float(d.discount_percentage or 0),
                    'is_active': bool(d.is_active),
                    'items_summary': ', '.join(parts),
                    'image_url': _deal_image_url(d.id) if has_img else '',
                })
            return jsonify({'ok': True, 'deals': out})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e), 'deals': []}), 500


@main_bp.route('/api/deals-management/menu-items', methods=['GET'])
@login_required
def api_dm_menu_items():
    """Menu items with sizes for deal builder (same DB as POS)."""
    try:
        from models import FastFoodMenuItem, FastFoodSize, SessionLocal
        session = SessionLocal()
        try:
            items = session.query(FastFoodMenuItem).filter_by(is_available=True).order_by(FastFoodMenuItem.name).all()
            data = []
            for m in items:
                sizes = session.query(FastFoodSize).filter_by(
                    fast_food_menu_item_id=m.id, is_available=True
                ).order_by(FastFoodSize.base_price.asc()).all()
                sz_list = [{'size_name': s.size_name, 'base_price': float(s.base_price or 0)} for s in sizes]
                data.append({
                    'id': m.id,
                    'name': m.name,
                    'base_price': float(m.base_price or 0),
                    'sizes': sz_list,
                })
            return jsonify({'ok': True, 'items': data})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e), 'items': []}), 500


def _dm_unit_price_for_line(session, menu_item_id, size_name):
    from models import FastFoodMenuItem, FastFoodSize
    m = session.query(FastFoodMenuItem).filter_by(id=menu_item_id).first()
    if not m:
        return 0.0
    if size_name and size_name != 'Standard':
        sz = (
            session.query(FastFoodSize)
            .filter_by(fast_food_menu_item_id=m.id, size_name=size_name)
            .first()
        )
        if sz:
            return float(sz.base_price or 0)
    return float(m.base_price or 0)


@main_bp.route('/api/deals-management/deals/<int:deal_id>', methods=['GET'])
@login_required
def api_dm_deal_get(deal_id):
    """Single deal with line items for edit form."""
    try:
        from models import FastFoodDeal, FastFoodDealItem, SessionLocal
        from sqlalchemy.orm import joinedload
        session = SessionLocal()
        try:
            deal = (
                session.query(FastFoodDeal)
                .options(
                    joinedload(FastFoodDeal.deal_items).joinedload(
                        FastFoodDealItem.fast_food_menu_item
                    )
                )
                .filter_by(id=deal_id)
                .first()
            )
            if not deal:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            lines = []
            for di in deal.deal_items or []:
                mid = di.fast_food_menu_item_id
                sz = di.size or 'Standard'
                up = _dm_unit_price_for_line(session, mid, sz)
                lines.append({
                    'menu_item_id': mid,
                    'size': sz,
                    'quantity': int(di.quantity or 1),
                    'unit_price': up,
                })
            has_img = bool((getattr(deal, 'image_path', None) or getattr(deal, 'thumbnail_path', None) or '').strip())
            return jsonify({
                'ok': True,
                'deal': {
                    'id': deal.id,
                    'name': deal.name,
                    'description': deal.description or '',
                    'original_price': float(deal.original_price or 0),
                    'deal_price': float(deal.deal_price or 0),
                    'discount_percentage': float(deal.discount_percentage or 0),
                    'is_active': bool(deal.is_active),
                    'items': lines,
                    'image_url': _deal_image_url(deal.id) if has_img else '',
                },
            })
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/deals-management/deals', methods=['POST'])
@login_required
def api_dm_deals_create():
    try:
        from models import FastFoodDeal, FastFoodDealItem, SessionLocal
        data = request.get_json() or {}
        name = (data.get('name') or '').strip()
        if not name:
            return jsonify({'ok': False, 'error': 'Deal name required.'}), 400
        items_in = data.get('items') or []
        if not items_in:
            return jsonify({'ok': False, 'error': 'Add at least one item to the deal.'}), 400
        deal_price = float(data.get('deal_price') or 0)
        if deal_price <= 0:
            return jsonify({'ok': False, 'error': 'Valid deal price required.'}), 400
        original = 0.0
        for it in items_in:
            q = int(it.get('quantity') or 1)
            up = float(it.get('unit_price') or 0)
            original += q * up
        if deal_price >= original:
            return jsonify({'ok': False, 'error': 'Deal price must be less than the sum of item prices.'}), 400
        disc_pct = ((original - deal_price) / original) * 100.0 if original > 0 else 0.0
        session = SessionLocal()
        try:
            deal = FastFoodDeal(
                name=name,
                description=(data.get('description') or '').strip() or None,
                image_path=(data.get('image_path') or '').strip() or None,
                original_price=original,
                deal_price=deal_price,
                discount_percentage=disc_pct,
                is_active=True,
            )
            session.add(deal)
            session.flush()
            for it in items_in:
                mid = int(it.get('menu_item_id') or it.get('fast_food_menu_item_id') or 0)
                if not mid:
                    continue
                session.add(FastFoodDealItem(
                    deal_id=deal.id,
                    fast_food_menu_item_id=mid,
                    item_type='menu_item',
                    quantity=int(it.get('quantity') or 1),
                    size=(it.get('size') or 'Standard')[:20],
                ))
            session.commit()
            return jsonify({'ok': True, 'id': deal.id})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/deals-management/deals/<int:deal_id>', methods=['PUT'])
@login_required
def api_dm_deals_update(deal_id):
    try:
        from models import FastFoodDeal, FastFoodDealItem, SessionLocal
        data = request.get_json() or {}
        session = SessionLocal()
        try:
            deal = session.query(FastFoodDeal).filter_by(id=deal_id).first()
            if not deal:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            name = (data.get('name') or '').strip()
            if name:
                deal.name = name
            if 'description' in data:
                deal.description = (data.get('description') or '').strip() or None
            if 'image_path' in data:
                deal.image_path = (data.get('image_path') or '').strip() or None
            items_in = data.get('items')
            if items_in is not None:
                if not items_in:
                    return jsonify({'ok': False, 'error': 'Deal needs at least one item.'}), 400
                session.query(FastFoodDealItem).filter_by(deal_id=deal.id).delete()
                original = 0.0
                for it in items_in:
                    q = int(it.get('quantity') or 1)
                    up = float(it.get('unit_price') or 0)
                    original += q * up
                deal_price = float(data.get('deal_price') or deal.deal_price or 0)
                if deal_price <= 0:
                    return jsonify({'ok': False, 'error': 'Valid deal price required.'}), 400
                if deal_price >= original:
                    return jsonify({'ok': False, 'error': 'Deal price must be less than item total.'}), 400
                deal.original_price = original
                deal.deal_price = deal_price
                deal.discount_percentage = ((original - deal_price) / original) * 100.0 if original > 0 else 0.0
                for it in items_in:
                    mid = int(it.get('menu_item_id') or it.get('fast_food_menu_item_id') or 0)
                    if not mid:
                        continue
                    session.add(FastFoodDealItem(
                        deal_id=deal.id,
                        fast_food_menu_item_id=mid,
                        item_type='menu_item',
                        quantity=int(it.get('quantity') or 1),
                        size=(it.get('size') or 'Standard')[:20],
                    ))
            elif 'deal_price' in data:
                deal_price = float(data.get('deal_price') or 0)
                if deal_price > 0:
                    deal.deal_price = deal_price
                    o = float(deal.original_price or 0)
                    if o > 0 and deal_price < o:
                        deal.discount_percentage = ((o - deal_price) / o) * 100.0
            session.commit()
            return jsonify({'ok': True})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/deals-management/deals/<int:deal_id>', methods=['DELETE'])
@login_required
def api_dm_deals_delete(deal_id):
    try:
        from models import FastFoodDeal, FastFoodDealItem, SessionLocal
        session = SessionLocal()
        try:
            deal = session.query(FastFoodDeal).filter_by(id=deal_id).first()
            if not deal:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            session.query(FastFoodDealItem).filter_by(deal_id=deal.id).delete()
            session.delete(deal)
            session.commit()
            return jsonify({'ok': True})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/deals-management/deals/<int:deal_id>/toggle', methods=['POST'])
@login_required
def api_dm_deals_toggle(deal_id):
    try:
        from models import FastFoodDeal, SessionLocal
        session = SessionLocal()
        try:
            deal = session.query(FastFoodDeal).filter_by(id=deal_id).first()
            if not deal:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            deal.is_active = not bool(deal.is_active)
            session.commit()
            return jsonify({'ok': True, 'is_active': deal.is_active})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/fast-food/tables')
@login_required
def api_ff_tables():
    try:
        from models import RestaurantTable, SessionLocal
        session = SessionLocal()
        tables = session.query(RestaurantTable).order_by(RestaurantTable.table_number).all()
        data = [{
            'id': t.id,
            'number': getattr(t, 'table_number', '') or str(t.id),
            'name': getattr(t, 'table_name', '') or '',
            'status': getattr(t, 'status', '') or 'available',
            'current_order_id': getattr(t, 'current_order_id', None),
            'capacity': getattr(t, 'capacity', 4),
            'section': getattr(t, 'section', '') or '',
        } for t in tables]
        session.close()
        return jsonify(data)
    except Exception:
        return jsonify([])


@main_bp.route('/api/fast-food/customers')
@login_required
def api_ff_customers():
    try:
        from models import Customer, SessionLocal
        session = SessionLocal()
        q = request.args.get('q', '')[:50]
        if q:
            customers = session.query(Customer).filter(Customer.name.ilike(f'%{q}%')).limit(20).all()
        else:
            customers = session.query(Customer).order_by(Customer.name).limit(50).all()
        data = [{'id': c.id, 'name': c.name, 'phone': getattr(c, 'phone', '') or '', 'address': getattr(c, 'address', '') or ''} for c in customers]
        session.close()
        return jsonify(data)
    except Exception:
        return jsonify([])


@main_bp.route('/api/fast-food/process-order', methods=['POST'])
@login_required
def api_ff_process_order():
    """Create or update a fast food order (aligned with PyQt POS: totals, deals, COGS, stock, Sale row)."""
    try:
        from datetime import datetime
        from sqlalchemy import func
        from models import (
            FastFoodOrder, FastFoodOrderItem, SessionLocal,
            RegisterSession, RegisterSessionStatus, Customer,
        )

        data = request.get_json() or {}
        items = data.get('items', [])
        editing_order_id = data.get('editing_order_id') or data.get('editing_fast_food_order_id')
        customer_name = (data.get('customer_name') or '').strip() or 'Walk-in Customer'
        customer_phone = (data.get('customer_phone') or '').strip()
        customer_address = (data.get('customer_address') or '').strip()
        save_customer = bool(data.get('save_customer', False))
        waiter_name = (data.get('waiter_name') or '').strip()
        delivery_boy_phone = (data.get('delivery_boy_phone') or '').strip()
        order_type = _normalize_ff_order_type(data.get('order_type'))
        raw_table = data.get('table_id')
        table_id = int(raw_table) if raw_table not in (None, '', 0, '0') else None
        if order_type != 'dine_in':
            table_id = None
        payment_method = (data.get('payment_method') or 'cash').strip().lower()
        discount_pct = float(data.get('discount_percentage', 0) or 0)
        discount_fixed = float(data.get('discount_fixed', 0) or 0)
        additional_charges = float(data.get('additional_charges', 0) or 0)
        delivery_fee = float(data.get('delivery_fee', 0) or 0) if order_type == 'delivery' else 0.0
        apply_tax = bool(data.get('apply_tax', False))
        waiter_user_id = data.get('waiter_user_id')

        if not items:
            return jsonify({'ok': False, 'error': 'No items in order'}), 400

        if payment_method == 'credit':
            if not save_customer:
                return jsonify({'ok': False, 'error': 'Credit sales require Save Customer with name and phone.'}), 400
            if not customer_name or customer_name == 'Walk-in Customer' or not customer_phone:
                return jsonify({'ok': False, 'error': 'Credit sales require customer name and phone.'}), 400

        session = SessionLocal()
        try:
            reg = session.query(RegisterSession).filter(
                RegisterSession.status == RegisterSessionStatus.open
            ).first()
            if not reg:
                return jsonify({'ok': False, 'error': 'Register is closed'}), 400

            # Build lines + subtotals (POS-style discountable subtotal)
            order_items_data = []
            subtotal = 0.0
            discountable_subtotal = 0.0
            for it in items:
                menu_id = it.get('menu_item_id')
                if menu_id is not None:
                    try:
                        menu_id = int(menu_id)
                    except (TypeError, ValueError):
                        menu_id = None
                deal_id = it.get('deal_id')
                try:
                    deal_id = int(deal_id) if deal_id is not None else None
                except (TypeError, ValueError):
                    deal_id = None
                is_deal = bool(deal_id) and (bool(it.get('is_deal')) or menu_id is None)
                if not is_deal and menu_id is None:
                    return jsonify({'ok': False, 'error': 'Each line needs menu_item_id or a valid deal_id'}), 400
                qty = int(it.get('quantity', 1)) or 1
                unit_price = float(it.get('unit_price', 0))
                total_price = unit_price * qty
                subtotal += total_price
                not_disc = bool(it.get('not_discounted', False))
                if not not_disc:
                    discountable_subtotal += total_price
                custom = (it.get('custom_instructions') or '').strip()
                if is_deal and deal_id:
                    deal_info = (
                        f"DEAL_ID:{deal_id}|ORIGINAL_PRICE:{it.get('original_price', '')}|"
                        f"DEAL_PRICE:{unit_price}"
                    )
                    custom = (custom + (' | ' if custom else '') + deal_info).strip()
                order_items_data.append({
                    'is_deal': is_deal,
                    'menu_item_id': None if is_deal else menu_id,
                    'quantity': qty,
                    'unit_price': unit_price,
                    'total_price': total_price,
                    'size': 'Deal Package' if is_deal else (it.get('size') or 'Standard'),
                    'custom_instructions': custom,
                })

            tax_amt = subtotal * 0.15 if apply_tax else 0.0
            pct_disc = (discountable_subtotal * discount_pct) / 100.0
            fixed_disc = min(discount_fixed, discountable_subtotal)
            discount_amt = max(pct_disc, fixed_disc)
            total = subtotal + tax_amt - discount_amt + delivery_fee + additional_charges

            # Customer
            customer_id = None
            cust = None
            if customer_name and customer_name != 'Walk-in Customer':
                cust = session.query(Customer).filter(
                    func.lower(Customer.name) == customer_name.lower()
                ).first()
            if cust:
                customer_id = cust.id
                if save_customer and (customer_phone or customer_address):
                    cust.phone = customer_phone or cust.phone
                    cust.address = customer_address or cust.address
            elif save_customer and customer_name and customer_name != 'Walk-in Customer':
                cust = Customer(
                    name=customer_name,
                    phone=customer_phone or None,
                    address=customer_address or None,
                    category='Customer',
                    credit_limit=0.0,
                    current_credit=0.0,
                    opening_balance=0.0,
                )
                session.add(cust)
                session.flush()
                customer_id = cust.id

            is_edit = False
            order = None
            order_number = None

            if editing_order_id:
                is_edit = True
                order = session.query(FastFoodOrder).filter_by(id=int(editing_order_id)).first()
                if not order:
                    return jsonify({'ok': False, 'error': 'Order not found'}), 404
                if (getattr(order, 'payment_status', '') or '').lower() == 'paid':
                    return jsonify({'ok': False, 'error': 'Paid orders cannot be edited.'}), 400
                order_number = order.order_number
                session.query(FastFoodOrderItem).filter_by(order_id=order.id).delete(synchronize_session=False)
            else:
                prefix = datetime.now().strftime('%y%m%d')
                last = session.query(FastFoodOrder).filter(
                    FastFoodOrder.order_number.like(f'{prefix}-%')
                ).order_by(FastFoodOrder.id.desc()).first()
                num = 1
                if last and last.order_number:
                    try:
                        num = int(last.order_number.split('-')[-1]) + 1
                    except Exception:
                        pass
                order_number = f'{prefix}-{num:03d}'
                order = FastFoodOrder(
                    order_number=order_number,
                    order_status='pending',
                    payment_status='pending',
                )
                session.add(order)

            session.flush()

            order.customer_id = customer_id
            order.customer_name = customer_name if not customer_id else None
            order.customer_phone = customer_phone or None
            order.customer_address = customer_address or None
            order.order_type = order_type
            order.table_id = table_id
            order.waiter_name = waiter_name or None
            order.delivery_boy_phone = delivery_boy_phone or None
            if waiter_user_id is not None:
                try:
                    order.waiter_user_id = int(waiter_user_id)
                except (TypeError, ValueError):
                    pass
            order.subtotal = subtotal
            order.tax_amount = tax_amt
            order.discount_percentage = discount_pct
            order.discount_amount = discount_amt
            order.delivery_fee = delivery_fee
            order.additional_charges = additional_charges
            order.total_amount = total
            order.payment_method = payment_method
            order.payment_status = getattr(order, 'payment_status', None) or 'pending'

            for oid in order_items_data:
                oi = FastFoodOrderItem(
                    order_id=order.id,
                    fast_food_menu_item_id=oid['menu_item_id'],
                    size=oid['size'] or 'Standard',
                    quantity=oid['quantity'],
                    unit_price=oid['unit_price'],
                    total_price=oid['total_price'],
                    custom_instructions=oid['custom_instructions'] or None,
                )
                session.add(oi)

            session.flush()

            req = _ff_compute_order_costs(session, order)

            if not is_edit:
                try:
                    _ff_deduct_ingredient_stock(session, req)
                except ValueError as ve:
                    session.rollback()
                    return jsonify({'ok': False, 'error': str(ve)}), 400
                order.inventory_applied = True
                order.stock_deducted = True
            else:
                order.inventory_applied = getattr(order, 'inventory_applied', False)
                order.stock_deducted = getattr(order, 'stock_deducted', False)

            if table_id:
                _ff_update_table(session, table_id, 'occupied', order.id)

            session.commit()
            session.refresh(order)

            cashier_id = getattr(current_user, 'id', None) or 1
            try:
                _ff_create_sale_record(order, cashier_id, reg.id)
            except Exception:
                pass

            return jsonify({
                'ok': True,
                'order_id': order.id,
                'order_number': order_number,
                'total': total,
                'editing': is_edit,
            })
        except Exception as e:
            session.rollback()
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/fast-food/orders', methods=['GET'])
@login_required
def api_ff_orders_list():
    """List fast food orders (pending pipeline or full history)."""
    try:
        from models import FastFoodOrder, SessionLocal
        session = SessionLocal()
        try:
            scope = (request.args.get('scope') or 'all').strip().lower()
            page = max(1, request.args.get('page', 1, type=int))
            per_page = min(100, max(10, request.args.get('per_page', 25, type=int)))
            q = session.query(FastFoodOrder)

            if scope == 'pending':
                q = q.filter(FastFoodOrder.order_status.in_(['pending', 'preparing', 'ready']))
            elif scope == 'active':
                q = q.filter(FastFoodOrder.order_status != 'cancelled')
            elif scope == 'history':
                q = q.filter(FastFoodOrder.order_status.in_(['delivered', 'cancelled']))

            st = request.args.get('status')
            if st and st != 'all':
                q = q.filter(FastFoodOrder.order_status == st)

            total = q.count()
            rows = q.order_by(FastFoodOrder.id.desc()).offset((page - 1) * per_page).limit(per_page).all()
            data = [_serialize_ff_order(session, o, include_items=False) for o in rows]
            return jsonify({'ok': True, 'orders': data, 'total': total, 'page': page, 'per_page': per_page})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/fast-food/orders/lookup', methods=['GET'])
@login_required
def api_ff_order_lookup():
    """Find order by order_number (partial)."""
    try:
        from models import FastFoodOrder, SessionLocal
        from sqlalchemy import or_
        q = (request.args.get('q') or '').strip()
        if not q:
            return jsonify({'ok': False, 'error': 'q required'}), 400
        session = SessionLocal()
        try:
            o = session.query(FastFoodOrder).filter(
                or_(
                    FastFoodOrder.order_number == q,
                    FastFoodOrder.order_number.ilike(f'%{q}%'),
                )
            ).order_by(FastFoodOrder.id.desc()).first()
            if not o:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            return jsonify({'ok': True, 'order': _serialize_ff_order(session, o, include_items=True)})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/fast-food/orders/<int:order_id>', methods=['GET'])
@login_required
def api_ff_order_get(order_id):
    try:
        from models import FastFoodOrder, SessionLocal
        session = SessionLocal()
        try:
            o = session.query(FastFoodOrder).filter_by(id=order_id).first()
            if not o:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            return jsonify({'ok': True, 'order': _serialize_ff_order(session, o, include_items=True)})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/fast-food/orders/<int:order_id>/status', methods=['POST'])
@login_required
def api_ff_order_set_status(order_id):
    try:
        from models import FastFoodOrder, SessionLocal
        data = request.get_json() or {}
        new_status = (data.get('order_status') or data.get('status') or '').strip().lower()
        if not new_status:
            return jsonify({'ok': False, 'error': 'order_status required'}), 400
        allowed = {'pending', 'preparing', 'ready', 'completed', 'delivered', 'cancelled'}
        if new_status not in allowed:
            return jsonify({'ok': False, 'error': 'Invalid order_status.'}), 400
        session = SessionLocal()
        try:
            o = session.query(FastFoodOrder).filter_by(id=order_id).first()
            if not o:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            old = (getattr(o, 'order_status', '') or '').lower()
            # Prevent changing status of cancelled orders.
            if old == 'cancelled':
                return jsonify({'ok': False, 'error': 'Cancelled order cannot change status.'}), 400
            # Disallow regressions (keep flow consistent with POS).
            rank = {'pending': 0, 'preparing': 1, 'ready': 2, 'completed': 3, 'delivered': 4, 'cancelled': 99}
            if old in rank and new_status in rank and new_status != 'cancelled':
                if rank[new_status] < rank[old]:
                    return jsonify({'ok': False, 'error': f'Cannot change status from {old} to {new_status}.'}), 400
            # If already paid, do not allow cancellation.
            if new_status == 'cancelled' and (getattr(o, 'payment_status', '') or '').lower() == 'paid':
                return jsonify({'ok': False, 'error': 'Cannot cancel a paid order.'}), 400
            o.order_status = new_status
            session.commit()
            return jsonify({'ok': True, 'order_number': o.order_number, 'order_status': o.order_status})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/fast-food/orders/<int:order_id>/cancel', methods=['POST'])
@login_required
def api_ff_order_cancel(order_id):
    try:
        from models import FastFoodOrder, SessionLocal
        session = SessionLocal()
        try:
            o = session.query(FastFoodOrder).filter_by(id=order_id).first()
            if not o:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            if (getattr(o, 'payment_status', '') or '').lower() == 'paid':
                return jsonify({'ok': False, 'error': 'Cannot cancel a paid order.'}), 400
            o.order_status = 'cancelled'
            session.commit()
            return jsonify({'ok': True})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


def _oh_customer_display(o):
    parts = []
    if getattr(o, 'customer', None):
        parts.append(o.customer.name)
    elif getattr(o, 'customer_name', None):
        parts.append((o.customer_name or '').strip())
    phone = (getattr(o, 'customer_phone', None) or '').strip()
    base = ' · '.join(parts) if parts else 'Walk-in Customer'
    return f"{base} ({phone})" if phone else base


def _oh_items_text(order, max_items=5):
    ois = order.order_items or []
    lines = []
    for item in ois[:max_items]:
        if getattr(item, 'fast_food_menu_item', None):
            name = item.fast_food_menu_item.name
        else:
            name = 'Deal'
        sz = getattr(item, 'size', None) or '—'
        lines.append(f"{item.quantity}x {name} ({sz})")
    if len(ois) > max_items:
        lines.append(f"... +{len(ois) - max_items} more")
    return ', '.join(lines) if lines else 'No items'


def _apply_order_history_date_filter(query, preset):
    """Match OrderHistoryDialog date presets."""
    from models import FastFoodOrder
    col = FastFoodOrder.created_at
    now = datetime.now()
    today = now.date()
    if not preset or preset == 'All':
        return query
    if preset == 'Today':
        start = datetime.combine(today, dt_time.min)
        end = datetime.combine(today + timedelta(days=1), dt_time.min)
        return query.filter(col >= start, col < end)
    if preset == 'Yesterday':
        y = today - timedelta(days=1)
        start = datetime.combine(y, dt_time.min)
        end = datetime.combine(today, dt_time.min)
        return query.filter(col >= start, col < end)
    if preset == 'This Week':
        week_start = today - timedelta(days=today.weekday())
        start = datetime.combine(week_start, dt_time.min)
        return query.filter(col >= start)
    if preset == 'This Month':
        month_start = today.replace(day=1)
        start = datetime.combine(month_start, dt_time.min)
        return query.filter(col >= start)
    return query


@main_bp.route('/api/order-history')
@login_required
def api_order_history():
    """OrderHistoryDialog: filters + pagination (50/page)."""
    try:
        from models import FastFoodOrder, SessionLocal
        from sqlalchemy.orm import selectinload, joinedload
        status_f = (request.args.get('status') or 'All').strip()
        payment_f = (request.args.get('payment') or 'All').strip()
        date_f = (request.args.get('date') or 'Today').strip()
        page = max(1, request.args.get('page', 1, type=int))
        per_page = min(100, max(10, request.args.get('per_page', 50, type=int)))

        session = SessionLocal()
        try:
            from models import FastFoodOrderItem
            q = session.query(FastFoodOrder).options(
                selectinload(FastFoodOrder.order_items).selectinload(FastFoodOrderItem.fast_food_menu_item),
                joinedload(FastFoodOrder.customer),
            )

            if status_f != 'All':
                q = q.filter(FastFoodOrder.order_status == status_f)
            if payment_f != 'All':
                q = q.filter(FastFoodOrder.payment_status == payment_f)
            q = _apply_order_history_date_filter(q, date_f)

            total = q.count()
            total_pages = max(1, (total + per_page - 1) // per_page) if total else 1
            page = min(page, total_pages)
            offset = (page - 1) * per_page
            rows = q.order_by(FastFoodOrder.created_at.desc()).offset(offset).limit(per_page).all()

            out = []
            for o in rows:
                dt = o.created_at
                dt_str = dt.strftime('%m/%d %H:%M') if dt else '—'
                disc = float(getattr(o, 'discount_amount', 0.0) or 0.0)
                out.append({
                    'id': o.id,
                    'order_number': o.order_number,
                    'order_number_display': f"#{o.order_number}",
                    'created_at': dt.isoformat() if dt else None,
                    'created_at_short': dt_str,
                    'customer': _oh_customer_display(o),
                    'items': _oh_items_text(o),
                    'order_status': o.order_status,
                    'order_status_title': (o.order_status or '').replace('_', ' ').title(),
                    'payment_status': o.payment_status,
                    'payment_status_title': (o.payment_status or '').replace('_', ' ').title(),
                    'discount': disc,
                    'total_amount': float(o.total_amount or 0),
                })
            return jsonify({
                'ok': True,
                'orders': out,
                'total': total,
                'page': page,
                'per_page': per_page,
                'total_pages': total_pages,
            })
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e), 'orders': []}), 500


@main_bp.route('/api/order-history/<int:order_id>/cancel', methods=['POST'])
@login_required
def api_order_history_cancel(order_id):
    """Proxy to same cancel rules as POS."""
    return api_ff_order_cancel(order_id)


@main_bp.route('/order-history')
@login_required
def order_history_page():
    return render_template('order_history.html')


@main_bp.route('/deals-management')
@login_required
def deals_management_page():
    return render_template('deals_management.html')


@main_bp.route('/api/fast-food/kitchen-display', methods=['GET'])
@login_required
def api_ff_kitchen_display():
    """Orders in kitchen pipeline (pending / preparing / ready)."""
    try:
        from models import FastFoodOrder, SessionLocal
        session = SessionLocal()
        try:
            rows = session.query(FastFoodOrder).filter(
                FastFoodOrder.order_status.in_(['pending', 'preparing', 'ready'])
            ).order_by(FastFoodOrder.id.asc()).limit(80).all()
            data = [_serialize_ff_order(session, o, include_items=True) for o in rows]
            return jsonify({'ok': True, 'orders': data})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/fast-food/tables/<int:table_id>', methods=['PATCH', 'PUT'])
@login_required
def api_ff_table_patch(table_id):
    """Update table status / current_order_id (POS table management)."""
    try:
        from models import RestaurantTable, SessionLocal
        data = request.get_json() or {}
        session = SessionLocal()
        try:
            t = session.query(RestaurantTable).filter_by(id=table_id).first()
            if not t:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            if 'status' in data and data['status']:
                t.status = str(data['status']).strip()
            if 'current_order_id' in data:
                v = data['current_order_id']
                t.current_order_id = int(v) if v not in (None, '', 0, '0') else None
            session.commit()
            return jsonify({
                'ok': True,
                'id': t.id,
                'status': t.status,
                'current_order_id': getattr(t, 'current_order_id', None),
            })
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/cashbook')
@login_required
def cashbook():
    return render_template('cashbook.html')


@main_bp.route('/customers')
@login_required
def customers():
    if not is_register_open():
        flash('The cash register must be open to access Accounts.', 'warning')
        return redirect(url_for('main.dashboard'))
    return render_template('customers.html')


@main_bp.route('/sales-history')
@login_required
def sales_history():
    return render_template('sales_history.html')


@main_bp.route('/api/sales-history')
@login_required
def api_sales_history():
    """Paginated sales history — PyQt SaleHistoryForm: fast food completed/ready only."""
    try:
        from models import SessionLocal
        page = max(1, request.args.get('page', 1, type=int))
        per_page = min(100, max(10, request.args.get('per_page', 50, type=int)))
        search = (request.args.get('search') or '').strip()
        session = SessionLocal()
        try:
            if search:
                merged, total, page, total_pages = _sh_search_transactions(
                    session, search, page=page, per_page=per_page
                )
            else:
                merged, total, page, total_pages = _sh_fetch_page(session, page, per_page)
            rows = []
            for ff, s in merged:
                row = _sh_serialize_row(session, ff, s)
                if row:
                    rows.append(row)
            return jsonify({
                'ok': True,
                'rows': rows,
                'total': total,
                'page': page,
                'per_page': per_page,
                'total_pages': total_pages,
            })
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e), 'rows': []}), 500


@main_bp.route('/api/sales-history/view/fast-food/<int:order_id>')
@login_required
def api_sales_history_view_ff(order_id):
    try:
        from models import SessionLocal, FastFoodOrder
        from sqlalchemy.orm import joinedload
        session = SessionLocal()
        try:
            o = (
                session.query(FastFoodOrder)
                .options(joinedload(FastFoodOrder.customer))
                .filter_by(id=order_id)
                .first()
            )
            if not o:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            detail = _serialize_ff_order(session, o, include_items=True)
            if getattr(o, 'customer', None):
                detail['customer'] = o.customer.name
            detail['summary'] = {
                'subtotal': float(o.subtotal or 0),
                'tax_amount': float(o.tax_amount or 0),
                'discount_amount': float(o.discount_amount or 0),
                'delivery_fee': float(o.delivery_fee or 0),
                'additional_charges': float(o.additional_charges or 0),
                'total_amount': float(o.total_amount or 0),
                'payment_method': o.payment_method,
                'payment_status': o.payment_status,
                'order_type': o.order_type,
            }
            return jsonify({'ok': True, 'detail': detail})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/sales-history/view/sale/<int:sale_id>')
@login_required
def api_sales_history_view_sale(sale_id):
    try:
        from models import SessionLocal, Sale, SaleItem
        from sqlalchemy.orm import joinedload
        session = SessionLocal()
        try:
            sale = (
                session.query(Sale)
                .options(
                    joinedload(Sale.customer),
                    joinedload(Sale.sale_items).joinedload(SaleItem.product),
                )
                .filter_by(id=sale_id)
                .first()
            )
            if not sale:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            items = []
            for si in sale.sale_items or []:
                try:
                    pname = si.product.name if si.product else 'Product'
                except Exception:
                    pname = 'Product'
                q = float(si.quantity or 0)
                up = float(si.unit_price or 0)
                items.append({
                    'name': pname,
                    'quantity': q,
                    'unit_price': up,
                    'total_price': q * up,
                })
            return jsonify({
                'ok': True,
                'detail': {
                    'id': sale.id,
                    'sale_date': sale.sale_date.isoformat() if sale.sale_date else None,
                    'customer': sale.customer.name if sale.customer else 'Walk-in Customer',
                    'total_amount': float(sale.total_amount or 0),
                    'discount': float(sale.discount or 0),
                    'tax_amount': float(sale.tax_amount or 0),
                    'payment_method': sale.payment_method,
                    'received_amount': float(sale.received_amount or 0),
                    'change': float(sale.change or 0),
                    'phone_number': sale.phone_number,
                    'fast_food_order_number': sale.fast_food_order_number,
                    'items': items,
                },
            })
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


def _expense_json(e):
    d = e.date
    if d is not None and hasattr(d, 'date'):
        d = d.date()
    date_s = d.isoformat() if d else None
    et = e.expense_type
    return {
        'id': e.id,
        'name': e.name,
        'amount': float(e.amount or 0),
        'remarks': e.remarks or '',
        'date': date_s,
        'expense_type': et.value if hasattr(et, 'value') else str(et),
    }


def _expense_parse_type(type_str):
    from models import ExpenseTypeEnum
    t = (type_str or '').strip()
    for m in ExpenseTypeEnum:
        if m.value.lower() == t.lower():
            return m
    raise ValueError('Invalid expense type')


@main_bp.route('/api/expenses', methods=['GET'])
@login_required
def api_expenses_list():
    """Current open register expenses (expense_controller.get_expenses parity)."""
    try:
        from models import Expense, RegisterSession, RegisterSessionStatus, SessionLocal
        session = SessionLocal()
        try:
            reg = session.query(RegisterSession).filter(
                RegisterSession.status == RegisterSessionStatus.open
            ).first()
            if not reg:
                return jsonify({'ok': True, 'expenses': [], 'register_open': False})
            rows = session.query(Expense).filter_by(register_id=reg.id).order_by(Expense.id.desc()).all()
            return jsonify({'ok': True, 'register_open': True, 'expenses': [_expense_json(x) for x in rows]})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e), 'expenses': []}), 500


@main_bp.route('/api/expenses', methods=['POST'])
@login_required
def api_expenses_create():
    try:
        from models import (
            Expense, RegisterSession, RegisterSessionStatus, SessionLocal, User as POSUser,
        )
        data = request.get_json() or {}
        name = (data.get('name') or '').strip()
        if name not in VALID_EXPENSE_NAMES:
            return jsonify({'ok': False, 'error': 'Select a valid expense name from the list.'}), 400
        try:
            amount = float(data.get('amount'))
        except (TypeError, ValueError):
            return jsonify({'ok': False, 'error': 'Invalid amount.'}), 400
        if amount <= 0:
            return jsonify({'ok': False, 'error': 'Amount must be greater than zero.'}), 400
        remarks = (data.get('remarks') or '').strip() or None
        date_s = (data.get('date') or '').strip()
        if not date_s:
            return jsonify({'ok': False, 'error': 'Date required.'}), 400
        try:
            date_obj = datetime.strptime(date_s[:10], '%Y-%m-%d').date()
        except ValueError:
            return jsonify({'ok': False, 'error': 'Invalid date.'}), 400
        try:
            et = _expense_parse_type(data.get('expense_type') or 'Fixed')
        except ValueError as ve:
            return jsonify({'ok': False, 'error': str(ve)}), 400

        session = SessionLocal()
        try:
            reg = session.query(RegisterSession).filter(
                RegisterSession.status == RegisterSessionStatus.open
            ).first()
            if not reg:
                return jsonify({'ok': False, 'error': 'No open register session. Open the cash register first.'}), 400
            user = session.query(POSUser).filter_by(id=current_user.id).first()
            if not user:
                return jsonify({'ok': False, 'error': 'User not found.'}), 400
            ex = Expense(
                name=name,
                amount=amount,
                register_id=reg.id,
                remarks=remarks,
                date=date_obj,
                expense_type=et,
                user=user,
                register_session=reg,
            )
            session.add(ex)
            session.commit()
            return jsonify({'ok': True, 'id': ex.id, 'expense': _expense_json(ex)})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/expenses/<int:eid>', methods=['PUT'])
@login_required
def api_expenses_update(eid):
    try:
        from models import Expense, SessionLocal, User as POSUser
        data = request.get_json() or {}
        name = (data.get('name') or '').strip()
        if name not in VALID_EXPENSE_NAMES:
            return jsonify({'ok': False, 'error': 'Select a valid expense name from the list.'}), 400
        try:
            amount = float(data.get('amount'))
        except (TypeError, ValueError):
            return jsonify({'ok': False, 'error': 'Invalid amount.'}), 400
        if amount <= 0:
            return jsonify({'ok': False, 'error': 'Amount must be greater than zero.'}), 400
        remarks = (data.get('remarks') or '').strip() or None
        date_s = (data.get('date') or '').strip()
        try:
            date_obj = datetime.strptime(date_s[:10], '%Y-%m-%d').date()
        except (ValueError, TypeError):
            return jsonify({'ok': False, 'error': 'Invalid date.'}), 400
        try:
            et = _expense_parse_type(data.get('expense_type') or 'Fixed')
        except ValueError as ve:
            return jsonify({'ok': False, 'error': str(ve)}), 400

        session = SessionLocal()
        try:
            ex = session.query(Expense).filter_by(id=eid).first()
            if not ex:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            user = session.query(POSUser).filter_by(id=current_user.id).first()
            if not user:
                return jsonify({'ok': False, 'error': 'User not found.'}), 400
            ex.name = name
            ex.amount = amount
            ex.remarks = remarks
            ex.date = date_obj
            ex.expense_type = et
            ex.user = user
            session.commit()
            return jsonify({'ok': True, 'expense': _expense_json(ex)})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/expenses/<int:eid>', methods=['DELETE'])
@login_required
def api_expenses_delete(eid):
    try:
        from models import Expense, SessionLocal
        session = SessionLocal()
        try:
            ex = session.query(Expense).filter_by(id=eid).first()
            if not ex:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            session.delete(ex)
            session.commit()
            return jsonify({'ok': True})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/expenses/history', methods=['GET'])
@login_required
def api_expenses_history():
    """Filtered history (ExpenseHistoryDialog / get_expenses_with_filters parity)."""
    try:
        from models import Expense, SessionLocal
        name_f = (request.args.get('name') or '').strip()
        type_f = (request.args.get('type') or '').strip()
        start_s = (request.args.get('start') or '').strip()
        end_s = (request.args.get('end') or '').strip()

        session = SessionLocal()
        try:
            q = session.query(Expense)
            if name_f and name_f != 'All':
                q = q.filter(Expense.name == name_f)
            if type_f and type_f != 'All':
                try:
                    et = _expense_parse_type(type_f)
                    q = q.filter(Expense.expense_type == et)
                except ValueError:
                    pass
            if start_s:
                try:
                    sd = datetime.strptime(start_s[:10], '%Y-%m-%d').date()
                    q = q.filter(Expense.date >= sd)
                except ValueError:
                    pass
            if end_s:
                try:
                    ed = datetime.strptime(end_s[:10], '%Y-%m-%d').date()
                    q = q.filter(Expense.date <= ed)
                except ValueError:
                    pass
            rows = q.order_by(Expense.date.desc(), Expense.id.desc()).all()
            total_amt = sum(float(x.amount or 0) for x in rows)
            return jsonify({
                'ok': True,
                'expenses': [_expense_json(x) for x in rows],
                'total_amount': total_amt,
            })
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e), 'expenses': []}), 500


@main_bp.route('/cashbook-history')
@login_required
def cashbook_history():
    return render_template('cashbook_history.html')


@main_bp.route('/api/register/history', methods=['GET'])
@login_required
def api_register_history():
    """Register sessions history (desktop RegisterHistoryView parity)."""
    try:
        from models import RegisterSession, SessionLocal, User as POSUser, Sale
        from sqlalchemy.orm import joinedload

        session = SessionLocal()
        try:
            date_from = (request.args.get('date_from') or '').strip()
            date_to = (request.args.get('date_to') or '').strip()
            status = (request.args.get('status') or '').strip().lower()  # open/closed/all
            limit = request.args.get('limit', 500)
            try:
                limit = max(1, min(2000, int(limit)))
            except (TypeError, ValueError):
                limit = 500

            q = session.query(RegisterSession).options(joinedload(RegisterSession.user))

            if date_from:
                try:
                    d0 = datetime.strptime(date_from[:10], '%Y-%m-%d').date()
                    q = q.filter(func.date(RegisterSession.opening_time) >= d0)
                except ValueError:
                    pass
            if date_to:
                try:
                    d1 = datetime.strptime(date_to[:10], '%Y-%m-%d').date()
                    q = q.filter(func.date(RegisterSession.opening_time) <= d1)
                except ValueError:
                    pass

            if status in ('open', 'closed'):
                from models import RegisterSessionStatus
                st = RegisterSessionStatus.open if status == 'open' else RegisterSessionStatus.closed
                q = q.filter(RegisterSession.status == st)

            rows = q.order_by(RegisterSession.opening_time.desc()).limit(limit).all()

            out = []
            for reg in rows:
                rid = reg.id
                disc = (
                    session.query(func.coalesce(func.sum(Sale.discount), 0))
                    .filter(_sale_matches_register_session(rid), Sale.is_return == False)  # noqa: E712
                    .scalar()
                    or 0
                )
                out.append({
                    'id': rid,
                    'status': reg.status.value if hasattr(reg.status, 'value') else str(reg.status),
                    'opening_date': reg.opening_time.strftime('%Y-%m-%d %H:%M:%S') if reg.opening_time else '',
                    'closing_date': reg.closing_time.strftime('%Y-%m-%d %H:%M:%S') if reg.closing_time else '',
                    'opened_by': reg.user.username if getattr(reg, 'user', None) else 'N/A',
                    'opening_cash': float(reg.opening_cash or 0),
                    'cash_sales': float(reg.total_cash_sales or 0),
                    'credit_sales': float(reg.total_credit_sales or 0),
                    'total_sales': float(reg.total_sales or 0),
                    'discount': float(disc or 0),
                    'expenses': float(reg.total_expenses or 0),
                    'return_amount': float(reg.return_amount or 0),
                    'closing_balance': float(reg.closing_cash or 0),
                })
            return jsonify({'ok': True, 'rows': out})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e), 'rows': []}), 500


@main_bp.route('/api/register/history/<int:rid>', methods=['GET'])
@login_required
def api_register_history_detail(rid):
    """Single register session detail snapshot (same fields as CashBook)."""
    try:
        from models import RegisterSession, SessionLocal
        session = SessionLocal()
        try:
            reg = session.query(RegisterSession).filter_by(id=rid).first()
            if not reg:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            # Refresh parity fields to avoid stale values.
            _sync_register_session_desktop(session, reg)
            session.commit()
            session.refresh(reg)
            return jsonify({'ok': True, 'detail': _register_detail_dict(reg)})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


# ---- Menu Management APIs (exact POS copy) ----
@main_bp.route('/api/menu-management/items')
@login_required
def api_menu_items():
    """List all menu items (management view - includes unavailable)"""
    try:
        from models import FastFoodMenuItem, FastFoodSize, FastFoodCategory, SessionLocal
        from sqlalchemy import or_
        session = SessionLocal()
        search = request.args.get('search', '').strip()
        page = max(1, request.args.get('page', 1, type=int))
        per_page = min(50, max(20, request.args.get('per_page', 50, type=int)))
        offset = (page - 1) * per_page
        q = session.query(FastFoodMenuItem)
        if search:
            like = f'%{search}%'
            q = q.filter(or_(
                FastFoodMenuItem.name.ilike(like),
                FastFoodMenuItem.description.ilike(like),
                FastFoodMenuItem.code.ilike(like)
            ))
        total = q.count()
        items = q.order_by(FastFoodMenuItem.id.asc()).offset(offset).limit(per_page).all()
        result = []
        for m in items:
            sq = session.query(FastFoodSize).filter_by(fast_food_menu_item_id=m.id)
            if hasattr(FastFoodSize, 'is_available'):
                sq = sq.filter(FastFoodSize.is_available == True)
            sizes = sq.all()
            sizes_text = ', '.join(s.size_name for s in sizes) if sizes else 'No sizes'
            has_img = bool((getattr(m, 'image_path', None) or getattr(m, 'thumbnail_path', None) or '').strip())
            result.append({
                'id': m.id, 'name': m.name, 'code': getattr(m, 'code', '') or '',
                'description': getattr(m, 'description', '') or '', 'base_price': float(m.base_price),
                'category': m.category.name if m.category else 'No Category',
                'category_id': m.category_id, 'sizes': sizes_text,
                'image_url': url_for('main.api_ff_image', item_id=m.id) if has_img else '',
                'is_available': getattr(m, 'is_available', True)
            })
        session.close()
        return jsonify({'items': result, 'total': total, 'page': page, 'per_page': per_page})
    except Exception as e:
        return jsonify({'error': str(e), 'items': [], 'total': 0}), 500


@main_bp.route('/api/menu-management/items/<int:item_id>')
@login_required
def api_menu_item_get(item_id):
    """Get single menu item for edit"""
    try:
        from models import FastFoodMenuItem, FastFoodSize, SessionLocal
        session = SessionLocal()
        m = session.query(FastFoodMenuItem).filter_by(id=item_id).first()
        if not m:
            session.close()
            return jsonify({'error': 'Not found'}), 404
        sizes = session.query(FastFoodSize).filter_by(fast_food_menu_item_id=m.id).all()
        sizes_text = ', '.join(s.size_name for s in sizes) if sizes else 'No sizes'
        data = {
            'id': m.id, 'name': m.name, 'code': getattr(m, 'code', '') or '',
            'description': getattr(m, 'description', '') or '', 'base_price': float(m.base_price),
            'category_id': m.category_id, 'sizes': sizes_text,
            'image_path': (getattr(m, 'image_path', None) or '') or '',
            'is_available': getattr(m, 'is_available', True)
        }
        session.close()
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@main_bp.route('/api/customer-app/sync-menu', methods=['POST'])
@login_required
def api_customer_app_sync_menu():
    """POST full menu to mobile customer app (CUSTOMERAPP on port 5500 by default)."""
    from app.customer_app_sync import run_customer_menu_sync

    ok, msg = run_customer_menu_sync()
    return jsonify({'ok': ok, 'message': msg}), (200 if ok else 502)


@main_bp.route('/api/menu-management/items', methods=['POST'])
@login_required
def api_menu_item_create():
    """Create menu item"""
    try:
        data = request.get_json() or {}
        name = (data.get('name') or '').strip()
        if not name:
            return jsonify({'ok': False, 'error': 'Name required'}), 400
        category_id = data.get('category_id')
        if not category_id:
            return jsonify({'ok': False, 'error': 'Category required'}), 400
        from models import FastFoodMenuItem, SessionLocal
        session = SessionLocal()
        item = FastFoodMenuItem(
            name=name,
            code=(data.get('code') or '').strip() or None,
            category_id=int(category_id),
            description=(data.get('description') or '').strip() or None,
            base_price=float(data.get('base_price', 0) or 0),
            image_path=(data.get('image_path') or '').strip() or None,
            is_available=bool(data.get('is_available', True))
        )
        session.add(item)
        session.commit()
        session.refresh(item)
        rid = item.id
        session.close()
        _schedule_customer_menu_sync()
        return jsonify({'ok': True, 'id': rid})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/menu-management/items/<int:item_id>', methods=['PUT', 'DELETE'])
@login_required
def api_menu_item_modify(item_id):
    try:
        from models import FastFoodMenuItem, SessionLocal
        session = SessionLocal()
        item = session.query(FastFoodMenuItem).filter_by(id=item_id).first()
        if not item:
            session.close()
            return jsonify({'ok': False, 'error': 'Not found'}), 404
        if request.method == 'DELETE':
            session.delete(item)
            session.commit()
            session.close()
            _schedule_customer_menu_sync()
            return jsonify({'ok': True})
        data = request.get_json() or {}
        if 'name' in data and data['name']:
            item.name = data['name'].strip()
        if 'code' in data:
            item.code = data['code'].strip() or None
        if 'category_id' in data:
            item.category_id = int(data['category_id'])
        if 'description' in data:
            item.description = data['description'].strip() or None
        if 'base_price' in data:
            item.base_price = float(data['base_price'] or 0)
        if 'image_path' in data:
            item.image_path = data['image_path'].strip() or None
        if 'is_available' in data:
            item.is_available = bool(data['is_available'])
        session.commit()
        session.close()
        _schedule_customer_menu_sync()
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/menu-management/categories')
@login_required
def api_menu_categories_full():
    """List categories with description (for management)"""
    try:
        from models import FastFoodCategory, SessionLocal
        from sqlalchemy import or_
        session = SessionLocal()
        search = request.args.get('search', '').strip()
        q = session.query(FastFoodCategory)
        if search:
            like = f'%{search}%'
            q = q.filter(or_(FastFoodCategory.name.ilike(like), FastFoodCategory.description.ilike(like)))
        cats = q.order_by(FastFoodCategory.id.asc()).all()
        data = [{'id': c.id, 'name': c.name, 'description': (c.description or '')} for c in cats]
        session.close()
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@main_bp.route('/api/menu-management/categories', methods=['POST'])
@login_required
def api_menu_category_create():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'ok': False, 'error': 'Name required'}), 400
    try:
        from models import FastFoodCategory, SessionLocal
        session = SessionLocal()
        cat = FastFoodCategory(name=name, description=(data.get('description') or '').strip() or None, is_active=True)
        session.add(cat)
        session.commit()
        session.refresh(cat)
        rid = cat.id
        session.close()
        _schedule_customer_menu_sync()
        return jsonify({'ok': True, 'id': rid})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/menu-management/categories/<int:cat_id>', methods=['PUT', 'DELETE'])
@login_required
def api_menu_category_modify(cat_id):
    try:
        from models import FastFoodCategory, FastFoodMenuItem, SessionLocal
        session = SessionLocal()
        cat = session.query(FastFoodCategory).filter_by(id=cat_id).first()
        if not cat:
            session.close()
            return jsonify({'ok': False, 'error': 'Not found'}), 404
        if request.method == 'DELETE':
            fallback = session.query(FastFoodCategory).filter(FastFoodCategory.id != cat_id).first()
            items_in_cat = session.query(FastFoodMenuItem).filter_by(category_id=cat_id).all()
            if items_in_cat and not fallback:
                session.close()
                return jsonify({'ok': False, 'error': 'Create another category first to reassign items'}), 400
            for mi in items_in_cat:
                if fallback:
                    mi.category_id = fallback.id
            session.delete(cat)
            session.commit()
            session.close()
            _schedule_customer_menu_sync()
            return jsonify({'ok': True})
        data = request.get_json() or {}
        if 'name' in data and data['name']:
            cat.name = data['name'].strip()
        if 'description' in data:
            cat.description = data['description'].strip() or None
        session.commit()
        session.close()
        _schedule_customer_menu_sync()
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/menu-management/sizes')
@login_required
def api_menu_sizes():
    try:
        from models import FastFoodSize, FastFoodMenuItem, SessionLocal
        from sqlalchemy import or_
        session = SessionLocal()
        search = request.args.get('search', '').strip()
        q = session.query(FastFoodSize).join(FastFoodMenuItem, FastFoodSize.fast_food_menu_item_id == FastFoodMenuItem.id)
        if search:
            like = f'%{search}%'
            q = q.filter(or_(FastFoodSize.size_name.ilike(like), FastFoodSize.size_description.ilike(like), FastFoodMenuItem.name.ilike(like)))
        sizes = q.order_by(FastFoodSize.id.asc()).all()
        data = [{'id': s.id, 'fast_food_item': s.fast_food_menu_item.name if s.fast_food_menu_item else 'Unknown', 'fast_food_menu_item_id': s.fast_food_menu_item_id, 'size_name': s.size_name, 'size_description': (s.size_description or '') or 'N/A', 'base_price': float(s.base_price or 0)} for s in sizes]
        session.close()
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@main_bp.route('/api/menu-management/sizes', methods=['POST'])
@login_required
def api_menu_size_create():
    data = request.get_json() or {}
    fast_food_menu_item_id = data.get('fast_food_menu_item_id')
    size_name = (data.get('size_name') or '').strip()
    if not fast_food_menu_item_id or not size_name:
        return jsonify({'ok': False, 'error': 'Item and size name required'}), 400
    try:
        from models import FastFoodSize, SessionLocal
        session = SessionLocal()
        s = FastFoodSize(fast_food_menu_item_id=int(fast_food_menu_item_id), size_name=size_name, size_description=(data.get('size_description') or '').strip() or None, base_price=float(data.get('base_price', 0) or 0), is_available=True)
        session.add(s)
        session.commit()
        session.refresh(s)
        rid = s.id
        session.close()
        _schedule_customer_menu_sync()
        return jsonify({'ok': True, 'id': rid})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/menu-management/sizes/<int:size_id>', methods=['PUT', 'DELETE'])
@login_required
def api_menu_size_modify(size_id):
    try:
        from models import FastFoodSize, SessionLocal
        session = SessionLocal()
        s = session.query(FastFoodSize).filter_by(id=size_id).first()
        if not s:
            session.close()
            return jsonify({'ok': False, 'error': 'Not found'}), 404
        if request.method == 'DELETE':
            session.delete(s)
            session.commit()
            session.close()
            _schedule_customer_menu_sync()
            return jsonify({'ok': True})
        data = request.get_json() or {}
        if 'size_name' in data and data['size_name']:
            s.size_name = data['size_name'].strip()
        if 'size_description' in data:
            s.size_description = data['size_description'].strip() or None
        if 'base_price' in data:
            s.base_price = float(data['base_price'] or 0)
        session.commit()
        session.close()
        _schedule_customer_menu_sync()
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/menu-management/items-all')
@login_required
def api_menu_items_all():
    """All menu items (no pagination) for size dropdown"""
    try:
        from models import FastFoodMenuItem, SessionLocal
        session = SessionLocal()
        items = session.query(FastFoodMenuItem).order_by(FastFoodMenuItem.name).all()
        data = [{'id': m.id, 'name': m.name} for m in items]
        session.close()
        return jsonify(data)
    except Exception as e:
        return jsonify([]), 500


# ---- Ingredients Management APIs (exact POS copy) ----
@main_bp.route('/api/ingredients/list')
@login_required
def api_ingredients_list():
    try:
        from models import Ingredient, IngredientCategory, SessionLocal
        from sqlalchemy import or_
        session = SessionLocal()
        search = request.args.get('search', '').strip()
        q = session.query(Ingredient)
        if search:
            like = f'%{search}%'
            q = q.outerjoin(Ingredient.category).filter(or_(
                Ingredient.name.ilike(like),
                Ingredient.code.ilike(like),
                IngredientCategory.name.ilike(like)
            ))
        items = q.order_by(Ingredient.id.asc()).all()
        data = [{
            'id': i.id, 'name': i.name, 'code': (i.code or ''), 'category': i.category.name if i.category else 'No Category',
            'category_id': i.category_id, 'current_stock': float(i.current_stock or 0), 'unit': (i.unit or ''),
            'min_stock_level': float(i.min_stock_level or 0), 'purchase_price_per_unit': float(i.purchase_price_per_unit or 0),
            'description': (getattr(i, 'description', '') or '')[:80]
        } for i in items]
        session.close()
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@main_bp.route('/api/ingredients')
@login_required
def api_ingredients_all():
    """All ingredients for recipe dropdown"""
    try:
        from models import Ingredient, SessionLocal
        session = SessionLocal()
        items = session.query(Ingredient).order_by(Ingredient.name).all()
        data = [{'id': i.id, 'name': i.name, 'unit': (i.unit or ''), 'purchase_price_per_unit': float(i.purchase_price_per_unit or 0)} for i in items]
        session.close()
        return jsonify(data)
    except Exception as e:
        return jsonify([]), 500


@main_bp.route('/api/ingredients', methods=['POST'])
@login_required
def api_ingredient_create():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    category_id = data.get('category_id')
    if not name or not category_id:
        return jsonify({'ok': False, 'error': 'Name and category required'}), 400
    try:
        from models import Ingredient, SessionLocal
        session = SessionLocal()
        ing = Ingredient(
            name=name,
            code=(data.get('code') or '').strip() or None,
            category_id=int(category_id),
            description=(data.get('description') or '').strip() or None,
            current_stock=float(data.get('current_stock', 0) or 0),
            min_stock_level=float(data.get('min_stock_level', 1) or 1),
            unit=(data.get('unit') or 'kg').strip() or 'kg',
            purchase_price_per_unit=float(data.get('purchase_price_per_unit', 0) or 0),
        )
        session.add(ing)
        session.commit()
        session.refresh(ing)
        rid = ing.id
        session.close()
        return jsonify({'ok': True, 'id': rid})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/ingredients/<int:ing_id>', methods=['GET', 'PUT', 'DELETE'])
@login_required
def api_ingredient_modify(ing_id):
    try:
        from models import Ingredient, SessionLocal
        session = SessionLocal()
        ing = session.query(Ingredient).filter_by(id=ing_id).first()
        if not ing:
            session.close()
            return jsonify({'ok': False, 'error': 'Not found'}), 404
        if request.method == 'GET':
            d = {'id': ing.id, 'name': ing.name, 'code': ing.code or '', 'category_id': ing.category_id,
                 'description': ing.description or '', 'current_stock': float(ing.current_stock or 0),
                 'min_stock_level': float(ing.min_stock_level or 0), 'unit': ing.unit or '',
                 'purchase_price_per_unit': float(ing.purchase_price_per_unit or 0)}
            session.close()
            return jsonify(d)
        if request.method == 'DELETE':
            session.delete(ing)
            session.commit()
            session.close()
            return jsonify({'ok': True})
        data = request.get_json() or {}
        if 'name' in data and data['name']:
            ing.name = data['name'].strip()
        if 'code' in data:
            ing.code = data['code'].strip() or None
        if 'category_id' in data:
            ing.category_id = int(data['category_id'])
        if 'description' in data:
            ing.description = data['description'].strip() or None
        if 'current_stock' in data:
            ing.current_stock = float(data['current_stock'] or 0)
        if 'min_stock_level' in data:
            ing.min_stock_level = float(data['min_stock_level'] or 0)
        if 'unit' in data:
            ing.unit = (data['unit'] or 'kg').strip() or 'kg'
        if 'purchase_price_per_unit' in data:
            ing.purchase_price_per_unit = float(data['purchase_price_per_unit'] or 0)
        session.commit()
        session.close()
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/ingredient-categories')
@login_required
def api_ingredient_categories():
    try:
        from models import IngredientCategory, SessionLocal
        from sqlalchemy import or_
        session = SessionLocal()
        search = request.args.get('search', '').strip()
        q = session.query(IngredientCategory)
        if search:
            like = f'%{search}%'
            q = q.filter(or_(IngredientCategory.name.ilike(like), IngredientCategory.description.ilike(like)))
        cats = q.order_by(IngredientCategory.id.asc()).all()
        data = [{'id': c.id, 'name': c.name, 'description': (c.description or '')} for c in cats]
        session.close()
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@main_bp.route('/api/ingredient-categories', methods=['POST'])
@login_required
def api_ingredient_category_create():
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'ok': False, 'error': 'Name required'}), 400
    try:
        from models import IngredientCategory, SessionLocal
        session = SessionLocal()
        cat = IngredientCategory(name=name, description=(data.get('description') or '').strip() or None)
        session.add(cat)
        session.commit()
        session.refresh(cat)
        return jsonify({'ok': True, 'id': cat.id})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500
    finally:
        session.close()


@main_bp.route('/api/ingredient-categories/<int:cat_id>', methods=['PUT', 'DELETE'])
@login_required
def api_ingredient_category_modify(cat_id):
    try:
        from models import IngredientCategory, Ingredient, SessionLocal
        session = SessionLocal()
        cat = session.query(IngredientCategory).filter_by(id=cat_id).first()
        if not cat:
            session.close()
            return jsonify({'ok': False, 'error': 'Not found'}), 404
        if request.method == 'DELETE':
            fallback = session.query(IngredientCategory).filter(IngredientCategory.id != cat_id).first()
            items = session.query(Ingredient).filter_by(category_id=cat_id).all()
            if items and not fallback:
                session.close()
                return jsonify({'ok': False, 'error': 'Create another category first'}), 400
            for i in items:
                if fallback:
                    i.category_id = fallback.id
            session.delete(cat)
            session.commit()
            session.close()
            return jsonify({'ok': True})
        data = request.get_json() or {}
        if 'name' in data and data['name']:
            cat.name = data['name'].strip()
        if 'description' in data:
            cat.description = data['description'].strip() or None
        session.commit()
        session.close()
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/ingredients/stock')
@login_required
def api_ingredients_stock():
    """Stock summary for Stock Management tab"""
    try:
        from models import Ingredient, IngredientCategory, SessionLocal
        session = SessionLocal()
        items = session.query(Ingredient).all()
        total_val = 0.0
        low_count = 0
        critical_count = 0
        rows = []
        for i in items:
            stock = float(i.current_stock or 0)
            min_stock = float(i.min_stock_level or 0)
            price = float(i.purchase_price_per_unit or 0)
            val = stock * price
            total_val += val
            if stock == 0:
                critical_count += 1
                status = 'Out of Stock'
            elif stock <= min_stock:
                low_count += 1
                status = 'Low Stock'
            else:
                status = 'In Stock'
            rows.append({
                'id': i.id, 'name': i.name, 'category': i.category.name if i.category else 'No Category',
                'current_stock': stock, 'min_stock_level': min_stock, 'unit': i.unit or '',
                'value': val, 'status': status
            })
        session.close()
        return jsonify({'items': rows, 'total_count': len(rows), 'low_stock_count': low_count, 'critical_count': critical_count, 'total_value': total_val})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@main_bp.route('/api/menu-management/recipe/<int:item_id>')
@login_required
def api_menu_recipe_get(item_id):
    """Get recipe (FastFoodIngredient) for a menu item"""
    try:
        from models import FastFoodIngredient, FastFoodSize, SessionLocal
        session = SessionLocal()
        rows = session.query(FastFoodIngredient).filter_by(fast_food_menu_item_id=item_id).all()
        data = [{'ingredient_id': r.ingredient_id, 'fast_food_size_id': getattr(r, 'fast_food_size_id', None), 'quantity': float(r.quantity or 0)} for r in rows]
        session.close()
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@main_bp.route('/api/menu-management/recipe/<int:item_id>', methods=['PUT'])
@login_required
def api_menu_recipe_save(item_id):
    """Save recipe for a menu item"""
    try:
        data = request.get_json() or {}
        recipe = data.get('recipe', [])
        from models import FastFoodIngredient, FastFoodMenuItem, SessionLocal
        session = SessionLocal()
        mi = session.query(FastFoodMenuItem).filter_by(id=item_id).first()
        if not mi:
            session.close()
            return jsonify({'ok': False, 'error': 'Menu item not found'}), 404
        existing = session.query(FastFoodIngredient).filter_by(fast_food_menu_item_id=item_id).all()
        for e in existing:
            session.delete(e)
        for r in recipe:
            ing_id = r.get('ingredient_id')
            size_id = r.get('fast_food_size_id')
            qty = float(r.get('quantity', 0) or 0)
            if ing_id and qty > 0:
                rec = FastFoodIngredient(
                    fast_food_menu_item_id=item_id,
                    ingredient_id=int(ing_id),
                    fast_food_size_id=int(size_id) if size_id else None,
                    quantity=qty,
                    cost_per_item=0.0
                )
                session.add(rec)
        session.commit()
        session.close()
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/menu')
@login_required
def menu():
    if not is_register_open():
        flash('The cash register must be open to access Menu Management.', 'warning')
        return redirect(url_for('main.dashboard'))
    return render_template('menu.html')


@main_bp.route('/ingredients')
@login_required
def ingredients():
    if not is_register_open():
        flash('The cash register must be open to access Ingredients & Stock.', 'warning')
        return redirect(url_for('main.dashboard'))
    return render_template('ingredients.html')


# Placeholder routes for other panels
@main_bp.route('/payments')
@login_required
def payments():
    return render_template('payments.html')


@main_bp.route('/profits')
@login_required
def profits():
    return render_template('profits.html')


@main_bp.route('/banks')
@login_required
def banks():
    return render_template('banks.html')


@main_bp.route('/expense')
@login_required
def expense():
    return render_template('expense.html', valid_expense_names=list(VALID_EXPENSE_NAMES))


@main_bp.route('/users')
@login_required
def users():
    return render_template('users.html')


# ---- Expirary (ingredient expiry — POS ingredient model) ----
@main_bp.route('/api/expirary/ingredients')
@login_required
def api_expirary_ingredients():
    """Filter ingredients by expiry: months=0 already expired; 1–12 = within next N months."""
    try:
        from models import Ingredient, SessionLocal
        from sqlalchemy.orm import joinedload
        months = request.args.get('months', 0, type=int)
        if months < 0 or months > 12:
            months = 6
        session = SessionLocal()
        try:
            today = datetime.now().date()
            q = (
                session.query(Ingredient)
                .options(
                    joinedload(Ingredient.category),
                    joinedload(Ingredient.supplier),
                )
                .filter(Ingredient.expiry_date.isnot(None))
            )
            if months == 0:
                q = q.filter(func.date(Ingredient.expiry_date) < today)
            else:
                end = today + relativedelta(months=months)
                q = q.filter(
                    func.date(Ingredient.expiry_date) >= today,
                    func.date(Ingredient.expiry_date) <= end,
                )
            rows = q.order_by(Ingredient.expiry_date.asc()).all()
            out = []
            for ing in rows:
                ed = ing.expiry_date
                ed_s = ed.date().isoformat() if ed and hasattr(ed, 'date') else (ed.isoformat() if ed else None)
                out.append({
                    'id': ing.id,
                    'name': ing.name,
                    'code': ing.code or '',
                    'category': ing.category.name if ing.category else '',
                    'supplier': ing.supplier.name if ing.supplier else '',
                    'expiry_date': ed_s,
                    'stock': float(ing.current_stock or 0),
                    'unit': ing.unit or '',
                })
            return jsonify({'ok': True, 'ingredients': out, 'filter_months': months})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e), 'ingredients': []}), 500


# ---- Business details (CompanyDetails) ----
COMPANY_UPLOAD_DIR = os.path.join(os.path.dirname(__file__), '..', 'static', 'uploads', 'company')


def _company_serialize(c):
    if not c:
        return None
    lp = (getattr(c, 'logo_path', None) or '').strip()
    logo_url = ''
    if lp:
        if lp.startswith('uploads/'):
            logo_url = url_for('static', filename=lp)
        elif lp.startswith('static/'):
            logo_url = url_for('static', filename=lp.replace('static/', '', 1))
        else:
            logo_url = url_for('main.api_company_logo')
    return {
        'id': c.id,
        'name': c.name or '',
        'address': c.address or '',
        'phone': c.phone or '',
        'email': c.email or '',
        'website': c.website or '',
        'pn': c.pn or '',
        'allow_negative_stock': bool(getattr(c, 'allow_negative_stock', False)),
        'allow_email': bool(getattr(c, 'allow_email', False)),
        'logo_url': logo_url,
    }


@main_bp.route('/api/company')
@login_required
def api_company_get():
    try:
        from models import CompanyDetails, SessionLocal
        session = SessionLocal()
        try:
            c = session.query(CompanyDetails).first()
            return jsonify({'ok': True, 'company': _company_serialize(c)})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/company', methods=['PUT'])
@login_required
def api_company_put():
    try:
        from models import CompanyDetails, SessionLocal
        data = request.get_json() or {}
        name = (data.get('name') or '').strip()
        address = (data.get('address') or '').strip()
        if not name or not address:
            return jsonify({'ok': False, 'error': 'Company name and address are required.'}), 400
        session = SessionLocal()
        try:
            c = session.query(CompanyDetails).first()
            if not c:
                c = CompanyDetails(
                    name=name,
                    address=address,
                    phone=(data.get('phone') or '').strip() or '-',
                    email=(data.get('email') or '').strip() or '-',
                )
                session.add(c)
            c.name = name
            c.address = address
            c.phone = (data.get('phone') or '').strip() or '-'
            c.email = (data.get('email') or '').strip() or '-'
            c.website = (data.get('website') or '').strip()
            c.pn = (data.get('pn') or '').strip()
            c.allow_negative_stock = bool(data.get('allow_negative_stock'))
            c.allow_email = bool(data.get('allow_email'))
            session.commit()
            return jsonify({'ok': True, 'company': _company_serialize(c)})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/company/logo', methods=['POST'])
@login_required
def api_company_logo_upload():
    try:
        from models import CompanyDetails, SessionLocal
        f = request.files.get('file')
        if not f or not f.filename:
            return jsonify({'ok': False, 'error': 'No file'}), 400
        ext = os.path.splitext(f.filename)[1].lower()
        if ext not in ('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.ico', '.webp'):
            return jsonify({'ok': False, 'error': 'Invalid image type'}), 400
        os.makedirs(COMPANY_UPLOAD_DIR, exist_ok=True)
        fn = secure_filename('logo_' + datetime.now().strftime('%Y%m%d_%H%M%S') + ext)
        path = os.path.join(COMPANY_UPLOAD_DIR, fn)
        f.save(path)
        rel = 'uploads/company/' + fn
        session = SessionLocal()
        try:
            c = session.query(CompanyDetails).first()
            if not c:
                c = CompanyDetails(name='Business', address='-', phone='-', email='-')
                session.add(c)
            c.logo_path = rel.replace('\\', '/')
            session.commit()
            return jsonify({'ok': True, 'logo_url': url_for('static', filename=rel)})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/company/logo')
@login_required
def api_company_logo():
    """Serve existing logo from DB path (absolute or under POS / static)."""
    try:
        from models import CompanyDetails, SessionLocal
        session = SessionLocal()
        try:
            c = session.query(CompanyDetails).first()
            if not c or not (getattr(c, 'logo_path', None) or '').strip():
                return '', 404
            p = (c.logo_path or '').strip()
            if p.startswith('uploads/'):
                full = os.path.join(current_app.root_path, 'static', p)
            elif p.startswith('static/'):
                full = os.path.join(current_app.root_path, p)
            elif os.path.isabs(p):
                full = p
            else:
                pos_root = os.path.abspath(os.path.join(current_app.root_path, '..', '..', 'POSRESTURANT'))
                full = os.path.normpath(os.path.join(pos_root, p))
            if os.path.isfile(full):
                ext = os.path.splitext(full)[1].lower()
                mime = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png', '.gif': 'image/gif', '.webp': 'image/webp', '.ico': 'image/x-icon'}.get(ext, 'application/octet-stream')
                return send_file(full, mimetype=mime)
            return '', 404
        finally:
            session.close()
    except Exception:
        return '', 404


# ---- Backup settings (BackupSetting model) ----
def _backup_settings_row(session):
    from models import BackupSetting
    row = session.query(BackupSetting).first()
    if not row:
        default_dir = os.path.join(os.getcwd(), 'backups')
        os.makedirs(default_dir, exist_ok=True)
        row = BackupSetting(
            auto_backup_enabled=False,
            daily_backup_time='02:00',
            instant_backup_enabled=False,
            backup_on_close=False,
            backup_directory=default_dir,
        )
        session.add(row)
        session.commit()
    return row


def _serialize_backup_setting(bs):
    return {
        'auto_backup_enabled': bool(bs.auto_backup_enabled),
        'daily_backup_time': bs.daily_backup_time or '02:00',
        'instant_backup_enabled': bool(bs.instant_backup_enabled),
        'backup_on_close': bool(bs.backup_on_close),
        'backup_directory': bs.backup_directory or '',
        'last_backup_date': bs.last_backup_date.isoformat() if getattr(bs, 'last_backup_date', None) else None,
    }


@main_bp.route('/api/backup-settings')
@login_required
def api_backup_settings_get():
    try:
        from models import BackupSetting, SessionLocal
        session = SessionLocal()
        try:
            bs = _backup_settings_row(session)
            return jsonify({'ok': True, 'settings': _serialize_backup_setting(bs)})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/backup-settings', methods=['PUT'])
@login_required
def api_backup_settings_put():
    try:
        from models import BackupSetting, SessionLocal
        data = request.get_json() or {}
        session = SessionLocal()
        try:
            bs = _backup_settings_row(session)
            if 'auto_backup_enabled' in data:
                bs.auto_backup_enabled = bool(data['auto_backup_enabled'])
            if 'daily_backup_time' in data:
                bs.daily_backup_time = (data.get('daily_backup_time') or '02:00')[:5]
            if 'instant_backup_enabled' in data:
                bs.instant_backup_enabled = bool(data['instant_backup_enabled'])
            if 'backup_on_close' in data:
                bs.backup_on_close = bool(data['backup_on_close'])
            if 'backup_directory' in data:
                d = (data.get('backup_directory') or '').strip()
                if d:
                    bs.backup_directory = d
            session.commit()
            return jsonify({'ok': True, 'settings': _serialize_backup_setting(bs)})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/backup-settings/run-backup', methods=['POST'])
@login_required
def api_backup_run_now():
    """Run mysqldump into configured backup directory (MySQL)."""
    try:
        from models import BackupSetting, SessionLocal
        uri = current_app.config.get('SQLALCHEMY_DATABASE_URI') or current_app.config.get('DATABASE_URL') or ''
        if not uri or 'mysql' not in str(uri).lower():
            return jsonify({'ok': False, 'error': 'Automated SQL dump requires a MySQL database URL in config.'}), 400
        from sqlalchemy.engine.url import make_url
        u = make_url(uri)
        session = SessionLocal()
        try:
            bs = _backup_settings_row(session)
            out_dir = (bs.backup_directory or '').strip() or os.path.join(os.getcwd(), 'backups')
            os.makedirs(out_dir, exist_ok=True)
            ts = datetime.now().strftime('%Y%m%d_%H%M%S')
            out_path = os.path.join(out_dir, f'pos_backup_{ts}.sql')
            env = os.environ.copy()
            if u.password:
                env['MYSQL_PWD'] = u.password
            cmd = [
                'mysqldump',
                f'-h{u.host or "127.0.0.1"}',
                f'-P{u.port or 3306}',
                f'-u{u.username or "root"}',
                '--single-transaction',
                '--routines',
                '--events',
                u.database,
            ]
            with open(out_path, 'wb') as dumpf:
                r = subprocess.run(cmd, stdout=dumpf, stderr=subprocess.PIPE, env=env)
            if r.returncode != 0:
                err = (r.stderr or b'').decode('utf-8', errors='replace')
                if os.path.isfile(out_path):
                    try:
                        os.remove(out_path)
                    except OSError:
                        pass
                return jsonify({'ok': False, 'error': 'mysqldump failed: ' + err[:500]}), 500
            bs.last_backup_date = datetime.now()
            session.commit()
            return jsonify({'ok': True, 'path': out_path, 'settings': _serialize_backup_setting(bs)})
        except FileNotFoundError:
            return jsonify({'ok': False, 'error': 'mysqldump not found. Install MySQL client tools and add to PATH.'}), 500
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/company')
@login_required
def company():
    return render_template('company.html')


@main_bp.route('/employees')
@login_required
def employees():
    return render_template('employees.html')


@main_bp.route('/backup')
@login_required
def backup():
    return render_template('backup.html')


@main_bp.route('/expirary')
@login_required
def expirary():
    return render_template('expirary.html')


@main_bp.route('/purchase-orders')
@login_required
def purchase_orders():
    return render_template('purchase_orders.html')


# --- Purchase orders API (CreatePurchaseOrderDialog + history parity with desktop) ---


@main_bp.route('/api/purchase-orders/options')
@login_required
def api_purchase_orders_options():
    try:
        from models import SessionLocal, Customer, Ingredient, Product, Bank, Warehouse

        session = SessionLocal()
        try:
            vendors = session.query(Customer).order_by(Customer.name).limit(5000).all()
            ingredients = session.query(Ingredient).order_by(Ingredient.name).limit(5000).all()
            products = session.query(Product).order_by(Product.name).limit(5000).all()
            banks = session.query(Bank).order_by(Bank.name).all()
            warehouses = session.query(Warehouse).order_by(Warehouse.name).all()
            return jsonify(
                {
                    'ok': True,
                    'register_open': is_register_open(),
                    'vendors': [{'id': c.id, 'name': c.name} for c in vendors],
                    'ingredients': [
                        {'id': i.id, 'name': i.name, 'unit': getattr(i, 'unit', '') or ''}
                        for i in ingredients
                    ],
                    'products': [{'id': p.id, 'name': p.name} for p in products],
                    'banks': [
                        {'id': b.id, 'name': b.name, 'balance': float(b.current_balance or 0)}
                        for b in banks
                    ],
                    'warehouses': [{'id': w.id, 'name': w.name} for w in warehouses],
                }
            )
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/purchase-orders', methods=['GET'])
@login_required
def api_purchase_orders_list():
    try:
        from models import SessionLocal

        from app.po_service import build_po_query, po_row_dict

        session = SessionLocal()
        try:
            lim = request.args.get('limit', 500)
            try:
                lim = max(1, min(2000, int(lim)))
            except (TypeError, ValueError):
                lim = 500
            args = {
                'status': request.args.get('status'),
                'date_from': request.args.get('date_from'),
                'date_to': request.args.get('date_to'),
                'vendor': request.args.get('vendor'),
                'product': request.args.get('product'),
            }
            q = build_po_query(session, args)
            rows = q.limit(lim).all()
            return jsonify({'ok': True, 'rows': [po_row_dict(p) for p in rows]})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/purchase-orders/<int:po_id>', methods=['GET'])
@login_required
def api_purchase_orders_get(po_id):
    try:
        from models import SessionLocal, PurchaseOrder, PurchaseOrderItem
        from sqlalchemy.orm import joinedload

        from app.po_service import po_detail_dict

        session = SessionLocal()
        try:
            po = (
                session.query(PurchaseOrder)
                .options(
                    joinedload(PurchaseOrder.customer),
                    joinedload(PurchaseOrder.items).joinedload(PurchaseOrderItem.product),
                    joinedload(PurchaseOrder.items).joinedload(PurchaseOrderItem.ingredient),
                )
                .filter_by(id=po_id)
                .first()
            )
            if not po:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            return jsonify({'ok': True, 'purchase_order': po_detail_dict(po)})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/purchase-orders', methods=['POST'])
@login_required
def api_purchase_orders_create():
    try:
        from models import SessionLocal, PurchaseOrder
        from sqlalchemy.orm import joinedload

        from app.po_service import create_or_update_purchase_order, po_detail_dict

        data = request.get_json() or {}
        session = SessionLocal()
        try:
            po = create_or_update_purchase_order(
                session, user_id=current_user.id, data=data, edit_po=None
            )
            po = (
                session.query(PurchaseOrder)
                .options(
                    joinedload(PurchaseOrder.customer),
                    joinedload(PurchaseOrder.items),
                )
                .filter_by(id=po.id)
                .first()
            )
            return jsonify({'ok': True, 'purchase_order': po_detail_dict(po)})
        except ValueError as ve:
            return jsonify({'ok': False, 'error': str(ve)}), 400
        except Exception as e:
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/purchase-orders/<int:po_id>', methods=['PUT'])
@login_required
def api_purchase_orders_update(po_id):
    try:
        from models import SessionLocal, PurchaseOrder, PurchaseOrderItem
        from sqlalchemy.orm import joinedload

        from app.po_service import create_or_update_purchase_order, po_detail_dict

        data = request.get_json() or {}
        session = SessionLocal()
        try:
            po = (
                session.query(PurchaseOrder)
                .options(
                    joinedload(PurchaseOrder.customer),
                    joinedload(PurchaseOrder.items),
                )
                .filter_by(id=po_id)
                .first()
            )
            if not po:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            po = create_or_update_purchase_order(
                session, user_id=current_user.id, data=data, edit_po=po
            )
            po = (
                session.query(PurchaseOrder)
                .options(
                    joinedload(PurchaseOrder.customer),
                    joinedload(PurchaseOrder.items),
                )
                .filter_by(id=po.id)
                .first()
            )
            return jsonify({'ok': True, 'purchase_order': po_detail_dict(po)})
        except ValueError as ve:
            return jsonify({'ok': False, 'error': str(ve)}), 400
        except Exception as e:
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/api/purchase-orders/<int:po_id>/receive', methods=['POST'])
@login_required
def api_purchase_orders_receive(po_id):
    try:
        from models import SessionLocal

        from app.po_service import mark_received

        session = SessionLocal()
        try:
            mark_received(session, po_id, current_user.id)
            return jsonify({'ok': True})
        except ValueError as ve:
            return jsonify({'ok': False, 'error': str(ve)}), 400
        except Exception as e:
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@main_bp.route('/reports')
@login_required
def reports():
    return render_template('reports.html')
