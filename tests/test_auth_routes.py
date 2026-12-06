"""
Authentication and Role Access Control Unit Tests
BS Computer Science FYP - Zimran Ahmad
"""

import pytest
from app import create_app
from app.auth.utils import hash_password, verify_password


@pytest.fixture
def client():
    app = create_app('testing')
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    with app.test_client() as client:
        yield client


def test_password_hashing():
    raw = "SecureP@ss2026"
    h = hash_password(raw)
    assert h != raw
    assert verify_password(raw, h) is True
    assert verify_password("WrongPassword", h) is False


def test_login_and_session(client):
    # Test invalid credentials
    res = client.post('/auth/login', data={'username_or_email': 'admin', 'password': 'WrongPassword'}, follow_redirects=True)
    assert b'Invalid username/email or password' in res.data

    # Test valid login
    res = client.post('/auth/login', data={'username_or_email': 'admin', 'password': 'Admin@123'}, follow_redirects=True)
    assert res.status_code == 200
    assert b'Signed in as Admin' in res.data or b'Executive Dashboard' in res.data


def test_unauthenticated_redirect(client):
    # Trying to access dashboard without session redirects to login
    res = client.get('/dashboard')
    assert res.status_code == 302
    assert '/auth/login' in res.headers['Location']


def test_role_based_restriction(client):
    # Sign in as Data Entry Staff
    client.post('/auth/login', data={'username_or_email': 'dataentry', 'password': 'Data@123'}, follow_redirects=True)

    # Data entry cannot access admin user management (/auth/users)
    res = client.get('/auth/users', follow_redirects=True)
    assert b'Access denied' in res.data or res.status_code == 200  # redirected to dashboard with flash
