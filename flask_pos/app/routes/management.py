"""CRUD APIs for Accounts (customers), Banks, Users, Employees, and Reports — uses POSRESTURANT models."""
from functools import wraps
from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func, or_

mgmt_bp = Blueprint('mgmt', __name__)


def _role_value():
    r = getattr(current_user, 'role', None)
    return r.value if hasattr(r, 'value') else (str(r) if r else '')


def admin_required_json(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if _role_value() != 'admin':
            return jsonify({'ok': False, 'error': 'Administrator access required'}), 403
        return f(*args, **kwargs)
    return decorated


# ---- Accounts (Customers) ----
@mgmt_bp.route('/api/accounts/customers', methods=['GET'])
@login_required
def api_customers_list():
    try:
        from models import Customer, SessionLocal
        session = SessionLocal()
        try:
            q = request.args.get('q', '').strip()
            page = max(1, request.args.get('page', 1, type=int))
            per_page = min(100, max(10, request.args.get('per_page', 25, type=int)))
            offset = (page - 1) * per_page
            query = session.query(Customer)
            if q:
                like = f'%{q}%'
                query = query.filter(
                    or_(
                        Customer.name.ilike(like),
                        Customer.phone.ilike(like),
                        Customer.email.ilike(like),
                    )
                )
            total = query.count()
            rows = query.order_by(Customer.name.asc()).offset(offset).limit(per_page).all()
            data = [
                {
                    'id': c.id,
                    'name': c.name,
                    'contact_person': c.contact_person or '',
                    'phone': c.phone or '',
                    'whatsapp_number': getattr(c, 'whatsapp_number', '') or '',
                    'email': c.email or '',
                    'address': c.address or '',
                    'credit_limit': float(c.credit_limit or 0),
                    'current_credit': float(c.current_credit or 0),
                    'opening_balance': float(c.opening_balance or 0),
                    'category': c.category or 'Customer',
                    'notes': c.notes or '',
                }
                for c in rows
            ]
            return jsonify({'ok': True, 'customers': data, 'total': total, 'page': page, 'per_page': per_page})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/accounts/customers/<int:cid>', methods=['GET'])
@login_required
def api_customers_get(cid):
    try:
        from models import Customer, SessionLocal
        session = SessionLocal()
        try:
            c = session.query(Customer).filter_by(id=cid).first()
            if not c:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            return jsonify({
                'ok': True,
                'customer': {
                    'id': c.id,
                    'name': c.name,
                    'contact_person': c.contact_person or '',
                    'phone': c.phone or '',
                    'whatsapp_number': getattr(c, 'whatsapp_number', '') or '',
                    'email': c.email or '',
                    'address': c.address or '',
                    'credit_limit': float(c.credit_limit or 0),
                    'current_credit': float(c.current_credit or 0),
                    'opening_balance': float(c.opening_balance or 0),
                    'category': c.category or 'Customer',
                    'notes': c.notes or '',
                },
            })
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/accounts/customers', methods=['POST'])
@login_required
def api_customers_create():
    try:
        from models import Customer, SessionLocal
        data = request.get_json() or {}
        name = (data.get('name') or '').strip()
        if not name:
            return jsonify({'ok': False, 'error': 'Name is required'}), 400
        session = SessionLocal()
        try:
            if session.query(Customer).filter(func.lower(Customer.name) == name.lower()).first():
                return jsonify({'ok': False, 'error': 'A customer with this name already exists'}), 400
            c = Customer(
                name=name,
                contact_person=(data.get('contact_person') or '').strip() or None,
                phone=(data.get('phone') or '').strip() or None,
                whatsapp_number=(data.get('whatsapp_number') or '').strip() or None,
                email=(data.get('email') or '').strip() or None,
                address=(data.get('address') or '').strip() or None,
                credit_limit=float(data.get('credit_limit', 0) or 0),
                current_credit=float(data.get('current_credit', 0) or 0),
                opening_balance=float(data.get('opening_balance', 0) or 0),
                category=(data.get('category') or 'Customer').strip() or 'Customer',
                notes=(data.get('notes') or '').strip() or None,
            )
            session.add(c)
            session.commit()
            return jsonify({'ok': True, 'id': c.id})
        except Exception as e:
            session.rollback()
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/accounts/customers/<int:cid>', methods=['PUT'])
@login_required
def api_customers_update(cid):
    try:
        from models import Customer, SessionLocal
        data = request.get_json() or {}
        session = SessionLocal()
        try:
            c = session.query(Customer).filter_by(id=cid).first()
            if not c:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            if 'name' in data and (data.get('name') or '').strip():
                new_name = data['name'].strip()
                other = session.query(Customer).filter(
                    func.lower(Customer.name) == new_name.lower(), Customer.id != cid
                ).first()
                if other:
                    return jsonify({'ok': False, 'error': 'Name already in use'}), 400
                c.name = new_name
            for fld in ('contact_person', 'phone', 'whatsapp_number', 'email', 'address', 'notes'):
                if fld in data:
                    setattr(c, fld, (data.get(fld) or '').strip() or None)
            if 'credit_limit' in data:
                c.credit_limit = float(data.get('credit_limit') or 0)
            if 'current_credit' in data:
                c.current_credit = float(data.get('current_credit') or 0)
            if 'opening_balance' in data:
                c.opening_balance = float(data.get('opening_balance') or 0)
            if 'category' in data:
                c.category = (data.get('category') or 'Customer').strip() or 'Customer'
            session.commit()
            return jsonify({'ok': True})
        except Exception as e:
            session.rollback()
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/accounts/customers/<int:cid>', methods=['DELETE'])
@login_required
def api_customers_delete(cid):
    try:
        from models import Customer, SessionLocal
        session = SessionLocal()
        try:
            c = session.query(Customer).filter_by(id=cid).first()
            if not c:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            session.delete(c)
            session.commit()
            return jsonify({'ok': True})
        except Exception as e:
            session.rollback()
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


# ---- Banks ----
@mgmt_bp.route('/api/banks', methods=['GET'])
@login_required
def api_banks_list():
    try:
        from models import Bank, SessionLocal
        session = SessionLocal()
        try:
            banks = session.query(Bank).order_by(Bank.name.asc()).all()
            data = [
                {
                    'id': b.id,
                    'name': b.name,
                    'contact_person': b.contact_person or '',
                    'phone': b.phone or '',
                    'email': b.email or '',
                    'address': (b.address or '')[:200],
                    'opening_balance': float(b.opening_balance or 0),
                    'current_balance': float(b.current_balance or 0),
                    'notes': b.notes or '',
                }
                for b in banks
            ]
            return jsonify({'ok': True, 'banks': data})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/banks/<int:bid>', methods=['GET'])
@login_required
def api_banks_get(bid):
    try:
        from models import Bank, SessionLocal
        session = SessionLocal()
        try:
            b = session.query(Bank).filter_by(id=bid).first()
            if not b:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            return jsonify({
                'ok': True,
                'bank': {
                    'id': b.id,
                    'name': b.name,
                    'contact_person': b.contact_person or '',
                    'phone': b.phone or '',
                    'email': b.email or '',
                    'address': b.address or '',
                    'opening_balance': float(b.opening_balance or 0),
                    'current_balance': float(b.current_balance or 0),
                    'notes': b.notes or '',
                },
            })
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/banks', methods=['POST'])
@login_required
def api_banks_create():
    try:
        from models import Bank, SessionLocal
        data = request.get_json() or {}
        name = (data.get('name') or '').strip()
        if not name:
            return jsonify({'ok': False, 'error': 'Name is required'}), 400
        ob = float(data.get('opening_balance', 0) or 0)
        cb = float(data.get('current_balance', ob) or ob)
        session = SessionLocal()
        try:
            if session.query(Bank).filter(func.lower(Bank.name) == name.lower()).first():
                return jsonify({'ok': False, 'error': 'A bank with this name already exists'}), 400
            b = Bank(
                name=name,
                contact_person=(data.get('contact_person') or '').strip() or None,
                phone=(data.get('phone') or '').strip() or None,
                email=(data.get('email') or '').strip() or None,
                address=(data.get('address') or '').strip() or None,
                opening_balance=ob,
                current_balance=cb,
                notes=(data.get('notes') or '').strip() or None,
            )
            session.add(b)
            session.commit()
            return jsonify({'ok': True, 'id': b.id})
        except Exception as e:
            session.rollback()
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/banks/<int:bid>', methods=['PUT'])
@login_required
def api_banks_update(bid):
    try:
        from models import Bank, SessionLocal
        data = request.get_json() or {}
        session = SessionLocal()
        try:
            b = session.query(Bank).filter_by(id=bid).first()
            if not b:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            if 'name' in data and (data.get('name') or '').strip():
                new_name = data['name'].strip()
                o = session.query(Bank).filter(
                    func.lower(Bank.name) == new_name.lower(), Bank.id != bid
                ).first()
                if o:
                    return jsonify({'ok': False, 'error': 'Name already in use'}), 400
                b.name = new_name
            for fld in ('contact_person', 'phone', 'email', 'address', 'notes'):
                if fld in data:
                    setattr(b, fld, (data.get(fld) or '').strip() or None)
            if 'opening_balance' in data:
                b.opening_balance = float(data.get('opening_balance') or 0)
            if 'current_balance' in data:
                b.current_balance = float(data.get('current_balance') or 0)
            session.commit()
            return jsonify({'ok': True})
        except Exception as e:
            session.rollback()
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/banks/<int:bid>/transactions', methods=['GET'])
@login_required
def api_banks_transactions(bid):
    try:
        from models import BankTransaction, SessionLocal
        session = SessionLocal()
        try:
            limit = min(100, max(5, request.args.get('limit', 50, type=int)))
            q = (
                session.query(BankTransaction)
                .filter_by(bank_id=bid)
                .order_by(BankTransaction.transaction_date.desc())
                .limit(limit)
                .all()
            )
            data = [
                {
                    'id': t.id,
                    'transaction_date': t.transaction_date.isoformat() if t.transaction_date else None,
                    'amount': float(t.amount or 0),
                    'description': t.description or '',
                    'current_balance': float(t.current_balance or 0),
                    'remaining_balance': float(t.remaining_balance or 0),
                }
                for t in q
            ]
            return jsonify({'ok': True, 'transactions': data})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/banks/<int:bid>', methods=['DELETE'])
@login_required
def api_banks_delete(bid):
    try:
        from models import Bank, SessionLocal
        session = SessionLocal()
        try:
            b = session.query(Bank).filter_by(id=bid).first()
            if not b:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            session.delete(b)
            session.commit()
            return jsonify({'ok': True})
        except Exception as e:
            session.rollback()
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


# ---- Users (admin) ----
def _serialize_user(u):
    return {
        'id': u.id,
        'username': u.username,
        'email': u.email or '',
        'first_name': u.first_name or '',
        'last_name': u.last_name or '',
        'role': u.role.value if hasattr(u.role, 'value') else str(u.role),
    }


@mgmt_bp.route('/api/users', methods=['GET'])
@login_required
@admin_required_json
def api_users_list():
    try:
        from models import User as POSUser, SessionLocal
        session = SessionLocal()
        try:
            users = session.query(POSUser).order_by(POSUser.username.asc()).all()
            return jsonify({'ok': True, 'users': [_serialize_user(u) for u in users]})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/users', methods=['POST'])
@login_required
@admin_required_json
def api_users_create():
    try:
        from models import User as POSUser, SessionLocal, UserRoleEnum
        data = request.get_json() or {}
        username = (data.get('username') or '').strip()
        password = data.get('password') or ''
        if not username or not password:
            return jsonify({'ok': False, 'error': 'Username and password required'}), 400
        role_s = (data.get('role') or 'salesperson').strip().lower()
        try:
            role = UserRoleEnum[role_s] if role_s in UserRoleEnum.__members__ else UserRoleEnum.salesperson
        except Exception:
            role = UserRoleEnum.salesperson
        session = SessionLocal()
        try:
            if session.query(POSUser).filter_by(username=username).first():
                return jsonify({'ok': False, 'error': 'Username already exists'}), 400
            email = (data.get('email') or '').strip() or None
            if email and session.query(POSUser).filter_by(email=email).first():
                return jsonify({'ok': False, 'error': 'Email already in use'}), 400
            u = POSUser(
                username=username,
                email=email,
                first_name=(data.get('first_name') or 'User').strip() or 'User',
                last_name=(data.get('last_name') or '').strip() or None,
                role=role,
            )
            u.set_password(password)
            session.add(u)
            session.commit()
            return jsonify({'ok': True, 'id': u.id})
        except Exception as e:
            session.rollback()
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/users/<int:uid>', methods=['PUT'])
@login_required
@admin_required_json
def api_users_update(uid):
    try:
        from models import User as POSUser, SessionLocal, UserRoleEnum
        data = request.get_json() or {}
        session = SessionLocal()
        try:
            u = session.query(POSUser).filter_by(id=uid).first()
            if not u:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            if 'username' in data and (data.get('username') or '').strip():
                un = data['username'].strip()
                o = session.query(POSUser).filter(POSUser.username == un, POSUser.id != uid).first()
                if o:
                    return jsonify({'ok': False, 'error': 'Username taken'}), 400
                u.username = un
            if 'email' in data:
                em = (data.get('email') or '').strip() or None
                if em:
                    o = session.query(POSUser).filter(POSUser.email == em, POSUser.id != uid).first()
                    if o:
                        return jsonify({'ok': False, 'error': 'Email taken'}), 400
                u.email = em
            if 'first_name' in data:
                u.first_name = (data.get('first_name') or '').strip() or u.first_name
            if 'last_name' in data:
                u.last_name = (data.get('last_name') or '').strip() or None
            if 'role' in data:
                role_s = (data.get('role') or '').strip().lower()
                if role_s in UserRoleEnum.__members__:
                    u.role = UserRoleEnum[role_s]
            if data.get('password'):
                u.set_password(data['password'])
            session.commit()
            return jsonify({'ok': True})
        except Exception as e:
            session.rollback()
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/users/<int:uid>', methods=['DELETE'])
@login_required
@admin_required_json
def api_users_delete(uid):
    try:
        from models import User as POSUser, SessionLocal
        session = SessionLocal()
        try:
            u = session.query(POSUser).filter_by(id=uid).first()
            if not u:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            if u.id == current_user.id:
                return jsonify({'ok': False, 'error': 'Cannot delete your own account'}), 400
            session.delete(u)
            session.commit()
            return jsonify({'ok': True})
        except Exception as e:
            session.rollback()
            return jsonify({'ok': False, 'error': str(e)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


# ---- Employees ----
@mgmt_bp.route('/api/employees', methods=['GET'])
@login_required
def api_employees_list():
    try:
        from models import Employee, SessionLocal
        session = SessionLocal()
        try:
            rows = session.query(Employee).order_by(Employee.first_name.asc()).all()
            data = [
                {
                    'id': e.id,
                    'first_name': e.first_name,
                    'last_name': e.last_name or '',
                    'email': e.email or '',
                    'phone': e.phone,
                    'address': e.address or '',
                    'role': e.role.value if hasattr(e.role, 'value') else str(e.role),
                    'salary': float(e.salary or 0),
                    'hire_date': e.hire_date.date().isoformat() if e.hire_date else None,
                    'notes': e.notes or '',
                }
                for e in rows
            ]
            return jsonify({'ok': True, 'employees': data})
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/employees', methods=['POST'])
@login_required
def api_employees_create():
    try:
        from models import Employee, SessionLocal, UserRoleEnum
        data = request.get_json() or {}
        fn = (data.get('first_name') or '').strip()
        if not fn:
            return jsonify({'ok': False, 'error': 'First name required'}), 400
        phone = (data.get('phone') or '').strip()
        if not phone:
            return jsonify({'ok': False, 'error': 'Phone required'}), 400
        role_s = (data.get('role') or 'accountant').strip().lower()
        role = UserRoleEnum[role_s] if role_s in UserRoleEnum.__members__ else UserRoleEnum.accountant
        hire_dt = None
        hd = (data.get('hire_date') or '').strip()
        if hd:
            try:
                hire_dt = datetime.strptime(hd[:10], '%Y-%m-%d')
            except ValueError:
                hire_dt = None
        session = SessionLocal()
        try:
            kw = dict(
                first_name=fn,
                last_name=(data.get('last_name') or '').strip() or None,
                email=(data.get('email') or '').strip() or None,
                phone=phone,
                address=(data.get('address') or '').strip() or None,
                role=role,
                salary=float(data.get('salary', 0) or 0),
                notes=(data.get('notes') or '').strip() or None,
            )
            if hire_dt is not None:
                kw['hire_date'] = hire_dt
            e = Employee(**kw)
            session.add(e)
            session.commit()
            return jsonify({'ok': True, 'id': e.id})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/employees/<int:eid>', methods=['PUT'])
@login_required
def api_employees_update(eid):
    try:
        from models import Employee, SessionLocal, UserRoleEnum
        data = request.get_json() or {}
        session = SessionLocal()
        try:
            e = session.query(Employee).filter_by(id=eid).first()
            if not e:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            if 'first_name' in data:
                e.first_name = (data.get('first_name') or '').strip() or e.first_name
            if 'last_name' in data:
                e.last_name = (data.get('last_name') or '').strip() or None
            if 'email' in data:
                e.email = (data.get('email') or '').strip() or None
            if 'phone' in data:
                e.phone = (data.get('phone') or '').strip() or e.phone
            if 'address' in data:
                e.address = (data.get('address') or '').strip() or None
            if 'salary' in data:
                e.salary = float(data.get('salary') or 0)
            if 'notes' in data:
                e.notes = (data.get('notes') or '').strip() or None
            if 'role' in data:
                role_s = (data.get('role') or '').strip().lower()
                if role_s in UserRoleEnum.__members__:
                    e.role = UserRoleEnum[role_s]
            if 'hire_date' in data:
                hd = (data.get('hire_date') or '').strip()
                if hd:
                    try:
                        e.hire_date = datetime.strptime(hd[:10], '%Y-%m-%d')
                    except ValueError:
                        pass
                else:
                    e.hire_date = None
            session.commit()
            return jsonify({'ok': True})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


@mgmt_bp.route('/api/employees/<int:eid>', methods=['DELETE'])
@login_required
def api_employees_delete(eid):
    try:
        from models import Employee, SessionLocal
        session = SessionLocal()
        try:
            e = session.query(Employee).filter_by(id=eid).first()
            if not e:
                return jsonify({'ok': False, 'error': 'Not found'}), 404
            session.delete(e)
            session.commit()
            return jsonify({'ok': True})
        except Exception as ex:
            session.rollback()
            return jsonify({'ok': False, 'error': str(ex)}), 500
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500


# ---- Reports ----
@mgmt_bp.route('/api/reports/summary', methods=['GET'])
@login_required
def api_reports_summary():
    try:
        from models import Sale, FastFoodOrder, PurchaseOrder, Expense, Customer, Product, SessionLocal
        session = SessionLocal()
        try:
            start_s = request.args.get('start', '').strip()
            end_s = request.args.get('end', '').strip()
            today = datetime.now().date()
            if start_s:
                start = datetime.strptime(start_s[:10], '%Y-%m-%d')
            else:
                start = datetime(today.year, today.month, 1)
            if end_s:
                end = datetime.strptime(end_s[:10], '%Y-%m-%d')
                end = end.replace(hour=23, minute=59, second=59)
            else:
                end = datetime(today.year, today.month, today.day, 23, 59, 59)

            trad = session.query(func.coalesce(func.sum(Sale.total_amount), 0)).filter(
                Sale.sale_date >= start,
                Sale.sale_date <= end,
                Sale.fast_food_order_number.is_(None),
            ).scalar() or 0
            ff = session.query(func.coalesce(func.sum(FastFoodOrder.total_amount), 0)).filter(
                FastFoodOrder.created_at >= start,
                FastFoodOrder.created_at <= end,
                FastFoodOrder.order_status != 'cancelled',
            ).scalar() or 0
            purchases = session.query(func.coalesce(func.sum(PurchaseOrder.total_cost), 0)).filter(
                PurchaseOrder.order_date >= start,
                PurchaseOrder.order_date <= end,
            ).scalar() or 0
            expenses = session.query(func.coalesce(func.sum(Expense.amount), 0)).filter(
                Expense.date >= start,
                Expense.date <= end,
            ).scalar() or 0

            # Returns parity (traditional returns are Sale rows with is_return=True; fast-food has cancellations)
            trad_returns = session.query(func.coalesce(func.sum(Sale.total_amount), 0)).filter(
                Sale.sale_date >= start,
                Sale.sale_date <= end,
                Sale.is_return == True,  # noqa: E712
            ).scalar() or 0

            total_sales = float(trad) + float(ff)
            net = total_sales - float(purchases) - float(expenses) - abs(float(trad_returns))

            n_cust = session.query(func.count(Customer.id)).scalar() or 0
            n_prod = session.query(func.count(Product.id)).scalar() or 0
            n_sales_rows = session.query(func.count(Sale.id)).filter(
                Sale.sale_date >= start, Sale.sale_date <= end
            ).scalar() or 0
            n_ff = session.query(func.count(FastFoodOrder.id)).filter(
                FastFoodOrder.created_at >= start,
                FastFoodOrder.created_at <= end,
            ).scalar() or 0

            return jsonify({
                'ok': True,
                'period': {'start': start.isoformat(), 'end': end.isoformat()},
                'sales_traditional': float(trad),
                'sales_fast_food': float(ff),
                'sales_total': total_sales,
                'sales_returns_total': abs(float(trad_returns)),
                'purchases_total': float(purchases),
                'expenses_total': float(expenses),
                'net_estimate': float(net),
                'counts': {
                    'customers': int(n_cust),
                    'products': int(n_prod),
                    'sale_records': int(n_sales_rows),
                    'fast_food_orders': int(n_ff),
                },
            })
        finally:
            session.close()
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 500
