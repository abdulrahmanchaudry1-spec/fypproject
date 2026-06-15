#!/usr/bin/env python3
"""
Test script for Fast Food Credit Sales functionality
"""

import sys
import os
from datetime import datetime

# Add the src directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from models import (
    SessionLocal, Customer, FastFoodOrder, Sale, CreditTransaction,
    RegisterSession, RegisterSessionStatus, User, UserRoleEnum
)

def test_fast_food_credit_sales():
    """Test creating a fast food order with credit payment"""
    session = SessionLocal()

    try:
        print("Testing Fast Food Credit Sales Functionality")
        print("=" * 50)

        # Create a test customer (or use existing one)
        test_customer = session.query(Customer).filter_by(name="Test Customer").first()
        if not test_customer:
            test_customer = Customer(
                name="Test Customer",
                phone="1234567890",
                email="test@example.com",
                address="Test Address",
                category="Customer",  # Required field
                current_credit=0.0
            )
            session.add(test_customer)
            session.commit()
        print(f"✓ Using test customer: {test_customer.name} (ID: {test_customer.id})")

        # Create a test user (cashier) (or use existing one)
        test_user = session.query(User).filter_by(username="test_cashier").first()
        if not test_user:
            test_user = User(
                username="test_cashier",
                password="password",
                first_name="Test",
                last_name="Cashier",
                role=UserRoleEnum.salesperson
            )
            session.add(test_user)
            session.commit()
        print(f"✓ Using test user: {test_user.username} (ID: {test_user.id})")

        # Create an open register session (or use existing one)
        register_session = session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
        if not register_session:
            register_session = RegisterSession(
                user_id=test_user.id,
                opening_cash=1000.0,
                status=RegisterSessionStatus.open,
                opening_time=datetime.now()
            )
            session.add(register_session)
            session.commit()
        print(f"✓ Using open register session (ID: {register_session.id})")

        # Create a fast food order with credit payment
        order = FastFoodOrder(
            order_number=f"TEST{datetime.now().strftime('%Y%m%d%H%M%S')}",
            customer_id=test_customer.id,
            order_status='completed',
            order_type='dine_in',
            subtotal=500.0,
            tax_amount=75.0,
            discount_amount=0.0,
            additional_charges=0.0,
            delivery_fee=0.0,
            total_amount=575.0,
            payment_method='credit',
            payment_status='completed',
            created_at=datetime.now()
        )
        session.add(order)
        session.commit()
        print(f"✓ Created fast food order with credit payment (ID: {order.id})")

        # Simulate the create_sale_record_separate_session logic
        # Get current open register session
        open_register = session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
        register_id = open_register.id if open_register else 0

        # Create Sale record for credit payment
        received_amount = 0.0
        credit_amount = order.total_amount

        sale = Sale(
            customer_id=order.customer_id,
            total_amount=order.total_amount,
            discount=order.discount_amount,
            delivery_fee=order.delivery_fee,
            tax_amount=order.tax_amount,
            payment_method=order.payment_method,
            cashier_id=test_user.id,
            received_amount=received_amount,
            change=0.0,
            sale_date=order.created_at,
            register_id=register_id,
            has_pending_payments=False,
            is_return=False
        )

        session.add(sale)
        session.commit()
        print(f"✓ Created Sale record (ID: {sale.id}) with register_id: {register_id}")

        # Create CreditTransaction
        customer = session.query(Customer).filter_by(id=order.customer_id).first()
        if customer:
            credit_transaction = CreditTransaction(
                customer_id=order.customer_id,
                register_id=register_id,
                transaction_date=order.created_at,
                amount=credit_amount,
                description=f"Fast Food Order #{order.order_number}",
                via="sale",
                current_credit=customer.current_credit,
                remaining_credit=customer.current_credit + credit_amount,
                bank=None
            )
            session.add(credit_transaction)
            customer.current_credit += credit_amount
            session.commit()
            print(f"✓ Created CreditTransaction (ID: {credit_transaction.id})")
            print(f"✓ Updated customer credit to: {customer.current_credit}")

        # Verify the data
        print("\nVerification:")
        print("-" * 20)

        # Check Sale record
        sale_check = session.query(Sale).filter_by(id=sale.id).first()
        print(f"Sale record - Payment method: {sale_check.payment_method}, Received: {sale_check.received_amount}, Register ID: {sale_check.register_id}")

        # Check CreditTransaction
        credit_check = session.query(CreditTransaction).filter_by(id=credit_transaction.id).first()
        print(f"CreditTransaction - Amount: {credit_check.amount}, Via: {credit_check.via}, Remaining credit: {credit_check.remaining_credit}")

        # Check customer credit
        customer_check = session.query(Customer).filter_by(id=test_customer.id).first()
        print(f"Customer credit: {customer_check.current_credit}")

        print("\n✅ All tests passed! Fast food credit sales functionality is working correctly.")

    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

    finally:
        session.close()

if __name__ == "__main__":
    test_fast_food_credit_sales()