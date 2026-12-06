"""
Controlled Construction Assistant Chatbot Engine
BS Computer Science FYP - Zimran Ahmad
University of Peshawar / GPCL

SECURITY & ARCHITECTURAL COMPLIANCE:
- Predefined, permission-checked backend retrieval functions.
- Controlled intent matching and entity extraction.
- Strictly parameterized SQL queries (No arbitrary LLM-generated SQL).
- Safe fallback when queries fall outside supported scope.
"""

import re
from datetime import date
from decimal import Decimal
from app.db import query_one, query_all
from app.workforce.identity_utils import mask_cnic, mask_passport


def find_mentioned_project(text: str):
    """Safely match project name or code mentioned in user query."""
    projects = query_all("SELECT id, code, name FROM projects")
    text_lower = text.lower()

    for p in projects:
        code_clean = p['code'].lower()
        name_clean = p['name'].lower()

        # Check code e.g. "RD-2026-001" or "rd-001"
        if code_clean in text_lower:
            return p

        # Check distinctive name keywords e.g. "karakoram", "indus", "swat", "kurram", "mohmand", "gomal"
        name_keywords = [w for w in name_clean.split() if len(w) > 3 and w not in ['section', 'link', 'phase', 'project', 'water', 'road', 'dualization']]
        for kw in name_keywords:
            if kw in text_lower:
                return p

    return None


def find_mentioned_material(text: str):
    """Safely match material name mentioned in user query."""
    materials = query_all("SELECT id, item_code, name, unit FROM materials")
    text_lower = text.lower()

    for m in materials:
        m_name_lower = m['name'].lower()
        if m['item_code'].lower() in text_lower:
            return m

        # Key terms like "cement", "steel", "aggregate", "bitumen", "sand", "diesel", "geotextile"
        key_tokens = ['cement', 'steel', 'aggregate', 'bitumen', 'asphalt', 'sand', 'diesel', 'fuel', 'geotextile']
        for token in key_tokens:
            if token in text_lower and token in m_name_lower:
                return m

    return None


# ----------------------------------------------------------------------
# Controlled Backend Retrieval Functions (Safe & Parameterized)
# ----------------------------------------------------------------------

def handle_budget_query(project=None):
    """Retrieve verified financial indicators from database."""
    if project:
        p_id = project['id']
        proj = query_one("SELECT name, code, approved_budget FROM projects WHERE id = %s", (p_id,))
        exp = query_one("SELECT COALESCE(SUM(amount), 0) AS spent FROM expenses WHERE project_id = %s", (p_id,))

        budget = float(proj['approved_budget'])
        spent = float(exp['spent'])
        remaining = budget - spent
        util = (spent / budget * 100.0) if budget > 0 else 0.0

        reply = (
            f"💰 **Financial Status for {proj['name']} ({proj['code']})**:\n\n"
            f"• **Approved Budget:** PKR {budget:,.2f}\n"
            f"• **Recorded Expenditure:** PKR {spent:,.2f}\n"
            f"• **Remaining Funds:** PKR {remaining:,.2f}\n"
            f"• **Budget Utilization:** {util:.1f}%\n"
        )
        if util > 100.0:
            reply += "\n⚠️ **CRITICAL ALERT:** This project has EXCEEDED its approved budget limit!"
        elif util > 85.0:
            reply += "\n⚠️ **Warning:** Budget utilization has reached high caution threshold (>85%)."
        else:
            reply += "\n✅ Spending is currently within approved financial limits."

        return reply

    else:
        # Global portfolio budget
        b_row = query_one("SELECT COALESCE(SUM(approved_budget), 0) AS total_b FROM projects")
        e_row = query_one("SELECT COALESCE(SUM(amount), 0) AS total_s FROM expenses")
        total_b = float(b_row['total_b'])
        total_s = float(e_row['total_s'])
        total_rem = total_b - total_s
        global_util = (total_s / total_b * 100.0) if total_b > 0 else 0.0

        return (
            f"💰 **Overall Portfolio Financial Summary**:\n\n"
            f"• **Total Approved Budget (All Projects):** PKR {total_b:,.2f}\n"
            f"• **Total Recorded Expenditure:** PKR {total_s:,.2f}\n"
            f"• **Total Remaining Liquidity:** PKR {total_rem:,.2f}\n"
            f"• **Portfolio Budget Utilization:** {global_util:.1f}%\n\n"
            f"💡 *Tip: Ask about a specific project like 'What is the budget for Karakoram Highway?' for detailed breakdowns.*"
        )


def handle_overdue_tasks_query(project=None):
    """Retrieve verified overdue tasks."""
    sql = """
        SELECT t.task_name, t.planned_end_date, t.priority, t.actual_progress,
               p.name AS project_name, p.code AS project_code,
               DATEDIFF(CURDATE(), t.planned_end_date) AS days_late
        FROM tasks t
        JOIN projects p ON t.project_id = p.id
        WHERE t.status != 'Completed' AND t.planned_end_date < CURDATE()
    """
    params = []
    if project:
        sql += " AND t.project_id = %s"
        params.append(project['id'])

    sql += " ORDER BY t.priority = 'Critical' DESC, days_late DESC LIMIT 8"
    tasks = query_all(sql, tuple(params))

    if not tasks:
        target_name = f"for **{project['name']}**" if project else "across all active construction projects"
        return f"✅ **Great news!** There are currently **no overdue tasks** {target_name}. All milestones are progressing on or ahead of scheduled deadlines."

    target_title = f"for **{project['name']}**" if project else "Across All Projects"
    reply = f"⏰ **Overdue Construction Tasks ({target_title})**:\n\n"

    for i, t in enumerate(tasks, 1):
        crit_badge = "🔴 [CRITICAL]" if t['priority'] == 'Critical' else f"🟡 [{t['priority']}]"
        reply += (
            f"{i}. {crit_badge} **{t['task_name']}** ({t['project_code']})\n"
            f"   • Deadline: {t['planned_end_date']} (**{t['days_late']} days overdue**)\n"
            f"   • Current Progress: {t['actual_progress']}%\n"
        )

    reply += "\n⚠️ *Immediate action recommended: Assign supplementary workforce to clear overdue milestones.*"
    return reply


def handle_low_stock_query():
    """Retrieve materials whose stock has fallen below minimum threshold."""
    low_materials = query_all(
        """
        SELECT item_code, name, category, unit, current_stock, minimum_threshold, supplier
        FROM materials 
        WHERE current_stock <= minimum_threshold 
        ORDER BY (current_stock / NULLIF(minimum_threshold, 0)) ASC
        """
    )

    if not low_materials:
        return "✅ **Inventory Status Optimal:** All construction materials are currently maintained above their minimum threshold levels. No immediate restocking is required."

    reply = f"🚨 **Low-Stock Inventory Alert ({len(low_materials)} Item{'s' if len(low_materials) > 1 else ''} Below Minimum)**:\n\n"
    for m in low_materials:
        deficit = float(m['minimum_threshold']) - float(m['current_stock'])
        reply += (
            f"• **{m['name']}** (`{m['item_code']}`)\n"
            f"  Current Stock: **{float(m['current_stock']):,.1f} {m['unit']}** (Minimum Required: {float(m['minimum_threshold']):,.1f} {m['unit']})\n"
            f"  Deficit: **{deficit:,.1f} {m['unit']}** | Supplier: {m['supplier'] or 'Standard Supplier'}\n\n"
        )

    reply += "📦 *Please issue purchase requisitions promptly to prevent site construction shutdowns.*"
    return reply


def handle_material_stock_query(material):
    """Retrieve single material stock details."""
    m = query_one("SELECT * FROM materials WHERE id = %s", (material['id'],))
    curr = float(m['current_stock'])
    thresh = float(m['minimum_threshold'])
    price = float(m['unit_price'])
    val = curr * price

    is_low = curr <= thresh
    status_str = "🚨 **LOW STOCK ALERT**" if is_low else "✅ Stock Level Adequate"

    return (
        f"📦 **Material Inventory Record: {m['name']}**\n\n"
        f"• **Item Code:** `{m['item_code']}`\n"
        f"• **Category:** {m['category']}\n"
        f"• **Current On-Site Stock:** **{curr:,.1f} {m['unit']}**\n"
        f"• **Minimum Threshold:** {thresh:,.1f} {m['unit']}\n"
        f"• **Unit Rate:** PKR {price:,.2f} per {m['unit']}\n"
        f"• **Total Valuation:** PKR {val:,.2f}\n"
        f"• **Storage Location:** {m['storage_location'] or 'Main Depot'}\n"
        f"• **Status:** {status_str}\n"
    )


def handle_project_progress_query(project=None):
    """Retrieve progress and schedule completion status."""
    if project:
        p = query_one("SELECT * FROM projects WHERE id = %s", (project['id'],))
        tasks_agg = query_one(
            """
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) AS comp
            FROM tasks WHERE project_id = %s
            """,
            (p['id'],)
        )
        total_t = tasks_agg['total'] or 0
        comp_t = tasks_agg['comp'] or 0

        spec_info = f"Road Length: {p['road_length_km']} km" if p['type'] == 'Road' else f"Reservoir: {p['dam_capacity_mcm']} MCM ({p['dam_type']})"

        return (
            f"🏗️ **Progress Summary for {p['name']} ({p['code']})**:\n\n"
            f"• **Infrastructure Type:** {p['type']} ({spec_info})\n"
            f"• **Location:** {p['location']}\n"
            f"• **Current Overall Progress:** **{float(p['overall_progress']):.1f}%**\n"
            f"• **Milestones Completed:** {comp_t} of {total_t} tasks\n"
            f"• **Current Operational Status:** **{p['status']}**\n"
            f"• **Timeline:** {p['start_date']} to {p['planned_end_date']}\n"
        )
    else:
        active_list = query_all("SELECT code, name, type, overall_progress, status FROM projects ORDER BY id ASC")
        reply = "📋 **Active Road & Dam Construction Projects**:\n\n"
        for p in active_list:
            reply += f"• **{p['code']}**: {p['name']} ({p['type']}) — **{float(p['overall_progress']):.1f}%** [{p['status']}]\n"
        reply += "\n💡 *Tip: Ask about a specific project (e.g. 'Progress of Kurram Tangi Dam') for details.*"
        return reply


def handle_risk_query(project=None):
    """Retrieve risk estimation from latest assessment or real-time baseline."""
    from app.risk.engine import calculate_project_risk_baseline

    if project:
        baseline = calculate_project_risk_baseline(project['id'])
        if not baseline:
            return "Unable to evaluate risk indicators for this project."

        b_badge = "🔴 High" if baseline['budget_risk_level'] == 'High' else ("🟡 Medium" if baseline['budget_risk_level'] == 'Medium' else "🟢 Low")
        s_badge = "🔴 High" if baseline['schedule_risk_level'] == 'High' else ("🟡 Medium" if baseline['schedule_risk_level'] == 'Medium' else "🟢 Low")

        reply = (
            f"🛡️ **AI Risk Assessment for {project['name']} ({project['code']})**:\n\n"
            f"• **Overall Risk Status:** **{baseline['overall_risk_level']}**\n"
            f"• **Budget Overrun Risk:** {b_badge} (Score: {baseline['budget_risk_score']}/100, CPI: {baseline['cpi']})\n"
            f"• **Schedule Delay Risk:** {s_badge} (Score: {baseline['schedule_risk_score']}/100, SPI: {baseline['spi']})\n\n"
            f"**Key Influencing Factors:**\n"
        )
        for f in (baseline['budget_factors'][:2] + baseline['schedule_factors'][:2]):
            reply += f"  - {f}\n"

        if baseline['recommendations']:
            reply += f"\n**Primary Recommendation:** {baseline['recommendations'][0]}\n"

        return reply
    else:
        high_risk_projects = []
        all_p = query_all("SELECT id, name, code FROM projects")
        for p in all_p:
            base = calculate_project_risk_baseline(p['id'])
            if base and base['overall_risk_level'] in ['High', 'Medium']:
                high_risk_projects.append((p, base))

        if not high_risk_projects:
            return "✅ **Portfolio Status Healthy:** All construction projects are currently categorized under **Low Risk** parameters."

        reply = "⚠️ **Projects Requiring Active Risk Oversight**:\n\n"
        for p, b in high_risk_projects:
            badge = "🔴 HIGH RISK" if b['overall_risk_level'] == 'High' else "🟡 MEDIUM RISK"
            reply += f"• **{p['name']}** ({p['code']}): {badge} (Budget Risk: {b['budget_risk_level']}, Schedule Delay Risk: {b['schedule_risk_level']})\n"

        reply += "\n💡 *Ask: 'What is the risk level for Indus Highway?' to see factor explanations.*"
        return reply


def handle_workforce_summary_query():
    """Retrieve workforce metrics, active personnel count, and designation distribution."""
    stats = query_one(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN status = 'Active' THEN 1 ELSE 0 END) AS active_cnt,
               SUM(CASE WHEN status = 'On Leave' THEN 1 ELSE 0 END) AS leave_cnt,
               SUM(CASE WHEN status = 'Inactive' THEN 1 ELSE 0 END) AS inactive_cnt
        FROM personnel
        """
    )
    total = (stats['total'] or 0) if stats else 0
    active = (stats['active_cnt'] or 0) if stats else 0
    on_leave = (stats['leave_cnt'] or 0) if stats else 0
    inactive = (stats['inactive_cnt'] or 0) if stats else 0

    top_trades = query_all(
        """
        SELECT d.name, COUNT(p.id) AS cnt
        FROM designations d
        LEFT JOIN personnel p ON p.designation_id = d.id
        GROUP BY d.id, d.name
        HAVING cnt > 0
        ORDER BY cnt DESC LIMIT 5
        """
    )

    reply = (
        "👷 **Workforce & Personnel Summary**:\n\n"
        f"• **Total Personnel Registered:** {total}\n"
        f"• **Active on Duty:** {active}\n"
        f"• **On Leave:** {on_leave}\n"
        f"• **Inactive:** {inactive}\n\n"
    )

    if top_trades:
        reply += "**Active Trade / Designation Distribution:**\n"
        for t in top_trades:
            reply += f"  - **{t['name']}**: {t['cnt']} workers\n"
    else:
        reply += "No designation assignments recorded yet.\n"

    reply += "\n💡 *Tip: Ask 'Find worker [name or ID]' to view specific workforce profile.*"
    return reply


def handle_personnel_lookup_query(query_text: str, user_role: str = None):
    """Safely search and summarize personnel profile by name or ID, masking identity numbers."""
    cleaned = query_text
    for stop_word in ['find', 'search', 'worker', 'personnel', 'who is', 'details of', 'show', 'cnic of', 'about']:
        cleaned = re.sub(rf'\b{stop_word}\b', '', cleaned, flags=re.IGNORECASE)
    cleaned = cleaned.strip()

    if not cleaned or len(cleaned) < 2:
        return handle_workforce_summary_query()

    search_param = f"%{cleaned}%"
    records = query_all(
        """
        SELECT p.id, p.personnel_id, p.full_name, p.phone, p.cnic, p.passport_number,
               p.nationality, p.status, p.employment_type,
               d.name AS designation_name, pr.name AS project_name
        FROM personnel p
        LEFT JOIN designations d ON p.designation_id = d.id
        LEFT JOIN projects pr ON p.project_id = pr.id
        WHERE p.full_name LIKE %s OR p.personnel_id LIKE %s OR p.cnic LIKE %s
        LIMIT 5
        """,
        (search_param, search_param, search_param)
    )

    if not records:
        return f"🔍 No personnel record found matching '*{cleaned}*'. Check the ID or spelling in the Personnel Directory."

    reply = f"👷 **Found {len(records)} Personnel Record(s) for '*{cleaned}*'**:\n\n"
    for r in records:
        masked_c = mask_cnic(r.get('cnic'), user_role)
        proj = r.get('project_name') or 'Unassigned'
        desig = r.get('designation_name') or 'Worker'

        reply += (
            f"• **{r['full_name']}** (ID: `{r['personnel_id']}`)\n"
            f"  - **Designation:** {desig} | **Project:** {proj}\n"
            f"  - **Status:** {r['status']} ({r['employment_type']})\n"
            f"  - **CNIC:** `{masked_c}`"
        )
        if user_role != 'Admin' and r.get('cnic'):
            reply += " *(Masked for privacy)*"
        reply += f"\n  - **Phone:** {r['phone']}\n\n"

    return reply


def handle_attendance_query(project=None):
    """Retrieve recent attendance verification status."""
    if project:
        p_id = project['id']
        att_rows = query_all(
            """
            SELECT a.work_date, a.status, COUNT(*) as cnt
            FROM attendance a
            WHERE a.project_id = %s
            GROUP BY a.work_date, a.status
            ORDER BY a.work_date DESC LIMIT 10
            """,
            (p_id,)
        )
        p_name = project['name']
    else:
        att_rows = query_all(
            """
            SELECT a.work_date, a.status, COUNT(*) as cnt
            FROM attendance a
            GROUP BY a.work_date, a.status
            ORDER BY a.work_date DESC LIMIT 10
            """
        )
        p_name = "All Projects"

    if not att_rows:
        return f"📅 **Attendance Records for {p_name}**:\n\nNo recent attendance entries have been recorded yet."

    latest_date = att_rows[0]['work_date']
    date_records = [r for r in att_rows if r['work_date'] == latest_date]

    reply = f"📅 **Attendance Summary for {p_name} ({latest_date})**:\n\n"
    for r in date_records:
        badge = "✅" if r['status'] == 'Present' else ("❌" if r['status'] == 'Absent' else "⚠️")
        reply += f"• {badge} **{r['status']}:** {r['cnt']} worker(s)\n"

    reply += "\n💡 *Tip: Access 'Workforce -> Attendance' from the menu for detailed logs.*"
    return reply


def handle_designations_query():
    """Retrieve designations list and categories."""
    rows = query_all("SELECT name, category, status FROM designations ORDER BY category, name LIMIT 25")
    if not rows:
        return "No designations currently configured."

    reply = "💼 **Configured Workforce Designations & Roles**:\n\n"
    current_cat = None
    for r in rows:
        if r['category'] != current_cat:
            current_cat = r['category']
            reply += f"\n**{current_cat or 'General'}:**\n"
        reply += f"• {r['name']} ({r['status']})\n"

    return reply


def handle_project_overview_query(project):
    """Return a complete, direct database summary for a single project."""
    from app.risk.engine import calculate_project_risk_baseline
    p = query_one("SELECT * FROM projects WHERE id = %s", (project['id'],))
    if not p:
        return "Project record not found."

    exp = query_one("SELECT COALESCE(SUM(amount), 0) AS spent FROM expenses WHERE project_id = %s", (p['id'],))
    tasks_agg = query_one(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) AS comp,
               SUM(CASE WHEN status != 'Completed' AND planned_end_date < CURDATE() THEN 1 ELSE 0 END) AS overdue
        FROM tasks WHERE project_id = %s
        """,
        (p['id'],)
    )
    budget = float(p['approved_budget'] or 0)
    spent = float(exp['spent'] or 0)
    remaining = budget - spent
    util = (spent / budget * 100.0) if budget > 0 else 0.0
    total_t = tasks_agg['total'] or 0
    comp_t = tasks_agg['comp'] or 0
    overdue_t = tasks_agg['overdue'] or 0

    baseline = calculate_project_risk_baseline(p['id'])
    risk_lvl = baseline['overall_risk_level'] if baseline else 'N/A'
    spec_info = (
        f"Road Length: {p['road_length_km']} km"
        if p['type'] == 'Road'
        else f"Reservoir: {p['dam_capacity_mcm']} MCM ({p['dam_type'] or 'Standard'})"
    )

    return (
        f"🏗️ **{p['name']} (`{p['code']}`) — Direct Project Summary**\n\n"
        f"• **Type & Specs:** {p['type']} ({spec_info})\n"
        f"• **Location:** {p['location']}\n"
        f"• **Status:** **{p['status']}** | **Progress:** **{float(p['overall_progress'] or 0):.1f}%**\n"
        f"• **Timeline:** {p['start_date']} to {p['planned_end_date']}\n"
        f"• **Tasks:** {comp_t}/{total_t} completed ({overdue_t} overdue)\n"
        f"• **Approved Budget:** PKR {budget:,.2f}\n"
        f"• **Total Spent:** PKR {spent:,.2f} ({util:.1f}%)\n"
        f"• **Remaining Budget:** PKR {remaining:,.2f}\n"
        f"• **AI Risk Level:** **{risk_lvl}**\n"
    )


def handle_all_projects_summary_query():
    """Return a direct portfolio overview of all construction projects."""
    projects = query_all(
        "SELECT id, code, name, type, location, approved_budget, overall_progress, status FROM projects ORDER BY id ASC"
    )
    if not projects:
        return "No construction projects are currently registered in the database."

    b_row = query_one("SELECT COALESCE(SUM(approved_budget), 0) AS total_b FROM projects")
    e_row = query_one("SELECT COALESCE(SUM(amount), 0) AS total_s FROM expenses")
    total_b = float(b_row['total_b'] or 0)
    total_s = float(e_row['total_s'] or 0)
    roads = sum(1 for p in projects if p['type'] == 'Road')
    dams = sum(1 for p in projects if p['type'] == 'Dam')

    reply = (
        f"📊 **InfraOps AI — Portfolio Overview ({len(projects)} Projects: {roads} Roads, {dams} Dams)**\n\n"
        f"• **Total Approved Budget:** PKR {total_b:,.2f}\n"
        f"• **Total Recorded Spent:** PKR {total_s:,.2f}\n"
        f"• **Remaining Liquidity:** PKR {total_b - total_s:,.2f}\n\n"
        f"**Registered Projects:**\n"
    )
    for p in projects:
        reply += f"• `{p['code']}` **{p['name']}** ({p['type']}) — **{float(p['overall_progress'] or 0):.1f}%** [{p['status']}]\n"
    return reply


def handle_expenses_query(project=None):
    """Return direct expense summary and latest transactions."""
    if project:
        rows = query_all(
            """
            SELECT category, amount, expense_date, description
            FROM expenses WHERE project_id = %s
            ORDER BY expense_date DESC, id DESC LIMIT 5
            """,
            (project['id'],)
        )
        tot = query_one("SELECT COALESCE(SUM(amount), 0) AS s, COUNT(*) AS cnt FROM expenses WHERE project_id = %s", (project['id'],))
        title = f"for **{project['name']} ({project['code']})**"
    else:
        rows = query_all(
            """
            SELECT e.category, e.amount, e.expense_date, e.description, p.code AS project_code
            FROM expenses e JOIN projects p ON e.project_id = p.id
            ORDER BY e.expense_date DESC, e.id DESC LIMIT 5
            """
        )
        tot = query_one("SELECT COALESCE(SUM(amount), 0) AS s, COUNT(*) AS cnt FROM expenses")
        title = "Across All Projects"

    total_spent = float(tot['s'] or 0)
    cnt = int(tot['cnt'] or 0)
    reply = f"🧾 **Expense Summary ({title})**:\n\n• **Total Transactions:** {cnt}\n• **Total Recorded Expenditure:** **PKR {total_spent:,.2f}**\n\n"
    if rows:
        reply += "**Latest Expenses:**\n"
        for r in rows:
            p_tag = f"[{r['project_code']}] " if 'project_code' in r else ""
            reply += f"• {r['expense_date']} — {p_tag}**{r['category']}**: PKR {float(r['amount']):,.2f} ({r['description'] or 'Expense'})\n"
    else:
        reply += "No expense records found."
    return reply


def handle_tasks_summary_query(project=None):
    """Return direct task breakdown and active/pending tasks."""
    where = "WHERE t.project_id = %s" if project else ""
    params = (project['id'],) if project else ()
    agg = query_one(
        f"""
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) AS completed,
               SUM(CASE WHEN status = 'In Progress' THEN 1 ELSE 0 END) AS in_progress,
               SUM(CASE WHEN status != 'Completed' AND planned_end_date < CURDATE() THEN 1 ELSE 0 END) AS overdue
        FROM tasks t {where}
        """,
        params
    )
    rows = query_all(
        f"""
        SELECT t.task_name, t.status, t.priority, t.actual_progress, p.code AS project_code
        FROM tasks t JOIN projects p ON t.project_id = p.id
        {where}
        ORDER BY t.status = 'Completed' ASC, t.priority = 'Critical' DESC, t.planned_end_date ASC
        LIMIT 6
        """,
        params
    )
    title = f"for **{project['name']}**" if project else "Across All Projects"
    reply = (
        f"📋 **Tasks Summary ({title})**:\n\n"
        f"• **Total Tasks:** {agg['total'] or 0} | **Completed:** {agg['completed'] or 0} | "
        f"**In Progress:** {agg['in_progress'] or 0} | **Overdue:** {agg['overdue'] or 0}\n\n"
    )
    if rows:
        reply += "**Key Tasks:**\n"
        for r in rows:
            reply += f"• `{r['project_code']}` **{r['task_name']}** — {float(r['actual_progress'] or 0):.0f}% [{r['status']} / {r['priority']}]\n"
    return reply


def handle_inventory_overview_query():
    """Return direct material inventory valuation and stock overview."""
    agg = query_one(
        """
        SELECT COUNT(*) AS total_items,
               COALESCE(SUM(current_stock * unit_price), 0) AS total_val,
               SUM(CASE WHEN current_stock <= minimum_threshold THEN 1 ELSE 0 END) AS low_cnt
        FROM materials
        """
    )
    items = query_all(
        "SELECT item_code, name, current_stock, minimum_threshold, unit FROM materials ORDER BY (current_stock <= minimum_threshold) DESC, id ASC LIMIT 6"
    )
    reply = (
        f"📦 **Material Inventory Overview**:\n\n"
        f"• **Total Tracked Materials:** {agg['total_items'] or 0}\n"
        f"• **Low-Stock Alerts:** {agg['low_cnt'] or 0}\n"
        f"• **Total Stock Valuation:** **PKR {float(agg['total_val'] or 0):,.2f}**\n\n"
        f"**Current Stock Snapshot:**\n"
    )
    for m in items:
        flag = "🚨" if float(m['current_stock']) <= float(m['minimum_threshold']) else "✅"
        reply += f"• {flag} `{m['item_code']}` **{m['name']}**: {float(m['current_stock']):,.1f} {m['unit']}\n"
    return reply


def handle_suppliers_query():
    """Return direct supplier directory and payable balance summary."""
    agg = query_one(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN status = 'Active' THEN 1 ELSE 0 END) AS active_cnt
        FROM suppliers
        """
    )
    rows = query_all(
        "SELECT supplier_code, name, category, status, phone FROM suppliers ORDER BY status = 'Active' DESC, id ASC LIMIT 6"
    )
    inv_row = query_one("SELECT COALESCE(SUM(total_amount), 0) AS inv_total FROM supplier_invoices")
    pay_row = query_one("SELECT COALESCE(SUM(amount), 0) AS pay_total FROM supplier_payments")
    invoiced = float(inv_row['inv_total'] or 0) if inv_row else 0.0
    paid = float(pay_row['pay_total'] or 0) if pay_row else 0.0

    reply = (
        f"🚚 **Suppliers & Vendors Summary**:\n\n"
        f"• **Total Suppliers:** {agg['total'] or 0} (**Active:** {agg['active_cnt'] or 0})\n"
        f"• **Total Invoiced:** PKR {invoiced:,.2f} | **Paid:** PKR {paid:,.2f} | **Outstanding:** PKR {invoiced - paid:,.2f}\n\n"
    )
    if rows:
        reply += "**Suppliers List:**\n"
        for s in rows:
            reply += f"• `{s['supplier_code']}` **{s['name']}** ({s['category']}) — [{s['status']}]\n"
    return reply


def handle_procurement_query():
    """Return direct Purchase Orders and Goods Receipts (GRN) summary."""
    po_agg = query_one(
        """
        SELECT COUNT(*) AS total_pos,
               COALESCE(SUM(total_amount), 0) AS total_val,
               SUM(CASE WHEN status = 'Approved' THEN 1 ELSE 0 END) AS approved_cnt,
               SUM(CASE WHEN status = 'Draft' THEN 1 ELSE 0 END) AS draft_cnt
        FROM purchase_orders
        """
    )
    grn_agg = query_one("SELECT COUNT(*) AS total_grns FROM goods_receipts")
    pos = query_all(
        """
        SELECT po.po_number, po.status, po.total_amount, s.name AS supplier_name
        FROM purchase_orders po
        LEFT JOIN suppliers s ON po.supplier_id = s.id
        ORDER BY po.id DESC LIMIT 5
        """
    )
    reply = (
        f"🛒 **Procurement (Purchase Orders & GRNs) Summary**:\n\n"
        f"• **Total Purchase Orders:** {po_agg['total_pos'] or 0} (Draft: {po_agg['draft_cnt'] or 0}, Approved: {po_agg['approved_cnt'] or 0})\n"
        f"• **Total PO Value:** **PKR {float(po_agg['total_val'] or 0):,.2f}**\n"
        f"• **Total Goods Receipts (GRN):** {grn_agg['total_grns'] or 0}\n\n"
    )
    if pos:
        reply += "**Recent Purchase Orders:**\n"
        for po in pos:
            reply += f"• `{po['po_number']}` ({po['supplier_name'] or 'Supplier'}) — PKR {float(po['total_amount'] or 0):,.2f} [{po['status']}]\n"
    return reply


def handle_help_query():
    return (
        "🤖 **Construction Assistant Support Capabilities**\n\n"
        "I am your controlled construction management AI assistant. I can answer inquiries verified directly from our MySQL project database:\n\n"
        "1. **Budgets & Spending:**\n"
        "   • *'What is the remaining budget?'*\n"
        "   • *'Show budget for Karakoram Highway'*\n"
        "2. **Tasks & Delays:**\n"
        "   • *'Which tasks are overdue?'*\n"
        "   • *'Are there delayed tasks for Indus Highway?'*\n"
        "3. **Material Inventory:**\n"
        "   • *'Which materials are below minimum stock?'*\n"
        "   • *'How much cement do we have left?'*\n"
        "4. **Progress & Risk:**\n"
        "   • *'What is the progress of Kurram Tangi Dam?'*\n"
        "   • *'What is the risk level for Indus Highway?'*\n"
        "5. **Workforce & Attendance:**\n"
        "   • *'How many active workers do we have?'*\n"
        "   • *'Find worker Hashir'*\n"
        "   • *'Show attendance summary'*\n"
        "   • *'List all designations'* or *'Kitne labour hain?'*\n\n"
        "🔒 *Notice: All queries are executed through parameterized, role-checked backend procedures without arbitrary SQL execution.*"
    )


# ----------------------------------------------------------------------
# Main Process Query Dispatcher
# ----------------------------------------------------------------------

def process_chat_message(user_message: str, selected_project_id: int = None, user_role: str = None) -> dict:
    """
    Analyzes user message, extracts intent and entities, executes controlled
    backend function, and returns formatted reply with suggested chips.
    """
    msg = user_message.strip()
    if not msg:
        return {
            'reply': "Please ask a question regarding project budgets, schedule progress, overdue tasks, or materials.",
            'intent': 'empty',
            'chips': ["What is the total budget?", "Which tasks are overdue?", "Low stock materials", "Help"]
        }

    msg_lower = msg.lower()

    # Determine project context (from explicit query mention or selected context)
    project = find_mentioned_project(msg)
    if not project and selected_project_id:
        project = query_one("SELECT id, code, name FROM projects WHERE id = %s", (selected_project_id,))

    # Determine material context
    material = find_mentioned_material(msg)

    # 1. Help / Info Intent
    if any(k in msg_lower for k in ['help', 'what can you do', 'who are you', 'capabilities', 'commands']):
        return {
            'reply': handle_help_query(),
            'intent': 'help',
            'chips': ["Project overview", "What is the remaining budget?", "Which tasks are overdue?", "Low stock materials"]
        }

    # 2. Low-Stock / Material Inventory Alerts
    if any(k in msg_lower for k in ['low stock', 'below minimum', 'stock alert', 'inventory alert', 'shortage', 'material shortage', 'restock', 'kam stock']):
        return {
            'reply': handle_low_stock_query(),
            'intent': 'low_stock',
            'chips': ["How much cement do we have?", "Show full inventory", "View overdue tasks"]
        }

    # 3. Specific Material Stock Inquiry
    if material and any(k in msg_lower for k in ['stock', 'quantity', 'how much', 'available', 'bags', 'tons', 'liters', 'inventory', 'kitna', 'kitni', 'left']):
        return {
            'reply': handle_material_stock_query(material),
            'intent': 'material_stock',
            'chips': ["Which materials are below minimum stock?", "Show full inventory", "What is the remaining budget?"]
        }

    # 4. Overdue / Late Tasks Inquiry
    if any(k in msg_lower for k in ['overdue', 'late', 'delayed task', 'behind schedule', 'pending task', 'which tasks']):
        return {
            'reply': handle_overdue_tasks_query(project),
            'intent': 'overdue_tasks',
            'chips': ["Show all tasks", "What is the risk level?", "Show low stock materials"]
        }

    # 5. Risk Assessment Inquiry
    if any(k in msg_lower for k in ['risk', 'delay risk', 'overrun risk', 'high risk', 'risk level', 'prediction', 'threat', 'khatra']):
        return {
            'reply': handle_risk_query(project),
            'intent': 'risk_assessment',
            'chips': ["Which tasks are overdue?", "What is the remaining budget?", "Project overview"]
        }

    # 6. Expenses / Spending Inquiry (specific expense breakdown or Roman-Urdu kharcha)
    if any(k in msg_lower for k in ['expense', 'expenses', 'kharcha', 'spending', 'recent expense', 'transactions']):
        return {
            'reply': handle_expenses_query(project),
            'intent': 'expenses',
            'chips': ["What is the remaining budget?", "Which tasks are overdue?", "Project overview"]
        }

    # 7. Budget Inquiry
    if any(k in msg_lower for k in ['budget', 'spent', 'expenditure', 'remaining', 'utilization', 'cost', 'money', 'financial', 'funds', 'paisa', 'lagat']):
        return {
            'reply': handle_budget_query(project),
            'intent': 'budget',
            'chips': ["Show recent expenses", "Which tasks are overdue?", "What is the risk level?"]
        }

    # 8. Suppliers & Vendors Inquiry
    if any(k in msg_lower for k in ['supplier', 'suppliers', 'vendor', 'vendors', 'payable']):
        return {
            'reply': handle_suppliers_query(),
            'intent': 'suppliers',
            'chips': ["Purchase orders summary", "Low stock materials", "What is the remaining budget?"]
        }

    # 9. Purchase Orders & GRNs Inquiry
    if any(k in msg_lower for k in ['purchase order', 'purchase orders', 'procurement', 'grn', 'goods receipt', 'deliveries']) or re.search(r'\bpo\b|\bpos\b', msg_lower):
        return {
            'reply': handle_procurement_query(),
            'intent': 'procurement',
            'chips': ["Show suppliers", "Show full inventory", "What is the remaining budget?"]
        }

    # 10. General Material Inventory Overview
    if any(k in msg_lower for k in ['inventory', 'materials', 'material', 'stock', 'warehouse']):
        return {
            'reply': handle_inventory_overview_query(),
            'intent': 'inventory_overview',
            'chips': ["Which materials are below minimum stock?", "Show suppliers", "Purchase orders summary"]
        }

    # 11. General Tasks Inquiry
    if any(k in msg_lower for k in ['task', 'tasks', 'schedule', 'milestone', 'milestones', 'kaam']):
        return {
            'reply': handle_tasks_summary_query(project),
            'intent': 'tasks_summary',
            'chips': ["Which tasks are overdue?", "What is the risk level?", "Project overview"]
        }

    # 12. Progress & Project Status Inquiry
    if any(k in msg_lower for k in ['progress', 'status', 'completion', 'active projects', 'how far', 'work done', 'road', 'dam']):
        return {
            'reply': handle_project_progress_query(project),
            'intent': 'progress',
            'chips': ["What is the remaining budget?", "Which tasks are overdue?", "Risk assessment"]
        }

    # 13. Workforce Summary / Staff Counts / Roman-Urdu
    if any(k in msg_lower for k in [
        'workforce', 'how many workers', 'total staff', 'total workers',
        'kitne worker', 'kitne labour', 'labour count', 'staff count',
        'active workers', 'labour summary', 'mazdoor', 'workers'
    ]):
        return {
            'reply': handle_workforce_summary_query(),
            'intent': 'workforce_summary',
            'chips': ["Find worker Hashir", "Show attendance summary", "List all designations", "Overall budget status"]
        }

    # 14. Attendance Inquiry / Roman-Urdu
    if any(k in msg_lower for k in [
        'attendance', 'who is present', 'who is absent', 'haziri',
        'aaj ki attendance', 'attendance record', 'daily attendance'
    ]):
        return {
            'reply': handle_attendance_query(project),
            'intent': 'attendance',
            'chips': ["How many active workers?", "Which tasks are overdue?", "Help"]
        }

    # 15. Designations & Trades Inquiry
    if any(k in msg_lower for k in [
        'designation', 'roles and designation', 'available roles', 'trades',
        'what roles', 'list roles', 'all designations'
    ]):
        return {
            'reply': handle_designations_query(),
            'intent': 'designations',
            'chips': ["How many active workers?", "Project overview", "Help"]
        }

    # 16. Specific Personnel Lookup
    if any(k in msg_lower for k in [
        'find worker', 'search worker', 'who is', 'cnic of',
        'worker id', 'details of worker', 'show worker', 'personnel id',
        'worker '
    ]) or msg_lower.startswith('wf-'):
        return {
            'reply': handle_personnel_lookup_query(msg, user_role),
            'intent': 'personnel_lookup',
            'chips': ["How many active workers?", "Show attendance summary", "List all designations"]
        }

    # 17. Direct Project Overview (if a project was mentioned OR user asked about projects / overview / summary)
    if project and not any(k in msg_lower for k in ['weather', 'news', 'joke', 'song']):
        return {
            'reply': handle_project_overview_query(project),
            'intent': 'project_overview',
            'chips': [
                f"Budget for {project['name']}",
                f"Overdue tasks for {project['name']}",
                f"Risk for {project['name']}"
            ]
        }

    if any(k in msg_lower for k in [
        'project', 'projects', 'overview', 'summary', 'dashboard',
        'system', 'all project', 'how many project', 'kitne project',
        'kya hal', 'report', 'detail', 'details', 'info', 'about'
    ]):
        return {
            'reply': handle_all_projects_summary_query(),
            'intent': 'portfolio_overview',
            'chips': ["What is the remaining budget?", "Which tasks are overdue?", "Low stock materials", "Show suppliers"]
        }

    # 18. If a specific material was mentioned alone (e.g. "cement" or "bitumen")
    if material:
        return {
            'reply': handle_material_stock_query(material),
            'intent': 'material_stock',
            'chips': ["Which materials are below minimum stock?", "Show full inventory", "Help"]
        }

    # 19. Fallback: Out of scope
    fallback_reply = (
        "I am specifically designed to answer verified questions regarding **road and dam project budgets, "
        "work progress, tasks, expenses, suppliers, purchase orders, material inventory, workforce, and risk indicators**.\n\n"
        "Here are questions I can answer directly right now:\n\n"
        "• *'Give me a project overview'* or *'How many projects do we have?'*\n"
        "• *'What is the total remaining budget?'*\n"
        "• *'Which tasks are overdue?'*\n"
        "• *'Show suppliers and purchase orders'*\n"
        "• *'Which materials are below minimum stock?'*"
    )
    return {
        'reply': fallback_reply,
        'intent': 'fallback',
        'chips': [
            "Project overview",
            "What is the remaining budget?",
            "Which tasks are overdue?",
            "Low stock materials"
        ]
    }
