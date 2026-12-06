"""
Workforce Management Routes
All routes for Personnel Directory, Designations, and Attendance modules.
"""

import re
from datetime import datetime
from flask import render_template, request, redirect, url_for, flash, session
from app.workforce import bp
from app.db import query_all, query_one, execute_query
from app.workforce.identity_utils import (
    validate_cnic, validate_passport, mask_cnic, mask_passport
)
from app.auth.utils import login_required, roles_required
from app.auth.permissions import permission_required


# ─── Helpers ─────────────────────────────────────────────────────────────────

def generate_personnel_id():
    """Generate a unique personnel ID like WF-20261028-0001."""
    date_part = datetime.utcnow().strftime('%Y%m%d')
    prefix = f"WF-{date_part}-"
    row = query_one(
        "SELECT COUNT(*) AS cnt FROM personnel WHERE personnel_id LIKE %s",
        (prefix + '%',)
    )
    seq = (row['cnt'] + 1) if row else 1
    candidate = f"{prefix}{seq:04d}"
    # Ensure uniqueness
    while query_one("SELECT id FROM personnel WHERE personnel_id = %s", (candidate,)):
        seq += 1
        candidate = f"{prefix}{seq:04d}"
    return candidate


# ═══════════════════════════════════════════════════════════════════════════════
# INDEX — redirect to personnel list
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/')
@login_required
@permission_required('workforce', 'view')
def index():
    return redirect(url_for('workforce.personnel'))


# ═══════════════════════════════════════════════════════════════════════════════
# PERSONNEL DIRECTORY
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/personnel')
@login_required
@permission_required('workforce', 'view')
def personnel():
    search = request.args.get('search', '').strip()
    filter_status = request.args.get('status', 'All')
    filter_designation = request.args.get('designation_id', '')
    filter_project = request.args.get('project_id', '')
    page = max(1, int(request.args.get('page', 1)))
    per_page = 15

    conditions = []
    params = []

    if search:
        conditions.append("(p.full_name LIKE %s OR p.personnel_id LIKE %s OR p.phone LIKE %s OR p.cnic LIKE %s OR p.passport_number LIKE %s)")
        like = f'%{search}%'
        params += [like, like, like, like, like]
    if filter_status and filter_status != 'All':
        conditions.append("p.status = %s")
        params.append(filter_status)
    if filter_designation:
        conditions.append("p.designation_id = %s")
        params.append(filter_designation)
    if filter_project:
        conditions.append("p.project_id = %s")
        params.append(filter_project)

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    count_row = query_one(
        f"SELECT COUNT(*) AS total FROM personnel p {where}", params
    )
    total = count_row['total'] if count_row else 0
    total_pages = max(1, (total + per_page - 1) // per_page)
    offset = (page - 1) * per_page

    personnel_list = query_all(
        f"""
        SELECT p.id, p.personnel_id, p.full_name, p.photo, p.phone,
               p.employment_type, p.status, p.joining_date,
               p.cnic, p.passport_number, p.nationality,
               d.name AS designation_name,
               pr.name AS project_name
        FROM personnel p
        LEFT JOIN designations d ON p.designation_id = d.id
        LEFT JOIN projects pr ON p.project_id = pr.id
        {where}
        ORDER BY p.full_name
        LIMIT %s OFFSET %s
        """,
        params + [per_page, offset]
    )

    role = session.get('role')
    for item in personnel_list:
        item['masked_cnic'] = mask_cnic(item.get('cnic'), role)
        item['masked_passport'] = mask_passport(item.get('passport_number'), role)

    designations = query_all("SELECT id, name FROM designations WHERE status='Active' ORDER BY name")
    projects = query_all("SELECT id, name FROM projects ORDER BY name")

    return render_template(
        'workforce/personnel_index.html',
        personnel=personnel_list,
        designations=designations,
        projects=projects,
        search=search,
        filter_status=filter_status,
        filter_designation=filter_designation,
        filter_project=filter_project,
        page=page,
        total_pages=total_pages,
        total=total,
    )


@bp.route('/personnel/create', methods=['GET', 'POST'])
@login_required
@permission_required('workforce', 'create')
def personnel_create():
    designations = query_all("SELECT id, name FROM designations WHERE status='Active' ORDER BY name")
    projects = query_all("SELECT id, name FROM projects ORDER BY name")

    if request.method == 'POST':
        errors = []
        full_name = request.form.get('full_name', '').strip()
        father_guardian = request.form.get('father_guardian', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        address = request.form.get('address', '').strip()
        emergency_contact = request.form.get('emergency_contact', '').strip()
        cnic = request.form.get('cnic', '').strip()
        passport_number = request.form.get('passport_number', '').strip()
        passport_expiry = request.form.get('passport_expiry', '').strip() or None
        nationality = request.form.get('nationality', 'Pakistani').strip() or 'Pakistani'
        designation_id = request.form.get('designation_id', '').strip()
        department = request.form.get('department', '').strip()
        project_id = request.form.get('project_id', '').strip() or None
        employment_type = request.form.get('employment_type', '').strip()
        joining_date = request.form.get('joining_date', '').strip()
        salary = request.form.get('salary', '').strip() or None
        status = request.form.get('status', 'Active').strip()
        notes = request.form.get('notes', '').strip()

        if not full_name:
            errors.append('Full Name is required.')
        if not phone:
            errors.append('Phone Number is required.')
        elif not re.match(r'^\+?[\d\s\-]{7,15}$', phone):
            errors.append('Phone Number format is invalid.')
        if email and not re.match(r'^[^@]+@[^@]+\.[^@]+$', email):
            errors.append('Email format is invalid.')
        if not designation_id:
            errors.append('Designation is required.')
        if not employment_type:
            errors.append('Employment Type is required.')
        if not joining_date:
            errors.append('Joining Date is required.')
        if salary:
            try:
                salary = float(salary)
                if salary < 0:
                    errors.append('Salary must be a positive number.')
            except ValueError:
                errors.append('Salary must be a valid number.')

        cnic_val, cnic_err = validate_cnic(cnic)
        if cnic_err:
            errors.append(cnic_err)
        elif cnic_val:
            existing_c = query_one("SELECT id FROM personnel WHERE cnic = %s", (cnic_val,))
            if existing_c:
                errors.append(f'A personnel record with CNIC "{cnic_val}" already exists.')

        pass_val, pass_exp, pass_err = validate_passport(passport_number, passport_expiry)
        if pass_err:
            errors.append(pass_err)
        elif pass_val:
            existing_p = query_one("SELECT id FROM personnel WHERE passport_number = %s", (pass_val,))
            if existing_p:
                errors.append(f'A personnel record with Passport "{pass_val}" already exists.')

        if errors:
            for e in errors:
                flash(e, 'danger')
            return render_template('workforce/personnel_create.html',
                                   designations=designations, projects=projects,
                                   form=request.form)

        personnel_id = generate_personnel_id()
        execute_query(
            """INSERT INTO personnel
               (personnel_id, full_name, father_guardian, phone, email, address,
                emergency_contact, cnic, passport_number, passport_expiry, nationality,
                designation_id, department, project_id,
                employment_type, joining_date, salary, status, notes)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (personnel_id, full_name, father_guardian, phone, email, address,
             emergency_contact, cnic_val, pass_val, pass_exp, nationality,
             designation_id, department, project_id,
             employment_type, joining_date, salary, status, notes)
        )
        flash(f'Personnel "{full_name}" added successfully (ID: {personnel_id}).', 'success')
        return redirect(url_for('workforce.personnel'))

    new_id_preview = generate_personnel_id()
    return render_template('workforce/personnel_create.html',
                           designations=designations, projects=projects,
                           new_id_preview=new_id_preview, form={})


@bp.route('/personnel/<int:pid>')
@login_required
@permission_required('workforce', 'view')
def personnel_detail(pid):
    p = query_one(
        """SELECT p.*, d.name AS designation_name, pr.name AS project_name
           FROM personnel p
           LEFT JOIN designations d ON p.designation_id = d.id
           LEFT JOIN projects pr ON p.project_id = pr.id
           WHERE p.id = %s""", (pid,)
    )
    if not p:
        flash('Personnel record not found.', 'danger')
        return redirect(url_for('workforce.personnel'))

    role = session.get('role')
    p['masked_cnic'] = mask_cnic(p.get('cnic'), role)
    p['masked_passport'] = mask_passport(p.get('passport_number'), role)

    attendance = query_all(
        """SELECT a.*, pr.name AS project_name
           FROM attendance a
           LEFT JOIN projects pr ON a.project_id = pr.id
           WHERE a.personnel_id = %s ORDER BY a.work_date DESC LIMIT 30""",
        (pid,)
    )
    return render_template('workforce/personnel_detail.html', p=p, attendance=attendance)


@bp.route('/personnel/<int:pid>/edit', methods=['GET', 'POST'])
@login_required
@permission_required('workforce', 'edit')
def personnel_edit(pid):
    p = query_one("SELECT * FROM personnel WHERE id = %s", (pid,))
    if not p:
        flash('Personnel record not found.', 'danger')
        return redirect(url_for('workforce.personnel'))

    designations = query_all("SELECT id, name FROM designations WHERE status='Active' ORDER BY name")
    projects = query_all("SELECT id, name FROM projects ORDER BY name")

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        phone = request.form.get('phone', '').strip()
        email = request.form.get('email', '').strip()
        address = request.form.get('address', '').strip()
        cnic = request.form.get('cnic', '').strip()
        passport_number = request.form.get('passport_number', '').strip()
        passport_expiry = request.form.get('passport_expiry', '').strip() or None
        nationality = request.form.get('nationality', 'Pakistani').strip() or 'Pakistani'
        designation_id = request.form.get('designation_id')
        department = request.form.get('department', '').strip()
        project_id = request.form.get('project_id') or None
        employment_type = request.form.get('employment_type')
        joining_date = request.form.get('joining_date')
        salary = request.form.get('salary') or None
        status = request.form.get('status', 'Active')
        notes = request.form.get('notes', '').strip()

        if not full_name or not phone:
            flash('Full Name and Phone are required.', 'danger')
            return render_template('workforce/personnel_edit.html', p=p,
                                   designations=designations, projects=projects)

        cnic_val, cnic_err = validate_cnic(cnic)
        if cnic_err:
            flash(cnic_err, 'danger')
            return render_template('workforce/personnel_edit.html', p=p,
                                   designations=designations, projects=projects)
        if cnic_val:
            existing_c = query_one("SELECT id FROM personnel WHERE cnic = %s AND id != %s", (cnic_val, pid))
            if existing_c:
                flash(f'A personnel record with CNIC "{cnic_val}" already exists.', 'danger')
                return render_template('workforce/personnel_edit.html', p=p,
                                       designations=designations, projects=projects)

        pass_val, pass_exp, pass_err = validate_passport(passport_number, passport_expiry)
        if pass_err:
            flash(pass_err, 'danger')
            return render_template('workforce/personnel_edit.html', p=p,
                                   designations=designations, projects=projects)
        if pass_val:
            existing_p = query_one("SELECT id FROM personnel WHERE passport_number = %s AND id != %s", (pass_val, pid))
            if existing_p:
                flash(f'A personnel record with Passport "{pass_val}" already exists.', 'danger')
                return render_template('workforce/personnel_edit.html', p=p,
                                       designations=designations, projects=projects)

        execute_query(
            """UPDATE personnel SET full_name=%s, phone=%s, email=%s, address=%s,
               cnic=%s, passport_number=%s, passport_expiry=%s, nationality=%s,
               designation_id=%s, department=%s, project_id=%s, employment_type=%s,
               joining_date=%s, salary=%s, status=%s, notes=%s
               WHERE id=%s""",
            (full_name, phone, email, address,
             cnic_val, pass_val, pass_exp, nationality,
             designation_id, department, project_id, employment_type,
             joining_date, salary, status, notes, pid)
        )
        flash('Personnel record updated successfully.', 'success')
        return redirect(url_for('workforce.personnel_detail', pid=pid))

    return render_template('workforce/personnel_edit.html', p=p,
                           designations=designations, projects=projects)


@bp.route('/personnel/<int:pid>/delete', methods=['POST'])
@login_required
@permission_required('workforce', 'delete')
def personnel_delete(pid):
    p = query_one("SELECT full_name FROM personnel WHERE id = %s", (pid,))
    if p:
        execute_query("DELETE FROM personnel WHERE id = %s", (pid,))
        flash(f'Personnel "{p["full_name"]}" deleted.', 'success')
    else:
        flash('Record not found.', 'danger')
    return redirect(url_for('workforce.personnel'))


# ═══════════════════════════════════════════════════════════════════════════════
# DESIGNATIONS & ROLES
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/designations')
@login_required
def designations():
    all_designations = query_all(
        "SELECT * FROM designations ORDER BY category, name"
    )
    return render_template('workforce/designations_index.html', designations=all_designations)


@bp.route('/designations/create', methods=['GET', 'POST'])
@login_required
@roles_required('Admin')
def designations_create():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        category = request.form.get('category', '').strip()
        description = request.form.get('description', '').strip()
        default_employment_type = request.form.get('default_employment_type') or None

        if not name:
            flash('Designation name is required.', 'danger')
            return render_template('workforce/designations_form.html', d=None, form=request.form)

        existing = query_one("SELECT id FROM designations WHERE name = %s", (name,))
        if existing:
            flash(f'Designation "{name}" already exists.', 'warning')
            return render_template('workforce/designations_form.html', d=None, form=request.form)

        execute_query(
            "INSERT INTO designations (name, category, description, default_employment_type) VALUES (%s,%s,%s,%s)",
            (name, category, description, default_employment_type)
        )
        flash(f'Designation "{name}" created successfully.', 'success')
        return redirect(url_for('workforce.designations'))

    return render_template('workforce/designations_form.html', d=None, form={})


@bp.route('/designations/<int:did>/edit', methods=['GET', 'POST'])
@login_required
@roles_required('Admin')
def designations_edit(did):
    d = query_one("SELECT * FROM designations WHERE id = %s", (did,))
    if not d:
        flash('Designation not found.', 'danger')
        return redirect(url_for('workforce.designations'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        category = request.form.get('category', '').strip()
        description = request.form.get('description', '').strip()
        default_employment_type = request.form.get('default_employment_type') or None

        if not name:
            flash('Designation name is required.', 'danger')
            return render_template('workforce/designations_form.html', d=d, form=request.form)

        execute_query(
            "UPDATE designations SET name=%s, category=%s, description=%s, default_employment_type=%s WHERE id=%s",
            (name, category, description, default_employment_type, did)
        )
        flash(f'Designation "{name}" updated.', 'success')
        return redirect(url_for('workforce.designations'))

    return render_template('workforce/designations_form.html', d=d, form=d)


@bp.route('/designations/<int:did>/toggle', methods=['POST'])
@login_required
@roles_required('Admin')
def designations_toggle(did):
    d = query_one("SELECT id, name, status FROM designations WHERE id = %s", (did,))
    if not d:
        flash('Designation not found.', 'danger')
        return redirect(url_for('workforce.designations'))
    new_status = 'Inactive' if d['status'] == 'Active' else 'Active'
    execute_query("UPDATE designations SET status=%s WHERE id=%s", (new_status, did))
    flash(f'Designation "{d["name"]}" set to {new_status}.', 'success')
    return redirect(url_for('workforce.designations'))


@bp.route('/designations/<int:did>/delete', methods=['POST'])
@login_required
@roles_required('Admin')
def designations_delete(did):
    d = query_one("SELECT name FROM designations WHERE id = %s", (did,))
    if not d:
        flash('Designation not found.', 'danger')
        return redirect(url_for('workforce.designations'))
    in_use = query_one("SELECT id FROM personnel WHERE designation_id = %s LIMIT 1", (did,))
    if in_use:
        flash(f'Cannot delete "{d["name"]}" — it is assigned to existing personnel.', 'warning')
        return redirect(url_for('workforce.designations'))
    execute_query("DELETE FROM designations WHERE id = %s", (did,))
    flash(f'Designation "{d["name"]}" deleted.', 'success')
    return redirect(url_for('workforce.designations'))


# ═══════════════════════════════════════════════════════════════════════════════
# ATTENDANCE & WORK RECORDS
# ═══════════════════════════════════════════════════════════════════════════════

@bp.route('/attendance')
@login_required
@permission_required('workforce', 'view')
def attendance():
    filter_project = request.args.get('project_id', '')
    filter_date = request.args.get('work_date', '')
    filter_status = request.args.get('status', 'All')
    page = max(1, int(request.args.get('page', 1)))
    per_page = 20

    conditions = []
    params = []

    if filter_project:
        conditions.append("a.project_id = %s")
        params.append(filter_project)
    if filter_date:
        conditions.append("a.work_date = %s")
        params.append(filter_date)
    if filter_status and filter_status != 'All':
        conditions.append("a.status = %s")
        params.append(filter_status)

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

    count_row = query_one(f"SELECT COUNT(*) AS total FROM attendance a {where}", params)
    total = count_row['total'] if count_row else 0
    total_pages = max(1, (total + per_page - 1) // per_page)
    offset = (page - 1) * per_page

    records = query_all(
        f"""SELECT a.*, p.full_name, p.personnel_id, pr.name AS project_name
            FROM attendance a
            JOIN personnel p ON a.personnel_id = p.id
            JOIN projects pr ON a.project_id = pr.id
            {where}
            ORDER BY a.work_date DESC, p.full_name
            LIMIT %s OFFSET %s""",
        params + [per_page, offset]
    )

    projects = query_all("SELECT id, name FROM projects ORDER BY name")
    return render_template(
        'workforce/attendance_index.html',
        records=records, projects=projects,
        filter_project=filter_project, filter_date=filter_date,
        filter_status=filter_status, page=page,
        total_pages=total_pages, total=total
    )


@bp.route('/attendance/create', methods=['GET', 'POST'])
@login_required
@permission_required('workforce', 'create')
def attendance_create():
    personnel_list = query_all(
        "SELECT id, personnel_id, full_name FROM personnel WHERE status='Active' ORDER BY full_name"
    )
    projects = query_all("SELECT id, name FROM projects ORDER BY name")

    if request.method == 'POST':
        personnel_id = request.form.get('personnel_id')
        project_id = request.form.get('project_id')
        work_date = request.form.get('work_date')
        att_status = request.form.get('status')
        hours_worked = request.form.get('hours_worked') or None
        overtime_hours = request.form.get('overtime_hours') or None
        description = request.form.get('description', '').strip()

        if not all([personnel_id, project_id, work_date, att_status]):
            flash('Personnel, Project, Date, and Status are all required.', 'danger')
            return render_template('workforce/attendance_form.html',
                                   personnel_list=personnel_list, projects=projects, form=request.form)

        existing = query_one(
            "SELECT id FROM attendance WHERE personnel_id=%s AND project_id=%s AND work_date=%s",
            (personnel_id, project_id, work_date)
        )
        if existing:
            flash('An attendance record already exists for this person, project, and date.', 'warning')
            return render_template('workforce/attendance_form.html',
                                   personnel_list=personnel_list, projects=projects, form=request.form)

        execute_query(
            """INSERT INTO attendance
               (personnel_id, project_id, work_date, status, hours_worked, overtime_hours, description, recorded_by)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
            (personnel_id, project_id, work_date, att_status,
             hours_worked, overtime_hours, description, session['user_id'])
        )
        flash('Attendance record saved successfully.', 'success')
        return redirect(url_for('workforce.attendance'))

    return render_template('workforce/attendance_form.html',
                           personnel_list=personnel_list, projects=projects,
                           form={}, today=datetime.utcnow().date().isoformat())
