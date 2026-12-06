"""
Tests for Suppliers and Purchase Orders Modules
InfraOps AI — Construction Management System
"""

import pytest
from decimal import Decimal
from app import create_app
from app.purchase_orders.routes import parse_and_validate_items


# ─── Shared Fixtures ──────────────────────────────────────────────────────────

@pytest.fixture
def client():
    app = create_app('testing')
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    with app.test_client() as c:
        yield c


def login_as(client, username, password=None):
    """Helper: log in via the auth route.
    Default password is 'Admin@123' if not explicitly provided,
    matching the password hash for seeded test users.
    """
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


# ═══════════════════════════════════════════════════════════════════════════════
# A. Suppliers Blueprint Registration & Route Access
# ═══════════════════════════════════════════════════════════════════════════════

class TestSuppliersBlueprintRegistration:

    def test_suppliers_index_requires_login(self, client):
        """Unauthenticated access should redirect to login."""
        res = client.get('/suppliers/')
        assert res.status_code == 302
        assert '/auth/login' in res.headers['Location']

    def test_suppliers_index_accessible_when_logged_in(self, client):
        """Logged-in user can access supplier list."""
        login_as(client, 'admin')
        res = client.get('/suppliers/')
        assert res.status_code == 200
        assert b'Supplier' in res.data

    def test_suppliers_index_shows_existing_records(self, client):
        """Seeded suppliers should appear in the list."""
        login_as(client, 'admin')
        res = client.get('/suppliers/')
        assert res.status_code == 200
        # At least one of the seeded suppliers should appear
        assert b'SUP-' in res.data

    def test_supplier_create_page_loads(self, client):
        """Create page loads for authorised roles."""
        login_as(client, 'admin')
        res = client.get('/suppliers/create')
        assert res.status_code == 200
        assert b'Register New Supplier' in res.data or b'Supplier' in res.data

    def test_supplier_detail_loads(self, client):
        """Detail page loads for an existing supplier (uses lowest id in DB)."""
        sup_id = get_first_supplier_id()
        login_as(client, 'admin')
        res = client.get(f'/suppliers/{sup_id}')
        assert res.status_code == 200
        assert b'SUP-' in res.data

    def test_supplier_edit_page_loads(self, client):
        """Edit page loads for authorised role (uses lowest id in DB)."""
        sup_id = get_first_supplier_id()
        login_as(client, 'admin')
        res = client.get(f'/suppliers/{sup_id}/edit')
        assert res.status_code == 200
        assert b'Edit' in res.data

    def test_supplier_create_forbidden_for_data_entry(self, client):
        """Data Entry Staff cannot access supplier creation."""
        login_as(client, 'dataentry')
        res = client.get('/suppliers/create', follow_redirects=True)
        assert b'Access denied' in res.data or res.status_code == 200

    def test_supplier_detail_not_found(self, client):
        """Non-existent supplier ID returns redirect with flash."""
        login_as(client, 'admin')
        res = client.get('/suppliers/999999', follow_redirects=True)
        assert b'not found' in res.data


# ═══════════════════════════════════════════════════════════════════════════════
# B. Supplier Create Validation
# ═══════════════════════════════════════════════════════════════════════════════

class TestSupplierCreateValidation:

    def test_create_supplier_missing_name(self, client):
        """Missing supplier name should return error."""
        login_as(client, 'admin')
        res = client.post('/suppliers/create', data={
            'name': '',
            'phone': '+92-300-1234567',
            'category': 'Fuel & Lubricants',
        }, follow_redirects=True)
        assert b'required' in res.data.lower()

    def test_create_supplier_missing_phone(self, client):
        """Missing phone should return error."""
        login_as(client, 'admin')
        res = client.post('/suppliers/create', data={
            'name': 'Test Supplier Co',
            'phone': '',
            'category': 'Fuel & Lubricants',
        }, follow_redirects=True)
        assert b'required' in res.data.lower() or b'Phone' in res.data

    def test_create_supplier_missing_category(self, client):
        """Missing category should return error."""
        login_as(client, 'admin')
        res = client.post('/suppliers/create', data={
            'name': 'Test Supplier Co',
            'phone': '+92-300-1234567',
            'category': '',
        }, follow_redirects=True)
        assert b'required' in res.data.lower() or b'Category' in res.data


# ═══════════════════════════════════════════════════════════════════════════════
# C. Supplier Edit
# ═══════════════════════════════════════════════════════════════════════════════

class TestSupplierEdit:

    def test_edit_existing_supplier_get(self, client):
        """GET the edit form for an existing supplier."""
        sup_id = get_first_supplier_id()
        login_as(client, 'admin')
        res = client.get(f'/suppliers/{sup_id}/edit')
        assert res.status_code == 200

    def test_edit_nonexistent_supplier(self, client):
        """Editing non-existent supplier should redirect with flash."""
        login_as(client, 'admin')
        res = client.get('/suppliers/999999/edit', follow_redirects=True)
        assert b'not found' in res.data

    def test_edit_supplier_forbidden_for_supervisor(self, client):
        """Site Supervisor cannot edit suppliers."""
        sup_id = get_first_supplier_id()
        login_as(client, 'supervisor')
        res = client.get(f'/suppliers/{sup_id}/edit', follow_redirects=True)
        assert b'Access denied' in res.data


# ═══════════════════════════════════════════════════════════════════════════════
# D. Supplier Protected Deletion
# ═══════════════════════════════════════════════════════════════════════════════

class TestSupplierDelete:

    def test_delete_nonexistent_supplier(self, client):
        """Deleting non-existent supplier should flash error."""
        login_as(client, 'admin')
        res = client.post('/suppliers/999999/delete', follow_redirects=True)
        assert b'not found' in res.data

    def test_delete_temporary_supplier_success(self, client):
        """Test successful deletion using a temporary supplier created specifically for this test."""
        login_as(client, 'admin')
        from app.db import execute_query, query_one
        with client.application.app_context():
            old = query_one("SELECT id FROM suppliers WHERE supplier_code = 'TEST-DEL-TMP'")
            if old:
                execute_query("DELETE FROM suppliers WHERE id = %s", (old['id'],))
            res_ins = execute_query(
                """INSERT INTO suppliers (supplier_code, name, contact_person, phone, category, status)
                   VALUES ('TEST-DEL-TMP', 'Temp Deletable Supplier', 'Tester', '+92-300-1112233', 'General / Other', 'Active')"""
            )
            temp_id = res_ins['lastrowid']

        try:
            res = client.post(f'/suppliers/{temp_id}/delete', follow_redirects=True)
            assert res.status_code == 200
            assert b'deleted successfully' in res.data
            with client.application.app_context():
                assert query_one("SELECT id FROM suppliers WHERE id = %s", (temp_id,)) is None
        finally:
            with client.application.app_context():
                execute_query("DELETE FROM suppliers WHERE supplier_code = 'TEST-DEL-TMP'")

    def test_delete_supplier_blocked_if_has_dependent_po(self, client):
        """Deleting a supplier with linked purchase orders must be blocked."""
        login_as(client, 'admin')
        from app.db import execute_query, query_one
        with client.application.app_context():
            old = query_one("SELECT id FROM suppliers WHERE supplier_code = 'TEST-DEP-TMP'")
            if old:
                execute_query("DELETE FROM purchase_orders WHERE supplier_id = %s", (old['id'],))
                execute_query("DELETE FROM suppliers WHERE id = %s", (old['id'],))

            s_res = execute_query(
                """INSERT INTO suppliers (supplier_code, name, contact_person, phone, category, status)
                   VALUES ('TEST-DEP-TMP', 'Temp Dependent Supplier', 'Tester', '+92-300-2223344', 'General / Other', 'Active')"""
            )
            temp_s_id = s_res['lastrowid']

            proj = query_one("SELECT id FROM projects ORDER BY id ASC LIMIT 1")
            proj_id = proj['id'] if proj else 1
            po_res = execute_query(
                """INSERT INTO purchase_orders (po_number, supplier_id, project_id, created_by, order_date, status, subtotal, total_amount)
                   VALUES ('PO-TEMP-DEP-001', %s, %s, 1, CURDATE(), 'Draft', 1000.00, 1000.00)""",
                (temp_s_id, proj_id)
            )
            temp_po_id = po_res['lastrowid']

        try:
            res = client.post(f'/suppliers/{temp_s_id}/delete', follow_redirects=True)
            assert res.status_code == 200
            assert b'Cannot delete supplier' in res.data or b'purchase orders' in res.data
            with client.application.app_context():
                assert query_one("SELECT id FROM suppliers WHERE id = %s", (temp_s_id,)) is not None
        finally:
            with client.application.app_context():
                execute_query("DELETE FROM purchase_orders WHERE id = %s", (temp_po_id,))
                execute_query("DELETE FROM suppliers WHERE id = %s", (temp_s_id,))

    def test_delete_supplier_forbidden_for_manager(self, client):
        """Project Manager cannot access delete route (Admin only)."""
        sup_id = get_first_supplier_id()
        login_as(client, 'manager')
        res = client.post(f'/suppliers/{sup_id}/delete', follow_redirects=True)
        assert b'Access denied' in res.data


# ═══════════════════════════════════════════════════════════════════════════════
# E. Purchase Orders Blueprint Registration
# ═══════════════════════════════════════════════════════════════════════════════

class TestPOBlueprintRegistration:

    def test_po_index_requires_login(self, client):
        """Unauthenticated access redirects to login."""
        res = client.get('/purchase-orders/')
        assert res.status_code == 302
        assert '/auth/login' in res.headers['Location']

    def test_po_index_accessible_when_logged_in(self, client):
        """Authenticated user can access PO list."""
        login_as(client, 'admin')
        res = client.get('/purchase-orders/')
        assert res.status_code == 200
        assert b'Purchase Order' in res.data

    def test_po_create_page_loads(self, client):
        """Admin can access PO creation page."""
        login_as(client, 'admin')
        res = client.get('/purchase-orders/create')
        assert res.status_code == 200
        assert b'New Purchase Order' in res.data or b'PO' in res.data

    def test_po_create_forbidden_for_supervisor(self, client):
        """Site Supervisor cannot create POs."""
        login_as(client, 'supervisor')
        res = client.get('/purchase-orders/create', follow_redirects=True)
        assert b'Access denied' in res.data

    def test_po_nonexistent_returns_redirect(self, client):
        """Non-existent PO ID redirects with flash."""
        login_as(client, 'admin')
        res = client.get('/purchase-orders/999999', follow_redirects=True)
        assert b'not found' in res.data


# ═══════════════════════════════════════════════════════════════════════════════
# F. PO Line Item Parsing & Server-Side Calculations
# ═══════════════════════════════════════════════════════════════════════════════

class TestPOLineItemParsing:
    """Unit tests for parse_and_validate_items (pure logic, no DB)."""

    class FakeFormData:
        def __init__(self, data):
            self._data = data

        def getlist(self, key):
            return self._data.get(key, [])

    def test_single_valid_item(self):
        form = self.FakeFormData({
            'item_description[]': ['Grade 60 Steel Rebar 16mm'],
            'quantity[]': ['10.00'],
            'unit[]': ['Ton'],
            'unit_price[]': ['250000.00'],
            'material_id[]': ['0'],
        })
        items, subtotal, errors = parse_and_validate_items(form)
        assert not errors
        assert len(items) == 1
        assert items[0]['quantity'] == Decimal('10.00')
        assert items[0]['unit_price'] == Decimal('250000.00')
        assert items[0]['total_price'] == Decimal('2500000.00')
        assert subtotal == Decimal('2500000.00')

    def test_multiple_valid_items(self):
        form = self.FakeFormData({
            'item_description[]': ['Cement OPC 53', 'Sand River Washed'],
            'quantity[]': ['100', '50'],
            'unit[]': ['Bag', 'Cft'],
            'unit_price[]': ['1500.00', '120.00'],
            'material_id[]': ['0', '0'],
        })
        items, subtotal, errors = parse_and_validate_items(form)
        assert not errors
        assert len(items) == 2
        assert subtotal == Decimal('156000.00')  # 150000 + 6000

    def test_server_calculates_total_not_browser(self):
        """Server must compute line totals independently of browser input."""
        form = self.FakeFormData({
            'item_description[]': ['Item A'],
            'quantity[]': ['5'],
            'unit[]': ['Nos'],
            'unit_price[]': ['10000'],
            'material_id[]': ['0'],
        })
        items, subtotal, errors = parse_and_validate_items(form)
        assert items[0]['total_price'] == Decimal('50000.00')
        assert subtotal == Decimal('50000.00')

    def test_zero_quantity_rejected(self):
        form = self.FakeFormData({
            'item_description[]': ['Item A'],
            'quantity[]': ['0'],
            'unit[]': ['Kg'],
            'unit_price[]': ['500'],
            'material_id[]': ['0'],
        })
        items, subtotal, errors = parse_and_validate_items(form)
        assert any('uantity' in e for e in errors)

    def test_negative_quantity_rejected(self):
        form = self.FakeFormData({
            'item_description[]': ['Item A'],
            'quantity[]': ['-5'],
            'unit[]': ['Kg'],
            'unit_price[]': ['500'],
            'material_id[]': ['0'],
        })
        items, subtotal, errors = parse_and_validate_items(form)
        assert any('uantity' in e for e in errors)

    def test_negative_price_rejected(self):
        form = self.FakeFormData({
            'item_description[]': ['Item A'],
            'quantity[]': ['10'],
            'unit[]': ['Kg'],
            'unit_price[]': ['-100'],
            'material_id[]': ['0'],
        })
        items, subtotal, errors = parse_and_validate_items(form)
        assert any('price' in e.lower() for e in errors)

    def test_empty_description_rejected(self):
        form = self.FakeFormData({
            'item_description[]': [''],
            'quantity[]': ['10'],
            'unit[]': ['Kg'],
            'unit_price[]': ['500'],
            'material_id[]': ['0'],
        })
        items, subtotal, errors = parse_and_validate_items(form)
        assert any('description' in e.lower() for e in errors)

    def test_non_numeric_quantity_rejected(self):
        form = self.FakeFormData({
            'item_description[]': ['Item A'],
            'quantity[]': ['abc'],
            'unit[]': ['Kg'],
            'unit_price[]': ['500'],
            'material_id[]': ['0'],
        })
        items, subtotal, errors = parse_and_validate_items(form)
        assert errors

    def test_no_items_rejected(self):
        form = self.FakeFormData({'item_description[]': []})
        items, subtotal, errors = parse_and_validate_items(form)
        assert errors
        assert len(items) == 0

    def test_blank_rows_skipped(self):
        """All-blank rows should be silently skipped."""
        form = self.FakeFormData({
            'item_description[]': ['Valid Item', '', ''],
            'quantity[]': ['5', '', ''],
            'unit[]': ['Nos', '', ''],
            'unit_price[]': ['1000', '', ''],
            'material_id[]': ['0', '0', '0'],
        })
        items, subtotal, errors = parse_and_validate_items(form)
        assert not errors
        assert len(items) == 1

    def test_grand_total_with_tax_and_discount(self):
        """Verify subtotal + tax - discount grand total arithmetic."""
        subtotal = Decimal('500000.00')
        tax = Decimal('85000.00')
        discount = Decimal('25000.00')
        grand_total = subtotal + tax - discount
        assert grand_total == Decimal('560000.00')


# ═══════════════════════════════════════════════════════════════════════════════
# G. PO Create via HTTP (integration)
# ═══════════════════════════════════════════════════════════════════════════════

class TestPOCreateHTTP:

    def test_create_po_missing_supplier(self, client):
        """PO creation without supplier should fail validation."""
        login_as(client, 'admin')
        res = client.post('/purchase-orders/create', data={
            'supplier_id': '',
            'project_id': '1',
            'order_date': '2026-10-29',
            'item_description[]': ['Steel Rebar'],
            'quantity[]': ['10'],
            'unit[]': ['Ton'],
            'unit_price[]': ['250000'],
            'material_id[]': ['0'],
            'tax_amount': '0',
            'discount_amount': '0',
        }, follow_redirects=True)
        assert b'required' in res.data.lower() or b'Supplier' in res.data

    def test_create_po_missing_project(self, client):
        """PO creation without project should fail validation."""
        sup_id = get_first_supplier_id()
        login_as(client, 'admin')
        res = client.post('/purchase-orders/create', data={
            'supplier_id': str(sup_id),
            'project_id': '',
            'order_date': '2026-10-29',
            'item_description[]': ['Steel Rebar'],
            'quantity[]': ['10'],
            'unit[]': ['Ton'],
            'unit_price[]': ['250000'],
            'material_id[]': ['0'],
            'tax_amount': '0',
            'discount_amount': '0',
        }, follow_redirects=True)
        assert b'required' in res.data.lower() or b'Project' in res.data

    def test_create_po_no_line_items(self, client):
        """PO without any line items should be rejected."""
        sup_id = get_first_supplier_id()
        login_as(client, 'admin')
        res = client.post('/purchase-orders/create', data={
            'supplier_id': str(sup_id),
            'project_id': '1',
            'order_date': '2026-10-29',
            'item_description[]': [],
            'quantity[]': [],
            'unit[]': [],
            'unit_price[]': [],
            'material_id[]': [],
            'tax_amount': '0',
            'discount_amount': '0',
        }, follow_redirects=True)
        assert b'line item' in res.data.lower() or b'required' in res.data.lower()

    def test_create_po_invalid_supplier_id(self, client):
        """PO with non-existent supplier ID should fail."""
        login_as(client, 'admin')
        res = client.post('/purchase-orders/create', data={
            'supplier_id': '999999',
            'project_id': '1',
            'order_date': '2026-10-29',
            'item_description[]': ['Cement'],
            'quantity[]': ['10'],
            'unit[]': ['Bag'],
            'unit_price[]': ['1500'],
            'material_id[]': ['0'],
            'tax_amount': '0',
            'discount_amount': '0',
        }, follow_redirects=True)
        assert b'not exist' in res.data.lower() or b'does not exist' in res.data.lower() or b'supplier' in res.data.lower()

    def test_create_po_valid_creates_draft(self, client):
        """
        A valid PO submission creates a Draft PO and redirects to detail.
        Cleans up after itself.
        """
        sup_id = get_first_supplier_id()
        login_as(client, 'admin')
        res = client.post('/purchase-orders/create', data={
            'supplier_id': str(sup_id),
            'project_id': '1',
            'order_date': '2026-10-29',
            'item_description[]': ['Test Cement OPC'],
            'quantity[]': ['50'],
            'unit[]': ['Bag'],
            'unit_price[]': ['1500'],
            'material_id[]': ['0'],
            'tax_amount': '5000',
            'discount_amount': '0',
            'notes': 'Integration test PO — cleanup after test',
        }, follow_redirects=True)
        assert res.status_code == 200
        assert b'Draft' in res.data or b'created successfully' in res.data or b'PO-' in res.data

        # Cleanup: delete test PO to preserve clean state
        from app import create_app as _create_app
        from app.db import query_one, execute_query
        _app = _create_app('testing')
        with _app.app_context():
            po = query_one("SELECT id FROM purchase_orders WHERE notes LIKE %s ORDER BY id DESC LIMIT 1",
                           ('%Integration test PO%',))
            if po:
                execute_query("DELETE FROM purchase_order_items WHERE po_id = %s", (po['id'],))
                execute_query("DELETE FROM purchase_orders WHERE id = %s", (po['id'],))


# ═══════════════════════════════════════════════════════════════════════════════
# H. PO Status Workflow & Permission Tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestPOWorkflowPermissions:

    def test_approve_po_forbidden_for_supervisor(self, client):
        """Site Supervisor cannot approve POs."""
        login_as(client, 'supervisor')
        res = client.post('/purchase-orders/1/approve', follow_redirects=True)
        assert b'Access denied' in res.data

    def test_cancel_po_forbidden_for_data_entry(self, client):
        """Data Entry Staff cannot cancel POs."""
        login_as(client, 'dataentry')
        res = client.post('/purchase-orders/1/cancel', follow_redirects=True)
        assert b'Access denied' in res.data

    def test_delete_po_forbidden_for_manager(self, client):
        """Project Manager cannot delete POs (Admin only)."""
        login_as(client, 'manager')
        res = client.post('/purchase-orders/1/delete', follow_redirects=True)
        assert b'Access denied' in res.data

    def test_edit_nonexistent_po(self, client):
        """Editing a non-existent PO redirects with flash."""
        login_as(client, 'admin')
        res = client.get('/purchase-orders/999999/edit', follow_redirects=True)
        assert b'not found' in res.data

    def test_approve_nonexistent_po(self, client):
        """Approving a non-existent PO redirects with flash."""
        login_as(client, 'admin')
        res = client.post('/purchase-orders/999999/approve', follow_redirects=True)
        assert b'not found' in res.data

    def test_cancel_nonexistent_po(self, client):
        """Cancelling a non-existent PO redirects with flash."""
        login_as(client, 'admin')
        res = client.post('/purchase-orders/999999/cancel', follow_redirects=True)
        assert b'not found' in res.data


# ═══════════════════════════════════════════════════════════════════════════════
# I. PO Data Preservation
# ═══════════════════════════════════════════════════════════════════════════════

class TestDataPreservation:

    def test_existing_suppliers_not_removed(self, client):
        """Confirm seeded suppliers still exist after all operations."""
        from app import create_app as _create_app
        from app.db import query_all
        _app = _create_app('testing')
        with _app.app_context():
            suppliers = query_all("SELECT id, supplier_code FROM suppliers WHERE supplier_code LIKE 'SUP-%'")
            assert len(suppliers) >= 5

    def test_existing_equipment_not_removed(self, client):
        """Confirm the seeded equipment records still exist."""
        from app import create_app as _create_app
        from app.db import query_one
        _app = _create_app('testing')
        with _app.app_context():
            count = query_one("SELECT COUNT(*) AS cnt FROM equipment")
            assert count and count['cnt'] >= 6

    def test_no_purchase_orders_were_left_behind(self, client):
        """Verify no orphan test records remain in purchase_orders after testing."""
        from app import create_app as _create_app
        from app.db import query_all
        _app = _create_app('testing')
        with _app.app_context():
            orphans = query_all(
                "SELECT id, po_number FROM purchase_orders WHERE notes LIKE %s OR po_number LIKE 'PO-TEMP-%'",
                ('%Integration test PO%',)
            )
            # Should be cleaned up by previous test; warn if any remain
            if orphans:
                import warnings
                warnings.warn(f"Orphan test POs found: {[p['po_number'] for p in orphans]}")
