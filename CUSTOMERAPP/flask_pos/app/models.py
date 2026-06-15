"""User model adapter for Flask-Login - uses POSRESTURANT models"""
import sys
import os

pos_src = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'POSRESTURANT', 'src')
if pos_src not in sys.path:
    sys.path.insert(0, pos_src)

from flask_login import UserMixin

# Import from existing POS models
from models import SessionLocal, User as POSUser, UserRoleEnum, RegisterSession, RegisterSessionStatus
from sqlalchemy import func
from datetime import datetime, timedelta

# Re-export for convenience
SessionLocal = SessionLocal
RegisterSession = RegisterSession
UserRoleEnum = UserRoleEnum


class User(UserMixin):
    """Flask-Login compatible User wrapper around POS User model."""
    def __init__(self, pos_user):
        self._pos = pos_user
        self.id = pos_user.id
        self.username = pos_user.username
        self.role = pos_user.role
        self.first_name = getattr(pos_user, 'first_name', '') or ''
        self.last_name = getattr(pos_user, 'last_name', '') or ''
    
    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip() or self.username
    
    def get_pos_user(self):
        return self._pos


def get_user_by_id(user_id):
    session = SessionLocal()
    try:
        pos_user = session.query(POSUser).filter_by(id=user_id).first()
        if pos_user:
            return User(pos_user)
    finally:
        session.close()
    return None


def authenticate(username, password):
    session = SessionLocal()
    try:
        user = session.query(POSUser).filter_by(username=username).first()
        if user and user.check_password(password):
            return User(user)
    finally:
        session.close()
    return None


def is_register_open():
    session = SessionLocal()
    try:
        rs = (
            session.query(RegisterSession)
            .filter(RegisterSession.status == RegisterSessionStatus.open)
            .first()
        )
        return bool(rs)
    finally:
        session.close()
    return False
