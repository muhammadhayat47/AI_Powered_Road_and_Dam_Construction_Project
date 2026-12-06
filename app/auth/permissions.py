"""
RBAC Permission Helpers for InfraOps AI
Provides permission_required decorator and helpers to check user access.
Individual user overrides take precedence over role defaults.
"""

from functools import wraps
from flask import session, redirect, url_for, flash, render_template, request, jsonify, g
from app.db import query_one, query_all, execute_query

VALID_ROLES = ('Admin', 'Project Manager', 'Site Supervisor', 'Data Entry Staff')

ROLE_DESCRIPTIONS = {
    'Admin': 'Full system access including user management, security settings, and all administrative functions.',
    'Project Manager': 'Manages construction projects, tasks, budgets, procurement, and AI prediction tools.',
    'Site Supervisor': 'Oversees field operations, task progress, inventory, and site-level reporting.',
    'Data Entry Staff': 'Enters and updates records for expenses, inventory, workforce, and deliveries.'
}

ROLE_ICONS = {
    'Admin': 'fa-solid fa-shield-halved',
    'Project Manager': 'fa-solid fa-helmet-safety',
    'Site Supervisor': 'fa-solid fa-hard-hat',
    'Data Entry Staff': 'fa-solid fa-keyboard'
}

ROLE_COLORS = {
    'Admin': 'danger',
    'Project Manager': 'primary',
    'Site Supervisor': 'success',
    'Data Entry Staff': 'secondary'
}

# Single source of truth for factory-default role permissions
# Tuple order: (can_view, can_create, can_edit, can_delete)
DEFAULT_ROLE_PERMISSIONS = {
    'Admin': {
        'dashboard':       (1, 1, 1, 1),
        'projects':        (1, 1, 1, 1),
        'tasks':           (1, 1, 1, 1),
        'expenses':        (1, 1, 1, 1),
        'inventory':       (1, 1, 1, 1),
        'suppliers':       (1, 1, 1, 1),
        'purchase_orders': (1, 1, 1, 1),
        'goods_receipts':  (1, 1, 1, 1),
        'workforce':       (1, 1, 1, 1),
        'risk':            (1, 1, 1, 1),
        'ai_prediction':   (1, 1, 1, 1),
        'reports':         (1, 1, 1, 1),
        'chatbot':         (1, 1, 1, 1),
        'user_management': (1, 1, 1, 1),
    },
    'Project Manager': {
        'dashboard':       (1, 1, 1, 1),
        'projects':        (1, 1, 1, 0),
        'tasks':           (1, 1, 1, 1),
        'expenses':        (1, 1, 1, 1),
        'inventory':       (1, 1, 1, 1),
        'suppliers':       (1, 1, 1, 0),
        'purchase_orders': (1, 1, 1, 0),
        'goods_receipts':  (1, 1, 1, 0),
        'workforce':       (1, 1, 1, 0),
        'risk':            (1, 1, 1, 1),
        'ai_prediction':   (1, 1, 1, 1),
        'reports':         (1, 1, 1, 1),
        'chatbot':         (1, 1, 1, 1),
        'user_management': (0, 0, 0, 0),
    },
    'Site Supervisor': {
        'dashboard':       (1, 0, 0, 0),
        'projects':        (1, 0, 0, 0),
        'tasks':           (1, 1, 1, 0),
        'expenses':        (1, 1, 1, 0),
        'inventory':       (1, 1, 1, 0),
        'suppliers':       (1, 0, 0, 0),
        'purchase_orders': (1, 0, 0, 0),
        'goods_receipts':  (1, 1, 0, 0),
        'workforce':       (1, 1, 1, 0),
        'risk':            (1, 0, 0, 0),
        'ai_prediction':   (1, 0, 0, 0),
        'reports':         (1, 0, 0, 0),
        'chatbot':         (1, 1, 0, 0),
        'user_management': (0, 0, 0, 0),
    },
    'Data Entry Staff': {
        'dashboard':       (1, 0, 0, 0),
        'projects':        (1, 0, 0, 0),
        'tasks':           (1, 0, 0, 0),
        'expenses':        (1, 1, 1, 0),
        'inventory':       (1, 1, 1, 0),
        'suppliers':       (1, 0, 0, 0),
        'purchase_orders': (1, 0, 0, 0),
        'goods_receipts':  (1, 0, 0, 0),
        'workforce':       (1, 1, 1, 0),
        'risk':            (0, 0, 0, 0),
        'ai_prediction':   (0, 0, 0, 0),
        'reports':         (1, 0, 0, 0),
        'chatbot':         (1, 0, 0, 0),
        'user_management': (0, 0, 0, 0),
    },
}


def _is_api_request():
    """Return True if the incoming request expects a JSON response."""
    if request.is_json:
        return True
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return True
    accept = request.headers.get('Accept', '')
    if 'application/json' in accept and 'text/html' not in accept:
        return True
    if '/api/' in request.path:
        return True
    return False


def get_user_permissions(user_id=None, role=None):
    """
    Build a dict of effective permissions for a user.
    Returns: { 'module_key': {'view': bool, 'create': bool, 'edit': bool, 'delete': bool, 'source': str}, ... }
    Results for the active session user are cached on flask.g for the duration of the request.
    """
    uid = user_id or session.get('user_id')
    user_role = role or session.get('role')
    is_session_user = (user_id is None and role is None)

    if is_session_user and hasattr(g, '_rbac_perms') and g._rbac_perms is not None:
        return g._rbac_perms

    if not uid or not user_role:
        if is_session_user:
            g._rbac_perms = {}
        return {}

    role_rows = query_all("""
        SELECT sm.module_key, rp.can_view, rp.can_create, rp.can_edit, rp.can_delete
        FROM role_permissions rp
        JOIN system_modules sm ON sm.id = rp.module_id
        WHERE rp.role = %s
    """, (user_role,))

    perms = {}
    for r in role_rows:
        perms[r['module_key']] = {
            'view':   bool(r['can_view']),
            'create': bool(r['can_create']),
            'edit':   bool(r['can_edit']),
            'delete': bool(r['can_delete']),
            'source': 'role'
        }

    override_rows = query_all("""
        SELECT sm.module_key, upo.can_view, upo.can_create, upo.can_edit, upo.can_delete
        FROM user_permission_overrides upo
        JOIN system_modules sm ON sm.id = upo.module_id
        WHERE upo.user_id = %s
    """, (uid,))

    for ov in override_rows:
        mk = ov['module_key']
        if mk not in perms:
            perms[mk] = {'view': False, 'create': False, 'edit': False, 'delete': False, 'source': 'override'}

        has_override = False
        for action_col, action_key in [('can_view', 'view'), ('can_create', 'create'), ('can_edit', 'edit'), ('can_delete', 'delete')]:
            if ov[action_col] is not None:
                perms[mk][action_key] = bool(ov[action_col])
                has_override = True

        if has_override:
            perms[mk]['source'] = 'override' if perms[mk]['source'] == 'override' else 'mixed'

    if is_session_user:
        g._rbac_perms = perms
    return perms


def clear_permission_cache():
    """Clear per-request cached permissions on flask.g."""
    if hasattr(g, '_rbac_perms'):
        g._rbac_perms = None


def has_permission(module_key, action='view'):
    """Check if the current session user has a specific permission."""
    if 'user_id' not in session:
        return False

    # Check live user role/active status if needed, or use session + DB overrides
    if session.get('role') == 'Admin':
        return True

    perms = get_user_permissions()
    mod = perms.get(module_key, {})
    return bool(mod.get(action, False))


def permission_required(module_key, action='view'):
    """
    Decorator: @permission_required('projects', 'edit')
    Enforces RBAC permissions on backend routes and API endpoints.
    Returns 403 JSON for API/AJAX requests, or 403 Forbidden HTML page for browser requests.
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                if _is_api_request():
                    return jsonify({'error': 'Authentication required.'}), 401
                flash('Please log in to access this page.', 'warning')
                return redirect(url_for('auth.login', next=request.url))

            # Verify user is still active in DB
            db_user = query_one("SELECT role, is_active FROM users WHERE id = %s", (session['user_id'],))
            if not db_user or not db_user['is_active']:
                session.clear()
                if _is_api_request():
                    return jsonify({'error': 'Account is inactive.'}), 401
                flash('Your account is inactive or unavailable.', 'danger')
                return redirect(url_for('auth.login'))

            # Sync role in case Admin updated it while user was logged in
            if db_user['role'] != session.get('role'):
                session['role'] = db_user['role']
                clear_permission_cache()

            if not has_permission(module_key, action):
                msg = f'Access denied. You do not have {action} permission for {module_key.replace("_", " ").title()}.'
                if _is_api_request():
                    return jsonify({'error': msg, 'module': module_key, 'action': action}), 403
                flash(msg, 'danger')
                return render_template('errors/403.html'), 403

            return f(*args, **kwargs)
        return decorated_function
    return decorator


def get_all_modules():
    """Return all system modules sorted by sort_order."""
    return query_all("SELECT * FROM system_modules ORDER BY sort_order ASC")


def get_role_permissions_matrix(role):
    """
    Return full permissions matrix for a role.
    Returns list of dicts with module info + permission bools.
    """
    return query_all("""
        SELECT sm.id AS module_id, sm.module_key, sm.display_name, sm.icon_class,
               sm.sort_order, sm.description,
               COALESCE(rp.can_view, 0) AS can_view,
               COALESCE(rp.can_create, 0) AS can_create,
               COALESCE(rp.can_edit, 0) AS can_edit,
               COALESCE(rp.can_delete, 0) AS can_delete
        FROM system_modules sm
        LEFT JOIN role_permissions rp ON rp.module_id = sm.id AND rp.role = %s
        ORDER BY sm.sort_order ASC
    """, (role,))


def get_user_permissions_detail(user_id):
    """
    Return detailed permissions for a specific user, showing role defaults
    and individual overrides for each module.
    """
    user = query_one(
        "SELECT id, username, full_name, email, role, is_active, created_at FROM users WHERE id = %s",
        (user_id,)
    )
    if not user:
        return None, []

    rows = query_all("""
        SELECT sm.id AS module_id, sm.module_key, sm.display_name, sm.icon_class,
               sm.sort_order, sm.description,
               COALESCE(rp.can_view, 0) AS role_view,
               COALESCE(rp.can_create, 0) AS role_create,
               COALESCE(rp.can_edit, 0) AS role_edit,
               COALESCE(rp.can_delete, 0) AS role_delete,
               upo.can_view AS override_view,
               upo.can_create AS override_create,
               upo.can_edit AS override_edit,
               upo.can_delete AS override_delete
        FROM system_modules sm
        LEFT JOIN role_permissions rp ON rp.module_id = sm.id AND rp.role = %s
        LEFT JOIN user_permission_overrides upo ON upo.module_id = sm.id AND upo.user_id = %s
        ORDER BY sm.sort_order ASC
    """, (user['role'], user_id))

    for r in rows:
        has_any_override = False
        for action in ['view', 'create', 'edit', 'delete']:
            override_val = r[f'override_{action}']
            role_val = r[f'role_{action}']
            if override_val is not None:
                r[f'eff_{action}'] = bool(override_val)
                r[f'src_{action}'] = 'override'
                has_any_override = True
            else:
                r[f'eff_{action}'] = bool(role_val)
                r[f'src_{action}'] = 'role'
        r['has_override'] = has_any_override

    return user, rows


def get_role_user_count(role):
    """Return number of users (active) with a specific role."""
    result = query_one("SELECT COUNT(*) AS cnt FROM users WHERE role = %s AND is_active = 1", (role,))
    return int(result['cnt']) if result else 0


def get_role_module_count(role):
    """Return number of modules with at least view access for a role."""
    result = query_one("""
        SELECT COUNT(*) AS cnt
        FROM role_permissions rp
        JOIN system_modules sm ON sm.id = rp.module_id
        WHERE rp.role = %s AND rp.can_view = 1
    """, (role,))
    return int(result['cnt']) if result else 0


def count_active_admins():
    """Return count of active Admin accounts."""
    result = query_one("SELECT COUNT(*) AS cnt FROM users WHERE role = 'Admin' AND is_active = 1")
    return int(result['cnt']) if result else 0


def save_role_permissions(role, permissions_payload):
    """
    Persist updated role permissions from a dict keyed by module_key:
    { 'projects': {'view': True, 'create': False, ...}, ... }
    Admin always retains full user_management access to prevent lockout.
    """
    if role not in VALID_ROLES:
        raise ValueError(f"Invalid role: {role}")

    modules = get_all_modules()
    mod_by_key = {m['module_key']: m['id'] for m in modules}

    for mk, mid in mod_by_key.items():
        if mk not in permissions_payload:
            continue
        p = permissions_payload[mk]
        v = 1 if p.get('view') else 0
        c = 1 if p.get('create') else 0
        e = 1 if p.get('edit') else 0
        d = 1 if p.get('delete') else 0

        # Safety lock: Admin cannot lose user_management access
        if role == 'Admin' and mk == 'user_management':
            v, c, e, d = 1, 1, 1, 1

        execute_query("""
            INSERT INTO role_permissions (role, module_id, can_view, can_create, can_edit, can_delete)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                can_view = VALUES(can_view),
                can_create = VALUES(can_create),
                can_edit = VALUES(can_edit),
                can_delete = VALUES(can_delete)
        """, (role, mid, v, c, e, d))

    clear_permission_cache()


def reset_role_permissions(role):
    """Reset a role's permissions back to factory defaults."""
    if role not in VALID_ROLES:
        raise ValueError(f"Invalid role: {role}")

    defaults = DEFAULT_ROLE_PERMISSIONS.get(role, {})
    modules = get_all_modules()
    for m in modules:
        mk = m['module_key']
        v, c, e, d = defaults.get(mk, (0, 0, 0, 0))
        execute_query("""
            INSERT INTO role_permissions (role, module_id, can_view, can_create, can_edit, can_delete)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                can_view = VALUES(can_view),
                can_create = VALUES(can_create),
                can_edit = VALUES(can_edit),
                can_delete = VALUES(can_delete)
        """, (role, m['id'], v, c, e, d))

    clear_permission_cache()


def save_user_permissions(target_user_id, permissions_payload, granted_by_id, new_role=None):
    """
    Save individual user permission overrides (and optionally update role).
    Stores NULL for any action matching the user's role default so 'Role' vs 'Override'
    stays accurate, and deletes rows where all 4 actions inherit from role.
    """
    user = query_one("SELECT id, role, is_active FROM users WHERE id = %s", (target_user_id,))
    if not user:
        raise ValueError("User not found.")

    effective_role = user['role']
    if new_role and new_role != user['role']:
        if new_role not in VALID_ROLES:
            raise ValueError(f"Invalid role: {new_role}")
        if user['role'] == 'Admin' and new_role != 'Admin' and user['is_active']:
            if count_active_admins() <= 1:
                raise ValueError("Cannot downgrade the last active Admin account.")
        execute_query("UPDATE users SET role = %s WHERE id = %s", (new_role, target_user_id))
        effective_role = new_role

    # Fetch role defaults for effective_role
    role_matrix = get_role_permissions_matrix(effective_role)
    role_defaults = {
        r['module_key']: {
            'module_id': r['module_id'],
            'view': bool(r['can_view']),
            'create': bool(r['can_create']),
            'edit': bool(r['can_edit']),
            'delete': bool(r['can_delete']),
        }
        for r in role_matrix
    }

    for mk, role_def in role_defaults.items():
        if mk not in permissions_payload:
            continue
        p = permissions_payload[mk]
        mid = role_def['module_id']

        ov_vals = {}
        any_diff = False
        for action in ('view', 'create', 'edit', 'delete'):
            desired = bool(p.get(action, False))
            if desired != role_def[action]:
                ov_vals[action] = 1 if desired else 0
                any_diff = True
            else:
                ov_vals[action] = None

        if any_diff:
            execute_query("""
                INSERT INTO user_permission_overrides
                    (user_id, module_id, can_view, can_create, can_edit, can_delete, granted_by)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    can_view = VALUES(can_view),
                    can_create = VALUES(can_create),
                    can_edit = VALUES(can_edit),
                    can_delete = VALUES(can_delete),
                    granted_by = VALUES(granted_by)
            """, (
                target_user_id, mid,
                ov_vals['view'], ov_vals['create'], ov_vals['edit'], ov_vals['delete'],
                granted_by_id
            ))
        else:
            execute_query(
                "DELETE FROM user_permission_overrides WHERE user_id = %s AND module_id = %s",
                (target_user_id, mid)
            )

    clear_permission_cache()


def reset_user_permissions(target_user_id):
    """Remove all individual permission overrides for a user so they inherit role defaults."""
    execute_query("DELETE FROM user_permission_overrides WHERE user_id = %s", (target_user_id,))
    clear_permission_cache()
