"""
Executive Construction Project Dashboard Routes
"""

from decimal import Decimal
import json
from flask import render_template, request, redirect, url_for, session
from app.dashboard import bp
from app.auth.utils import login_required
from app.auth.permissions import permission_required
from app.db import query_one, query_all


@bp.route('/')
@bp.route('/dashboard')
@login_required
@permission_required('dashboard', 'view')
def index():
    project_filter = request.args.get('project_id', type=int)

    # All projects for selector
    all_projects = query_all("SELECT id, name, code, type, status FROM projects ORDER BY name ASC")

    # Metrics aggregation
    if project_filter:
        proj_sql = "WHERE p.id = %s"
        proj_param = (project_filter,)
        exp_sql = "WHERE project_id = %s"
        exp_param = (project_filter,)
        task_sql = "WHERE project_id = %s"
        task_param = (project_filter,)
    else:
        proj_sql = ""
        proj_param = ()
        exp_sql = ""
        exp_param = ()
        task_sql = ""
        task_param = ()

    # Summary counts
    total_projects = query_one(f"SELECT COUNT(*) AS cnt FROM projects p {proj_sql}", proj_param)['cnt']
    road_projects = query_one(f"SELECT COUNT(*) AS cnt FROM projects p {proj_sql} {'AND' if proj_sql else 'WHERE'} p.type = 'Road'", proj_param)['cnt']
    dam_projects = query_one(f"SELECT COUNT(*) AS cnt FROM projects p {proj_sql} {'AND' if proj_sql else 'WHERE'} p.type = 'Dam'", proj_param)['cnt']
    active_projects = query_one(f"SELECT COUNT(*) AS cnt FROM projects p {proj_sql} {'AND' if proj_sql else 'WHERE'} p.status = 'Active'", proj_param)['cnt']
    delayed_projects = query_one(f"SELECT COUNT(*) AS cnt FROM projects p {proj_sql} {'AND' if proj_sql else 'WHERE'} p.status = 'Delayed'", proj_param)['cnt']

    budget_agg = query_one(f"SELECT COALESCE(SUM(approved_budget), 0) AS total_b FROM projects p {proj_sql}", proj_param)
    total_budget = Decimal(str(budget_agg['total_b']))

    exp_agg = query_one(f"SELECT COALESCE(SUM(amount), 0) AS total_e FROM expenses {exp_sql}", exp_param)
    total_spent = Decimal(str(exp_agg['total_e']))

    remaining_budget = total_budget - total_spent
    budget_utilization = (total_spent / total_budget * 100) if total_budget > 0 else Decimal('0.00')

    # Progress and task metrics
    prog_agg = query_one(f"SELECT COALESCE(AVG(overall_progress), 0) AS avg_p FROM projects p {proj_sql}", proj_param)
    avg_progress = round(float(prog_agg['avg_p']), 2)

    overdue_tasks = query_all(
        f"""
        SELECT t.*, p.name AS project_name, p.code AS project_code,
               DATEDIFF(CURDATE(), t.planned_end_date) AS days_late
        FROM tasks t
        JOIN projects p ON t.project_id = p.id
        WHERE t.status != 'Completed' AND t.planned_end_date < CURDATE()
        {'AND t.project_id = %s' if project_filter else ''}
        ORDER BY days_late DESC
        LIMIT 6
        """,
        (project_filter,) if project_filter else ()
    )
    overdue_count = query_one(
        f"""
        SELECT COUNT(*) AS cnt FROM tasks t 
        WHERE t.status != 'Completed' AND t.planned_end_date < CURDATE()
        {'AND t.project_id = %s' if project_filter else ''}
        """,
        (project_filter,) if project_filter else ()
    )['cnt']

    # Low-stock materials
    low_stock_materials = query_all(
        """
        SELECT * FROM materials 
        WHERE current_stock <= minimum_threshold 
        ORDER BY (current_stock / NULLIF(minimum_threshold, 0)) ASC 
        LIMIT 6
        """
    )
    low_stock_count = query_one("SELECT COUNT(*) AS cnt FROM materials WHERE current_stock <= minimum_threshold")['cnt']

    # Module counts for quick navigation cards
    supplier_count = query_one("SELECT COUNT(*) AS cnt FROM suppliers")['cnt']
    po_count = query_one(
        f"SELECT COUNT(*) AS cnt FROM purchase_orders {'WHERE project_id=%s' if project_filter else ''}",
        (project_filter,) if project_filter else ()
    )['cnt']
    grn_count = query_one(
        f"SELECT COUNT(*) AS cnt FROM goods_receipts {'WHERE project_id=%s' if project_filter else ''}",
        (project_filter,) if project_filter else ()
    )['cnt']

    # Chart Data 1: Project Progress (Planned vs Actual)
    chart_projects = query_all(
        f"""
        SELECT p.id, p.name, p.code, p.type, p.overall_progress,
               COALESCE(AVG(t.planned_progress), 0) AS avg_planned,
               COALESCE(AVG(t.actual_progress), 0) AS avg_actual
        FROM projects p
        LEFT JOIN tasks t ON p.id = t.project_id
        {proj_sql}
        GROUP BY p.id
        ORDER BY p.id ASC
        LIMIT 8
        """,
        proj_param
    )

    project_names = [f"{p['code']} ({p['type']})" for p in chart_projects]
    chart_project_ids = [p['id'] for p in chart_projects]
    planned_progress_data = [round(float(p['avg_planned']), 1) for p in chart_projects]
    actual_progress_data = [round(float(p['overall_progress']), 1) for p in chart_projects]

    # Chart Data 2: Budget vs Spent
    budget_chart_projects = query_all(
        f"""
        SELECT p.code, p.approved_budget, COALESCE(SUM(e.amount), 0) AS spent
        FROM projects p
        LEFT JOIN expenses e ON p.id = e.project_id
        {proj_sql}
        GROUP BY p.id
        ORDER BY p.id ASC
        LIMIT 8
        """,
        proj_param
    )
    budget_labels = [p['code'] for p in budget_chart_projects]
    budget_values = [round(float(p['approved_budget']) / 1_000_000, 2) for p in budget_chart_projects]  # in Millions
    spent_values = [round(float(p['spent']) / 1_000_000, 2) for p in budget_chart_projects]

    # Chart Data 3: Expense Category Breakdown
    cat_exp = query_all(
        f"""
        SELECT category, SUM(amount) AS cat_total 
        FROM expenses {exp_sql}
        GROUP BY category 
        ORDER BY cat_total DESC
        """,
        exp_param
    )
    cat_labels = [c['category'] for c in cat_exp]
    cat_totals = [round(float(c['cat_total']), 2) for c in cat_exp]

    # Chart Data 4: Risk distribution
    risk_dist = query_all(
        f"""
        SELECT overall_risk_status, COUNT(*) AS cnt
        FROM (
            SELECT ra.overall_risk_status
            FROM risk_assessments ra
            INNER JOIN (
                SELECT project_id, MAX(id) AS max_id 
                FROM risk_assessments GROUP BY project_id
            ) latest ON ra.id = latest.max_id
            {'WHERE ra.project_id = %s' if project_filter else ''}
        ) r
        GROUP BY overall_risk_status
        """,
        (project_filter,) if project_filter else ()
    )
    risk_counts = {'Low': 0, 'Medium': 0, 'High': 0}
    for r in risk_dist:
        risk_counts[r['overall_risk_status']] = int(r['cnt'])

    return render_template(
        'dashboard/index.html',
        all_projects=all_projects,
        selected_project_id=project_filter,
        total_projects=total_projects,
        road_projects=road_projects,
        dam_projects=dam_projects,
        active_projects=active_projects,
        delayed_projects=delayed_projects,
        total_budget=float(total_budget),
        total_spent=float(total_spent),
        remaining_budget=float(remaining_budget),
        budget_utilization=round(float(budget_utilization), 2),
        avg_progress=avg_progress,
        overdue_tasks=overdue_tasks,
        overdue_count=overdue_count,
        low_stock_materials=low_stock_materials,
        low_stock_count=low_stock_count,
        supplier_count=supplier_count,
        po_count=po_count,
        grn_count=grn_count,
        # Chart JSON strings for frontend
        chart_labels=json.dumps(project_names),
        chart_project_ids=json.dumps(chart_project_ids),
        chart_planned=json.dumps(planned_progress_data),
        chart_actual=json.dumps(actual_progress_data),
        chart_budget_labels=json.dumps(budget_labels),
        chart_budget_values=json.dumps(budget_values),
        chart_spent_values=json.dumps(spent_values),
        chart_cat_labels=json.dumps(cat_labels),
        chart_cat_values=json.dumps(cat_totals),
        chart_risk_counts=json.dumps(risk_counts)
    )
