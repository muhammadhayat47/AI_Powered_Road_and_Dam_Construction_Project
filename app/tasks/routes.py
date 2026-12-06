"""
Construction Task and Schedule Progress Management Routes
"""

from datetime import datetime, date
from decimal import Decimal
from flask import render_template, request, redirect, url_for, flash, session
from app.tasks import bp
from app.auth.utils import login_required, roles_required
from app.auth.permissions import permission_required
from app.db import query_one, query_all, execute_query


def sync_project_progress(project_id: int):
    """Automatically recalculate and synchronize overall project progress from tasks."""
    res = query_one(
        "SELECT COALESCE(AVG(actual_progress), 0) AS avg_prog FROM tasks WHERE project_id = %s",
        (project_id,)
    )
    avg_prog = round(float(res['avg_prog'] or 0), 2)
    execute_query("UPDATE projects SET overall_progress = %s WHERE id = %s", (avg_prog, project_id))


@bp.route('/')
@login_required
@permission_required('tasks', 'view')
def index():
    project_id = request.args.get('project_id', type=int)
    status = request.args.get('status', 'All')
    priority = request.args.get('priority', 'All')
    overdue = request.args.get('overdue', 'All')
    search = request.args.get('search', '').strip()

    sql = """
        SELECT t.*, p.name AS project_name, p.code AS project_code, p.type AS project_type,
               u.full_name AS assigned_user_name,
               CASE WHEN t.status != 'Completed' AND t.planned_end_date < CURDATE() THEN 1 ELSE 0 END AS is_overdue,
               DATEDIFF(CURDATE(), t.planned_end_date) AS days_overdue
        FROM tasks t
        JOIN projects p ON t.project_id = p.id
        LEFT JOIN users u ON t.assigned_to = u.id
        WHERE 1=1
    """
    params = []

    if project_id:
        sql += " AND t.project_id = %s"
        params.append(project_id)

    if status in ['Pending', 'In Progress', 'Completed', 'Delayed']:
        sql += " AND t.status = %s"
        params.append(status)

    if priority in ['Low', 'Medium', 'High', 'Critical']:
        sql += " AND t.priority = %s"
        params.append(priority)

    if overdue == '1':
        sql += " AND t.status != 'Completed' AND t.planned_end_date < CURDATE()"

    if search:
        sql += " AND (t.task_name LIKE %s OR t.wbs_phase LIKE %s OR p.name LIKE %s)"
        like_search = f"%{search}%"
        params.extend([like_search, like_search, like_search])

    sql += " ORDER BY is_overdue DESC, t.planned_end_date ASC"
    tasks = query_all(sql, tuple(params))
    projects = query_all("SELECT id, name, code, type FROM projects ORDER BY name ASC")

    return render_template(
        'tasks/index.html',
        tasks=tasks,
        projects=projects,
        selected_project=project_id,
        selected_status=status,
        selected_priority=priority,
        selected_overdue=overdue,
        search=search
    )


@bp.route('/create', methods=['GET', 'POST'])
@login_required
@permission_required('tasks', 'create')
def create():
    projects = query_all("SELECT id, name, code, type FROM projects ORDER BY name ASC")
    users = query_all("SELECT id, full_name, role FROM users WHERE is_active = 1 ORDER BY full_name ASC")

    preselected_project = request.args.get('project_id', type=int)

    if request.method == 'POST':
        project_id = request.form.get('project_id', type=int)
        task_name = request.form.get('task_name', '').strip()
        wbs_phase = request.form.get('wbs_phase', '').strip()
        description = request.form.get('description', '').strip()
        start_date_str = request.form.get('planned_start_date', '').strip()
        end_date_str = request.form.get('planned_end_date', '').strip()
        priority = request.form.get('priority', 'Medium')
        assigned_to = request.form.get('assigned_to', type=int) or None

        if not project_id or not task_name or not wbs_phase or not start_date_str or not end_date_str:
            flash('Please fill in all required task fields.', 'danger')
            return render_template('tasks/create.html', projects=projects, users=users, form_data=request.form)

        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
            if end_date < start_date:
                flash('Planned end date cannot be earlier than planned start date.', 'danger')
                return render_template('tasks/create.html', projects=projects, users=users, form_data=request.form)
        except ValueError:
            flash('Invalid date format. Use YYYY-MM-DD.', 'danger')
            return render_template('tasks/create.html', projects=projects, users=users, form_data=request.form)

        execute_query(
            """
            INSERT INTO tasks 
            (project_id, task_name, wbs_phase, description, planned_start_date, planned_end_date, 
             planned_progress, actual_progress, status, priority, assigned_to)
            VALUES (%s, %s, %s, %s, %s, %s, 0.00, 0.00, 'Pending', %s, %s)
            """,
            (project_id, task_name, wbs_phase, description, start_date, end_date, priority, assigned_to)
        )

        sync_project_progress(project_id)
        flash(f"Task '{task_name}' created successfully.", 'success')
        return redirect(url_for('tasks.index', project_id=project_id))

    return render_template('tasks/create.html', projects=projects, users=users, preselected_project=preselected_project, form_data={})


@bp.route('/<int:task_id>/edit', methods=['GET', 'POST'])
@login_required
@permission_required('tasks', 'edit')
def edit(task_id):
    task = query_one(
        """
        SELECT t.*, p.name AS project_name, p.code AS project_code 
        FROM tasks t 
        JOIN projects p ON t.project_id = p.id 
        WHERE t.id = %s
        """,
        (task_id,)
    )
    if not task:
        flash('Task not found.', 'danger')
        return redirect(url_for('tasks.index'))

    users = query_all("SELECT id, full_name, role FROM users WHERE is_active = 1 ORDER BY full_name ASC")

    if request.method == 'POST':
        task_name = request.form.get('task_name', '').strip()
        wbs_phase = request.form.get('wbs_phase', '').strip()
        description = request.form.get('description', '').strip()
        planned_start_str = request.form.get('planned_start_date', '').strip()
        planned_end_str = request.form.get('planned_end_date', '').strip()
        actual_start_str = request.form.get('actual_start_date', '').strip()
        actual_end_str = request.form.get('actual_end_date', '').strip()
        planned_progress_str = request.form.get('planned_progress', '0').strip()
        actual_progress_str = request.form.get('actual_progress', '0').strip()
        status = request.form.get('status', task['status']).strip()
        priority = request.form.get('priority', task['priority']).strip()
        assigned_to = request.form.get('assigned_to', type=int) or None

        try:
            planned_prog = Decimal(planned_progress_str)
            actual_prog = Decimal(actual_progress_str)
            if not (0 <= planned_prog <= 100 and 0 <= actual_prog <= 100):
                raise ValueError
        except Exception:
            flash('Progress values must be between 0 and 100 percent.', 'danger')
            return render_template('tasks/edit.html', task=task, users=users)

        try:
            p_start = datetime.strptime(planned_start_str, '%Y-%m-%d').date()
            p_end = datetime.strptime(planned_end_str, '%Y-%m-%d').date()
            a_start = datetime.strptime(actual_start_str, '%Y-%m-%d').date() if actual_start_str else None
            a_end = datetime.strptime(actual_end_str, '%Y-%m-%d').date() if actual_end_str else None
        except ValueError:
            flash('Invalid date format.', 'danger')
            return render_template('tasks/edit.html', task=task, users=users)

        # Auto-update status if 100% progress
        if actual_prog == Decimal('100.00') and status != 'Completed':
            status = 'Completed'
            if not a_end:
                a_end = date.today()

        execute_query(
            """
            UPDATE tasks SET 
                task_name = %s, wbs_phase = %s, description = %s,
                planned_start_date = %s, planned_end_date = %s,
                actual_start_date = %s, actual_end_date = %s,
                planned_progress = %s, actual_progress = %s,
                status = %s, priority = %s, assigned_to = %s
            WHERE id = %s
            """,
            (task_name, wbs_phase, description, p_start, p_end, a_start, a_end,
             planned_prog, actual_prog, status, priority, assigned_to, task_id)
        )

        sync_project_progress(task['project_id'])
        flash(f"Task '{task_name}' progress updated successfully.", 'success')
        return redirect(url_for('tasks.index', project_id=task['project_id']))

    return render_template('tasks/edit.html', task=task, users=users)


@bp.route('/<int:task_id>/quick-progress', methods=['POST'])
@login_required
@permission_required('tasks', 'edit')
def quick_progress(task_id):
    """AJAX / Quick update of actual progress from task list."""
    task = query_one("SELECT id, project_id, task_name FROM tasks WHERE id = %s", (task_id,))
    if not task:
        flash('Task not found.', 'danger')
        return redirect(url_for('tasks.index'))

    try:
        new_progress = Decimal(request.form.get('actual_progress', '0'))
        if not (0 <= new_progress <= 100):
            raise ValueError
    except Exception:
        flash('Invalid progress value.', 'danger')
        return redirect(url_for('tasks.index'))

    new_status = 'Completed' if new_progress == 100 else ('In Progress' if new_progress > 0 else 'Pending')
    execute_query(
        "UPDATE tasks SET actual_progress = %s, status = %s WHERE id = %s",
        (new_progress, new_status, task_id)
    )
    sync_project_progress(task['project_id'])
    flash(f"Task '{task['task_name']}' updated to {new_progress}%.", 'success')
    return redirect(request.referrer or url_for('tasks.index'))


@bp.route('/<int:task_id>/delete', methods=['POST'])
@login_required
@permission_required('tasks', 'delete')
def delete(task_id):
    task = query_one("SELECT id, project_id, task_name FROM tasks WHERE id = %s", (task_id,))
    if not task:
        flash('Task not found.', 'danger')
        return redirect(url_for('tasks.index'))

    project_id = task['project_id']
    execute_query("DELETE FROM tasks WHERE id = %s", (task_id,))
    sync_project_progress(project_id)
    flash(f"Task '{task['task_name']}' deleted.", 'info')
    return redirect(url_for('tasks.index', project_id=project_id))
