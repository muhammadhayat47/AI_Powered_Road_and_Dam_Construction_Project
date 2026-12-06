"""
Transparent Rule-Based Baseline Risk Engine for Civil Construction Projects
BS Computer Science FYP - Zimran Ahmad
University of Peshawar / GPCL

Implements transparent, domain-informed baseline logic based on PMBOK
Earned Value Management (EVM) for Road and Dam projects.
"""

from datetime import date, datetime
from decimal import Decimal
from app.db import query_one, query_all


def calculate_project_risk_baseline(project_id: int):
    """
    Evaluates project risk indicators using transparent domain rules.
    Returns:
        dict: comprehensive risk indicators, scores, levels, factors, and recommendations.
    """
    project = query_one("SELECT * FROM projects WHERE id = %s", (project_id,))
    if not project:
        return None

    # 1. Financial Indicators
    approved_budget = float(project['approved_budget'])
    exp_row = query_one(
        "SELECT COALESCE(SUM(amount), 0) AS total_spent FROM expenses WHERE project_id = %s",
        (project_id,)
    )
    actual_spent = float(exp_row['total_spent']) if exp_row else 0.0
    remaining_budget = approved_budget - actual_spent
    budget_utilization = (actual_spent / approved_budget * 100.0) if approved_budget > 0 else 0.0

    # 2. Schedule Indicators
    start_date = project['start_date']
    planned_end = project['planned_end_date']
    today = date.today()

    total_days = max(1, (planned_end - start_date).days)
    elapsed_days = max(0, (today - start_date).days)
    elapsed_ratio = min(1.0, elapsed_days / total_days)

    # 3. Tasks Indicators
    tasks_summary = query_one(
        """
        SELECT 
            COUNT(*) AS total_tasks,
            SUM(CASE WHEN status != 'Completed' AND planned_end_date < CURDATE() THEN 1 ELSE 0 END) AS overdue_tasks,
            SUM(CASE WHEN status != 'Completed' AND planned_end_date < CURDATE() AND priority = 'Critical' THEN 1 ELSE 0 END) AS critical_overdue,
            COALESCE(AVG(planned_progress), 0) AS avg_planned_prog,
            COALESCE(AVG(actual_progress), 0) AS avg_actual_prog
        FROM tasks 
        WHERE project_id = %s
        """,
        (project_id,)
    )

    total_tasks = int(tasks_summary['total_tasks'] or 0)
    overdue_tasks = int(tasks_summary['overdue_tasks'] or 0)
    critical_overdue = int(tasks_summary['critical_overdue'] or 0)
    planned_progress = float(tasks_summary['avg_planned_prog'] or (elapsed_ratio * 100.0))
    actual_progress = float(project['overall_progress'])

    progress_variance = actual_progress - planned_progress
    overdue_ratio = (overdue_tasks / total_tasks) if total_tasks > 0 else 0.0

    # 4. Earned Value Calculations
    # EV = Earned Value (Value of physical work performed)
    earned_value = approved_budget * (actual_progress / 100.0)
    # PV = Planned Value (Budgeted cost of work scheduled)
    planned_value = approved_budget * (planned_progress / 100.0)

    # CPI = EV / AC (Cost Performance Index)
    cpi = (earned_value / actual_spent) if actual_spent > 0 else 1.0
    # SPI = EV / PV (Schedule Performance Index)
    spi = (earned_value / planned_value) if planned_value > 0 else 1.0

    # Burn Rate = Utilization % / Elapsed Schedule %
    burn_rate_ratio = (budget_utilization / (elapsed_ratio * 100.0)) if elapsed_ratio > 0 else 1.0

    # ------------------------------------------------------------------
    # 5. Rule-Based Evaluation: Budget-Overrun Risk
    # ------------------------------------------------------------------
    budget_risk_score = 0.0
    budget_factors = []

    # Factor A: Cost Performance Index (CPI)
    if cpi < 0.70:
        budget_risk_score += 45.0
        budget_factors.append(f"Critical Cost Performance Index (CPI = {cpi:.2f} < 0.70): work completed is yielding significantly less value than expenditure incurred.")
    elif cpi < 0.88:
        budget_risk_score += 28.0
        budget_factors.append(f"Sub-optimal Cost Performance Index (CPI = {cpi:.2f}): spending rate is running above budgeted baseline.")
    elif cpi >= 1.05:
        budget_risk_score = max(0.0, budget_risk_score - 5.0)
        budget_factors.append(f"Favorable Cost Performance Index (CPI = {cpi:.2f}): cost efficiency is performing ahead of target.")
    else:
        budget_risk_score += 10.0
        budget_factors.append(f"Stable Cost Performance Index (CPI = {cpi:.2f}): expenditure closely aligns with work performed.")

    # Factor B: Expenditure vs Physical Progress Gap
    spent_prog_gap = budget_utilization - actual_progress
    if spent_prog_gap > 25.0:
        budget_risk_score += 35.0
        budget_factors.append(f"Severe utilization divergence: {budget_utilization:.1f}% budget consumed vs only {actual_progress:.1f}% completed (gap of +{spent_prog_gap:.1f}%).")
    elif spent_prog_gap > 12.0:
        budget_risk_score += 20.0
        budget_factors.append(f"Moderate utilization variance: {budget_utilization:.1f}% budget consumed vs {actual_progress:.1f}% completed (gap of +{spent_prog_gap:.1f}%).")
    else:
        budget_factors.append(f"Balanced utilization: budget consumption ({budget_utilization:.1f}%) is in equilibrium with progress ({actual_progress:.1f}%).")

    # Factor C: Budget Exhaustion vs Remaining Work
    work_remaining = 100.0 - actual_progress
    if remaining_budget <= 0 and work_remaining > 5.0:
        budget_risk_score += 30.0
        budget_factors.append(f"APPROVED BUDGET EXHAUSTED: PKR {actual_spent:,.2f} spent with {work_remaining:.1f}% work still unfinished.")
    elif remaining_budget < (approved_budget * 0.15) and work_remaining > 35.0:
        budget_risk_score += 25.0
        budget_factors.append(f"Liquidity pressure: Less than 15% budget remaining while {work_remaining:.1f}% work remains.")

    budget_risk_score = round(min(100.0, max(0.0, budget_risk_score)), 1)
    if budget_risk_score >= 70.0:
        budget_risk_level = 'High'
    elif budget_risk_score >= 40.0:
        budget_risk_level = 'Medium'
    else:
        budget_risk_level = 'Low'

    # ------------------------------------------------------------------
    # 6. Rule-Based Evaluation: Schedule-Delay Risk
    # ------------------------------------------------------------------
    schedule_risk_score = 0.0
    schedule_factors = []

    # Factor A: Schedule Performance Index (SPI)
    if spi < 0.70:
        schedule_risk_score += 40.0
        schedule_factors.append(f"Severe Schedule Performance Index (SPI = {spi:.2f} < 0.70): physical progress is lagging significantly behind the master schedule.")
    elif spi < 0.88:
        schedule_risk_score += 25.0
        schedule_factors.append(f"Lagging Schedule Performance Index (SPI = {spi:.2f}): project execution rate is behind planned baseline.")
    elif spi >= 1.05:
        schedule_risk_score = max(0.0, schedule_risk_score - 5.0)
        schedule_factors.append(f"Accelerated schedule delivery (SPI = {spi:.2f}): task progression is tracking ahead of timetable.")
    else:
        schedule_risk_score += 10.0
        schedule_factors.append(f"On-time schedule execution (SPI = {spi:.2f}): delivery is matching the planned calendar.")

    # Factor B: Progress Variance
    if progress_variance < -20.0:
        schedule_risk_score += 35.0
        schedule_factors.append(f"Critical progress deficit: actual completion ({actual_progress:.1f}%) is {abs(progress_variance):.1f}% behind planned progress ({planned_progress:.1f}%).")
    elif progress_variance < -8.0:
        schedule_risk_score += 20.0
        schedule_factors.append(f"Moderate progress deficit: actual completion is {abs(progress_variance):.1f}% behind schedule target.")
    else:
        schedule_factors.append(f"Progress variance is acceptable ({progress_variance:+.1f}% variance).")

    # Factor C: Overdue Tasks and Critical Path Impact
    if critical_overdue > 0:
        schedule_risk_score += (critical_overdue * 18.0)
        schedule_factors.append(f"{critical_overdue} CRITICAL priority task(s) currently overdue, posing direct critical path delays.")
    if overdue_tasks > 0:
        schedule_risk_score += (overdue_tasks * 6.0)
        schedule_factors.append(f"{overdue_tasks} total milestone task(s) past planned completion deadline.")
    else:
        schedule_factors.append("No overdue tasks detected; all scheduled milestones remain active or completed.")

    schedule_risk_score = round(min(100.0, max(0.0, schedule_risk_score)), 1)
    if schedule_risk_score >= 70.0:
        schedule_risk_level = 'High'
    elif schedule_risk_score >= 40.0:
        schedule_risk_level = 'Medium'
    else:
        schedule_risk_level = 'Low'

    # ------------------------------------------------------------------
    # 7. Composite Overall Risk & Recommendations
    # ------------------------------------------------------------------
    if budget_risk_level == 'High' or schedule_risk_level == 'High':
        overall_risk_level = 'High'
    elif budget_risk_level == 'Medium' or schedule_risk_level == 'Medium':
        overall_risk_level = 'Medium'
    else:
        overall_risk_level = 'Low'

    recommendations = []
    p_type = project['type']

    if budget_risk_level == 'High':
        recommendations.append("Conduct an urgent cost-audit on heavy machinery leasing and high-consumption materials.")
        recommendations.append("Halt discretionary contractor work orders until budget realignment is signed by Project Director.")
    elif budget_risk_level == 'Medium':
        recommendations.append("Monitor weekly expense disbursements closely against unit rate baselines.")

    if schedule_risk_level == 'High':
        if p_type == 'Road':
            recommendations.append("Deploy double paving shifts and additional motor graders to clear subgrade and base course backlog.")
        else: # Dam
            recommendations.append("Expedite river diversion and plinth concreting shifts before upcoming seasonal runoff / river swelling.")
        recommendations.append("Reassign site crews immediately to overdue critical path tasks.")
    elif schedule_risk_level == 'Medium':
        recommendations.append("Perform weekly Look-Ahead schedule reviews with site supervisors to prevent further slippage.")

    if overall_risk_level == 'Low':
        recommendations.append("Project execution is within standard engineering parameters; maintain standard quality and safety inspections.")

    return {
        'project': project,
        'approved_budget': approved_budget,
        'actual_spent': actual_spent,
        'remaining_budget': remaining_budget,
        'budget_utilization': round(budget_utilization, 2),
        'elapsed_ratio': round(elapsed_ratio, 3),
        'planned_progress': round(planned_progress, 2),
        'actual_progress': round(actual_progress, 2),
        'progress_variance': round(progress_variance, 2),
        'total_tasks': total_tasks,
        'overdue_tasks': overdue_tasks,
        'critical_overdue': critical_overdue,
        'overdue_ratio': round(overdue_ratio, 3),
        'cpi': round(cpi, 3),
        'spi': round(spi, 3),
        'burn_rate_ratio': round(burn_rate_ratio, 3),
        'budget_risk_score': budget_risk_score,
        'budget_risk_level': budget_risk_level,
        'budget_factors': budget_factors,
        'schedule_risk_score': schedule_risk_score,
        'schedule_risk_level': schedule_risk_level,
        'schedule_factors': schedule_factors,
        'overall_risk_level': overall_risk_level,
        'recommendations': recommendations
    }
