"""
Material Inventory and Stock Management Routes
"""

from datetime import datetime, date
from decimal import Decimal
from flask import render_template, request, redirect, url_for, flash, session
from app.inventory import bp
from app.auth.utils import login_required, roles_required
from app.auth.permissions import permission_required
from app.db import query_one, query_all, execute_query


MATERIAL_CATEGORIES = [
    'Binding Agents',
    'Structural Steel',
    'Aggregates & Sand',
    'Bitumen & Paving',
    'Earthwork Geosynthetics',
    'Hydraulic & Spillway Parts',
    'Fuel & Lubricants',
    'Pipes & Drainage',
    'General Hardware & Tools'
]


@bp.route('/')
@login_required
@permission_required('inventory', 'view')
def index():
    category = request.args.get('category', 'All')
    low_stock = request.args.get('low_stock', 'All')
    search = request.args.get('search', '').strip()

    sql = """
        SELECT m.*,
               (m.current_stock * m.unit_price) AS total_valuation,
               CASE WHEN m.current_stock <= m.minimum_threshold THEN 1 ELSE 0 END AS is_low_stock
        FROM materials m
        WHERE 1=1
    """
    params = []

    if category in MATERIAL_CATEGORIES:
        sql += " AND m.category = %s"
        params.append(category)

    if low_stock == '1':
        sql += " AND m.current_stock <= m.minimum_threshold"

    if search:
        sql += " AND (m.name LIKE %s OR m.item_code LIKE %s OR m.supplier LIKE %s)"
        like_search = f"%{search}%"
        params.extend([like_search, like_search, like_search])

    sql += " ORDER BY is_low_stock DESC, m.name ASC"
    materials = query_all(sql, tuple(params))

    # Aggregates
    all_mat = query_all("SELECT current_stock, minimum_threshold, unit_price FROM materials")
    total_items = len(all_mat)
    low_stock_count = sum(1 for m in all_mat if m['current_stock'] <= m['minimum_threshold'])
    total_inventory_val = sum(Decimal(str(m['current_stock'])) * Decimal(str(m['unit_price'])) for m in all_mat)

    return render_template(
        'inventory/index.html',
        materials=materials,
        categories=MATERIAL_CATEGORIES,
        selected_category=category,
        selected_low_stock=low_stock,
        search=search,
        total_items=total_items,
        low_stock_count=low_stock_count,
        total_inventory_val=float(total_inventory_val)
    )


@bp.route('/create', methods=['GET', 'POST'])
@login_required
@permission_required('inventory', 'create')
def create():
    if request.method == 'POST':
        item_code = request.form.get('item_code', '').strip().upper()
        name = request.form.get('name', '').strip()
        category = request.form.get('category', '').strip()
        unit = request.form.get('unit', '').strip()
        stock_str = request.form.get('current_stock', '0').strip()
        min_thresh_str = request.form.get('minimum_threshold', '10').strip()
        unit_price_str = request.form.get('unit_price', '0').strip()
        storage_location = request.form.get('storage_location', '').strip()
        supplier = request.form.get('supplier', '').strip()

        if not item_code or not name or not category or not unit:
            flash('Please fill in all required material fields.', 'danger')
            return render_template('inventory/create.html', categories=MATERIAL_CATEGORIES, form_data=request.form)

        try:
            stock = Decimal(stock_str)
            thresh = Decimal(min_thresh_str)
            price = Decimal(unit_price_str)
            if stock < 0 or thresh < 0 or price < 0:
                raise ValueError
        except Exception:
            flash('Stock, minimum threshold, and unit price must be non-negative numbers.', 'danger')
            return render_template('inventory/create.html', categories=MATERIAL_CATEGORIES, form_data=request.form)

        # Unique code check
        existing = query_one("SELECT id FROM materials WHERE item_code = %s", (item_code,))
        if existing:
            flash(f"Material item code '{item_code}' already exists.", 'danger')
            return render_template('inventory/create.html', categories=MATERIAL_CATEGORIES, form_data=request.form)

        execute_query(
            """
            INSERT INTO materials 
            (item_code, name, category, unit, current_stock, minimum_threshold, unit_price, storage_location, supplier)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (item_code, name, category, unit, stock, thresh, price, storage_location, supplier)
        )

        flash(f"Material '{name}' ({item_code}) registered successfully.", 'success')
        return redirect(url_for('inventory.index'))

    return render_template('inventory/create.html', categories=MATERIAL_CATEGORIES, form_data={})


@bp.route('/transaction', methods=['GET', 'POST'])
@login_required
@permission_required('inventory', 'edit')
def transaction():
    materials = query_all("SELECT id, item_code, name, unit, current_stock, minimum_threshold FROM materials ORDER BY name ASC")
    projects = query_all("SELECT id, name, code, type FROM projects ORDER BY name ASC")
    preselected_mat = request.args.get('material_id', type=int)

    if request.method == 'POST':
        material_id = request.form.get('material_id', type=int)
        trans_type = request.form.get('transaction_type', '').strip()
        qty_str = request.form.get('quantity', '').strip()
        date_str = request.form.get('transaction_date', '').strip()
        project_id = request.form.get('project_id', type=int) or None
        notes = request.form.get('notes', '').strip()

        if not material_id or not trans_type or not qty_str or not date_str:
            flash('Please complete all mandatory transaction fields.', 'danger')
            return render_template('inventory/transaction.html', materials=materials, projects=projects, form_data=request.form)

        try:
            qty = Decimal(qty_str)
            if qty <= 0:
                raise ValueError
        except Exception:
            flash('Quantity must be greater than zero.', 'danger')
            return render_template('inventory/transaction.html', materials=materials, projects=projects, form_data=request.form)

        try:
            trans_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date format.', 'danger')
            return render_template('inventory/transaction.html', materials=materials, projects=projects, form_data=request.form)

        material = query_one("SELECT * FROM materials WHERE id = %s", (material_id,))
        if not material:
            flash('Selected material not found.', 'danger')
            return render_template('inventory/transaction.html', materials=materials, projects=projects, form_data=request.form)

        current_stock = Decimal(str(material['current_stock']))
        minimum_threshold = Decimal(str(material['minimum_threshold']))

        if trans_type == 'Stock Out':
            if qty > current_stock:
                flash(f"Insufficient stock! Available: {current_stock} {material['unit']}, Requested: {qty} {material['unit']}.", 'danger')
                return render_template('inventory/transaction.html', materials=materials, projects=projects, form_data=request.form)
            new_stock = current_stock - qty
        elif trans_type == 'Stock In':
            new_stock = current_stock + qty
        elif trans_type == 'Adjustment':
            new_stock = qty  # for adjustment, quantity becomes the corrected stock
        else:
            flash('Invalid transaction type.', 'danger')
            return render_template('inventory/transaction.html', materials=materials, projects=projects, form_data=request.form)

        # Record transaction log
        execute_query(
            """
            INSERT INTO material_transactions 
            (material_id, project_id, transaction_type, quantity, transaction_date, notes, performed_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (material_id, project_id, trans_type, qty, trans_date, notes, session['user_id'])
        )

        # Update current stock
        execute_query("UPDATE materials SET current_stock = %s WHERE id = %s", (new_stock, material_id))

        if new_stock <= minimum_threshold:
            flash(
                f"Transaction recorded. Current stock of '{material['name']}' is now {new_stock} {material['unit']}. "
                f"ALERT: Stock has fallen below minimum threshold of {minimum_threshold} {material['unit']}!",
                'warning'
            )
        else:
            flash(f"Transaction recorded successfully. Current stock of '{material['name']}' updated to {new_stock} {material['unit']}.", 'success')

        return redirect(url_for('inventory.index'))

    return render_template(
        'inventory/transaction.html',
        materials=materials,
        projects=projects,
        preselected_mat=preselected_mat,
        today=date.today().strftime('%Y-%m-%d'),
        form_data={}
    )


@bp.route('/history')
@login_required
@permission_required('inventory', 'view')
def history():
    material_id = request.args.get('material_id', type=int)
    project_id = request.args.get('project_id', type=int)

    sql = """
        SELECT mt.*, m.name AS material_name, m.item_code, m.unit,
               p.name AS project_name, p.code AS project_code,
               u.full_name AS performed_by_name
        FROM material_transactions mt
        JOIN materials m ON mt.material_id = m.id
        LEFT JOIN projects p ON mt.project_id = p.id
        LEFT JOIN users u ON mt.performed_by = u.id
        WHERE 1=1
    """
    params = []
    if material_id:
        sql += " AND mt.material_id = %s"
        params.append(material_id)
    if project_id:
        sql += " AND mt.project_id = %s"
        params.append(project_id)

    sql += " ORDER BY mt.transaction_date DESC, mt.id DESC LIMIT 100"
    transactions = query_all(sql, tuple(params))
    materials = query_all("SELECT id, name, item_code FROM materials ORDER BY name ASC")
    projects = query_all("SELECT id, name, code FROM projects ORDER BY name ASC")

    return render_template(
        'inventory/history.html',
        transactions=transactions,
        materials=materials,
        projects=projects,
        selected_mat=material_id,
        selected_proj=project_id
    )
