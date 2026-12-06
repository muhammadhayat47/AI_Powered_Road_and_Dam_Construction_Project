"""
Goods Receipts (GRN) Management Routes
InfraOps AI - Construction Management System
"""

from datetime import datetime, date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from flask import render_template, request, redirect, url_for, flash, session, jsonify
from app.goods_receipts import bp
from app.auth.utils import login_required, roles_required
from app.auth.permissions import permission_required
from app.db import query_all, query_one, execute_query, get_db


GRN_STATUSES = ['Draft', 'Verified', 'Rejected']


def generate_grn_number():
    """Generates next unique GRN number like GRN-20261029-0001."""
    date_str = datetime.now().strftime('%Y%m%d')
    prefix = f"GRN-{date_str}-"
    row = query_one(
        "SELECT COUNT(*) AS cnt FROM goods_receipts WHERE grn_number LIKE %s",
        (prefix + '%',)
    )
    seq = (row['cnt'] + 1) if row else 1
    code = f"{prefix}{seq:04d}"
    while query_one("SELECT id FROM goods_receipts WHERE grn_number = %s", (code,)):
        seq += 1
        code = f"{prefix}{seq:04d}"
    return code


def parse_and_validate_grn_items(form_data):
    """
    Parses and server-side validates GRN line items from request.form.
    Returns (parsed_items, total_accepted_val, errors).
    """
    errors = []
    descriptions = form_data.getlist('item_description[]')
    rec_quantities = form_data.getlist('received_quantity[]')
    acc_quantities = form_data.getlist('accepted_quantity[]')
    rej_quantities = form_data.getlist('rejected_quantity[]')
    units = form_data.getlist('unit[]')
    unit_prices = form_data.getlist('unit_price[]')
    material_ids = form_data.getlist('material_id[]')
    po_item_ids = form_data.getlist('po_item_id[]')
    remarks_list = form_data.getlist('remarks[]')

    if not descriptions:
        errors.append("At least one goods receipt line item is required.")
        return [], Decimal('0.00'), errors

    parsed_items = []
    total_accepted_val = Decimal('0.00')

    for i in range(len(descriptions)):
        desc = descriptions[i].strip() if i < len(descriptions) else ''
        rec_str = rec_quantities[i].strip() if i < len(rec_quantities) else ''
        acc_str = acc_quantities[i].strip() if i < len(acc_quantities) else ''
        rej_str = rej_quantities[i].strip() if i < len(rej_quantities) else '0'
        unit = units[i].strip() if i < len(units) else ''
        price_str = unit_prices[i].strip() if i < len(unit_prices) else '0'
        mat_id_raw = material_ids[i].strip() if i < len(material_ids) else ''
        po_item_id_raw = po_item_ids[i].strip() if i < len(po_item_ids) else ''
        remarks = remarks_list[i].strip() if i < len(remarks_list) else ''

        # Skip completely blank lines
        if not desc and not rec_str and not unit:
            continue

        row_num = i + 1

        if not desc:
            errors.append(f"Line #{row_num}: Item description is required.")

        if not unit:
            errors.append(f"Line #{row_num}: Unit of measurement is required.")

        # Validate received quantity
        try:
            rec_qty = Decimal(rec_str)
            if rec_qty <= 0:
                errors.append(f"Line #{row_num}: Received quantity must be greater than zero.")
        except (InvalidOperation, ValueError):
            errors.append(f"Line #{row_num}: Invalid received quantity '{rec_str}'. Must be a number.")
            rec_qty = Decimal('0.00')

        # Validate accepted quantity
        try:
            acc_qty = Decimal(acc_str) if acc_str else rec_qty
            if acc_qty < 0:
                errors.append(f"Line #{row_num}: Accepted quantity cannot be negative.")
            elif acc_qty > rec_qty:
                errors.append(f"Line #{row_num}: Accepted quantity cannot exceed received quantity.")
        except (InvalidOperation, ValueError):
            errors.append(f"Line #{row_num}: Invalid accepted quantity '{acc_str}'.")
            acc_qty = Decimal('0.00')

        # Validate rejected quantity
        try:
            rej_qty = Decimal(rej_str) if rej_str else Decimal('0.00')
            if rej_qty < 0:
                errors.append(f"Line #{row_num}: Rejected quantity cannot be negative.")
        except (InvalidOperation, ValueError):
            rej_qty = Decimal('0.00')

        # Validate unit price
        try:
            price = Decimal(price_str) if price_str else Decimal('0.00')
            if price < 0:
                errors.append(f"Line #{row_num}: Unit price cannot be negative.")
        except (InvalidOperation, ValueError):
            errors.append(f"Line #{row_num}: Invalid unit price '{price_str}'.")
            price = Decimal('0.00')

        # Catalog Material ID check
        mat_id = None
        if mat_id_raw and mat_id_raw != '0':
            try:
                mid = int(mat_id_raw)
                check_mat = query_one("SELECT id FROM materials WHERE id = %s", (mid,))
                if check_mat:
                    mat_id = mid
                else:
                    errors.append(f"Line #{row_num}: Selected catalog material does not exist.")
            except ValueError:
                mat_id = None

        # PO Item ID check
        po_item_id = None
        if po_item_id_raw and po_item_id_raw != '0':
            try:
                p_item_id = int(po_item_id_raw)
                check_po_item = query_one("SELECT id FROM purchase_order_items WHERE id = %s", (p_item_id,))
                if check_po_item:
                    po_item_id = p_item_id
                else:
                    errors.append(f"Line #{row_num}: Selected PO line item does not exist.")
            except ValueError:
                po_item_id = None

        line_val = (acc_qty * price).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        total_accepted_val += line_val

        parsed_items.append({
            'po_item_id': po_item_id,
            'material_id': mat_id,
            'item_description': desc,
            'received_quantity': rec_qty,
            'accepted_quantity': acc_qty,
            'rejected_quantity': rej_qty,
            'unit': unit,
            'unit_price': price,
            'remarks': remarks or None
        })

    if not parsed_items:
        errors.append("At least one valid goods receipt line item must be provided.")

    return parsed_items, total_accepted_val, errors


# ═══════════════════════════════════════════════════════════════════════════════
# 1. GOODS RECEIPTS INDEX / LIST
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/')
@login_required
@permission_required('goods_receipts', 'view')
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
        conditions.append("(gr.grn_number LIKE %s OR s.name LIKE %s OR po.po_number LIKE %s OR gr.delivery_note_number LIKE %s)")
        like = f"%{search}%"
        params.extend([like, like, like, like])

    if status and status != 'All':
        conditions.append("gr.status = %s")
        params.append(status)

    if project_id:
        conditions.append("gr.project_id = %s")
        params.append(project_id)

    if supplier_id:
        conditions.append("gr.supplier_id = %s")
        params.append(supplier_id)

    if start_date:
        conditions.append("gr.delivery_date >= %s")
        params.append(start_date)

    if end_date:
        conditions.append("gr.delivery_date <= %s")
        params.append(end_date)

    where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    # Count total
    count_sql = f"""
        SELECT COUNT(*) AS cnt
        FROM goods_receipts gr
        JOIN suppliers s ON gr.supplier_id = s.id
        LEFT JOIN purchase_orders po ON gr.po_id = po.id
        {where_clause}
    """
    total_row = query_one(count_sql, tuple(params))
    total = total_row['cnt'] if total_row else 0
    total_pages = max(1, (total + per_page - 1) // per_page)
    offset = (page - 1) * per_page

    # Query rows
    query_sql = f"""
        SELECT 
            gr.*,
            s.name AS supplier_name,
            s.supplier_code,
            p.name AS project_name,
            p.code AS project_code,
            po.po_number,
            u.full_name AS received_by_name,
            (SELECT COUNT(*) FROM goods_receipt_items WHERE grn_id = gr.id) AS item_count,
            (SELECT COALESCE(SUM(accepted_quantity * unit_price), 0) FROM goods_receipt_items WHERE grn_id = gr.id) AS accepted_value
        FROM goods_receipts gr
        JOIN suppliers s ON gr.supplier_id = s.id
        JOIN projects p ON gr.project_id = p.id
        LEFT JOIN purchase_orders po ON gr.po_id = po.id
        JOIN users u ON gr.received_by = u.id
        {where_clause}
        ORDER BY gr.delivery_date DESC, gr.id DESC
        LIMIT %s OFFSET %s
    """
    page_params = list(params) + [per_page, offset]
    receipts = query_all(query_sql, tuple(page_params))

    # Summary statistics
    summary = query_one(
        """SELECT 
               COUNT(*) AS total_grns,
               COALESCE(SUM(CASE WHEN status='Verified' THEN 1 ELSE 0 END), 0) AS verified_cnt,
               COALESCE(SUM(CASE WHEN status='Draft' THEN 1 ELSE 0 END), 0) AS draft_cnt,
               COALESCE(SUM(CASE WHEN status='Rejected' THEN 1 ELSE 0 END), 0) AS rejected_cnt
           FROM goods_receipts"""
    )

    tot_val_row = query_one(
        """SELECT COALESCE(SUM(gri.accepted_quantity * gri.unit_price), 0) AS total_val
           FROM goods_receipt_items gri
           JOIN goods_receipts gr ON gri.grn_id = gr.id
           WHERE gr.status != 'Rejected'"""
    )
    total_val = tot_val_row['total_val'] if tot_val_row else Decimal('0.00')

    all_suppliers = query_all("SELECT id, name, supplier_code FROM suppliers ORDER BY name ASC")
    all_projects = query_all("SELECT id, name, code FROM projects ORDER BY name ASC")

    return render_template(
        'goods_receipts/index.html',
        receipts=receipts,
        statuses=GRN_STATUSES,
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
        summary=summary,
        total_val=total_val
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 2. CREATE GOODS RECEIPT
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/create', methods=['GET', 'POST'])
@login_required
@permission_required('goods_receipts', 'create')
def create():
    po_id_param = request.args.get('po_id', type=int)

    # Approved or partially received POs that can be received against
    pos = query_all(
        """SELECT po.id, po.po_number, po.order_date, po.status, po.supplier_id, po.project_id,
                  s.name AS supplier_name, p.name AS project_name
           FROM purchase_orders po
           JOIN suppliers s ON po.supplier_id = s.id
           JOIN projects p ON po.project_id = p.id
           WHERE po.status IN ('Approved', 'Partially Received')
           ORDER BY po.id DESC"""
    )
    suppliers = query_all("SELECT id, name, supplier_code FROM suppliers WHERE status = 'Active' ORDER BY name ASC")
    projects = query_all("SELECT id, name, code, type FROM projects WHERE status != 'Completed' ORDER BY name ASC")
    materials = query_all("SELECT id, item_code, name, unit, unit_price, current_stock FROM materials ORDER BY name ASC")

    selected_po = None
    po_items = []
    if po_id_param:
        selected_po = query_one(
            """SELECT po.*, s.name AS supplier_name, p.name AS project_name
               FROM purchase_orders po
               JOIN suppliers s ON po.supplier_id = s.id
               JOIN projects p ON po.project_id = p.id
               WHERE po.id = %s""",
            (po_id_param,)
        )
        if selected_po:
            po_items = query_all(
                """SELECT poi.*, m.name AS material_name, m.item_code
                   FROM purchase_order_items poi
                   LEFT JOIN materials m ON poi.material_id = m.id
                   WHERE poi.po_id = %s
                   ORDER BY poi.id ASC""",
                (po_id_param,)
            )

    if request.method == 'POST':
        errors = []
        po_id_raw = request.form.get('po_id', '').strip()
        supplier_id_raw = request.form.get('supplier_id', '').strip()
        project_id_raw = request.form.get('project_id', '').strip()
        delivery_date_str = request.form.get('delivery_date', '').strip()
        delivery_note = request.form.get('delivery_note_number', '').strip() or None
        grn_status = request.form.get('status', 'Verified').strip()
        notes = request.form.get('notes', '').strip() or None

        if grn_status not in GRN_STATUSES:
            grn_status = 'Verified'

        # Validate Supplier
        supplier_id = None
        if not supplier_id_raw:
            errors.append("Supplier is required.")
        else:
            try:
                sid = int(supplier_id_raw)
                sup = query_one("SELECT id, name FROM suppliers WHERE id = %s", (sid,))
                if not sup:
                    errors.append("Selected supplier does not exist.")
                else:
                    supplier_id = sid
            except ValueError:
                errors.append("Invalid supplier selection.")

        # Validate Project
        project_id = None
        if not project_id_raw:
            errors.append("Project is required.")
        else:
            try:
                pid = int(project_id_raw)
                proj = query_one("SELECT id, name FROM projects WHERE id = %s", (pid,))
                if not proj:
                    errors.append("Selected project does not exist.")
                else:
                    project_id = pid
            except ValueError:
                errors.append("Invalid project selection.")

        # Validate Delivery Date
        delivery_date = None
        if not delivery_date_str:
            errors.append("Delivery date is required.")
        else:
            try:
                delivery_date = datetime.strptime(delivery_date_str, '%Y-%m-%d').date()
            except ValueError:
                errors.append("Invalid delivery date format. Use YYYY-MM-DD.")

        # Validate Optional PO
        po_id = None
        if po_id_raw:
            try:
                poid = int(po_id_raw)
                po_check = query_one("SELECT id, status FROM purchase_orders WHERE id = %s", (poid,))
                if not po_check:
                    errors.append("Selected purchase order does not exist.")
                elif po_check['status'] not in ('Approved', 'Partially Received'):
                    errors.append(f"Cannot create receipt against PO with status '{po_check['status']}'. Must be Approved or Partially Received.")
                else:
                    po_id = poid
            except ValueError:
                errors.append("Invalid purchase order ID.")

        # Parse & Validate Items
        items, total_accepted_val, item_errors = parse_and_validate_grn_items(request.form)
        errors.extend(item_errors)

        if errors:
            for err in errors:
                flash(err, 'danger')
            return render_template(
                'goods_receipts/create.html',
                pos=pos,
                suppliers=suppliers,
                projects=projects,
                materials=materials,
                selected_po=selected_po,
                po_items=po_items,
                form_data=request.form,
                auto_grn=generate_grn_number()
            )

        # Execute Transactional Write
        conn = get_db()
        cursor = conn.cursor(dictionary=True)
        grn_number = generate_grn_number()
        received_by = session.get('user_id', 1)

        try:
            # 1. Insert goods_receipts header
            cursor.execute(
                """INSERT INTO goods_receipts 
                   (grn_number, po_id, supplier_id, project_id, delivery_date, delivery_note_number, received_by, status, notes)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (grn_number, po_id, supplier_id, project_id, delivery_date, delivery_note, received_by, grn_status, notes)
            )
            grn_id = cursor.lastrowid

            # 2. Insert goods_receipt_items
            for item in items:
                cursor.execute(
                    """INSERT INTO goods_receipt_items
                       (grn_id, po_item_id, material_id, item_description, received_quantity, accepted_quantity, rejected_quantity, unit, unit_price, remarks)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    (grn_id, item['po_item_id'], item['material_id'], item['item_description'],
                     item['received_quantity'], item['accepted_quantity'], item['rejected_quantity'],
                     item['unit'], item['unit_price'], item['remarks'])
                )

                # 3. If GRN is Verified, update inventory and PO fulfillment atomically
                if grn_status == 'Verified' and item['accepted_quantity'] > 0:
                    # Update PO item received quantity
                    if item['po_item_id']:
                        cursor.execute(
                            """UPDATE purchase_order_items 
                               SET received_quantity = COALESCE(received_quantity, 0) + %s 
                               WHERE id = %s""",
                            (item['accepted_quantity'], item['po_item_id'])
                        )

                    # Update Material stock and log transaction
                    if item['material_id']:
                        cursor.execute(
                            """UPDATE materials 
                               SET current_stock = current_stock + %s, updated_at = CURRENT_TIMESTAMP 
                               WHERE id = %s""",
                            (item['accepted_quantity'], item['material_id'])
                        )
                        cursor.execute(
                            """INSERT INTO material_transactions 
                               (material_id, project_id, transaction_type, quantity, transaction_date, notes, performed_by)
                               VALUES (%s, %s, 'Stock In', %s, %s, %s, %s)""",
                            (item['material_id'], project_id, item['accepted_quantity'],
                             delivery_date, f"GRN: {grn_number} ({item['item_description']})", received_by)
                        )

            # 4. If linked to PO, recalculate PO status
            if po_id and grn_status == 'Verified':
                cursor.execute(
                    """SELECT quantity, received_quantity 
                       FROM purchase_order_items 
                       WHERE po_id = %s""",
                    (po_id,)
                )
                po_rows = cursor.fetchall()
                if po_rows:
                    all_received = all(
                        (Decimal(str(r['received_quantity'] or 0)) >= Decimal(str(r['quantity'])))
                        for r in po_rows
                    )
                    any_received = any(
                        (Decimal(str(r['received_quantity'] or 0)) > Decimal('0.00'))
                        for r in po_rows
                    )
                    new_po_status = 'Received' if all_received else ('Partially Received' if any_received else 'Approved')
                    cursor.execute(
                        "UPDATE purchase_orders SET status = %s WHERE id = %s",
                        (new_po_status, po_id)
                    )

            conn.commit()
            flash(f"Goods Receipt {grn_number} registered successfully ({grn_status}).", "success")
            return redirect(url_for('goods_receipts.detail', gid=grn_id))

        except Exception as e:
            conn.rollback()
            flash(f"Database error during Goods Receipt creation: {str(e)}", "danger")
            return render_template(
                'goods_receipts/create.html',
                pos=pos,
                suppliers=suppliers,
                projects=projects,
                materials=materials,
                selected_po=selected_po,
                po_items=po_items,
                form_data=request.form,
                auto_grn=generate_grn_number()
            )
        finally:
            cursor.close()

    return render_template(
        'goods_receipts/create.html',
        pos=pos,
        suppliers=suppliers,
        projects=projects,
        materials=materials,
        selected_po=selected_po,
        po_items=po_items,
        form_data={},
        auto_grn=generate_grn_number()
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 3. GOODS RECEIPT DETAIL
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/<int:gid>')
@login_required
@permission_required('goods_receipts', 'view')
def detail(gid):
    receipt = query_one(
        """SELECT 
               gr.*,
               s.name AS supplier_name,
               s.supplier_code,
               s.phone AS supplier_phone,
               s.email AS supplier_email,
               p.name AS project_name,
               p.code AS project_code,
               po.po_number,
               po.order_date AS po_order_date,
               po.status AS po_status,
               u.full_name AS received_by_name,
               u.role AS received_by_role
           FROM goods_receipts gr
           JOIN suppliers s ON gr.supplier_id = s.id
           JOIN projects p ON gr.project_id = p.id
           LEFT JOIN purchase_orders po ON gr.po_id = po.id
           JOIN users u ON gr.received_by = u.id
           WHERE gr.id = %s""",
        (gid,)
    )

    if not receipt:
        flash("Goods Receipt record not found.", "danger")
        return redirect(url_for('goods_receipts.index'))

    items = query_all(
        """SELECT 
               gri.*,
               m.item_code,
               m.current_stock,
               poi.quantity AS po_ordered_qty,
               poi.received_quantity AS po_total_received_qty,
               (gri.accepted_quantity * gri.unit_price) AS line_accepted_value
           FROM goods_receipt_items gri
           LEFT JOIN materials m ON gri.material_id = m.id
           LEFT JOIN purchase_order_items poi ON gri.po_item_id = poi.id
           WHERE gri.grn_id = %s
           ORDER BY gri.id ASC""",
        (gid,)
    )

    total_received_qty = sum(item['received_quantity'] for item in items)
    total_accepted_qty = sum(item['accepted_quantity'] for item in items)
    total_rejected_qty = sum(item['rejected_quantity'] or 0 for item in items)
    total_accepted_val = sum(Decimal(str(item['line_accepted_value'])) for item in items)

    return render_template(
        'goods_receipts/detail.html',
        grn=receipt,
        items=items,
        total_received_qty=total_received_qty,
        total_accepted_qty=total_accepted_qty,
        total_rejected_qty=total_rejected_qty,
        total_accepted_val=total_accepted_val
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 4. VERIFY DRAFT GOODS RECEIPT
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/<int:gid>/verify', methods=['POST'])
@login_required
@permission_required('goods_receipts', 'edit')
def verify(gid):
    receipt = query_one("SELECT * FROM goods_receipts WHERE id = %s", (gid,))
    if not receipt:
        flash("Goods Receipt not found.", "danger")
        return redirect(url_for('goods_receipts.index'))

    if receipt['status'] != 'Draft':
        flash(f"Receipt is already in '{receipt['status']}' status.", "warning")
        return redirect(url_for('goods_receipts.detail', gid=gid))

    items = query_all("SELECT * FROM goods_receipt_items WHERE grn_id = %s", (gid,))

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        # Mark GRN Verified
        cursor.execute("UPDATE goods_receipts SET status = 'Verified' WHERE id = %s", (gid,))

        # Apply inventory & PO updates
        for item in items:
            if item['accepted_quantity'] > 0:
                if item['po_item_id']:
                    cursor.execute(
                        """UPDATE purchase_order_items 
                           SET received_quantity = COALESCE(received_quantity, 0) + %s 
                           WHERE id = %s""",
                        (item['accepted_quantity'], item['po_item_id'])
                    )
                if item['material_id']:
                    cursor.execute(
                        """UPDATE materials 
                           SET current_stock = current_stock + %s, updated_at = CURRENT_TIMESTAMP 
                           WHERE id = %s""",
                        (item['accepted_quantity'], item['material_id'])
                    )
                    cursor.execute(
                        """INSERT INTO material_transactions 
                           (material_id, project_id, transaction_type, quantity, transaction_date, notes, performed_by)
                           VALUES (%s, %s, 'Stock In', %s, %s, %s, %s)""",
                        (item['material_id'], receipt['project_id'], item['accepted_quantity'],
                         receipt['delivery_date'], f"GRN Verification: {receipt['grn_number']}", session.get('user_id', 1))
                    )

        # Update PO status if linked
        if receipt['po_id']:
            cursor.execute(
                "SELECT quantity, received_quantity FROM purchase_order_items WHERE po_id = %s",
                (receipt['po_id'],)
            )
            po_rows = cursor.fetchall()
            if po_rows:
                all_rec = all((Decimal(str(r['received_quantity'] or 0)) >= Decimal(str(r['quantity']))) for r in po_rows)
                any_rec = any((Decimal(str(r['received_quantity'] or 0)) > 0) for r in po_rows)
                new_status = 'Received' if all_rec else ('Partially Received' if any_rec else 'Approved')
                cursor.execute("UPDATE purchase_orders SET status = %s WHERE id = %s", (new_status, receipt['po_id']))

        conn.commit()
        flash(f"Goods Receipt {receipt['grn_number']} verified and stock updated.", "success")
    except Exception as e:
        conn.rollback()
        flash(f"Verification failed: {str(e)}", "danger")
    finally:
        cursor.close()

    return redirect(url_for('goods_receipts.detail', gid=gid))


# ═══════════════════════════════════════════════════════════════════════════════
# 5. DELETE GOODS RECEIPT (Protected Admin Operation)
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/<int:gid>/delete', methods=['POST'])
@login_required
@permission_required('goods_receipts', 'delete')
def delete(gid):
    receipt = query_one("SELECT * FROM goods_receipts WHERE id = %s", (gid,))
    if not receipt:
        flash("Goods Receipt not found.", "danger")
        return redirect(url_for('goods_receipts.index'))

    # Check for downstream links, e.g. supplier invoices
    has_inv = query_one(
        "SELECT id FROM supplier_invoices WHERE po_id = %s LIMIT 1",
        (receipt['po_id'],)
    ) if receipt['po_id'] else None

    if has_inv:
        flash("Cannot delete this Goods Receipt because supplier invoices are linked to the parent PO.", "warning")
        return redirect(url_for('goods_receipts.detail', gid=gid))

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        # If Verified, reverse stock and PO items
        if receipt['status'] == 'Verified':
            items = query_all("SELECT * FROM goods_receipt_items WHERE grn_id = %s", (gid,))
            for item in items:
                if item['accepted_quantity'] > 0:
                    if item['po_item_id']:
                        cursor.execute(
                            """UPDATE purchase_order_items 
                               SET received_quantity = GREATEST(0, COALESCE(received_quantity, 0) - %s)
                               WHERE id = %s""",
                            (item['accepted_quantity'], item['po_item_id'])
                        )
                    if item['material_id']:
                        cursor.execute(
                            """UPDATE materials 
                               SET current_stock = GREATEST(0, current_stock - %s)
                               WHERE id = %s""",
                            (item['accepted_quantity'], item['material_id'])
                        )
                        cursor.execute(
                            """INSERT INTO material_transactions 
                               (material_id, project_id, transaction_type, quantity, transaction_date, notes, performed_by)
                               VALUES (%s, %s, 'Adjustment', %s, %s, %s, %s)""",
                            (item['material_id'], receipt['project_id'], -item['accepted_quantity'],
                             date.today(), f"Reversal of deleted GRN: {receipt['grn_number']}", session.get('user_id', 1))
                        )

            # Re-evaluate PO status
            if receipt['po_id']:
                cursor.execute(
                    "SELECT quantity, received_quantity FROM purchase_order_items WHERE po_id = %s",
                    (receipt['po_id'],)
                )
                po_rows = cursor.fetchall()
                if po_rows:
                    all_rec = all((Decimal(str(r['received_quantity'] or 0)) >= Decimal(str(r['quantity']))) for r in po_rows)
                    any_rec = any((Decimal(str(r['received_quantity'] or 0)) > 0) for r in po_rows)
                    new_status = 'Received' if all_rec else ('Partially Received' if any_rec else 'Approved')
                    cursor.execute("UPDATE purchase_orders SET status = %s WHERE id = %s", (new_status, receipt['po_id']))

        # Delete items and header
        cursor.execute("DELETE FROM goods_receipt_items WHERE grn_id = %s", (gid,))
        cursor.execute("DELETE FROM goods_receipts WHERE id = %s", (gid,))
        conn.commit()
        flash(f"Goods Receipt {receipt['grn_number']} deleted successfully.", "success")
        return redirect(url_for('goods_receipts.index'))
    except Exception as e:
        conn.rollback()
        flash(f"Deletion failed: {str(e)}", "danger")
        return redirect(url_for('goods_receipts.detail', gid=gid))
    finally:
        cursor.close()


# ═══════════════════════════════════════════════════════════════════════════════
# 6. API: FETCH PO ITEMS FOR DYNAMIC FORM
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/api/po/<int:poid>/items')
@login_required
@permission_required('goods_receipts', 'view')
def api_po_items(poid):
    po = query_one(
        """SELECT po.id, po.po_number, po.supplier_id, po.project_id, s.name AS supplier_name, p.name AS project_name
           FROM purchase_orders po
           JOIN suppliers s ON po.supplier_id = s.id
           JOIN projects p ON po.project_id = p.id
           WHERE po.id = %s""",
        (poid,)
    )
    if not po:
        return jsonify({'error': 'Purchase order not found'}), 404

    items = query_all(
        """SELECT poi.id AS po_item_id, poi.material_id, poi.item_description, poi.quantity, 
                  COALESCE(poi.received_quantity, 0) AS received_quantity, poi.unit, poi.unit_price,
                  m.name AS material_name, m.item_code
           FROM purchase_order_items poi
           LEFT JOIN materials m ON poi.material_id = m.id
           WHERE poi.po_id = %s
           ORDER BY poi.id ASC""",
        (poid,)
    )

    items_data = []
    for it in items:
        qty = float(it['quantity'])
        rec = float(it['received_quantity'])
        remaining = max(0.0, qty - rec)
        items_data.append({
            'po_item_id': it['po_item_id'],
            'material_id': it['material_id'] or 0,
            'item_description': it['item_description'],
            'ordered_qty': qty,
            'received_qty': rec,
            'remaining_qty': remaining,
            'unit': it['unit'],
            'unit_price': float(it['unit_price'])
        })

    return jsonify({
        'po': {
            'id': po['id'],
            'po_number': po['po_number'],
            'supplier_id': po['supplier_id'],
            'project_id': po['project_id'],
            'supplier_name': po['supplier_name'],
            'project_name': po['project_name']
        },
        'items': items_data
    })
