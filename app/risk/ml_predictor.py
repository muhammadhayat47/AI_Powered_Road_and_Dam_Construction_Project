"""
Machine Learning Inference Wrapper for Construction Risk
BS Computer Science FYP - Zimran Ahmad
"""

import os
import joblib
import pandas as pd
import numpy as np
from flask import current_app

_budget_model = None
_schedule_model = None

FEATURE_COLS = [
    'project_type_road',
    'budget_utilization',
    'elapsed_ratio',
    'planned_progress',
    'actual_progress',
    'progress_variance',
    'cost_performance_index',
    'schedule_performance_index',
    'burn_rate_ratio',
    'overdue_task_count',
    'overdue_task_ratio'
]


def load_ml_models():
    global _budget_model, _schedule_model
    if _budget_model is None or _schedule_model is None:
        model_dir = current_app.config.get('ML_MODEL_DIR')
        if not model_dir or not os.path.exists(model_dir):
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
            model_dir = os.path.join(base_dir, 'ml', 'models')

        b_path = os.path.join(model_dir, 'budget_risk_model.joblib')
        s_path = os.path.join(model_dir, 'schedule_risk_model.joblib')

        if os.path.exists(b_path) and os.path.exists(s_path):
            try:
                _budget_model = joblib.load(b_path)
                _schedule_model = joblib.load(s_path)
            except Exception as e:
                current_app.logger.warning(f"Could not load ML models: {e}")
                return None, None
    return _budget_model, _schedule_model


def predict_project_risk_ml(indicators: dict):
    """
    Runs ML model inference on the extracted project indicators.
    Returns:
        dict: ML predictions, probabilities, and confidence.
    """
    budget_model, schedule_model = load_ml_models()
    if not budget_model or not schedule_model:
        return None

    # Construct input DataFrame with exact features
    p_type_road = 1.0 if indicators['project']['type'] == 'Road' else 0.0
    
    input_df = pd.DataFrame([{
        'project_type_road': p_type_road,
        'budget_utilization': float(indicators['budget_utilization']),
        'elapsed_ratio': float(indicators['elapsed_ratio']),
        'planned_progress': float(indicators['planned_progress']),
        'actual_progress': float(indicators['actual_progress']),
        'progress_variance': float(indicators['progress_variance']),
        'cost_performance_index': float(indicators['cpi']),
        'schedule_performance_index': float(indicators['spi']),
        'burn_rate_ratio': float(indicators['burn_rate_ratio']),
        'overdue_task_count': int(indicators['overdue_tasks']),
        'overdue_task_ratio': float(indicators['overdue_ratio'])
    }])[FEATURE_COLS]

    try:
        # Budget model prediction
        b_pred = budget_model.predict(input_df)[0]
        b_probs = budget_model.predict_proba(input_df)[0]
        b_classes = list(budget_model.classes_)
        b_conf = round(float(np.max(b_probs)) * 100, 1)

        # Schedule model prediction
        s_pred = schedule_model.predict(input_df)[0]
        s_probs = schedule_model.predict_proba(input_df)[0]
        s_classes = list(schedule_model.classes_)
        s_conf = round(float(np.max(s_probs)) * 100, 1)

        return {
            'ml_available': True,
            'budget_risk': str(b_pred),
            'budget_confidence': b_conf,
            'budget_probabilities': {cls: round(float(prob) * 100, 1) for cls, prob in zip(b_classes, b_probs)},
            'schedule_risk': str(s_pred),
            'schedule_confidence': s_conf,
            'schedule_probabilities': {cls: round(float(prob) * 100, 1) for cls, prob in zip(s_classes, s_probs)},
            'algorithm': 'Random Forest Classifier (scikit-learn)'
        }
    except Exception as e:
        current_app.logger.warning(f"Inference error: {e}")
        return None
