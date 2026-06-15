"""Authentication routes"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from app.models import authenticate

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        if not username or not password:
            flash('Please enter both username and password.', 'error')
            return render_template('login.html')
        user = authenticate(username, password)
        if user:
            login_user(user, remember=bool(request.form.get('remember')))
            next_page = request.args.get('next') or url_for('main.dashboard')
            flash(f'Welcome, {user.full_name}!', 'success')
            return redirect(next_page)
        flash('Invalid username or password. Please try again.', 'error')
    return render_template('login.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))
