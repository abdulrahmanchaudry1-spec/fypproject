# src/models/session_manager.py

from sqlalchemy.orm import Session
from models import SessionLocal

class SessionManager:
    """A simple session manager using context managers."""

    @staticmethod
    def get_session() -> Session:
        """Provide a transactional scope around a series of operations."""
        return SessionLocal()


