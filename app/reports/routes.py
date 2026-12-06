"""
Reports and Data Export Routes
BS Computer Science FYP - Zimran Ahmad
"""

import io
import csv
from datetime import datetime, date
from decimal import Decimal
from flask import render_template, request, redirect, url_for, flash, Response, session
from app.reports import bp
from app.auth.utils import login_required
from app.auth.permissions import permission_required
from app.db import query_one, query_all
from app.projects.routes import get_project_stats
from app.risk.engine import calculate_project_risk_baseline


@bp.route('/')
@login_required
@permission_required('reports', 'view')
def index():
    projects = query_all("SELECT id, name, code, type FROM projects ORDER BY name ASC")
    return render_template('reports/index.html', projects=projects)


@bp.route('/project-summary/<int:project_id>')
@login_required
@permission_required('reports', 'view')
def project_summary(project_id):
    stats = get_project_stats(project_id)
    if not stats:
        flash('Project not found.', 'danger')
        return redirect(url_for('reports.index'))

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

    baseline_risk = calculate_project_risk_baseline(project_id)

    return render_template(
        'reports/project_summary.html',
        stats=stats,
        tasks=tasks,
        expenses=expenses,
        cat_breakdown=cat_breakdown,
        baseline_risk=baseline_risk,
        generated_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    )


@bp.route('/financial-report')
@login_required
@permission_required('reports', 'view')
def financial_report():
    project_id = request.args.get('project_id', type=int)

    sql = """
        SELECT e.*, p.name AS project_name, p.code AS project_code, p.type AS project_type,
               p.approved_budget, u.full_name AS recorded_user_name
        FROM expenses e
        JOIN projects p ON e.project_id = p.id
        LEFT JOIN users u ON e.recorded_by = u.id
        WHERE 1=1
    """
    params = []
    if project_id:
        sql += " AND e.project_id = %s"
        params.append(project_id)

    sql += " ORDER BY e.expense_date DESC"
    expenses = query_all(sql, tuple(params))
    projects = query_all("SELECT id, name, code, approved_budget FROM projects ORDER BY name ASC")

    # Financial Aggregations
    if project_id:
        proj = query_one("SELECT name, code, approved_budget FROM projects WHERE id = %s", (project_id,))
        total_budget = Decimal(str(proj['approved_budget'])) if proj else Decimal('0.00')
        report_title = f"Financial Audit: {proj['name']} ({proj['code']})"
    else:
        b_row = query_one("SELECT COALESCE(SUM(approved_budget), 0) AS total_b FROM projects")
        total_budget = Decimal(str(b_row['total_b']))
        report_title = "Enterprise Construction Financial & Expense Audit"

    total_spent = sum(Decimal(str(e['amount'])) for e in expenses)
    remaining = total_budget - total_spent
    util_pct = (total_spent / total_budget * 100) if total_budget > 0 else Decimal('0.00')

    cat_breakdown = query_all(
        f"""
        SELECT category, SUM(amount) AS total_amount, COUNT(*) AS count
        FROM expenses {'WHERE project_id = %s' if project_id else ''}
        GROUP BY category ORDER BY total_amount DESC
        """,
        (project_id,) if project_id else ()
    )

    return render_template(
        'reports/financial_report.html',
        expenses=expenses,
        projects=projects,
        selected_project=project_id,
        total_budget=float(total_budget),
        total_spent=float(total_spent),
        remaining=float(remaining),
        util_pct=round(float(util_pct), 2),
        cat_breakdown=cat_breakdown,
        report_title=report_title,
        generated_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    )


@bp.route('/risk-report')
@login_required
@permission_required('reports', 'view')
def risk_report():
    projects = query_all("SELECT * FROM projects ORDER BY id ASC")
    evaluations = []

    for p in projects:
        base = calculate_project_risk_baseline(p['id'])
        if base:
            evaluations.append(base)

    return render_template(
        'reports/risk_report.html',
        evaluations=evaluations,
        generated_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    )


@bp.route('/export/csv/<data_type>')
@login_required
@permission_required('reports', 'view')
def export_csv(data_type):
    """Generate CSV file download for Excel compatibility."""
    output = io.StringIO()
    writer = csv.writer(output)

    if data_type == 'projects':
        filename = f"construction_projects_{date.today().strftime('%Y%m%d')}.csv"
        writer.writerow(['ID', 'Code', 'Project Name', 'Type', 'Location', 'Approved Budget (PKR)', 'Start Date', 'Planned End Date', 'Status', 'Overall Progress (%)', 'Road Length (km)', 'Dam Capacity (MCM)', 'Dam Type'])
        rows = query_all("SELECT * FROM projects ORDER BY id ASC")
        for r in rows:
            writer.writerow([
                r['id'], r['code'], r['name'], r['type'], r['location'],
                f"{float(r['approved_budget']):.2f}", r['start_date'], r['planned_end_date'],
                r['status'], float(r['overall_progress']), r['road_length_km'] or '',
                r['dam_capacity_mcm'] or '', r['dam_type'] or ''
            ])

    elif data_type == 'expenses':
        filename = f"construction_expenses_{date.today().strftime('%Y%m%d')}.csv"
        writer.writerow(['Expense ID', 'Project Code', 'Project Name', 'Expense Date', 'Category', 'Amount (PKR)', 'Invoice Number', 'Description', 'Recorded By'])
        rows = query_all("""
            SELECT e.*, p.code, p.name AS project_name, u.full_name AS user_name
            FROM expenses e
            JOIN projects p ON e.project_id = p.id
            LEFT JOIN users u ON e.recorded_by = u.id
            ORDER BY e.expense_date DESC
        """)
        for r in rows:
            writer.writerow([
                r['id'], r['code'], r['project_name'], r['expense_date'],
                r['category'], f"{float(r['amount']):.2f}", r['invoice_number'] or '',
                r['description'] or '', r['user_name'] or ''
            ])

    elif data_type == 'tasks':
        filename = f"construction_tasks_{date.today().strftime('%Y%m%d')}.csv"
        writer.writerow(['Task ID', 'Project Code', 'Task Name', 'WBS Phase', 'Planned Start', 'Planned End', 'Planned Progress (%)', 'Actual Progress (%)', 'Status', 'Priority', 'Assigned To'])
        rows = query_all("""
            SELECT t.*, p.code, u.full_name AS assigned_user
            FROM tasks t
            JOIN projects p ON t.project_id = p.id
            LEFT JOIN users u ON t.assigned_to = u.id
            ORDER BY t.planned_start_date ASC
        """)
        for r in rows:
            writer.writerow([
                r['id'], r['code'], r['task_name'], r['wbs_phase'],
                r['planned_start_date'], r['planned_end_date'],
                float(r['planned_progress']), float(r['actual_progress']),
                r['status'], r['priority'], r['assigned_user'] or ''
            ])

    elif data_type == 'inventory':
        filename = f"material_inventory_{date.today().strftime('%Y%m%d')}.csv"
        writer.writerow(['Material ID', 'Item Code', 'Material Name', 'Category', 'Unit', 'Current Stock', 'Minimum Threshold', 'Unit Price (PKR)', 'Total Valuation (PKR)', 'Storage Location', 'Supplier'])
        rows = query_all("SELECT * FROM materials ORDER BY name ASC")
        for r in rows:
            c_stock = float(r['current_stock'])
            u_price = float(r['unit_price'])
            writer.writerow([
                r['id'], r['item_code'], r['name'], r['category'], r['unit'],
                c_stock, float(r['minimum_threshold']), u_price,
                round(c_stock * u_price, 2), r['storage_location'] or '', r['supplier'] or ''
            ])
    else:
        flash('Invalid export data type requested.', 'danger')
        return redirect(url_for('reports.index'))

    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename={filename}'}
    )
