"""Flask POS Configuration"""
import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'rms-flask-secret-key-2025'
    DATABASE_URL = os.environ.get('DATABASE_URL') or 'mysql+pymysql://root:Usman5666!!@localhost:3306/pos_ss'
    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True}
    SESSION_COOKIE_SECURE = False
    SESSION_COOKIE_SAMESITE = 'Lax'
