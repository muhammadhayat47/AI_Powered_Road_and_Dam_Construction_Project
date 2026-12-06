"""
Supplier Management Routes
InfraOps AI - Construction Management System
"""

import re
from decimal import Decimal
from flask import render_template, request, redirect, url_for, flash, session
from app.suppliers import bp
from app.auth.utils import login_required, roles_required
from app.auth.permissions import permission_required
from app.db import query_all, query_one, execute_query


SUPPLIER_CATEGORIES = [
    'Fuel & Lubricants',
    'Raw Materials & Cement',
    'Steel & Rebar',
    'Equipment & Machinery',
    'Bitumen & Paving',
    'General Hardware & Tools',
    'Pipes & Drainage',
    'Safety & PPE',
    'Subcontractor & Services',
    'General / Other'
]

PAYMENT_TERMS = [
    'Net 15',
    'Net 30',
    'Net 60',
    'Advance Payment',
    'Immediate / Cash',
    'Milestone / Progressive'
]


def generate_supplier_code():
    """Generates next unique supplier code e.g. SUP-0006."""
    row = query_one("SELECT COUNT(*) AS cnt FROM suppliers")
    seq = (row['cnt'] + 1) if row else 1
    code = f"SUP-{seq:04d}"
    while query_one("SELECT id FROM suppliers WHERE supplier_code = %s", (code,)):
        seq += 1
        code = f"SUP-{seq:04d}"
    return code


@bp.route('/')
@login_required
@permission_required('suppliers', 'view')
def index():
    search = request.args.get('search', '').strip()
    category = request.args.get('category', 'All')
    status = request.args.get('status', 'All')
    page = max(1, int(request.args.get('page', 1)))
    per_page = 15

    conditions = []
    params = []

    if search:
        conditions.append("(s.name LIKE %s OR s.supplier_code LIKE %s OR s.contact_person LIKE %s OR s.phone LIKE %s)")
        like = f"%{search}%"
        params.extend([like, like, like, like])
    if category != 'All':
        conditions.append("s.category = %s")
        params.append(category)
    if status != 'All':
        conditions.append("s.status = %s")
        params.append(status)

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    count_row = query_one(f"SELECT COUNT(*) AS total FROM suppliers s {where}", tuple(params))
    total = count_row['total'] if count_row else 0
    total_pages = max(1, (total + per_page - 1) // per_page)
    offset = (page - 1) * per_page

    suppliers_list = query_all(
        f"""
        SELECT s.*,
               COALESCE((SELECT SUM(si.total_amount) FROM supplier_invoices si WHERE si.supplier_id = s.id AND si.status != 'Cancelled'), 0) AS total_invoiced,
               COALESCE((SELECT SUM(sp.amount) FROM supplier_payments sp WHERE sp.supplier_id = s.id), 0) AS total_paid
        FROM suppliers s
        {where}
        ORDER BY s.name ASC
        LIMIT %s OFFSET %s
        """,
        tuple(params + [per_page, offset])
    )

    for sup in suppliers_list:
        inv = Decimal(str(sup.get('total_invoiced') or 0))
        paid = Decimal(str(sup.get('total_paid') or 0))
        sup['outstanding_balance'] = max(Decimal('0.00'), inv - paid)

    # Global summary statistics
    all_sup = query_all("SELECT id, status FROM suppliers")
    total_suppliers = len(all_sup)
    active_suppliers = sum(1 for s in all_sup if s['status'] == 'Active')

    tot_inv_row = query_one("SELECT COALESCE(SUM(total_amount), 0) AS t_inv FROM supplier_invoices WHERE status != 'Cancelled'")
    tot_pay_row = query_one("SELECT COALESCE(SUM(amount), 0) AS t_pay FROM supplier_payments")
    tot_inv = Decimal(str(tot_inv_row['t_inv'])) if tot_inv_row else Decimal('0')
    tot_pay = Decimal(str(tot_pay_row['t_pay'])) if tot_pay_row else Decimal('0')
    total_payables = max(Decimal('0.00'), tot_inv - tot_pay)

    return render_template(
        'suppliers/index.html',
        suppliers=suppliers_list,
        categories=SUPPLIER_CATEGORIES,
        selected_category=category,
        selected_status=status,
        search=search,
        page=page,
        total_pages=total_pages,
        total=total,
        total_suppliers=total_suppliers,
        active_suppliers=active_suppliers,
        total_payables=float(total_payables)
    )


@bp.route('/create', methods=['GET', 'POST'])
@login_required
@permission_required('suppliers', 'create')
def create():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        contact_person = request.form.get('contact_person', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        address = request.form.get('address', '').strip()
        category = request.form.get('category', '').strip()
        tax_number = request.form.get('tax_number', '').strip()
        payment_terms = request.form.get('payment_terms', 'Net 30').strip()
        bank_details = request.form.get('bank_details', '').strip()
        status = request.form.get('status', 'Active').strip()
        notes = request.form.get('notes', '').strip()

        errors = []
        if not name:
            errors.append('Company / Supplier Name is required.')
        if not phone:
            errors.append('Contact Phone Number is required.')
        elif not re.match(r'^\+?[\d\s\-]{7,25}$', phone):
            errors.append('Phone number format is invalid.')
        if email and not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email):
            errors.append('Email format is invalid.')
        if not category:
            errors.append('Supplier Category is required.')

        if errors:
            for err in errors:
                flash(err, 'danger')
            return render_template(
                'suppliers/create.html',
                categories=SUPPLIER_CATEGORIES,
                payment_terms=PAYMENT_TERMS,
                code_preview=generate_supplier_code(),
                form_data=request.form
            )

        code = generate_supplier_code()
        execute_query(
            """INSERT INTO suppliers
               (supplier_code, name, contact_person, phone, email, address,
                category, tax_number, payment_terms, bank_details, status, notes)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (code, name, contact_person, phone, email, address,
             category, tax_number, payment_terms, bank_details, status, notes)
        )
        flash(f'Supplier "{name}" ({code}) created successfully.', 'success')
        return redirect(url_for('suppliers.index'))

    return render_template(
        'suppliers/create.html',
        categories=SUPPLIER_CATEGORIES,
        payment_terms=PAYMENT_TERMS,
        code_preview=generate_supplier_code(),
        form_data={}
    )


@bp.route('/<int:sid>')
@login_required
@permission_required('suppliers', 'view')
def detail(sid):
    sup = query_one("SELECT * FROM suppliers WHERE id = %s", (sid,))
    if not sup:
        flash('Supplier record not found.', 'danger')
        return redirect(url_for('suppliers.index'))

    # Purchase Orders
    orders = query_all(
        """SELECT po.*, p.name AS project_name, p.code AS project_code
           FROM purchase_orders po
           JOIN projects p ON po.project_id = p.id
           WHERE po.supplier_id = %s
           ORDER BY po.order_date DESC LIMIT 20""",
        (sid,)
    )

    # Deliveries / GRNs
    deliveries = query_all(
        """SELECT grn.*, p.name AS project_name, po.po_number
           FROM goods_receipts grn
           JOIN projects p ON grn.project_id = p.id
           LEFT JOIN purchase_orders po ON grn.po_id = po.id
           WHERE grn.supplier_id = %s
           ORDER BY grn.delivery_date DESC LIMIT 20""",
        (sid,)
    )

    # Invoices
    invoices = query_all(
        """SELECT si.*, p.name AS project_name
           FROM supplier_invoices si
           JOIN projects p ON si.project_id = p.id
           WHERE si.supplier_id = %s
           ORDER BY si.invoice_date DESC LIMIT 20""",
        (sid,)
    )

    # Payments
    payments = query_all(
        """SELECT sp.*, p.name AS project_name, si.invoice_code, si.supplier_invoice_no
           FROM supplier_payments sp
           JOIN projects p ON sp.project_id = p.id
           JOIN supplier_invoices si ON sp.invoice_id = si.id
           WHERE sp.supplier_id = %s
           ORDER BY sp.payment_date DESC LIMIT 20""",
        (sid,)
    )

    # Fuel records supplied
    fuel_records = query_all(
        """SELECT fr.*, p.name AS project_name, eq.name AS equipment_name
           FROM fuel_records fr
           JOIN projects p ON fr.project_id = p.id
           LEFT JOIN equipment eq ON fr.equipment_id = eq.id
           WHERE fr.supplier_id = %s
           ORDER BY fr.transaction_date DESC LIMIT 20""",
        (sid,)
    )

    tot_invoiced = sum(Decimal(str(i['total_amount'])) for i in invoices if i['status'] != 'Cancelled')
    tot_paid = sum(Decimal(str(p['amount'])) for p in payments)
    outstanding_balance = max(Decimal('0.00'), tot_invoiced - tot_paid)

    return render_template(
        'suppliers/detail.html',
        s=sup,
        orders=orders,
        deliveries=deliveries,
        invoices=invoices,
        payments=payments,
        fuel_records=fuel_records,
        tot_invoiced=float(tot_invoiced),
        tot_paid=float(tot_paid),
        outstanding_balance=float(outstanding_balance)
    )


@bp.route('/<int:sid>/edit', methods=['GET', 'POST'])
@login_required
@permission_required('suppliers', 'edit')
def edit(sid):
    sup = query_one("SELECT * FROM suppliers WHERE id = %s", (sid,))
    if not sup:
        flash('Supplier record not found.', 'danger')
        return redirect(url_for('suppliers.index'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        contact_person = request.form.get('contact_person', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        address = request.form.get('address', '').strip()
        category = request.form.get('category', '').strip()
        tax_number = request.form.get('tax_number', '').strip()
        payment_terms = request.form.get('payment_terms', 'Net 30').strip()
        bank_details = request.form.get('bank_details', '').strip()
        status = request.form.get('status', 'Active').strip()
        notes = request.form.get('notes', '').strip()

        errors = []
        if not name:
            errors.append('Company / Supplier Name is required.')
        if not phone:
            errors.append('Contact Phone Number is required.')
        elif not re.match(r'^\+?[\d\s\-]{7,25}$', phone):
            errors.append('Phone number format is invalid.')
        if email and not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email):
            errors.append('Email format is invalid.')
        if not category:
            errors.append('Supplier Category is required.')

        if errors:
            for err in errors:
                flash(err, 'danger')
            form_sup = dict(sup)
            form_sup.update(request.form)
            return render_template(
                'suppliers/edit.html',
                s=form_sup,
                categories=SUPPLIER_CATEGORIES,
                payment_terms=PAYMENT_TERMS
            )

        execute_query(
            """UPDATE suppliers
               SET name=%s, contact_person=%s, phone=%s, email=%s, address=%s,
                   category=%s, tax_number=%s, payment_terms=%s, bank_details=%s,
                   status=%s, notes=%s
               WHERE id=%s""",
            (name, contact_person, phone, email, address, category,
             tax_number, payment_terms, bank_details, status, notes, sid)
        )
        flash(f'Supplier "{name}" updated successfully.', 'success')
        return redirect(url_for('suppliers.detail', sid=sid))

    return render_template(
        'suppliers/edit.html',
        s=sup,
        categories=SUPPLIER_CATEGORIES,
        payment_terms=PAYMENT_TERMS
    )


@bp.route('/<int:sid>/toggle', methods=['POST'])
@login_required
@permission_required('suppliers', 'edit')
def toggle(sid):
    sup = query_one("SELECT id, name, status FROM suppliers WHERE id = %s", (sid,))
    if not sup:
        flash('Supplier not found.', 'danger')
        return redirect(url_for('suppliers.index'))

    new_status = 'Inactive' if sup['status'] == 'Active' else 'Active'
    execute_query("UPDATE suppliers SET status = %s WHERE id = %s", (new_status, sid))
    flash(f'Supplier "{sup["name"]}" status changed to {new_status}.', 'info')
    return redirect(url_for('suppliers.detail', sid=sid))


@bp.route('/<int:sid>/delete', methods=['POST'])
@login_required
@permission_required('suppliers', 'delete')
def delete(sid):
    sup = query_one("SELECT id, name FROM suppliers WHERE id = %s", (sid,))
    if not sup:
        flash('Supplier not found.', 'danger')
        return redirect(url_for('suppliers.index'))

    # Check for linked operational or financial transactions
    has_po = query_one("SELECT id FROM purchase_orders WHERE supplier_id = %s LIMIT 1", (sid,))
    has_grn = query_one("SELECT id FROM goods_receipts WHERE supplier_id = %s LIMIT 1", (sid,))
    has_inv = query_one("SELECT id FROM supplier_invoices WHERE supplier_id = %s LIMIT 1", (sid,))
    has_fuel = query_one("SELECT id FROM fuel_records WHERE supplier_id = %s LIMIT 1", (sid,))

    if has_po or has_grn or has_inv or has_fuel:
        flash(
            f'Cannot delete supplier "{sup["name"]}" because active purchase orders, invoices, or delivery transactions are linked to it. Please deactivate the supplier instead.',
            'warning'
        )
        return redirect(url_for('suppliers.detail', sid=sid))

    execute_query("DELETE FROM suppliers WHERE id = %s", (sid,))
    flash(f'Supplier "{sup["name"]}" deleted successfully.', 'success')
    return redirect(url_for('suppliers.index'))
