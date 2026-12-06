"""
AI-Based Construction Risk Engine and ML Inference Tests
BS Computer Science FYP - Zimran Ahmad
"""

import pytest
from app import create_app
from app.risk.engine import calculate_project_risk_baseline
from app.risk.ml_predictor import predict_project_risk_ml, load_ml_models


@pytest.fixture
def app_ctx():
    app = create_app('testing')
    with app.app_context():
        yield app


def test_baseline_risk_calculation(app_ctx):
    # Test project 1 (Karakoram Highway)
    res = calculate_project_risk_baseline(1)
    assert res is not None
    assert 'budget_risk_level' in res
    assert 'schedule_risk_level' in res
    assert 'overall_risk_level' in res
    assert 'cpi' in res
    assert 'spi' in res
    assert res['budget_risk_level'] in ['Low', 'Medium', 'High']


def test_delayed_project_risk_detection(app_ctx):
    # Test project 2 (Indus Highway - known troubled project with overdue tasks)
    res = calculate_project_risk_baseline(2)
    assert res is not None
    assert res['overdue_tasks'] > 0
    assert res['overall_risk_level'] in ['High', 'Medium']
    # Check that factors explain the overrun and delay
    assert len(res['budget_factors']) > 0
    assert len(res['schedule_factors']) > 0


def test_ml_model_loading_and_inference(app_ctx):
    # Test loading scikit-learn models
    b_model, s_model = load_ml_models()
    assert b_model is not None
    assert s_model is not None

    # Test running inference on indicators dict
    baseline = calculate_project_risk_baseline(1)
    ml_result = predict_project_risk_ml(baseline)

    assert ml_result is not None
    assert ml_result['ml_available'] is True
    assert ml_result['budget_risk'] in ['Low', 'Medium', 'High']
    assert ml_result['schedule_risk'] in ['Low', 'Medium', 'High']
    assert 0 <= ml_result['budget_confidence'] <= 100
