# controllers/customer_controller.py

from sqlalchemy.orm import Session
from models import Customer
from models import SessionLocal
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)

class CustomerController:
    def __init__(self):
        self.session: Session = SessionLocal()
    
    def get_all_customers(self) -> List[Customer]:
        try:
            return self.session.query(Customer).all()
        except Exception as e:
            logger.exception("Error fetching all customers")
            return []
    
    def get_customer_by_id(self, customer_id: int) -> Optional[Customer]:
        try:
            return self.session.query(Customer).filter(Customer.id == customer_id).first()
        except Exception as e:
            logger.exception(f"Error fetching customer with ID {customer_id}")
            return None
    
    def add_customer(self, name: str, email: str, phone: str, address: str) -> bool:
        try:
            # Check if customer with the same email exists
            existing_customer = self.session.query(Customer).filter(Customer.email == email).first()
            if existing_customer:
                logger.warning(f"Customer with email {email} already exists.")
                return False
            
            customer = Customer(
                name=name,
                email=email,
                phone=phone,
                address=address
            )
            self.session.add(customer)
            self.session.commit()
            logger.info(f"Customer '{name}' added successfully.")
            return True
        except Exception as e:
            logger.exception("Error adding new customer")
            self.session.rollback()
            return False
    
    def edit_customer(self, customer_id: int, name: str, email: str, phone: str, address: str) -> bool:
        try:
            customer = self.session.query(Customer).filter(Customer.id == customer_id).first()
            if not customer:
                logger.warning(f"Customer with ID {customer_id} does not exist.")
                return False
            
            customer.name = name
            customer.email = email
            customer.phone = phone
            customer.address = address
            self.session.commit()
            logger.info(f"Customer ID {customer_id} updated successfully.")
            return True
        except Exception as e:
            logger.exception(f"Error editing customer with ID {customer_id}")
            self.session.rollback()
            return False
    
    def delete_customer(self, customer_id: int) -> bool:
        try:
            customer = self.session.query(Customer).filter(Customer.id == customer_id).first()
            if not customer:
                logger.warning(f"Customer with ID {customer_id} does not exist.")
                return False
            
            self.session.delete(customer)
            self.session.commit()
            logger.info(f"Customer ID {customer_id} deleted successfully.")
            return True
        except Exception as e:
            logger.exception(f"Error deleting customer with ID {customer_id}")
            self.session.rollback()
            return False
    
    def search_customers(self, search_term: str) -> List[Customer]:
        try:
            return self.session.query(Customer).filter(
                (Customer.name.ilike(f"%{search_term}%")) |
                (Customer.id == search_term)
            ).all()
        except Exception as e:
            logger.exception(f"Error searching customers with term '{search_term}'")
            return []
    
    def close_session(self):
        """
        Closes the database session.
        """
        self.session.close()


