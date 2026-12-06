"""
Authentication and Role-Based Access Control (RBAC) Utilities
"""

from functools import wraps
from flask import session, redirect, url_for, flash, abort, request, g
from werkzeug.security import generate_password_hash, check_password_hash
from app.db import query_one


def hash_password(password: str) -> str:
    """Hash password using Werkzeug scrypt."""
    return generate_password_hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify plain password against hashed password."""
    if not password or not password_hash:
        return False
    return check_password_hash(password_hash, password)


def login_user(user_dict: dict):
    """Store user details in session."""
    session.clear()
    session['user_id'] = user_dict['id']
    session['username'] = user_dict['username']
    session['full_name'] = user_dict['full_name']
    session['email'] = user_dict['email']
    session['role'] = user_dict['role']
    session.permanent = True


def logout_user():
    """Clear session data."""
    session.clear()


def get_current_user():
    """Retrieve full user dict from database or None."""
    if 'user_id' not in session:
        return None
    user = query_one(
        "SELECT id, username, email, full_name, role, is_active, created_at FROM users WHERE id = %s",
        (session['user_id'],)
    )
    return user


def login_required(f):
    """Decorator ensuring the user is signed in."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function


def roles_required(*allowed_roles):
    """Decorator ensuring the user has one of the specified roles."""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in to access this page.', 'warning')
                return redirect(url_for('auth.login', next=request.url))

            user_role = session.get('role')
            if user_role not in allowed_roles:
                flash(f'Access denied. Required role: {", ".join(allowed_roles)}. Your role is: {user_role}.', 'danger')
                return redirect(url_for('dashboard.index'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator
