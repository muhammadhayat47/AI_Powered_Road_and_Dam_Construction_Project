"""
Tests for Universal Global Search and Privacy Masking
"""

import pytest
from app import create_app
from app.search.routes import perform_global_search


@pytest.fixture
def client():
    app = create_app('testing')
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    with app.test_client() as client:
        yield client


def test_search_unauthenticated(client):
    res = client.get('/search/?q=test')
    assert res.status_code == 302
    assert '/auth/login' in res.headers['Location']


def test_search_authenticated(client):
    # Log in as Admin
    client.post('/auth/login', data={'username_or_email': 'admin', 'password': 'Admin@123'}, follow_redirects=True)

    # Empty search
    res = client.get('/search/')
    assert res.status_code == 200
    assert b'Universal Infrastructure Search' in res.data

    # Query matching existing project
    res = client.get('/search/?q=Road')
    assert res.status_code == 200
    assert b'matched records' in res.data


def test_search_suggest_api(client):
    client.post('/auth/login', data={'username_or_email': 'admin', 'password': 'Admin@123'}, follow_redirects=True)
    res = client.get('/search/suggest?q=Dam')
    assert res.status_code == 200
    data = res.get_json()
    assert 'query' in data
    assert 'total' in data
    assert 'items' in data
    assert isinstance(data['items'], list)


def test_search_masking_by_role(client):
    app = create_app('testing')
    with app.app_context():
        # Admin search sees full or unmasked format
        admin_res = perform_global_search("Hashir", user_role="Admin")
        if admin_res['personnel']:
            for p in admin_res['personnel']:
                if p['cnic']:
                    assert p['masked_cnic'] == p['cnic']

        # Non-admin search sees masked format
        non_admin_res = perform_global_search("Hashir", user_role="Site Supervisor")
        if non_admin_res['personnel']:
            for p in non_admin_res['personnel']:
                if p['cnic']:
                    assert "*-" in p['masked_cnic'] or "*" in p['masked_cnic']
