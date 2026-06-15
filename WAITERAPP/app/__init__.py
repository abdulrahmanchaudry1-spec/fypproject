from flask import Flask
from flask_sqlalchemy import SQLAlchemy
import os
import sys
from pathlib import Path

db = SQLAlchemy()

def create_app():
    # When bundled with PyInstaller, templates/static live under sys._MEIPASS.
    # We point Flask at explicit folders so the .exe can find them reliably.
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        package_dir = Path(sys._MEIPASS) / "app"
    else:
        package_dir = Path(__file__).resolve().parent

    app = Flask(
        __name__,
        template_folder=str(package_dir / "templates"),
        static_folder=str(package_dir / "static"),
        static_url_path="/static",
    )
    
    # Configuration - connects to SAME MySQL database as POS system
    app.config['SECRET_KEY'] = 'waiter-app-secret-key-2024'
    
    # MySQL connection (same as POS system - MUST match POS database!)
    MYSQL_URL = os.getenv('DATABASE_URL', 'mysql+pymysql://root:Usman5666!!@localhost:3306/pos_ss')
    app.config['SQLALCHEMY_DATABASE_URI'] = MYSQL_URL
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
        'pool_pre_ping': True,
        'pool_size': 5,
        'max_overflow': 10,
        'pool_timeout': 5,
        'pool_recycle': 1800,
    }
    
    # Initialize Extensions
    db.init_app(app)
    
    # Register Blueprints
    from .routes import waiter_bp
    from .api import api_bp
    
    app.register_blueprint(waiter_bp)
    app.register_blueprint(api_bp, url_prefix='/api')
    
    # Create tables + align shared POS schema (defaults for NOT NULL columns, missing waiter columns)
    with app.app_context():
        from . import models
        db.create_all()
        models.ensure_tables_exist(db)
    
    return app

