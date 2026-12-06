"""
Authentication Routes: Login, Logout, Profile, User Management & RBAC
"""

from flask import render_template, request, redirect, url_for, flash, session, jsonify
from app.auth import bp
from app.auth.utils import hash_password, verify_password, login_user, logout_user, login_required, roles_required
from app.auth.permissions import (
    VALID_ROLES, ROLE_DESCRIPTIONS, ROLE_ICONS, ROLE_COLORS,
    get_all_modules, get_role_permissions_matrix, get_user_permissions_detail,
    get_role_user_count, get_role_module_count, count_active_admins,
    save_role_permissions, reset_role_permissions,
    save_user_permissions, reset_user_permissions, permission_required
)
from app.db import query_one, query_all, execute_query


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        login_input = request.form.get('username_or_email', '').strip()
        password = request.form.get('password', '').strip()

        if not login_input or not password:
            flash('Please enter both your username/email and password.', 'warning')
            return render_template('auth/login.html')

        user = query_one(
            """
            SELECT id, username, email, password_hash, full_name, role, is_active 
            FROM users 
            WHERE username = %s OR email = %s
            """,
            (login_input, login_input)
        )

        if not user:
            flash('Invalid username/email or password.', 'danger')
            return render_template('auth/login.html')

        if not user.get('is_active'):
            flash('Your account has been deactivated. Please contact the administrator.', 'danger')
            return render_template('auth/login.html')

        if not verify_password(password, user['password_hash']):
            flash('Invalid username/email or password.', 'danger')
            return render_template('auth/login.html')

        login_user(user)
        flash(f"Welcome back, {user['full_name']}! Signed in as {user['role']}.", 'success')

        next_page = request.args.get('next')
        if next_page and next_page.startswith('/'):
            return redirect(next_page)
        return redirect(url_for('dashboard.index'))

    return render_template('auth/login.html')


@bp.route('/logout')
def logout():
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('auth.login'))


@bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user = query_one("SELECT * FROM users WHERE id = %s", (session['user_id'],))

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        current_password = request.form.get('current_password', '').strip()
        new_password = request.form.get('new_password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()

        if not full_name:
            flash('Full Name cannot be empty.', 'warning')
            return render_template('auth/profile.html', user=user)

        execute_query("UPDATE users SET full_name = %s WHERE id = %s", (full_name, session['user_id']))
        session['full_name'] = full_name

        if new_password:
            if not current_password:
                flash('Please enter your current password to set a new password.', 'warning')
                return render_template('auth/profile.html', user=user)

            if not verify_password(current_password, user['password_hash']):
                flash('Incorrect current password.', 'danger')
                return render_template('auth/profile.html', user=user)

            if len(new_password) < 6:
                flash('New password must be at least 6 characters long.', 'warning')
                return render_template('auth/profile.html', user=user)

            if new_password != confirm_password:
                flash('New passwords do not match.', 'danger')
                return render_template('auth/profile.html', user=user)

            new_hash = hash_password(new_password)
            execute_query("UPDATE users SET password_hash = %s WHERE id = %s", (new_hash, session['user_id']))
            flash('Password updated successfully!', 'success')
        else:
            flash('Profile details updated successfully!', 'success')

        return redirect(url_for('auth.profile'))

    return render_template('auth/profile.html', user=user)


@bp.route('/users', methods=['GET', 'POST'])
@login_required
@permission_required('user_management', 'view')
def users():
    if request.method == 'POST':
        # Creating a user requires 'create' permission
        from app.auth.permissions import has_permission
        if not has_permission('user_management', 'create'):
            flash('Access denied. You do not have permission to create users.', 'danger')
            return render_template('errors/403.html'), 403

        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        full_name = request.form.get('full_name', '').strip()
        role = request.form.get('role', 'Site Supervisor')
        password = request.form.get('password', '').strip()

        if role not in VALID_ROLES:
            flash('Invalid role selected.', 'danger')
            return redirect(url_for('auth.users'))

        if not username or not email or not full_name or not password:
            flash('All user fields are required.', 'warning')
            return redirect(url_for('auth.users'))

        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'warning')
            return redirect(url_for('auth.users'))

        existing = query_one(
            "SELECT id FROM users WHERE username = %s OR email = %s",
            (username, email)
        )
        if existing:
            flash('A user with that username or email already exists.', 'danger')
            return redirect(url_for('auth.users'))

        pw_hash = hash_password(password)
        execute_query(
            """
            INSERT INTO users (username, email, password_hash, full_name, role, is_active)
            VALUES (%s, %s, %s, %s, %s, 1)
            """,
            (username, email, pw_hash, full_name, role)
        )
        flash(f"User '{username}' created successfully as {role}.", 'success')
        return redirect(url_for('auth.users'))

    # Search and role filtering
    search_q = request.args.get('search', '').strip()
    role_filter = request.args.get('role', '').strip()

    sql = """
        SELECT u.id, u.username, u.email, u.full_name, u.role, u.is_active, u.created_at,
               (SELECT COUNT(*) FROM user_permission_overrides upo WHERE upo.user_id = u.id) AS override_count
        FROM users u
        WHERE 1=1
    """
    params = []
    if search_q:
        sql += " AND (u.username LIKE %s OR u.full_name LIKE %s OR u.email LIKE %s)"
        like_q = f"%{search_q}%"
        params.extend([like_q, like_q, like_q])
    if role_filter and role_filter in VALID_ROLES:
        sql += " AND u.role = %s"
        params.append(role_filter)
    sql += " ORDER BY u.id ASC"

    all_users = query_all(sql, tuple(params))

    # Build Role Access Cards data
    total_modules = len(get_all_modules())
    role_cards = []
    for r in VALID_ROLES:
        role_cards.append({
            'name': r,
            'user_count': get_role_user_count(r),
            'module_count': get_role_module_count(r),
            'total_modules': total_modules,
            'description': ROLE_DESCRIPTIONS.get(r, ''),
            'icon': ROLE_ICONS.get(r, 'fa-solid fa-user-shield'),
            'color': ROLE_COLORS.get(r, 'secondary')
        })

    return render_template(
        'auth/users.html',
        users=all_users,
        role_cards=role_cards,
        valid_roles=VALID_ROLES,
        search_q=search_q,
        role_filter=role_filter
    )


@bp.route('/users/<int:user_id>/toggle', methods=['POST'])
@login_required
@roles_required('Admin')
def toggle_user(user_id):
    if user_id == session['user_id']:
        flash('You cannot deactivate your own admin account.', 'danger')
        return redirect(url_for('auth.users'))

    target_user = query_one("SELECT id, is_active, username, role FROM users WHERE id = %s", (user_id,))
    if not target_user:
        flash('User not found.', 'danger')
        return redirect(url_for('auth.users'))

    # Prevent deactivating the last active Admin
    if target_user['role'] == 'Admin' and target_user['is_active']:
        if count_active_admins() <= 1:
            flash('Cannot deactivate the last active Admin account.', 'danger')
            return redirect(url_for('auth.users'))

    new_status = 0 if target_user['is_active'] else 1
    execute_query("UPDATE users SET is_active = %s WHERE id = %s", (new_status, user_id))
    action_str = 'activated' if new_status else 'deactivated'
    flash(f"User '{target_user['username']}' has been {action_str}.", 'info')
    return redirect(url_for('auth.users'))


@bp.route('/users/<int:user_id>/access', methods=['GET'])
@login_required
@roles_required('Admin')
def user_access_detail(user_id):
    """Return JSON with full user details and module-by-module permission matrix."""
    user, modules = get_user_permissions_detail(user_id)
    if not user:
        return jsonify({'error': 'User not found.'}), 404

    is_self = (user_id == session.get('user_id'))
    created_str = user['created_at'].strftime('%b %d, %Y') if user.get('created_at') else 'N/A'

    return jsonify({
        'user': {
            'id': user['id'],
            'username': user['username'],
            'full_name': user['full_name'],
            'email': user['email'],
            'role': user['role'],
            'is_active': bool(user['is_active']),
            'created_at': created_str
        },
        'is_self': is_self,
        'valid_roles': list(VALID_ROLES),
        'modules': [
            {
                'module_id': m['module_id'],
                'module_key': m['module_key'],
                'display_name': m['display_name'],
                'icon_class': m['icon_class'],
                'description': m['description'],
                'role_view': bool(m['role_view']),
                'role_create': bool(m['role_create']),
                'role_edit': bool(m['role_edit']),
                'role_delete': bool(m['role_delete']),
                'eff_view': m['eff_view'],
                'eff_create': m['eff_create'],
                'eff_edit': m['eff_edit'],
                'eff_delete': m['eff_delete'],
                'src_view': m['src_view'],
                'src_create': m['src_create'],
                'src_edit': m['src_edit'],
                'src_delete': m['src_delete'],
                'has_override': m['has_override'],
            }
            for m in modules
        ]
    })


@bp.route('/users/<int:user_id>/permissions', methods=['POST'])
@login_required
@roles_required('Admin')
def update_user_permissions(user_id):
    """Save individual user permission overrides and/or role assignment."""
    if user_id == session.get('user_id'):
        return jsonify({'error': 'You cannot modify your own role or permissions.'}), 403

    data = request.get_json(silent=True) or {}
    perms_payload = data.get('permissions')
    new_role = data.get('role')

    if not isinstance(perms_payload, dict):
        return jsonify({'error': 'Invalid permissions payload.'}), 400

    try:
        save_user_permissions(user_id, perms_payload, session['user_id'], new_role=new_role)
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    return jsonify({'success': True, 'message': 'User access permissions saved successfully.'})


@bp.route('/users/<int:user_id>/permissions/reset', methods=['POST'])
@login_required
@roles_required('Admin')
def reset_user_access(user_id):
    """Reset individual user permission overrides back to their assigned role defaults."""
    if user_id == session.get('user_id'):
        return jsonify({'error': 'You cannot modify your own permissions.'}), 403

    target = query_one("SELECT id, username FROM users WHERE id = %s", (user_id,))
    if not target:
        return jsonify({'error': 'User not found.'}), 404

    reset_user_permissions(user_id)
    return jsonify({
        'success': True,
        'message': f"All individual overrides cleared for '{target['username']}'. Inheriting role defaults."
    })


@bp.route('/roles/<role_name>/permissions', methods=['GET'])
@login_required
@roles_required('Admin')
def role_permissions_detail(role_name):
    """Return JSON with role metadata and default permission matrix."""
    if role_name not in VALID_ROLES:
        return jsonify({'error': f'Invalid role: {role_name}'}), 404

    matrix = get_role_permissions_matrix(role_name)
    return jsonify({
        'role': {
            'name': role_name,
            'description': ROLE_DESCRIPTIONS.get(role_name, ''),
            'user_count': get_role_user_count(role_name),
            'module_count': get_role_module_count(role_name),
            'icon': ROLE_ICONS.get(role_name, 'fa-solid fa-user-shield'),
            'color': ROLE_COLORS.get(role_name, 'secondary')
        },
        'matrix': [
            {
                'module_id': m['module_id'],
                'module_key': m['module_key'],
                'display_name': m['display_name'],
                'icon_class': m['icon_class'],
                'description': m['description'],
                'can_view': bool(m['can_view']),
                'can_create': bool(m['can_create']),
                'can_edit': bool(m['can_edit']),
                'can_delete': bool(m['can_delete'])
            }
            for m in matrix
        ]
    })


@bp.route('/roles/<role_name>/permissions', methods=['POST'])
@login_required
@roles_required('Admin')
def update_role_permissions(role_name):
    """Save updated permissions for a role."""
    if role_name not in VALID_ROLES:
        return jsonify({'error': f'Invalid role: {role_name}'}), 404

    data = request.get_json(silent=True) or {}
    perms_payload = data.get('permissions')
    if not isinstance(perms_payload, dict):
        return jsonify({'error': 'Invalid permissions payload.'}), 400

    try:
        save_role_permissions(role_name, perms_payload)
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    return jsonify({
        'success': True,
        'message': f"Permissions for '{role_name}' saved successfully.",
        'module_count': get_role_module_count(role_name)
    })


@bp.route('/roles/<role_name>/permissions/reset', methods=['POST'])
@login_required
@roles_required('Admin')
def reset_role_permissions_route(role_name):
    """Reset a role's permissions back to factory defaults."""
    if role_name not in VALID_ROLES:
        return jsonify({'error': f'Invalid role: {role_name}'}), 404

    reset_role_permissions(role_name)
    return jsonify({
        'success': True,
        'message': f"Permissions for '{role_name}' reset to system defaults."
    })
