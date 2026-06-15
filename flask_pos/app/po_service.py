"""Purchase order create/list/receive — aligned with POSRESTURANT PurchaseOrderForm + history."""
from __future__ import annotations

import os
import sys

# POSRESTURANT SQLAlchemy models (same import path as app.routes.main)
_pos_src = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "POSRESTURANT", "src"))
if _pos_src not in sys.path:
    sys.path.insert(0, _pos_src)

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import false, func, or_
from sqlalchemy.orm import Session, joinedload


def parse_order_datetime(date_str: Optional[str]):
    from models import get_local_time

    if not date_str:
        return get_local_time()
    d = datetime.strptime(str(date_str)[:10], "%Y-%m-%d").date()
    ref = get_local_time()
    return ref.replace(year=d.year, month=d.month, day=d.day, hour=0, minute=0, second=0, microsecond=0)


def parse_expiry(val: Optional[str]):
    if not val:
        return None
    try:
        from models import get_local_time

        d = datetime.strptime(str(val)[:10], "%Y-%m-%d").date()
        ref = get_local_time()
        return ref.replace(
            year=d.year, month=d.month, day=d.day, hour=0, minute=0, second=0, microsecond=0
        )
    except ValueError:
        return None


def po_row_dict(po) -> Dict[str, Any]:
    items = po.items or []
    parts = []
    for it in items:
        if it.product:
            parts.append(f"{it.product.name} (Qty: {it.quantity})")
        elif it.ingredient:
            parts.append(f"{it.ingredient.name} (Qty: {it.quantity})")
    pt = getattr(po, "purchase_type", None) or "inventory"
    pt_label = "Restaurant Supplies" if pt == "restaurant_supplies" else "Inventory"
    st = po.status.value if hasattr(po.status, "value") else str(po.status)
    return {
        "id": po.id,
        "vendor": po.customer.name if po.customer else "N/A",
        "payment_method": po.payment_method,
        "purchase_type": pt,
        "purchase_type_label": pt_label,
        "order_date": po.order_date.strftime("%Y-%m-%d %H:%M") if po.order_date else "",
        "total_cost": float(po.total_cost or 0),
        "status": st,
        "cash_paid": float(po.cash_paid or 0),
        "items_summary": ", ".join(parts) if parts else "N/A",
        "can_edit": st == "Pending",
        "can_receive": st == "Pending",
    }


def build_po_query(session: Session, args: Dict[str, Any]):
    from models import PurchaseOrder, Customer, PurchaseOrderItem, Product, Ingredient, PurchaseOrderStatusEnum

    q = session.query(PurchaseOrder).options(
        joinedload(PurchaseOrder.customer),
        joinedload(PurchaseOrder.items).joinedload(PurchaseOrderItem.product),
        joinedload(PurchaseOrder.items).joinedload(PurchaseOrderItem.ingredient),
    )
    sf = (args.get("status") or "").strip()
    if sf:
        for e in PurchaseOrderStatusEnum:
            if e.value.lower() == sf.lower():
                q = q.filter(PurchaseOrder.status == e)
                break
    df = args.get("date_from")
    dt_to = args.get("date_to")
    if df:
        try:
            d0 = datetime.strptime(str(df)[:10], "%Y-%m-%d").date()
            q = q.filter(func.date(PurchaseOrder.order_date) >= d0)
        except ValueError:
            pass
    if dt_to:
        try:
            d1 = datetime.strptime(str(dt_to)[:10], "%Y-%m-%d").date()
            q = q.filter(func.date(PurchaseOrder.order_date) <= d1)
        except ValueError:
            pass
    vsearch = (args.get("vendor") or "").strip()
    if vsearch:
        like = f"%{vsearch.lower()}%"
        ids = [r[0] for r in session.query(Customer.id).filter(func.lower(Customer.name).like(like)).all()]
        if ids:
            q = q.filter(PurchaseOrder.customer_id.in_(ids))
        else:
            q = q.filter(false())
    psearch = (args.get("product") or "").strip()
    if psearch:
        like = f"%{psearch.lower()}%"
        subq = (
            session.query(PurchaseOrderItem.purchase_order_id)
            .outerjoin(Product, PurchaseOrderItem.product_id == Product.id)
            .outerjoin(Ingredient, PurchaseOrderItem.ingredient_id == Ingredient.id)
            .filter(
                or_(
                    func.lower(func.coalesce(Product.name, "")).like(like),
                    func.lower(func.coalesce(Ingredient.name, "")).like(like),
                )
            )
            .distinct()
        )
        q = q.filter(PurchaseOrder.id.in_(subq))
    return q.order_by(PurchaseOrder.order_date.desc())


def po_detail_dict(po) -> Dict[str, Any]:
    base = po_row_dict(po)
    base["customer_id"] = po.customer_id
    base["warehouse_id"] = po.warehouse_id
    base["via"] = po.via
    base["items"] = []
    for it in po.items or []:
        q = it.quantity
        base["items"].append(
            {
                "id": it.id,
                "item_type": "product" if it.product_id else "ingredient",
                "product_id": it.product_id,
                "ingredient_id": it.ingredient_id,
                "quantity": int(q) if q is not None and float(q) == int(q) else float(q or 0),
                "unit_size": int(it.unit_size or 1),
                "purchase_price_per_unit": float(it.purchase_price_per_unit or 0),
                "sale_price_per_unit": float(it.sale_price_per_unit or 0),
                "discount": float(it.discount or 0),
                "total_price": float(it.total_price or 0),
                "expiry_date": it.expiry_date.strftime("%Y-%m-%d") if it.expiry_date else None,
                "translated_name": it.translated_name or "",
            }
        )
    return base


def create_or_update_purchase_order(
    session: Session,
    *,
    user_id: int,
    data: Dict[str, Any],
    edit_po=None,
) -> Any:
    from models import (
        PurchaseOrder,
        PurchaseOrderItem,
        Customer,
        Bank,
        BankTransaction,
        CreditTransaction,
        RegisterSession,
        RegisterSessionStatus,
        PurchaseOrderStatusEnum,
        get_local_time,
    )

    try:
        reg = (
            session.query(RegisterSession)
            .filter(RegisterSession.status == RegisterSessionStatus.open)
            .first()
        )
        if not reg:
            raise ValueError("No open register session. Open CashBook first.")

        customer_id = int(data.get("customer_id") or 0)
        vendor = session.query(Customer).filter_by(id=customer_id).first()
        if not vendor:
            raise ValueError("Please select a valid vendor (customer).")

        payment_method = (data.get("payment_method") or "").strip()
        if payment_method.lower() == "select" or not payment_method:
            raise ValueError("Please select a payment method.")

        purchase_type = (data.get("purchase_type") or "inventory").strip()
        if purchase_type not in ("inventory", "restaurant_supplies"):
            purchase_type = "inventory"

        order_dt = parse_order_datetime(data.get("order_date"))
        warehouse_id = data.get("warehouse_id")
        try:
            warehouse_id = (
                int(warehouse_id) if warehouse_id is not None and str(warehouse_id).strip() != "" else None
            )
        except (TypeError, ValueError):
            warehouse_id = None

        raw_items: List[Dict[str, Any]] = list(data.get("items") or [])
        items_data = []
        for it in raw_items:
            item_type = (it.get("item_type") or "ingredient").lower()
            qty = float(it.get("quantity") or 0)
            if qty <= 0:
                continue
            q_store = max(1, int(round(qty)))
            ppu = float(it.get("purchase_price_per_unit") or 0)
            row_total = max(q_store * ppu, 0.0)
            pid = it.get("product_id")
            iid = it.get("ingredient_id")
            if item_type == "product":
                pid = int(pid) if pid else None
                iid = None
            else:
                iid = int(iid) if iid else None
                pid = None
            if not pid and not iid:
                continue
            items_data.append(
                {
                    "product_id": pid,
                    "ingredient_id": iid,
                    "product_type": "product" if pid else "ingredient",
                    "quantity": q_store,
                    "unit_size": int(it.get("unit_size") or 1),
                    "purchase_price_per_unit": ppu,
                    "sale_price_per_unit": float(it.get("sale_price_per_unit") or 0),
                    "discount_percentage": float(it.get("discount") or 0),
                    "row_total": row_total,
                    "expiry_date": parse_expiry(it.get("expiry_date")),
                    "translated_name": (it.get("translated_name") or "").strip() or None,
                    "shelf_id": it.get("shelf_id"),
                }
            )

        if not items_data:
            raise ValueError("Add at least one line item with quantity & price.")

        total_cost = sum(i["row_total"] for i in items_data)

        cash_paid = 0.0
        vias = "cash"
        credit_amount = 0.0
        pm = payment_method.lower()

        if pm == "credit":
            cash_paid = float(data.get("cash_paid") or 0)
            if cash_paid > total_cost:
                raise ValueError("Cash paid exceeds total cost.")
            credit_amount = total_cost - cash_paid
        elif pm == "bank":
            bank_id = int(data.get("bank_id") or 0)
            bank = session.query(Bank).filter_by(id=bank_id).first()
            if not bank:
                raise ValueError("Select a bank for bank payment.")
            amount = float(total_cost)
            if amount <= 0:
                raise ValueError("Invalid bank payment amount.")
            prev = float(bank.current_balance or 0)
            if prev < amount:
                raise ValueError("Insufficient bank balance.")
            bank.current_balance = prev - amount
            vias = "bank"
            new_bal = float(bank.current_balance or 0)
            bt = BankTransaction(
                bank_id=bank.id,
                register_id=reg.id,
                via="purchase",
                amount=-amount,
                description="Payment for purchase",
                current_balance=new_bal + amount,
                remaining_balance=new_bal,
                transaction_date=get_local_time(),
            )
            session.add(bt)
            session.add(bank)
            cash_paid = amount
            credit_amount = 0.0
        else:
            cash_paid = float(total_cost)

        if edit_po:
            if edit_po.status != PurchaseOrderStatusEnum.pending:
                raise ValueError("Cannot edit a received or closed purchase order.")
            old_vendor = edit_po.customer
            old_credit = float(edit_po.total_cost or 0) - float(edit_po.cash_paid or 0)
            if old_vendor and old_credit:
                old_vendor.current_credit = float(old_vendor.current_credit or 0) + old_credit
                session.add(old_vendor)
            session.query(PurchaseOrderItem).filter_by(purchase_order_id=edit_po.id).delete(
                synchronize_session=False
            )
            po_obj = edit_po
            po_obj.customer_id = customer_id
            po_obj.payment_method = payment_method
            po_obj.order_date = order_dt
            po_obj.expected_delivery_date = order_dt
            po_obj.cash_paid = cash_paid
            po_obj.total_cost = total_cost
            po_obj.warehouse_id = warehouse_id
            po_obj.purchase_type = purchase_type
            po_obj.via = vias
            session.add(po_obj)
            session.flush()
        else:
            po_obj = PurchaseOrder(
                customer_id=customer_id,
                payment_method=payment_method,
                register_id=reg.id,
                via=vias,
                order_date=order_dt,
                expected_delivery_date=order_dt,
                status=PurchaseOrderStatusEnum.pending,
                total_cost=total_cost,
                cash_paid=cash_paid,
                warehouse_id=warehouse_id,
                purchase_type=purchase_type,
            )
            session.add(po_obj)
            session.flush()

        for it in items_data:
            shelf_id = it.get("shelf_id")
            try:
                shelf_id = int(shelf_id) if shelf_id is not None and str(shelf_id).strip() != "" else None
            except (TypeError, ValueError):
                shelf_id = None
            poi = PurchaseOrderItem(
                purchase_order_id=po_obj.id,
                product_id=it["product_id"] if it["product_type"] == "product" else None,
                ingredient_id=it["ingredient_id"] if it["product_type"] == "ingredient" else None,
                quantity=it["quantity"],
                unit_size=it["unit_size"],
                expiry_date=it["expiry_date"],
                purchase_price_per_unit=it["purchase_price_per_unit"],
                sale_price_per_unit=it["sale_price_per_unit"],
                discount=it["discount_percentage"],
                total_price=it["row_total"],
                translated_name=it["translated_name"],
                shelf_id=shelf_id,
            )
            session.add(poi)

        session.flush()

        if pm == "credit" and credit_amount > 0:
            # Desktop shows a warning on limit but still records the PO — match that behaviour.
            vendor.current_credit = float(vendor.current_credit or 0) - credit_amount
            session.add(vendor)
            vct = CreditTransaction(
                customer_id=vendor.id,
                amount=-credit_amount,
                register_id=reg.id,
                via="purchase",
                description=f"Credit from Purchase Order {po_obj.id}",
                current_credit=float(vendor.current_credit or 0) + credit_amount,
                remaining_credit=float(vendor.current_credit or 0),
                transaction_date=get_local_time(),
            )
            session.add(vct)

        try:
            from models import AuditLog

            session.add(
                AuditLog(
                    user_id=user_id,
                    action=f"{'Updated' if edit_po else 'Created'} PO #{po_obj.id}",
                )
            )
        except Exception:
            pass

        session.commit()
        session.refresh(po_obj)
        return po_obj
    except Exception:
        session.rollback()
        raise


def mark_received(session: Session, po_id: int, user_id: int) -> None:
    from models import (
        PurchaseOrder,
        PurchaseOrderItem,
        Product,
        Ingredient,
        WarehouseProduct,
        PurchaseOrderStatusEnum,
        AuditLog,
    )

    try:
        po = (
            session.query(PurchaseOrder)
            .options(
                joinedload(PurchaseOrder.warehouse),
                joinedload(PurchaseOrder.items).joinedload(PurchaseOrderItem.product),
                joinedload(PurchaseOrder.items).joinedload(PurchaseOrderItem.ingredient),
            )
            .filter_by(id=po_id)
            .first()
        )
        if not po:
            raise ValueError("Purchase order not found.")
        if po.status == PurchaseOrderStatusEnum.received:
            raise ValueError("Already marked as received.")
        if po.status == PurchaseOrderStatusEnum.returned:
            raise ValueError("Returned orders cannot be received.")

        warehouse = po.warehouse if po.warehouse_id else None

        for item in po.items or []:
            if item.product_id and item.product:
                product = item.product
                prodct_qty = 0.0
                wh_sum = session.query(func.coalesce(func.sum(WarehouseProduct.stock), 0.0)).filter_by(
                    product_id=product.id
                ).scalar()
                if wh_sum is not None:
                    prodct_qty = float(wh_sum)
                pack_size = max(int(product.pack_size or 1), 1)
                productt_whole = float(product.stock_pack or 0) + (float(product.stock_single or 0) / pack_size)
                product_wholes = productt_whole + prodct_qty
                product_price = product_wholes * float(product.purchase_price_pack or 0)
                item_qty = float(item.quantity or 0)
                priceamounts = item_qty * float(item.purchase_price_per_unit or 0)
                discount = (priceamounts * float(item.discount or 0)) / 100.0
                price_qty_item = priceamounts - discount
                total_qty = product_wholes + item_qty
                total_price = price_qty_item + product_price
                final_price = (total_price / total_qty) if total_qty > 0 else float(product.purchase_price_pack or 0)

                if warehouse:
                    wp = (
                        session.query(WarehouseProduct)
                        .filter_by(warehouse_id=warehouse.id, product_id=product.id)
                        .first()
                    )
                    if wp:
                        wp.stock = float(wp.stock or 0) + item_qty
                        session.add(wp)
                    else:
                        session.add(
                            WarehouseProduct(
                                warehouse_id=warehouse.id,
                                product_id=product.id,
                                stock=item_qty,
                                stock_single=0,
                            )
                        )
                else:
                    product.stock_pack = float(product.stock_pack or 0) + item_qty

                if int(product.pack_size or 1) != int(item.unit_size or 1):
                    product.pack_size = int(item.unit_size or 1)

                if float(product.purchase_price_pack or 0) != float(final_price):
                    product.purchase_price_pack = float(final_price)
                if item.expiry_date:
                    product.expiry_date = item.expiry_date
                if item.sale_price_per_unit:
                    if float(product.sale_price_pack or 0) != float(item.sale_price_per_unit):
                        product.sale_price_pack = float(item.sale_price_per_unit)
                if item.translated_name:
                    product.translated_name = item.translated_name
                if item.shelf_id:
                    product.shelf_id = item.shelf_id
                session.add(product)

            elif item.ingredient_id and item.ingredient:
                ingredient = item.ingredient
                received_qty = float(item.quantity or 0)
                current_stock_before = float(getattr(ingredient, "current_stock", 0.0) or 0.0)
                old_price = float(getattr(ingredient, "purchase_price_per_unit", 0.0) or 0.0)
                discount_pct = float(getattr(item, "discount", 0.0) or 0.0)
                line_price = float(getattr(item, "purchase_price_per_unit", 0.0) or 0.0)
                effective_line_price = max(line_price * (1.0 - (discount_pct / 100.0)), 0.0)
                if received_qty > 0:
                    new_stock = current_stock_before + received_qty
                    if new_stock > 0:
                        new_avg_price = (
                            (current_stock_before * old_price) + (received_qty * effective_line_price)
                        ) / new_stock
                        ingredient.purchase_price_per_unit = float(new_avg_price)
                ingredient.current_stock = current_stock_before + received_qty
                if item.expiry_date:
                    ingredient.expiry_date = item.expiry_date
                if item.translated_name:
                    ingredient.translated_name = item.translated_name
                session.add(ingredient)

        po.status = PurchaseOrderStatusEnum.received
        session.add(po)
        try:
            session.add(
                AuditLog(user_id=user_id, action=f"Marked Purchase Order ID {po_id} as Received")
            )
        except Exception:
            pass
        session.commit()
    except Exception:
        session.rollback()
        raise
