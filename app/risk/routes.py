"""
AI-Based Construction Project Risk Prediction Routes
BS Computer Science FYP - Zimran Ahmad
"""

import os
import json
from decimal import Decimal
from flask import render_template, request, redirect, url_for, flash, session, current_app
from app.risk import bp
from app.auth.utils import login_required, roles_required
from app.auth.permissions import permission_required
from app.risk.engine import calculate_project_risk_baseline
from app.risk.ml_predictor import predict_project_risk_ml
from app.db import query_one, query_all, execute_query


def get_model_evaluation_metrics():
    """Load transparent ML model evaluation metrics from JSON file."""
    model_dir = current_app.config.get('ML_MODEL_DIR')
    if not model_dir or not os.path.exists(model_dir):
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
        model_dir = os.path.join(base_dir, 'ml', 'models')

    metrics_path = os.path.join(model_dir, 'model_metrics.json')
    if os.path.exists(metrics_path):
        try:
            with open(metrics_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return None
    return None


@bp.route('/')
@login_required
@permission_required('risk', 'view')
def index():
    # Fetch all projects with their latest risk assessment
    projects = query_all("SELECT id, name, code, type, status, approved_budget, overall_progress FROM projects ORDER BY id ASC")
    
    risk_summaries = []
    matrix_counts = {
        'Low_Low': 0, 'Low_Medium': 0, 'Low_High': 0,
        'Medium_Low': 0, 'Medium_Medium': 0, 'Medium_High': 0,
        'High_Low': 0, 'High_Medium': 0, 'High_High': 0
    }

    for p in projects:
        # Calculate real-time indicators for current state
        baseline = calculate_project_risk_baseline(p['id'])
        if baseline:
            b_risk = baseline['budget_risk_level']
            s_risk = baseline['schedule_risk_level']
            overall = baseline['overall_risk_level']
            
            key = f"{b_risk}_{s_risk}"
            if key in matrix_counts:
                matrix_counts[key] += 1
                
            risk_summaries.append({
                'project': p,
                'baseline': baseline,
                'overall_risk': overall,
                'b_risk': b_risk,
                's_risk': s_risk
            })

    model_metrics = get_model_evaluation_metrics()

    return render_template(
        'risk/index.html',
        risk_summaries=risk_summaries,
        matrix_counts=matrix_counts,
        model_metrics=model_metrics
    )


@bp.route('/assess/<int:project_id>')
@login_required
@permission_required('risk', 'view')
def assess(project_id):
    project = query_one("SELECT * FROM projects WHERE id = %s", (project_id,))
    if not project:
        flash('Project not found.', 'danger')
        return redirect(url_for('risk.index'))

    # 1. Rule-Based Baseline Engine
    baseline = calculate_project_risk_baseline(project_id)

    # 2. Scikit-learn ML Prediction
    ml_result = predict_project_risk_ml(baseline)

    # 3. Model evaluation metrics & transparency documentation
    model_metrics = get_model_evaluation_metrics()

    # 4. Past risk assessments for this project
    history = query_all(
        """
        SELECT ra.*, u.full_name AS assessor_name 
        FROM risk_assessments ra
        LEFT JOIN users u ON ra.assessed_by = u.id
        WHERE ra.project_id = %s
        ORDER BY ra.assessment_date DESC, ra.id DESC
        LIMIT 10
        """,
        (project_id,)
    )

    return render_template(
        'risk/assess.html',
        project=project,
        baseline=baseline,
        ml_result=ml_result,
        model_metrics=model_metrics,
        history=history
    )


@bp.route('/save/<int:project_id>', methods=['POST'])
@login_required
@permission_required('risk', 'create')
def save_assessment(project_id):
    project = query_one("SELECT id, name FROM projects WHERE id = %s", (project_id,))
    if not project:
        flash('Project not found.', 'danger')
        return redirect(url_for('risk.index'))

    baseline = calculate_project_risk_baseline(project_id)
    ml_result = predict_project_risk_ml(baseline)

    budget_level = baseline['budget_risk_level']
    budget_score = baseline['budget_risk_score']
    budget_factors_str = "\n".join(baseline['budget_factors'])

    schedule_level = baseline['schedule_risk_level']
    schedule_score = baseline['schedule_risk_score']
    schedule_factors_str = "\n".join(baseline['schedule_factors'])

    ml_b = ml_result['budget_risk'] if ml_result else None
    ml_s = ml_result['schedule_risk'] if ml_result else None

    overall = baseline['overall_risk_level']
    recs_str = "\n".join(baseline['recommendations'])

    execute_query(
        """
        INSERT INTO risk_assessments
        (project_id, budget_risk_level, budget_risk_score, budget_risk_factors,
         schedule_risk_level, schedule_risk_score, schedule_risk_factors,
         ml_budget_risk, ml_schedule_risk, overall_risk_status, recommendations, assessed_by)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (project_id, budget_level, budget_score, budget_factors_str,
         schedule_level, schedule_score, schedule_factors_str,
         ml_b, ml_s, overall, recs_str, session['user_id'])
    )

    flash(f"Risk assessment for '{project['name']}' saved to system audit records.", 'success')
    return redirect(url_for('risk.assess', project_id=project_id))
