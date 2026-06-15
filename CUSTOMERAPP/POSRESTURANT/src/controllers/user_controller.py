# controllers/user_controller.py

from sqlalchemy.orm import Session
from models import User
from models import SessionLocal
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)

class UserController:
    def __init__(self):
        self.session: Session = SessionLocal()
    
    def get_all_users(self) -> List[User]:
        try:
            return self.session.query(User).all()
        except Exception as e:
            logger.exception("Error fetching all users")
            return []
    
    def get_user_by_id(self, user_id: int) -> Optional[User]:
        try:
            return self.session.query(User).filter(User.id == user_id).first()
        except Exception as e:
            logger.exception(f"Error fetching user with ID {user_id}")
            return None
    
    def add_user(self, username: str, password: str, email: str, role: str, status: str) -> bool:
        try:
            # Check if user with the same username or email exists
            existing_user = self.session.query(User).filter(
                (User.username == username) | (User.email == email)
            ).first()
            if existing_user:
                logger.warning(f"User with username '{username}' or email '{email}' already exists.")
                return False
            
            # Hash the password before storing (ensure you have a hashing mechanism)
            hashed_password = self.hash_password(password)
            
            user = User(
                username=username,
                password=hashed_password,
                email=email,
                role=role,
                status=status
            )
            self.session.add(user)
            self.session.commit()
            logger.info(f"User '{username}' added successfully.")
            return True
        except Exception as e:
            logger.exception("Error adding new user")
            self.session.rollback()
            return False
    
    def edit_user(self, user_id: int, email: str, role: str, status: str, password: Optional[str] = None) -> bool:
        try:
            user = self.session.query(User).filter(User.id == user_id).first()
            if not user:
                logger.warning(f"User with ID {user_id} does not exist.")
                return False
            
            user.email = email
            user.role = role
            user.status = status
            if password:
                user.password = self.hash_password(password)
            self.session.commit()
            logger.info(f"User ID {user_id} updated successfully.")
            return True
        except Exception as e:
            logger.exception(f"Error editing user with ID {user_id}")
            self.session.rollback()
            return False
    
    def delete_user(self, user_id: int) -> bool:
        try:
            user = self.session.query(User).filter(User.id == user_id).first()
            if not user:
                logger.warning(f"User with ID {user_id} does not exist.")
                return False
            
            self.session.delete(user)
            self.session.commit()
            logger.info(f"User ID {user_id} deleted successfully.")
            return True
        except Exception as e:
            logger.exception(f"Error deleting user with ID {user_id}")
            self.session.rollback()
            return False
    
    def search_users(self, search_term: str) -> List[User]:
        try:
            return self.session.query(User).filter(
                (User.username.ilike(f"%{search_term}%")) |
                (User.email.ilike(f"%{search_term}%")) |
                (User.id == search_term)
            ).all()
        except Exception as e:
            logger.exception(f"Error searching users with term '{search_term}'")
            return []
    
    def hash_password(self, password: str) -> str:
        """
        Hashes the password using a secure hashing algorithm.
        Replace this with your preferred hashing mechanism.
        """
        import hashlib
        return hashlib.sha256(password.encode('utf-8')).hexdigest()
    
    def close_session(self):
        """
        Closes the database session.
        """
        self.session.close()


