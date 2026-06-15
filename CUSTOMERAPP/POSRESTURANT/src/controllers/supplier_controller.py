# controllers/supplier_controller.py

from sqlalchemy.orm import Session
from models import Supplier
from models import SessionLocal
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)

class SupplierController:
    def __init__(self):
        self.session: Session = SessionLocal()
    
    def get_all_suppliers(self) -> List[Supplier]:
        try:
            return self.session.query(Supplier).all()
        except Exception as e:
            logger.exception("Error fetching all suppliers")
            return []
    
    def get_supplier_by_id(self, supplier_id: int) -> Optional[Supplier]:
        try:
            return self.session.query(Supplier).filter(Supplier.id == supplier_id).first()
        except Exception as e:
            logger.exception(f"Error fetching supplier with ID {supplier_id}")
            return None
    
    def add_supplier(self, name: str, email: str, phone: str, address: str) -> bool:
        try:
            # Check if supplier with the same email exists
            existing_supplier = self.session.query(Supplier).filter(Supplier.email == email).first()
            if existing_supplier:
                logger.warning(f"Supplier with email {email} already exists.")
                return False
            
            supplier = Supplier(
                name=name,
                email=email,
                phone=phone,
                address=address
            )
            self.session.add(supplier)
            self.session.commit()
            logger.info(f"Supplier '{name}' added successfully.")
            return True
        except Exception as e:
            logger.exception("Error adding new supplier")
            self.session.rollback()
            return False
    
    def edit_supplier(self, supplier_id: int, name: str, email: str, phone: str, address: str) -> bool:
        try:
            supplier = self.session.query(Supplier).filter(Supplier.id == supplier_id).first()
            if not supplier:
                logger.warning(f"Supplier with ID {supplier_id} does not exist.")
                return False
            
            supplier.name = name
            supplier.email = email
            supplier.phone = phone
            supplier.address = address
            self.session.commit()
            logger.info(f"Supplier ID {supplier_id} updated successfully.")
            return True
        except Exception as e:
            logger.exception(f"Error editing supplier with ID {supplier_id}")
            self.session.rollback()
            return False
    
    def delete_supplier(self, supplier_id: int) -> bool:
        try:
            supplier = self.session.query(Supplier).filter(Supplier.id == supplier_id).first()
            if not supplier:
                logger.warning(f"Supplier with ID {supplier_id} does not exist.")
                return False
            
            self.session.delete(supplier)
            self.session.commit()
            logger.info(f"Supplier ID {supplier_id} deleted successfully.")
            return True
        except Exception as e:
            logger.exception(f"Error deleting supplier with ID {supplier_id}")
            self.session.rollback()
            return False
    
    def search_suppliers(self, search_term: str) -> List[Supplier]:
        try:
            return self.session.query(Supplier).filter(
                (Supplier.name.ilike(f"%{search_term}%")) |
                (Supplier.id == search_term)
            ).all()
        except Exception as e:
            logger.exception(f"Error searching suppliers with term '{search_term}'")
            return []
    
    def close_session(self):
        """
        Closes the database session.
        """
        self.session.close()


