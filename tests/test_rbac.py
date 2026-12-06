"""
Comprehensive RBAC (Role-Based Access Control) Tests for InfraOps AI
Tests role defaults, role cards, user access modal APIs, individual overrides,
backend route enforcement, API 403 responses, and last-Admin protection.
"""

import pytest
from app import create_app
from app.db import query_one, query_all, execute_query
from app.auth.permissions import reset_role_permissions, reset_user_permissions


@pytest.fixture
def app():
    application = create_app('testing')
    application.config['TESTING'] = True
    application.config['WTF_CSRF_ENABLED'] = False
    return application


@pytest.fixture
def client(app):
    with app.test_client() as c:
        yield c


def login_as(client, username, password=None):
    pwd = password if password is not None else 'Admin@123'
    return client.post('/auth/login', data={
        'username_or_email': username,
        'password': pwd
    }, follow_redirects=True)


def test_admin_permissions_and_users_page(client):
    res = login_as(client, 'admin', 'Admin@123')
    assert res.status_code == 200

    res = client.get('/auth/users')
    assert res.status_code == 200
    assert b'Role Access Profiles' in res.data
    assert b'Project Manager' in res.data
    assert b'Site Supervisor' in res.data
    assert b'Data Entry Staff' in res.data


def test_project_manager_permissions(client):
    login_as(client, 'manager')

    # PM can access projects, tasks, expenses, suppliers, POs, risk, ai_prediction, reports
    assert client.get('/projects/').status_code == 200
    assert client.get('/tasks/').status_code == 200
    assert client.get('/expenses/').status_code == 200
    assert client.get('/suppliers/').status_code == 200
    assert client.get('/purchase-orders/').status_code == 200
    assert client.get('/risk/').status_code == 200
    assert client.get('/ai-prediction/').status_code == 200
    assert client.get('/reports/').status_code == 200

    # PM cannot access User Management
    res = client.get('/auth/users')
    assert res.status_code == 403


def test_site_supervisor_permissions(client):
    login_as(client, 'supervisor')

    # Supervisor can view projects, tasks, inventory, and create tasks
    assert client.get('/projects/').status_code == 200
    assert client.get('/tasks/').status_code == 200
    assert client.get('/tasks/create').status_code == 200
    assert client.get('/inventory/').status_code == 200

    # Supervisor cannot create projects or access user management
    assert client.get('/projects/create').status_code == 403
    assert client.get('/auth/users').status_code == 403


def test_data_entry_permissions(client):
    login_as(client, 'dataentry')

    # Data entry can view dashboard, expenses, inventory, and create expenses
    assert client.get('/dashboard').status_code == 200
    assert client.get('/expenses/').status_code == 200
    assert client.get('/expenses/create').status_code == 200
    assert client.get('/inventory/').status_code == 200

    # Data entry cannot access risk, ai_prediction, or user_management
    assert client.get('/risk/').status_code == 403
    assert client.get('/ai-prediction/').status_code == 403
    assert client.get('/auth/users').status_code == 403


def test_unauthorized_api_requests_return_403_json(client):
    login_as(client, 'dataentry')

    res = client.post(
        '/auth/roles/Site%20Supervisor/permissions',
        json={'permissions': {}},
        headers={'Accept': 'application/json'}
    )
    assert res.status_code in (302, 403)

    res_ai = client.post(
        '/ai-prediction/predict',
        json={'project_type': 'Road'},
        headers={'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest'}
    )
    assert res_ai.status_code == 403
    assert 'error' in res_ai.get_json()


def test_role_card_modal_get_and_save_and_reset(app, client):
    login_as(client, 'admin', 'Admin@123')

    # Open role permissions matrix
    res = client.get('/auth/roles/Data%20Entry%20Staff/permissions')
    assert res.status_code == 200
    data = res.get_json()
    assert data['role']['name'] == 'Data Entry Staff'
    assert len(data['matrix']) == 14

    # Update Data Entry Staff to grant risk:view temporarily
    payload = {}
    for m in data['matrix']:
        payload[m['module_key']] = {
            'view': True if m['module_key'] == 'risk' else m['can_view'],
            'create': m['can_create'],
            'edit': m['can_edit'],
            'delete': m['can_delete'],
        }

    try:
        save_res = client.post('/auth/roles/Data%20Entry%20Staff/permissions', json={'permissions': payload})
        assert save_res.status_code == 200
        assert save_res.get_json()['success'] is True

        # Verify Data Entry Staff can now access /risk/
        client.get('/auth/logout')
        login_as(client, 'dataentry')
        assert client.get('/risk/').status_code == 200
    finally:
        # Reset back to factory default
        client.get('/auth/logout')
        login_as(client, 'admin', 'Admin@123')
        reset_res = client.post('/auth/roles/Data%20Entry%20Staff/permissions/reset')
        assert reset_res.status_code == 200
        with app.app_context():
            reset_role_permissions('Data Entry Staff')


def test_user_access_modal_and_individual_overrides(app, client):
    login_as(client, 'admin', 'Admin@123')

    with app.app_context():
        pm = query_one("SELECT id, role FROM users WHERE username = 'manager'")
        assert pm is not None
        pm_id = pm['id']

    # Click user -> fetch access details
    res = client.get(f'/auth/users/{pm_id}/access')
    assert res.status_code == 200
    detail = res.get_json()
    assert detail['user']['username'] == 'manager'
    assert detail['is_self'] is False

    # Override: revoke 'expenses' view for this specific PM, keep everything else
    payload = {}
    for m in detail['modules']:
        payload[m['module_key']] = {
            'view': False if m['module_key'] == 'expenses' else m['eff_view'],
            'create': False if m['module_key'] == 'expenses' else m['eff_create'],
            'edit': False if m['module_key'] == 'expenses' else m['eff_edit'],
            'delete': False if m['module_key'] == 'expenses' else m['eff_delete'],
        }

    try:
        save_res = client.post(
            f'/auth/users/{pm_id}/permissions',
            json={'role': detail['user']['role'], 'permissions': payload}
        )
        assert save_res.status_code == 200

        # Verify source shows 'override' for expenses
        verify_res = client.get(f'/auth/users/{pm_id}/access').get_json()
        exp_mod = next(m for m in verify_res['modules'] if m['module_key'] == 'expenses')
        assert exp_mod['has_override'] is True
        assert exp_mod['eff_view'] is False
        assert exp_mod['src_view'] == 'override'

        # Verify PM is now blocked from /expenses/ on backend
        client.get('/auth/logout')
        login_as(client, 'manager')
        assert client.get('/expenses/').status_code == 403
        # But another module like /projects/ still works
        assert client.get('/projects/').status_code == 200
    finally:
        client.get('/auth/logout')
        login_as(client, 'admin', 'Admin@123')
        client.post(f'/auth/users/{pm_id}/permissions/reset')
        with app.app_context():
            reset_user_permissions(pm_id)


def test_prevent_self_modification_and_last_admin_protection(app, client):
    login_as(client, 'admin', 'Admin@123')

    with app.app_context():
        admin_user = query_one("SELECT id FROM users WHERE username = 'admin'")
        admin_id = admin_user['id']
        active_admins = query_all("SELECT id FROM users WHERE role = 'Admin' AND is_active = 1")

    # 1. Cannot modify own permissions/role
    res_self = client.post(
        f'/auth/users/{admin_id}/permissions',
        json={'role': 'Project Manager', 'permissions': {}}
    )
    assert res_self.status_code == 403

    # 2. Cannot deactivate own account
    res_toggle = client.post(f'/auth/users/{admin_id}/toggle', follow_redirects=True)
    assert b'cannot deactivate your own admin account' in res_toggle.data

    # 3. Verify last active admin guard at helper level if only 1 admin is active
    if len(active_admins) == 1:
        from app.auth.permissions import save_user_permissions
        with app.app_context():
            with pytest.raises(ValueError, match='last active Admin'):
                save_user_permissions(admin_id, {}, admin_id, new_role='Project Manager')
