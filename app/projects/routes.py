"""
Construction Project Management Routes (Road & Dam Projects)
"""

from datetime import datetime, date
from decimal import Decimal
from flask import render_template, request, redirect, url_for, flash, session, abort
from app.projects import bp
from app.auth.utils import login_required, roles_required
from app.auth.permissions import permission_required
from app.db import query_one, query_all, execute_query


def get_project_stats(project_id: int):
    """Calculate financial and progress summary for a specific project."""
    project = query_one("SELECT * FROM projects WHERE id = %s", (project_id,))
    if not project:
        return None

    # Calculate total spent
    exp_summary = query_one(
        "SELECT COALESCE(SUM(amount), 0) AS total_spent FROM expenses WHERE project_id = %s",
        (project_id,)
    )
    total_spent = Decimal(str(exp_summary['total_spent'])) if exp_summary else Decimal('0.00')
    approved_budget = Decimal(str(project['approved_budget']))
    remaining_budget = approved_budget - total_spent
    budget_utilization = (total_spent / approved_budget * 100) if approved_budget > 0 else Decimal('0.00')

    # Tasks stats
    tasks_summary = query_one(
        """
        SELECT 
            COUNT(*) AS total_tasks,
            SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) AS completed_tasks,
            SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress_tasks,
            SUM(CASE WHEN status != 'Completed' AND planned_end_date < CURDATE() THEN 1 ELSE 0 END) AS overdue_tasks,
            COALESCE(AVG(actual_progress), 0) AS avg_actual_progress,
            COALESCE(AVG(planned_progress), 0) AS avg_planned_progress
        FROM tasks 
        WHERE project_id = %s
        """,
        (project_id,)
    )

    # Latest risk assessment
    latest_risk = query_one(
        """
        SELECT * FROM risk_assessments 
        WHERE project_id = %s 
        ORDER BY assessment_date DESC, id DESC 
        LIMIT 1
        """,
        (project_id,)
    )

    return {
        'project': project,
        'approved_budget': float(approved_budget),
        'total_spent': float(total_spent),
        'remaining_budget': float(remaining_budget),
        'budget_utilization': round(float(budget_utilization), 2),
        'total_tasks': int(tasks_summary['total_tasks'] or 0),
        'completed_tasks': int(tasks_summary['completed_tasks'] or 0),
        'in_progress_tasks': int(tasks_summary['in_progress_tasks'] or 0),
        'overdue_tasks': int(tasks_summary['overdue_tasks'] or 0),
        'avg_actual_progress': round(float(tasks_summary['avg_actual_progress'] or 0), 2),
        'avg_planned_progress': round(float(tasks_summary['avg_planned_progress'] or 0), 2),
        'latest_risk': latest_risk
    }


@bp.route('/')
@login_required
@permission_required('projects', 'view')
def index():
    project_type = request.args.get('type', 'All')
    status = request.args.get('status', 'All')
    search = request.args.get('search', '').strip()

    sql = """
        SELECT 
            p.*,
            COALESCE(SUM(e.amount), 0) AS total_spent,
            COUNT(t.id) AS task_count,
            SUM(CASE WHEN t.status != 'Completed' AND t.planned_end_date < CURDATE() THEN 1 ELSE 0 END) AS overdue_count
        FROM projects p
        LEFT JOIN expenses e ON p.id = e.project_id
        LEFT JOIN tasks t ON p.id = t.project_id
        WHERE 1=1
    """
    params = []

    if project_type in ['Road', 'Dam']:
        sql += " AND p.type = %s"
        params.append(project_type)

    if status in ['Planning', 'Active', 'On Hold', 'Completed', 'Delayed']:
        sql += " AND p.status = %s"
        params.append(status)

    if search:
        sql += " AND (p.name LIKE %s OR p.code LIKE %s OR p.location LIKE %s)"
        like_search = f"%{search}%"
        params.extend([like_search, like_search, like_search])

    sql += " GROUP BY p.id ORDER BY p.id DESC"
    projects_raw = query_all(sql, tuple(params))

    projects = []
    for p in projects_raw:
        budget = Decimal(str(p['approved_budget']))
        spent = Decimal(str(p['total_spent']))
        rem = budget - spent
        util = (spent / budget * 100) if budget > 0 else Decimal('0.00')

        p_dict = dict(p)
        p_dict['approved_budget'] = float(budget)
        p_dict['total_spent'] = float(spent)
        p_dict['remaining_budget'] = float(rem)
        p_dict['budget_utilization'] = round(float(util), 2)
        p_dict['overdue_count'] = int(p.get('overdue_count') or 0)
        p_dict['task_count'] = int(p.get('task_count') or 0)
        projects.append(p_dict)

    return render_template(
        'projects/index.html',
        projects=projects,
        selected_type=project_type,
        selected_status=status,
        search=search
    )


@bp.route('/create', methods=['GET', 'POST'])
@login_required
@permission_required('projects', 'create')
def create():
    if request.method == 'POST':
        code = request.form.get('code', '').strip().upper()
        name = request.form.get('name', '').strip()
        p_type = request.form.get('type', '').strip()
        description = request.form.get('description', '').strip()
        location = request.form.get('location', '').strip()
        budget_str = request.form.get('approved_budget', '').strip()
        start_date_str = request.form.get('start_date', '').strip()
        planned_end_str = request.form.get('planned_end_date', '').strip()
        status = request.form.get('status', 'Planning').strip()

        # Road attributes
        road_length_str = request.form.get('road_length_km', '').strip()
        # Dam attributes
        dam_capacity_str = request.form.get('dam_capacity_mcm', '').strip()
        dam_type = request.form.get('dam_type', '').strip()

        # Validations
        if not code or not name or not p_type or not location or not budget_str or not start_date_str or not planned_end_str:
            flash('Please fill in all mandatory fields marked with an asterisk (*).', 'danger')
            return render_template('projects/create.html', form_data=request.form)

        if p_type not in ['Road', 'Dam']:
            flash('Invalid project type selected. Choose either Road or Dam.', 'danger')
            return render_template('projects/create.html', form_data=request.form)

        try:
            budget = Decimal(budget_str)
            if budget <= 0:
                raise ValueError
        except Exception:
            flash('Approved budget must be a positive number.', 'danger')
            return render_template('projects/create.html', form_data=request.form)

        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
            planned_end = datetime.strptime(planned_end_str, '%Y-%m-%d').date()
            if planned_end < start_date:
                flash('Planned end date cannot be earlier than project start date.', 'danger')
                return render_template('projects/create.html', form_data=request.form)
        except ValueError:
            flash('Invalid date format. Please use YYYY-MM-DD.', 'danger')
            return render_template('projects/create.html', form_data=request.form)

        # Check unique code
        existing = query_one("SELECT id FROM projects WHERE code = %s", (code,))
        if existing:
            flash(f"A project with code '{code}' already exists.", 'danger')
            return render_template('projects/create.html', form_data=request.form)

        road_length = float(road_length_str) if (p_type == 'Road' and road_length_str) else None
        dam_capacity = float(dam_capacity_str) if (p_type == 'Dam' and dam_capacity_str) else None
        dam_type_val = dam_type if p_type == 'Dam' else None

        execute_query(
            """
            INSERT INTO projects 
            (code, name, type, description, location, approved_budget, start_date, planned_end_date, 
             status, overall_progress, road_length_km, dam_capacity_mcm, dam_type, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 0.00, %s, %s, %s, %s)
            """,
            (code, name, p_type, description, location, budget, start_date, planned_end,
             status, road_length, dam_capacity, dam_type_val, session['user_id'])
        )

        flash(f"Construction Project '{name}' ({code}) registered successfully!", 'success')
        return redirect(url_for('projects.index'))

    return render_template('projects/create.html', form_data={})


@bp.route('/<int:project_id>')
@login_required
@permission_required('projects', 'view')
def detail(project_id):
    stats = get_project_stats(project_id)
    if not stats:
        flash('Project not found.', 'danger')
        return redirect(url_for('projects.index'))

    # Fetch tasks
    tasks = query_all(
        """
        SELECT t.*, u.full_name AS assigned_user_name,
               CASE WHEN t.status != 'Completed' AND t.planned_end_date < CURDATE() THEN 1 ELSE 0 END AS is_overdue
        FROM tasks t
        LEFT JOIN users u ON t.assigned_to = u.id
        WHERE t.project_id = %s
        ORDER BY t.planned_start_date ASC
        """,
        (project_id,)
    )

    # Fetch expenses
    expenses = query_all(
        """
        SELECT e.*, u.full_name AS recorded_user_name
        FROM expenses e
        LEFT JOIN users u ON e.recorded_by = u.id
        WHERE e.project_id = %s
        ORDER BY e.expense_date DESC
        """,
        (project_id,)
    )

    # Category breakdown for expenses
    cat_breakdown = query_all(
        """
        SELECT category, SUM(amount) AS total_amount, COUNT(*) AS count
        FROM expenses 
        WHERE project_id = %s 
        GROUP BY category 
        ORDER BY total_amount DESC
        """,
        (project_id,)
    )

    # Material movements linked to this project
    transactions = query_all(
        """
        SELECT mt.*, m.name AS material_name, m.unit, m.item_code, u.full_name AS user_name
        FROM material_transactions mt
        JOIN materials m ON mt.material_id = m.id
        LEFT JOIN users u ON mt.performed_by = u.id
        WHERE mt.project_id = %s
        ORDER BY mt.transaction_date DESC
        """,
        (project_id,)
    )

    # All risk assessments for this project
    risk_history = query_all(
        """
        SELECT ra.*, u.full_name AS assessor_name
        FROM risk_assessments ra
        LEFT JOIN users u ON ra.assessed_by = u.id
        WHERE ra.project_id = %s
        ORDER BY ra.assessment_date DESC
        """,
        (project_id,)
    )

    return render_template(
        'projects/detail.html',
        stats=stats,
        tasks=tasks,
        expenses=expenses,
        cat_breakdown=cat_breakdown,
        transactions=transactions,
        risk_history=risk_history
    )


@bp.route('/<int:project_id>/edit', methods=['GET', 'POST'])
@login_required
@permission_required('projects', 'edit')
def edit(project_id):
    project = query_one("SELECT * FROM projects WHERE id = %s", (project_id,))
    if not project:
        flash('Project not found.', 'danger')
        return redirect(url_for('projects.index'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        description = request.form.get('description', '').strip()
        location = request.form.get('location', '').strip()
        budget_str = request.form.get('approved_budget', '').strip()
        start_date_str = request.form.get('start_date', '').strip()
        planned_end_str = request.form.get('planned_end_date', '').strip()
        actual_end_str = request.form.get('actual_end_date', '').strip()
        status = request.form.get('status', project['status']).strip()
        overall_progress_str = request.form.get('overall_progress', str(project['overall_progress'])).strip()

        road_length_str = request.form.get('road_length_km', '').strip()
        dam_capacity_str = request.form.get('dam_capacity_mcm', '').strip()
        dam_type = request.form.get('dam_type', '').strip()

        if not name or not location or not budget_str or not start_date_str or not planned_end_str:
            flash('Please fill in all mandatory fields.', 'danger')
            return render_template('projects/edit.html', project=project)

        try:
            budget = Decimal(budget_str)
            progress = Decimal(overall_progress_str)
            if budget <= 0 or progress < 0 or progress > 100:
                raise ValueError
        except Exception:
            flash('Invalid budget or progress percentage value.', 'danger')
            return render_template('projects/edit.html', project=project)

        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
            planned_end = datetime.strptime(planned_end_str, '%Y-%m-%d').date()
            actual_end = datetime.strptime(actual_end_str, '%Y-%m-%d').date() if actual_end_str else None
        except ValueError:
            flash('Invalid date format.', 'danger')
            return render_template('projects/edit.html', project=project)

        road_length = float(road_length_str) if (project['type'] == 'Road' and road_length_str) else None
        dam_capacity = float(dam_capacity_str) if (project['type'] == 'Dam' and dam_capacity_str) else None
        dam_type_val = dam_type if project['type'] == 'Dam' else None

        execute_query(
            """
            UPDATE projects SET 
                name = %s, description = %s, location = %s, approved_budget = %s,
                start_date = %s, planned_end_date = %s, actual_end_date = %s, status = %s,
                overall_progress = %s, road_length_km = %s, dam_capacity_mcm = %s, dam_type = %s
            WHERE id = %s
            """,
            (name, description, location, budget, start_date, planned_end, actual_end,
             status, progress, road_length, dam_capacity, dam_type_val, project_id)
        )

        flash(f"Project '{name}' updated successfully.", 'success')
        return redirect(url_for('projects.detail', project_id=project_id))

    return render_template('projects/edit.html', project=project)


@bp.route('/<int:project_id>/delete', methods=['POST'])
@login_required
@permission_required('projects', 'delete')
def delete(project_id):
    project = query_one("SELECT id, name, code FROM projects WHERE id = %s", (project_id,))
    if not project:
        flash('Project not found.', 'danger')
        return redirect(url_for('projects.index'))

    execute_query("DELETE FROM projects WHERE id = %s", (project_id,))
    flash(f"Project '{project['name']}' ({project['code']}) and all associated records deleted.", 'info')
    return redirect(url_for('projects.index'))
