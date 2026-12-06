"""
Budget and Expense Tracking Routes
"""

from datetime import datetime, date
from decimal import Decimal
from flask import render_template, request, redirect, url_for, flash, session
from app.expenses import bp
from app.auth.utils import login_required, roles_required
from app.auth.permissions import permission_required
from app.db import query_one, query_all, execute_query


EXPENSE_CATEGORIES = [
    'Labor & Workforce',
    'Heavy Equipment & Machinery',
    'Raw Construction Materials',
    'Subcontractors',
    'Permits & Environmental',
    'Fuel & Logistics',
    'Safety & Inspection',
    'Miscellaneous'
]


@bp.route('/')
@login_required
@permission_required('expenses', 'view')
def index():
    project_id = request.args.get('project_id', type=int)
    category = request.args.get('category', 'All')
    start_date = request.args.get('start_date', '').strip()
    end_date = request.args.get('end_date', '').strip()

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

    if category in EXPENSE_CATEGORIES:
        sql += " AND e.category = %s"
        params.append(category)

    if start_date:
        sql += " AND e.expense_date >= %s"
        params.append(start_date)

    if end_date:
        sql += " AND e.expense_date <= %s"
        params.append(end_date)

    sql += " ORDER BY e.expense_date DESC, e.id DESC"
    expenses = query_all(sql, tuple(params))
    projects = query_all("SELECT id, name, code, approved_budget FROM projects ORDER BY name ASC")

    # Financial Aggregation
    if project_id:
        selected_proj = query_one("SELECT approved_budget FROM projects WHERE id = %s", (project_id,))
        total_budget = Decimal(str(selected_proj['approved_budget'])) if selected_proj else Decimal('0.00')
    else:
        budget_row = query_one("SELECT COALESCE(SUM(approved_budget), 0) AS total_b FROM projects")
        total_budget = Decimal(str(budget_row['total_b']))

    total_expenditure = sum(Decimal(str(e['amount'])) for e in expenses)
    remaining_budget = total_budget - total_expenditure
    utilization_pct = (total_expenditure / total_budget * 100) if total_budget > 0 else Decimal('0.00')

    # Category breakdown for chart
    cat_summary = {}
    for cat in EXPENSE_CATEGORIES:
        cat_summary[cat] = 0.0
    for e in expenses:
        cat_summary[e['category']] = cat_summary.get(e['category'], 0.0) + float(e['amount'])

    return render_template(
        'expenses/index.html',
        expenses=expenses,
        projects=projects,
        categories=EXPENSE_CATEGORIES,
        selected_project=project_id,
        selected_category=category,
        start_date=start_date,
        end_date=end_date,
        total_budget=float(total_budget),
        total_expenditure=float(total_expenditure),
        remaining_budget=float(remaining_budget),
        utilization_pct=round(float(utilization_pct), 2),
        cat_summary=cat_summary
    )


@bp.route('/create', methods=['GET', 'POST'])
@login_required
@permission_required('expenses', 'create')
def create():
    projects = query_all("SELECT id, name, code, approved_budget FROM projects ORDER BY name ASC")
    preselected_project = request.args.get('project_id', type=int)

    if request.method == 'POST':
        project_id = request.form.get('project_id', type=int)
        expense_date_str = request.form.get('expense_date', '').strip()
        category = request.form.get('category', '').strip()
        amount_str = request.form.get('amount', '').strip()
        invoice_number = request.form.get('invoice_number', '').strip()
        description = request.form.get('description', '').strip()

        if not project_id or not expense_date_str or not category or not amount_str:
            flash('Please complete all mandatory expense fields.', 'danger')
            return render_template(
                'expenses/create.html',
                projects=projects,
                categories=EXPENSE_CATEGORIES,
                form_data=request.form
            )

        if category not in EXPENSE_CATEGORIES:
            flash('Invalid expense category.', 'danger')
            return render_template(
                'expenses/create.html',
                projects=projects,
                categories=EXPENSE_CATEGORIES,
                form_data=request.form
            )

        try:
            amount = Decimal(amount_str)
            if amount <= 0:
                raise ValueError
        except Exception:
            flash('Amount must be a positive decimal number.', 'danger')
            return render_template(
                'expenses/create.html',
                projects=projects,
                categories=EXPENSE_CATEGORIES,
                form_data=request.form
            )

        try:
            expense_date = datetime.strptime(expense_date_str, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date format.', 'danger')
            return render_template(
                'expenses/create.html',
                projects=projects,
                categories=EXPENSE_CATEGORIES,
                form_data=request.form
            )

        # Budget Check & Warning
        proj = query_one(
            """
            SELECT p.name, p.approved_budget, COALESCE(SUM(e.amount), 0) AS current_spent
            FROM projects p
            LEFT JOIN expenses e ON p.id = e.project_id
            WHERE p.id = %s
            GROUP BY p.id
            """,
            (project_id,)
        )

        curr_spent = Decimal(str(proj['current_spent']))
        appr_budget = Decimal(str(proj['approved_budget']))
        projected_spent = curr_spent + amount
        projected_util = (projected_spent / appr_budget * 100) if appr_budget > 0 else Decimal('0')

        # Insert expense
        execute_query(
            """
            INSERT INTO expenses 
            (project_id, expense_date, category, amount, invoice_number, description, recorded_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (project_id, expense_date, category, amount, invoice_number, description, session['user_id'])
        )

        if projected_util > Decimal('100.00'):
            flash(
                f"Expense of PKR {amount:,.2f} recorded. WARNING: Project '{proj['name']}' has EXCEEDED approved budget! (Utilization: {projected_util:.1f}%)",
                'danger'
            )
        elif projected_util > Decimal('85.00'):
            flash(
                f"Expense of PKR {amount:,.2f} recorded. Budget alert: Project is nearing budget limit ({projected_util:.1f}% utilized).",
                'warning'
            )
        else:
            flash(f"Expense of PKR {amount:,.2f} recorded successfully.", 'success')

        return redirect(url_for('expenses.index', project_id=project_id))

    return render_template(
        'expenses/create.html',
        projects=projects,
        categories=EXPENSE_CATEGORIES,
        preselected_project=preselected_project,
        today=date.today().strftime('%Y-%m-%d'),
        form_data={}
    )


@bp.route('/<int:expense_id>/delete', methods=['POST'])
@login_required
@permission_required('expenses', 'delete')
def delete(expense_id):
    expense = query_one("SELECT id, project_id, amount, description FROM expenses WHERE id = %s", (expense_id,))
    if not expense:
        flash('Expense record not found.', 'danger')
        return redirect(url_for('expenses.index'))

    project_id = expense['project_id']
    execute_query("DELETE FROM expenses WHERE id = %s", (expense_id,))
    flash(f"Expense record #{expense_id} deleted.", 'info')
    return redirect(url_for('expenses.index', project_id=project_id))
