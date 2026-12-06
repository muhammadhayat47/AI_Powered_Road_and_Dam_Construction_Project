"""
Universal Global Search Routes
InfraOps AI - Construction Management System
"""

from flask import render_template, request, jsonify, session
from app.search import bp
from app.auth.utils import login_required
from app.db import query_all
from app.workforce.identity_utils import mask_cnic, mask_passport


def perform_global_search(query_str: str, user_role: str):
    """
    Executes parameterized search queries across all major system modules.
    Enforces privacy masking on sensitive identity fields for non-admin roles.
    """
    term = query_str.strip()
    if not term:
        return {
            'projects': [], 'personnel': [], 'tasks': [],
            'inventory': [], 'expenses': [], 'designations': [],
            'attendance': [], 'total_count': 0
        }

    like = f"%{term}%"

    # 1. Projects
    projects = query_all(
        """SELECT id, code, name, type, location, status, overall_progress
           FROM projects
           WHERE name LIKE %s OR code LIKE %s OR location LIKE %s
           ORDER BY id ASC LIMIT 8""",
        (like, like, like)
    )

    # 2. Personnel (Search by name, ID, phone, cnic, passport)
    personnel = query_all(
        """SELECT p.id, p.personnel_id, p.full_name, p.phone, p.cnic,
                  p.passport_number, p.status, p.employment_type,
                  d.name AS designation_name, pr.name AS project_name
           FROM personnel p
           LEFT JOIN designations d ON p.designation_id = d.id
           LEFT JOIN projects pr ON p.project_id = pr.id
           WHERE p.full_name LIKE %s OR p.personnel_id LIKE %s OR p.phone LIKE %s
                 OR p.cnic LIKE %s OR p.passport_number LIKE %s
           ORDER BY p.full_name ASC LIMIT 8""",
        (like, like, like, like, like)
    )
    for p in personnel:
        p['masked_cnic'] = mask_cnic(p.get('cnic'), user_role)
        p['masked_passport'] = mask_passport(p.get('passport_number'), user_role)

    # 3. Tasks & Schedule
    tasks = query_all(
        """SELECT t.id, t.task_name, t.priority, t.status, t.planned_end_date,
                  pr.name AS project_name, pr.id AS project_id
           FROM tasks t
           LEFT JOIN projects pr ON t.project_id = pr.id
           WHERE t.task_name LIKE %s OR t.description LIKE %s
           ORDER BY t.planned_end_date ASC LIMIT 8""",
        (like, like)
    )

    # 4. Inventory / Materials
    inventory = query_all(
        """SELECT id, item_code, name, category, current_stock, unit, minimum_threshold
           FROM materials
           WHERE name LIKE %s OR item_code LIKE %s OR category LIKE %s
           ORDER BY name ASC LIMIT 8""",
        (like, like, like)
    )

    # 5. Expenses
    expenses = query_all(
        """SELECT e.id, e.category, e.amount, e.expense_date, e.invoice_number,
                  e.description, pr.name AS project_name
           FROM expenses e
           LEFT JOIN projects pr ON e.project_id = pr.id
           WHERE e.invoice_number LIKE %s OR e.description LIKE %s OR e.category LIKE %s
           ORDER BY e.expense_date DESC LIMIT 8""",
        (like, like, like)
    )

    # 6. Designations
    designations = query_all(
        """SELECT id, name, category, status
           FROM designations
           WHERE name LIKE %s OR category LIKE %s
           ORDER BY name ASC LIMIT 8""",
        (like, like)
    )

    # 7. Attendance
    attendance = query_all(
        """SELECT a.id, a.work_date, a.status, a.hours_worked,
                  p.full_name, p.personnel_id, pr.name AS project_name
           FROM attendance a
           JOIN personnel p ON a.personnel_id = p.id
           JOIN projects pr ON a.project_id = pr.id
           WHERE p.full_name LIKE %s OR p.personnel_id LIKE %s OR a.status LIKE %s
           ORDER BY a.work_date DESC LIMIT 8""",
        (like, like, like)
    )

    total_count = (
        len(projects) + len(personnel) + len(tasks) +
        len(inventory) + len(expenses) + len(designations) +
        len(attendance)
    )

    return {
        'projects': projects,
        'personnel': personnel,
        'tasks': tasks,
        'inventory': inventory,
        'expenses': expenses,
        'designations': designations,
        'attendance': attendance,
        'total_count': total_count
    }


@bp.route('/', methods=['GET'])
@login_required
def results():
    query_str = request.args.get('q', '').strip()
    role = session.get('role')
    data = perform_global_search(query_str, role)

    return render_template(
        'search/results.html',
        q=query_str,
        results=data,
        total_count=data['total_count']
    )


@bp.route('/suggest', methods=['GET'])
@login_required
def suggest():
    query_str = request.args.get('q', '').strip()
    role = session.get('role')
    data = perform_global_search(query_str, role)

    # Format lightweight JSON preview
    preview = []
    for p in data['projects'][:3]:
        preview.append({
            'category': 'Project',
            'title': f"{p['name']} ({p['code']})",
            'subtitle': f"{p['type']} • {p['status']}",
            'url': f"/projects/{p['id']}"
        })
    for w in data['personnel'][:3]:
        preview.append({
            'category': 'Personnel',
            'title': w['full_name'],
            'subtitle': f"{w['personnel_id']} • {w.get('designation_name') or 'Worker'}",
            'url': f"/workforce/personnel/{w['id']}"
        })
    for t in data['tasks'][:2]:
        preview.append({
            'category': 'Task',
            'title': t['task_name'],
            'subtitle': f"{t.get('project_name')} • {t['status']}",
            'url': "/tasks/"
        })
    for m in data['inventory'][:2]:
        preview.append({
            'category': 'Material',
            'title': m['name'],
            'subtitle': f"Stock: {m['current_stock']} {m['unit']}",
            'url': "/inventory/"
        })

    return jsonify({
        'query': query_str,
        'total': data['total_count'],
        'items': preview
    })
