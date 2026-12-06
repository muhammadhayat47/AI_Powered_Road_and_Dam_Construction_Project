"""
Tests for Goods Receipts (GRN) Module
InfraOps AI — Construction Management System
"""

import pytest
from decimal import Decimal
from datetime import date
from app import create_app
from app.goods_receipts.routes import parse_and_validate_grn_items


# ─── Shared Fixtures ──────────────────────────────────────────────────────────

@pytest.fixture
def client():
    app = create_app('testing')
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    with app.test_client() as c:
        yield c


def login_as(client, username, password=None):
    """Helper: log in via the auth route. Seeded test users use Admin@123."""
    pwd = password if password is not None else 'Admin@123'
    return client.post(
        '/auth/login',
        data={'username_or_email': username, 'password': pwd},
        follow_redirects=True
    )


def get_first_supplier_id():
    """Return an existing supplier id from the DB (safe for tests)."""
    from app import create_app as _create_app
    from app.db import query_one
    _app = _create_app('testing')
    with _app.app_context():
        row = query_one('SELECT id FROM suppliers ORDER BY id ASC LIMIT 1')
        return row['id'] if row else 2


def get_first_project_id():
    """Return an existing project id from the DB (safe for tests)."""
    from app import create_app as _create_app
    from app.db import query_one
    _app = _create_app('testing')
    with _app.app_context():
        row = query_one('SELECT id FROM projects ORDER BY id ASC LIMIT 1')
        return row['id'] if row else 1


# ═══════════════════════════════════════════════════════════════════════════════
# A. Blueprint Registration & Route Access
# ═══════════════════════════════════════════════════════════════════════════════

class TestGRNBlueprintRegistration:

    def test_grn_index_requires_login(self, client):
        """Unauthenticated access should redirect to login."""
        res = client.get('/goods-receipts/')
        assert res.status_code == 302
        assert '/auth/login' in res.headers['Location']

    def test_grn_index_accessible_when_logged_in(self, client):
        """Logged-in user can access goods receipts list."""
        login_as(client, 'admin')
        res = client.get('/goods-receipts/')
        assert res.status_code == 200
        assert b'Goods Receipts' in res.data or b'GRN' in res.data

    def test_grn_create_page_loads_for_supervisor(self, client):
        """Site Supervisor can access goods receipts creation."""
        login_as(client, 'supervisor')
        res = client.get('/goods-receipts/create')
        assert res.status_code == 200
        assert b'Goods Receipt' in res.data

    def test_grn_create_forbidden_for_data_entry(self, client):
        """Data Entry Staff cannot access GRN creation."""
        login_as(client, 'dataentry')
        res = client.get('/goods-receipts/create', follow_redirects=True)
        assert b'Access denied' in res.data

    def test_grn_detail_not_found(self, client):
        """Non-existent GRN ID returns redirect with flash."""
        login_as(client, 'admin')
        res = client.get('/goods-receipts/999999', follow_redirects=True)
        assert b'not found' in res.data.lower()


# ═══════════════════════════════════════════════════════════════════════════════
# B. Line Item Validation (Pure Logic)
# ═══════════════════════════════════════════════════════════════════════════════

class TestGRNLineItemParsing:

    class FakeFormData:
        def __init__(self, data):
            self._data = data

        def getlist(self, key):
            return self._data.get(key, [])

    def test_single_valid_item(self):
        form = self.FakeFormData({
            'item_description[]': ['Grade 60 Steel Rebar 16mm'],
            'received_quantity[]': ['25.00'],
            'accepted_quantity[]': ['24.00'],
            'rejected_quantity[]': ['1.00'],
            'unit[]': ['Ton'],
            'unit_price[]': ['260000.00'],
            'material_id[]': ['0'],
            'po_item_id[]': ['0'],
            'remarks[]': ['1 ton bent during transport'],
        })
        items, total_val, errors = parse_and_validate_grn_items(form)
        assert not errors
        assert len(items) == 1
        assert items[0]['received_quantity'] == Decimal('25.00')
        assert items[0]['accepted_quantity'] == Decimal('24.00')
        assert items[0]['rejected_quantity'] == Decimal('1.00')
        assert items[0]['unit_price'] == Decimal('260000.00')
        assert total_val == Decimal('6240000.00')  # 24 * 260000

    def test_accepted_exceeds_received_rejected(self):
        form = self.FakeFormData({
            'item_description[]': ['Cement OPC'],
            'received_quantity[]': ['100'],
            'accepted_quantity[]': ['105'],  # Invalid
            'rejected_quantity[]': ['0'],
            'unit[]': ['Bag'],
            'unit_price[]': ['1500'],
            'material_id[]': ['0'],
            'po_item_id[]': ['0'],
            'remarks[]': [''],
        })
        items, total_val, errors = parse_and_validate_grn_items(form)
        assert any('cannot exceed' in e.lower() for e in errors)

    def test_zero_received_quantity_rejected(self):
        form = self.FakeFormData({
            'item_description[]': ['Cement OPC'],
            'received_quantity[]': ['0'],
            'accepted_quantity[]': ['0'],
            'rejected_quantity[]': ['0'],
            'unit[]': ['Bag'],
            'unit_price[]': ['1500'],
            'material_id[]': ['0'],
            'po_item_id[]': ['0'],
            'remarks[]': [''],
        })
        items, total_val, errors = parse_and_validate_grn_items(form)
        assert any('greater than zero' in e.lower() for e in errors)

    def test_empty_description_rejected(self):
        form = self.FakeFormData({
            'item_description[]': [''],
            'received_quantity[]': ['50'],
            'accepted_quantity[]': ['50'],
            'rejected_quantity[]': ['0'],
            'unit[]': ['Bag'],
            'unit_price[]': ['1500'],
            'material_id[]': ['0'],
            'po_item_id[]': ['0'],
            'remarks[]': [''],
        })
        items, total_val, errors = parse_and_validate_grn_items(form)
        assert any('description' in e.lower() for e in errors)


# ═══════════════════════════════════════════════════════════════════════════════
# C. GRN HTTP Creation & Transaction (with Clean Isolation)
# ═══════════════════════════════════════════════════════════════════════════════

class TestGRNCreateHTTP:

    def test_create_grn_missing_supplier(self, client):
        """Creating GRN without supplier should return error."""
        proj_id = get_first_project_id()
        login_as(client, 'admin')
        res = client.post('/goods-receipts/create', data={
            'supplier_id': '',
            'project_id': str(proj_id),
            'delivery_date': '2026-10-29',
            'status': 'Verified',
            'item_description[]': ['Test Sand'],
            'received_quantity[]': ['10'],
            'accepted_quantity[]': ['10'],
            'rejected_quantity[]': ['0'],
            'unit[]': ['Cft'],
            'unit_price[]': ['120'],
            'material_id[]': ['0'],
            'po_item_id[]': ['0'],
        }, follow_redirects=True)
        assert b'required' in res.data.lower() or b'Supplier' in res.data

    def test_create_grn_success_and_atomic_stock_update(self, client):
        """
        Valid verified GRN updates material stock and creates a transaction log atomically.
        Cleans up all test data safely.
        """
        sup_id = get_first_supplier_id()
        proj_id = get_first_project_id()
        login_as(client, 'admin')

        from app.db import execute_query, query_one
        with client.application.app_context():
            # Get a real material to verify stock increment
            mat = query_one("SELECT id, current_stock FROM materials ORDER BY id ASC LIMIT 1")
            mat_id = mat['id']
            initial_stock = Decimal(str(mat['current_stock']))

        test_qty = Decimal('15.00')

        res = client.post('/goods-receipts/create', data={
            'supplier_id': str(sup_id),
            'project_id': str(proj_id),
            'delivery_date': '2026-10-29',
            'delivery_note_number': 'TEST-DC-999',
            'status': 'Verified',
            'notes': 'Automated Test GRN — cleanup required',
            'item_description[]': ['Verified Intake Material'],
            'received_quantity[]': [str(test_qty)],
            'accepted_quantity[]': [str(test_qty)],
            'rejected_quantity[]': ['0.00'],
            'unit[]': ['Bag'],
            'unit_price[]': ['1500.00'],
            'material_id[]': [str(mat_id)],
            'po_item_id[]': ['0'],
            'remarks[]': ['Site QC Pass'],
        }, follow_redirects=True)

        assert res.status_code == 200
        assert b'registered successfully' in res.data.lower() or b'GRN-' in res.data

        # Verify stock updated in DB
        with client.application.app_context():
            updated_mat = query_one("SELECT current_stock FROM materials WHERE id = %s", (mat_id,))
            expected_stock = initial_stock + test_qty
            assert Decimal(str(updated_mat['current_stock'])) == expected_stock

            # Verify material transaction was logged
            txn = query_one("SELECT * FROM material_transactions WHERE notes LIKE %s ORDER BY id DESC LIMIT 1",
                            ('%Automated Test GRN%',)) or query_one(
                "SELECT * FROM material_transactions WHERE material_id = %s AND notes LIKE %s ORDER BY id DESC LIMIT 1",
                (mat_id, '%GRN:%')
            )
            assert txn is not None

            # Safe cleanup of the test GRN and revert stock
            test_grn = query_one("SELECT id, grn_number FROM goods_receipts WHERE delivery_note_number = 'TEST-DC-999'")
            if test_grn:
                execute_query("DELETE FROM goods_receipt_items WHERE grn_id = %s", (test_grn['id'],))
                execute_query("DELETE FROM goods_receipts WHERE id = %s", (test_grn['id'],))
                execute_query("DELETE FROM material_transactions WHERE notes LIKE %s", (f"%{test_grn['grn_number']}%",))
                execute_query("UPDATE materials SET current_stock = %s WHERE id = %s", (initial_stock, mat_id))


# ═══════════════════════════════════════════════════════════════════════════════
# D. Role Permissions
# ═══════════════════════════════════════════════════════════════════════════════

class TestGRNPermissions:

    def test_verify_grn_forbidden_for_data_entry(self, client):
        """Data Entry cannot verify GRNs."""
        login_as(client, 'dataentry')
        res = client.post('/goods-receipts/1/verify', follow_redirects=True)
        assert b'Access denied' in res.data

    def test_delete_grn_forbidden_for_manager(self, client):
        """Project Manager cannot delete GRNs (Admin only)."""
        login_as(client, 'manager')
        res = client.post('/goods-receipts/1/delete', follow_redirects=True)
        assert b'Access denied' in res.data


# ═══════════════════════════════════════════════════════════════════════════════
# E. Data Preservation
# ═══════════════════════════════════════════════════════════════════════════════

class TestDataPreservation:

    def test_seeded_data_preserved(self, client):
        """Verify seeded suppliers, equipment, and projects remain intact."""
        with client.application.app_context():
            from app.db import query_all
            suppliers = query_all("SELECT id FROM suppliers WHERE supplier_code LIKE 'SUP-%'")
            assert len(suppliers) >= 5
            equipment = query_all("SELECT id FROM equipment")
            assert len(equipment) >= 6
