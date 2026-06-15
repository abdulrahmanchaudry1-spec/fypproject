"""Flask POS Application Factory"""
import os
import sys

# Add POSRESTURANT src to path for models
pos_src = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'POSRESTURANT', 'src')
if pos_src not in sys.path:
    sys.path.insert(0, pos_src)

from flask import Flask
from flask_login import LoginManager

def create_app(config_class='config.Config'):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # POS models read DATABASE_URL from the environment — must match Flask before any `import models`.
    from app.db_bootstrap import (
        ensure_mysql_database_exists,
        init_pos_database,
        sync_database_url_from_flask_config,
    )

    db_uri = sync_database_url_from_flask_config(app)
    ensure_mysql_database_exists(app, db_uri)

    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    
    @login_manager.user_loader
    def load_user(user_id):
        from app.models import get_user_by_id
        return get_user_by_id(int(user_id))
    
    from app.routes.auth import auth_bp
    from app.routes.main import main_bp, inject_nav
    from app.routes.management import mgmt_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(main_bp)
    app.register_blueprint(mgmt_bp)
    app.context_processor(inject_nav)

    # Second pass: create any missing tables + run initialize_database() seed/migrations (safe if models already imported).
    init_pos_database(app)

    return app
