"""
Purchase Order Management Routes
InfraOps AI - Construction Management System
"""

from datetime import datetime, date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from flask import render_template, request, redirect, url_for, flash, session
from app.purchase_orders import bp
from app.auth.utils import login_required, roles_required
from app.auth.permissions import permission_required
from app.db import query_all, query_one, execute_query, get_db


PO_STATUSES = ['Draft', 'Approved', 'Partially Received', 'Received', 'Cancelled']


def generate_po_number():
    """Generates next unique PO number like PO-20261029-0001."""
    date_str = datetime.now().strftime('%Y%m%d')
    prefix = f"PO-{date_str}-"
    row = query_one(
        "SELECT COUNT(*) AS cnt FROM purchase_orders WHERE po_number LIKE %s",
        (prefix + '%',)
    )
    seq = (row['cnt'] + 1) if row else 1
    code = f"{prefix}{seq:04d}"
    while query_one("SELECT id FROM purchase_orders WHERE po_number = %s", (code,)):
        seq += 1
        code = f"{prefix}{seq:04d}"
    return code


def parse_and_validate_items(form_data):
    """
    Parses and server-side validates multi-row line items from request.form.
    Returns (parsed_items, subtotal, errors).
    """
    errors = []
    descriptions = form_data.getlist('item_description[]')
    quantities = form_data.getlist('quantity[]')
    units = form_data.getlist('unit[]')
    unit_prices = form_data.getlist('unit_price[]')
    material_ids = form_data.getlist('material_id[]')

    if not descriptions:
        errors.append("At least one purchase order line item is required.")
        return [], Decimal('0.00'), errors

    parsed_items = []
    subtotal = Decimal('0.00')

    for i in range(len(descriptions)):
        desc = descriptions[i].strip() if i < len(descriptions) else ''
        qty_str = quantities[i].strip() if i < len(quantities) else ''
        unit = units[i].strip() if i < len(units) else ''
        price_str = unit_prices[i].strip() if i < len(unit_prices) else ''
        mat_id_raw = material_ids[i].strip() if i < len(material_ids) else ''

        # Skip completely blank lines
        if not desc and not qty_str and not price_str:
            continue

        row_num = len(parsed_items) + 1

        if not desc:
            errors.append(f"Line #{row_num}: Item description is required.")
        if not unit:
            errors.append(f"Line #{row_num}: Unit of measure is required.")

        try:
            qty = Decimal(qty_str)
            if qty <= 0:
                errors.append(f"Line #{row_num}: Quantity must be greater than zero.")
        except (InvalidOperation, ValueError):
            errors.append(f"Line #{row_num}: Invalid quantity '{qty_str}'. Must be a positive number.")
            qty = Decimal('0.00')

        try:
            price = Decimal(price_str)
            if price < 0:
                errors.append(f"Line #{row_num}: Unit price cannot be negative.")
        except (InvalidOperation, ValueError):
            errors.append(f"Line #{row_num}: Invalid unit price '{price_str}'. Must be a valid number.")
            price = Decimal('0.00')

        mat_id = None
        if mat_id_raw and mat_id_raw != '0':
            try:
                mat_id_int = int(mat_id_raw)
                mat_check = query_one("SELECT id FROM materials WHERE id = %s", (mat_id_int,))
                if mat_check:
                    mat_id = mat_id_int
                else:
                    errors.append(f"Line #{row_num}: Selected catalog material does not exist.")
            except ValueError:
                mat_id = None

        line_total = (qty * price).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        subtotal += line_total

        parsed_items.append({
            'material_id': mat_id,
            'description': desc,
            'quantity': qty,
            'unit': unit,
            'unit_price': price,
            'total_price': line_total
        })

    if not parsed_items:
        errors.append("At least one valid line item must be provided.")

    return parsed_items, subtotal, errors


# ═══════════════════════════════════════════════════════════════════════════════
# 1. PURCHASE ORDERS INDEX / LIST
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/')
@login_required
@permission_required('purchase_orders', 'view')
def index():
    search = request.args.get('search', '').strip()
    status = request.args.get('status', 'All').strip()
    project_id = request.args.get('project_id', type=int)
    supplier_id = request.args.get('supplier_id', type=int)
    start_date = request.args.get('start_date', '').strip()
    end_date = request.args.get('end_date', '').strip()
    page = max(1, int(request.args.get('page', 1)))
    per_page = 15

    conditions = []
    params = []

    if search:
        conditions.append("(po.po_number LIKE %s OR s.name LIKE %s OR po.notes LIKE %s)")
        like = f"%{search}%"
        params.extend([like, like, like])

    if status and status != 'All':
        conditions.append("po.status = %s")
        params.append(status)

    if project_id:
        conditions.append("po.project_id = %s")
        params.append(project_id)

    if supplier_id:
        conditions.append("po.supplier_id = %s")
        params.append(supplier_id)

    if start_date:
        conditions.append("po.order_date >= %s")
        params.append(start_date)

    if end_date:
        conditions.append("po.order_date <= %s")
        params.append(end_date)

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    count_row = query_one(
        f"""SELECT COUNT(*) AS total
            FROM purchase_orders po
            JOIN suppliers s ON po.supplier_id = s.id
            JOIN projects p ON po.project_id = p.id
            {where}""",
        tuple(params)
    )
    total = count_row['total'] if count_row else 0
    total_pages = max(1, (total + per_page - 1) // per_page)
    offset = (page - 1) * per_page

    orders = query_all(
        f"""SELECT po.*, s.name AS supplier_name, s.supplier_code,
                   p.name AS project_name, p.code AS project_code,
                   u.full_name AS created_by_name,
                   (SELECT COUNT(*) FROM purchase_order_items WHERE po_id = po.id) AS item_count
            FROM purchase_orders po
            JOIN suppliers s ON po.supplier_id = s.id
            JOIN projects p ON po.project_id = p.id
            JOIN users u ON po.created_by = u.id
            {where}
            ORDER BY po.order_date DESC, po.id DESC
            LIMIT %s OFFSET %s""",
        tuple(params + [per_page, offset])
    )

    # Metrics
    summary = query_one(
        """SELECT 
               COUNT(*) AS total_pos,
               COALESCE(SUM(total_amount), 0) AS total_val,
               COALESCE(SUM(CASE WHEN status='Draft' THEN 1 ELSE 0 END), 0) AS draft_cnt,
               COALESCE(SUM(CASE WHEN status='Approved' THEN 1 ELSE 0 END), 0) AS approved_cnt,
               COALESCE(SUM(CASE WHEN status IN ('Partially Received', 'Received') THEN 1 ELSE 0 END), 0) AS received_cnt
           FROM purchase_orders"""
    )

    all_suppliers = query_all("SELECT id, name, supplier_code FROM suppliers ORDER BY name ASC")
    all_projects = query_all("SELECT id, name, code FROM projects ORDER BY name ASC")

    return render_template(
        'purchase_orders/index.html',
        orders=orders,
        statuses=PO_STATUSES,
        suppliers=all_suppliers,
        projects=all_projects,
        selected_status=status,
        selected_project=project_id,
        selected_supplier=supplier_id,
        start_date=start_date,
        end_date=end_date,
        search=search,
        page=page,
        total_pages=total_pages,
        total=total,
        summary=summary
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 2. CREATE PURCHASE ORDER
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/create', methods=['GET', 'POST'])
@login_required
@permission_required('purchase_orders', 'create')
def create():
    suppliers = query_all("SELECT id, name, supplier_code, payment_terms, status FROM suppliers WHERE status = 'Active' ORDER BY name ASC")
    projects = query_all("SELECT id, name, code, type FROM projects WHERE status != 'Completed' ORDER BY name ASC")
    materials = query_all("SELECT id, item_code, name, unit, unit_price, current_stock FROM materials ORDER BY name ASC")

    preselected_supplier = request.args.get('supplier_id', type=int)
    preselected_project = request.args.get('project_id', type=int)

    if request.method == 'POST':
        errors = []
        supplier_id_raw = request.form.get('supplier_id', '').strip()
        project_id_raw = request.form.get('project_id', '').strip()
        order_date_str = request.form.get('order_date', '').strip()
        exp_date_str = request.form.get('expected_delivery_date', '').strip()
        payment_terms = request.form.get('payment_terms', '').strip() or None
        tax_str = request.form.get('tax_amount', '0.00').strip()
        disc_str = request.form.get('discount_amount', '0.00').strip()
        notes = request.form.get('notes', '').strip() or None

        # Validate Supplier
        supplier = None
        if not supplier_id_raw:
            errors.append("Supplier is required.")
        else:
            try:
                sid = int(supplier_id_raw)
                supplier = query_one("SELECT id, name, payment_terms FROM suppliers WHERE id = %s", (sid,))
                if not supplier:
                    errors.append("Selected supplier does not exist.")
            except ValueError:
                errors.append("Invalid supplier selection.")

        # Validate Project
        project = None
        if not project_id_raw:
            errors.append("Project is required.")
        else:
            try:
                pid = int(project_id_raw)
                project = query_one("SELECT id, name FROM projects WHERE id = %s", (pid,))
                if not project:
                    errors.append("Selected project does not exist.")
            except ValueError:
                errors.append("Invalid project selection.")

        # Validate Dates
        order_date = None
        if not order_date_str:
            errors.append("Order Date is required.")
        else:
            try:
                order_date = datetime.strptime(order_date_str, '%Y-%m-%d').date()
            except ValueError:
                errors.append("Invalid Order Date format (YYYY-MM-DD expected).")

        expected_delivery_date = None
        if exp_date_str:
            try:
                expected_delivery_date = datetime.strptime(exp_date_str, '%Y-%m-%d').date()
                if order_date and expected_delivery_date < order_date:
                    errors.append("Expected Delivery Date cannot precede Order Date.")
            except ValueError:
                errors.append("Invalid Expected Delivery Date format (YYYY-MM-DD expected).")

        # Validate Tax & Discount
        try:
            tax_amount = Decimal(tax_str or '0.00')
            if tax_amount < 0:
                errors.append("Tax amount cannot be negative.")
        except (InvalidOperation, ValueError):
            errors.append("Invalid tax amount.")
            tax_amount = Decimal('0.00')

        try:
            discount_amount = Decimal(disc_str or '0.00')
            if discount_amount < 0:
                errors.append("Discount amount cannot be negative.")
        except (InvalidOperation, ValueError):
            errors.append("Invalid discount amount.")
            discount_amount = Decimal('0.00')

        # Parse Line Items
        parsed_items, subtotal, item_errors = parse_and_validate_items(request.form)
        errors.extend(item_errors)

        if subtotal <= 0:
            errors.append("Purchase Order subtotal must be greater than zero.")

        total_amount = subtotal + tax_amount - discount_amount
        if total_amount < 0:
            errors.append("Total amount cannot be negative (Discount exceeds subtotal + tax).")

        if errors:
            for err in errors:
                flash(err, 'danger')
            return render_template(
                'purchase_orders/create.html',
                suppliers=suppliers,
                projects=projects,
                materials=materials,
                po_number_preview=generate_po_number(),
                today=datetime.now().strftime('%Y-%m-%d'),
                form_data=request.form
            )

        # Transactional Insertion
        conn = get_db()
        try:
            po_number = generate_po_number()
            created_by = session['user_id']

            res = execute_query(
                """INSERT INTO purchase_orders
                   (po_number, supplier_id, project_id, order_date, expected_delivery_date,
                    subtotal, tax_amount, discount_amount, total_amount, status,
                    payment_terms, notes, created_by)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'Draft', %s, %s, %s)""",
                (po_number, supplier['id'], project['id'], order_date, expected_delivery_date,
                 subtotal, tax_amount, discount_amount, total_amount,
                 payment_terms or supplier.get('payment_terms'), notes, created_by),
                commit=False
            )
            po_id = res['lastrowid']

            for item in parsed_items:
                execute_query(
                    """INSERT INTO purchase_order_items
                       (po_id, material_id, item_description, quantity, unit, unit_price, total_price, received_quantity)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, 0.00)""",
                    (po_id, item['material_id'], item['description'], item['quantity'],
                     item['unit'], item['unit_price'], item['total_price']),
                    commit=False
                )

            conn.commit()
            flash(f"Purchase Order '{po_number}' created successfully as Draft.", 'success')
            return redirect(url_for('purchase_orders.detail', poid=po_id))
        except Exception as e:
            conn.rollback()
            flash(f"Database error while saving Purchase Order: {str(e)}", 'danger')
            return render_template(
                'purchase_orders/create.html',
                suppliers=suppliers,
                projects=projects,
                materials=materials,
                po_number_preview=generate_po_number(),
                today=datetime.now().strftime('%Y-%m-%d'),
                form_data=request.form
            )

    return render_template(
        'purchase_orders/create.html',
        suppliers=suppliers,
        projects=projects,
        materials=materials,
        po_number_preview=generate_po_number(),
        today=datetime.now().strftime('%Y-%m-%d'),
        preselected_supplier=preselected_supplier,
        preselected_project=preselected_project,
        form_data={}
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 3. PURCHASE ORDER DETAIL VIEW
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/<int:poid>')
@login_required
@permission_required('purchase_orders', 'view')
def detail(poid):
    po = query_one(
        """SELECT po.*,
                  s.name AS supplier_name, s.supplier_code, s.contact_person, s.phone AS supplier_phone, s.email AS supplier_email,
                  p.name AS project_name, p.code AS project_code, p.location AS project_location,
                  uc.full_name AS creator_name,
                  ua.full_name AS approver_name
           FROM purchase_orders po
           JOIN suppliers s ON po.supplier_id = s.id
           JOIN projects p ON po.project_id = p.id
           JOIN users uc ON po.created_by = uc.id
           LEFT JOIN users ua ON po.approved_by = ua.id
           WHERE po.id = %s""",
        (poid,)
    )

    if not po:
        flash("Purchase Order not found.", "danger")
        return redirect(url_for('purchase_orders.index'))

    items = query_all(
        """SELECT poi.*, m.item_code, m.name AS material_name
           FROM purchase_order_items poi
           LEFT JOIN materials m ON poi.material_id = m.id
           WHERE poi.po_id = %s
           ORDER BY poi.id ASC""",
        (poid,)
    )

    # Deliveries / GRNs linked to this PO
    grns = query_all(
        """SELECT grn.*, u.full_name AS received_by_name
           FROM goods_receipts grn
           JOIN users u ON grn.received_by = u.id
           WHERE grn.po_id = %s
           ORDER BY grn.delivery_date DESC""",
        (poid,)
    )

    # Invoices linked to this PO
    invoices = query_all(
        """SELECT si.*
           FROM supplier_invoices si
           WHERE si.po_id = %s
           ORDER BY si.invoice_date DESC""",
        (poid,)
    )

    # Calculate fulfillment progress percentage across items
    total_ordered_qty = sum(Decimal(str(item['quantity'])) for item in items)
    total_received_qty = sum(Decimal(str(item['received_quantity'] or 0)) for item in items)
    fulfillment_pct = round((total_received_qty / total_ordered_qty * 100), 1) if total_ordered_qty > 0 else 0.0

    return render_template(
        'purchase_orders/detail.html',
        po=po,
        items=items,
        grns=grns,
        invoices=invoices,
        fulfillment_pct=fulfillment_pct
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 4. EDIT PURCHASE ORDER
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/<int:poid>/edit', methods=['GET', 'POST'])
@login_required
@permission_required('purchase_orders', 'edit')
def edit(poid):
    po = query_one("SELECT * FROM purchase_orders WHERE id = %s", (poid,))
    if not po:
        flash("Purchase Order not found.", "danger")
        return redirect(url_for('purchase_orders.index'))

    # Security rule: Only Draft POs can be edited
    if po['status'] != 'Draft':
        flash(f"Cannot edit Purchase Order '{po['po_number']}' because it is in '{po['status']}' status.", "warning")
        return redirect(url_for('purchase_orders.detail', poid=poid))

    suppliers = query_all("SELECT id, name, supplier_code, payment_terms FROM suppliers WHERE status = 'Active' OR id = %s ORDER BY name ASC", (po['supplier_id'],))
    projects = query_all("SELECT id, name, code FROM projects ORDER BY name ASC")
    materials = query_all("SELECT id, item_code, name, unit, unit_price FROM materials ORDER BY name ASC")

    if request.method == 'POST':
        errors = []
        supplier_id_raw = request.form.get('supplier_id', '').strip()
        project_id_raw = request.form.get('project_id', '').strip()
        order_date_str = request.form.get('order_date', '').strip()
        exp_date_str = request.form.get('expected_delivery_date', '').strip()
        payment_terms = request.form.get('payment_terms', '').strip() or None
        tax_str = request.form.get('tax_amount', '0.00').strip()
        disc_str = request.form.get('discount_amount', '0.00').strip()
        notes = request.form.get('notes', '').strip() or None

        supplier = None
        if not supplier_id_raw:
            errors.append("Supplier is required.")
        else:
            try:
                sid = int(supplier_id_raw)
                supplier = query_one("SELECT id, name FROM suppliers WHERE id = %s", (sid,))
                if not supplier:
                    errors.append("Selected supplier does not exist.")
            except ValueError:
                errors.append("Invalid supplier selection.")

        project = None
        if not project_id_raw:
            errors.append("Project is required.")
        else:
            try:
                pid = int(project_id_raw)
                project = query_one("SELECT id, name FROM projects WHERE id = %s", (pid,))
                if not project:
                    errors.append("Selected project does not exist.")
            except ValueError:
                errors.append("Invalid project selection.")

        order_date = None
        if not order_date_str:
            errors.append("Order Date is required.")
        else:
            try:
                order_date = datetime.strptime(order_date_str, '%Y-%m-%d').date()
            except ValueError:
                errors.append("Invalid Order Date format.")

        expected_delivery_date = None
        if exp_date_str:
            try:
                expected_delivery_date = datetime.strptime(exp_date_str, '%Y-%m-%d').date()
                if order_date and expected_delivery_date < order_date:
                    errors.append("Expected Delivery Date cannot precede Order Date.")
            except ValueError:
                errors.append("Invalid Expected Delivery Date format.")

        try:
            tax_amount = Decimal(tax_str or '0.00')
            if tax_amount < 0:
                errors.append("Tax amount cannot be negative.")
        except (InvalidOperation, ValueError):
            errors.append("Invalid tax amount.")
            tax_amount = Decimal('0.00')

        try:
            discount_amount = Decimal(disc_str or '0.00')
            if discount_amount < 0:
                errors.append("Discount amount cannot be negative.")
        except (InvalidOperation, ValueError):
            errors.append("Invalid discount amount.")
            discount_amount = Decimal('0.00')

        parsed_items, subtotal, item_errors = parse_and_validate_items(request.form)
        errors.extend(item_errors)

        if subtotal <= 0:
            errors.append("Subtotal must be greater than zero.")

        total_amount = subtotal + tax_amount - discount_amount
        if total_amount < 0:
            errors.append("Total amount cannot be negative.")

        if errors:
            for err in errors:
                flash(err, 'danger')
            return render_template(
                'purchase_orders/edit.html',
                po=po,
                items=parsed_items,
                suppliers=suppliers,
                projects=projects,
                materials=materials,
                form_data=request.form
            )

        conn = get_db()
        try:
            execute_query(
                """UPDATE purchase_orders
                   SET supplier_id=%s, project_id=%s, order_date=%s, expected_delivery_date=%s,
                       subtotal=%s, tax_amount=%s, discount_amount=%s, total_amount=%s,
                       payment_terms=%s, notes=%s
                   WHERE id=%s AND status='Draft'""",
                (supplier['id'], project['id'], order_date, expected_delivery_date,
                 subtotal, tax_amount, discount_amount, total_amount,
                 payment_terms, notes, poid),
                commit=False
            )

            # Replace items atomically
            execute_query("DELETE FROM purchase_order_items WHERE po_id = %s", (poid,), commit=False)

            for item in parsed_items:
                execute_query(
                    """INSERT INTO purchase_order_items
                       (po_id, material_id, item_description, quantity, unit, unit_price, total_price, received_quantity)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, 0.00)""",
                    (poid, item['material_id'], item['description'], item['quantity'],
                     item['unit'], item['unit_price'], item['total_price']),
                    commit=False
                )

            conn.commit()
            flash(f"Purchase Order '{po['po_number']}' updated successfully.", "success")
            return redirect(url_for('purchase_orders.detail', poid=poid))
        except Exception as e:
            conn.rollback()
            flash(f"Database error while updating Purchase Order: {str(e)}", "danger")

    items = query_all("SELECT * FROM purchase_order_items WHERE po_id = %s ORDER BY id ASC", (poid,))
    return render_template(
        'purchase_orders/edit.html',
        po=po,
        items=items,
        suppliers=suppliers,
        projects=projects,
        materials=materials,
        form_data={}
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 5. APPROVE PURCHASE ORDER
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/<int:poid>/approve', methods=['POST'])
@login_required
@permission_required('purchase_orders', 'edit')
def approve(poid):
    po = query_one("SELECT * FROM purchase_orders WHERE id = %s", (poid,))
    if not po:
        flash("Purchase Order not found.", "danger")
        return redirect(url_for('purchase_orders.index'))

    if po['status'] != 'Draft':
        flash(f"Cannot approve PO '{po['po_number']}' because it is in status '{po['status']}'. Only 'Draft' orders can be approved.", "warning")
        return redirect(url_for('purchase_orders.detail', poid=poid))

    # Verify order has line items
    items_count = query_one("SELECT COUNT(*) AS cnt FROM purchase_order_items WHERE po_id = %s", (poid,))
    if not items_count or items_count['cnt'] == 0:
        flash(f"Cannot approve PO '{po['po_number']}' without any line items.", "danger")
        return redirect(url_for('purchase_orders.detail', poid=poid))

    approver_id = session['user_id']
    execute_query(
        "UPDATE purchase_orders SET status = 'Approved', approved_by = %s WHERE id = %s AND status = 'Draft'",
        (approver_id, poid)
    )
    flash(f"Purchase Order '{po['po_number']}' has been officially APPROVED.", "success")
    return redirect(url_for('purchase_orders.detail', poid=poid))


# ═══════════════════════════════════════════════════════════════════════════════
# 6. CANCEL PURCHASE ORDER
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/<int:poid>/cancel', methods=['POST'])
@login_required
@permission_required('purchase_orders', 'edit')
def cancel(poid):
    po = query_one("SELECT * FROM purchase_orders WHERE id = %s", (poid,))
    if not po:
        flash("Purchase Order not found.", "danger")
        return redirect(url_for('purchase_orders.index'))

    if po['status'] not in ('Draft', 'Approved'):
        flash(f"Cannot cancel PO '{po['po_number']}' because it is in status '{po['status']}'.", "warning")
        return redirect(url_for('purchase_orders.detail', poid=poid))

    # Check if any items have already been received
    received_row = query_one(
        "SELECT SUM(received_quantity) AS tot_rec FROM purchase_order_items WHERE po_id = %s",
        (poid,)
    )
    if received_row and received_row['tot_rec'] and Decimal(str(received_row['tot_rec'])) > 0:
        flash(f"Cannot cancel PO '{po['po_number']}' because materials have already been partially received via Goods Receipts.", "danger")
        return redirect(url_for('purchase_orders.detail', poid=poid))

    execute_query(
        "UPDATE purchase_orders SET status = 'Cancelled' WHERE id = %s AND status IN ('Draft', 'Approved')",
        (poid,)
    )
    flash(f"Purchase Order '{po['po_number']}' has been cancelled.", "info")
    return redirect(url_for('purchase_orders.detail', poid=poid))


# ═══════════════════════════════════════════════════════════════════════════════
# 7. DELETE PURCHASE ORDER
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/<int:poid>/delete', methods=['POST'])
@login_required
@permission_required('purchase_orders', 'delete')
def delete(poid):
    po = query_one("SELECT * FROM purchase_orders WHERE id = %s", (poid,))
    if not po:
        flash("Purchase Order not found.", "danger")
        return redirect(url_for('purchase_orders.index'))

    if po['status'] not in ('Draft', 'Cancelled'):
        flash(f"Cannot delete PO '{po['po_number']}' in '{po['status']}' status. Please cancel it or leave it in audit logs.", "warning")
        return redirect(url_for('purchase_orders.detail', poid=poid))

    has_grn = query_one("SELECT id FROM goods_receipts WHERE po_id = %s LIMIT 1", (poid,))
    has_inv = query_one("SELECT id FROM supplier_invoices WHERE po_id = %s LIMIT 1", (poid,))
    if has_grn or has_inv:
        flash(f"Cannot delete PO '{po['po_number']}' because dependent goods receipts or invoices are linked to it.", "warning")
        return redirect(url_for('purchase_orders.detail', poid=poid))

    execute_query("DELETE FROM purchase_orders WHERE id = %s", (poid,))
    flash(f"Purchase Order '{po['po_number']}' and all its line items were deleted.", "success")
    return redirect(url_for('purchase_orders.index'))
