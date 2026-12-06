"""
Machine Learning Training and Evaluation Script for Construction Risk Models
BS Computer Science Final Year Project - Zimran Ahmad
University of Peshawar / GPCL

Trains Random Forest Classifiers on construction indicators to predict:
1. Budget Overrun Risk (Low, Medium, High)
2. Schedule Delay Risk (Low, Medium, High)

Evaluates precision, recall, f1-score, and confusion matrix honestly.
"""

import os
import json
import joblib
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score, precision_recall_fscore_support


FEATURE_COLS = [
    'project_type_road',      # 1 if Road, 0 if Dam
    'budget_utilization',     # % of budget spent
    'elapsed_ratio',          # time elapsed / total planned duration
    'planned_progress',       # planned completion %
    'actual_progress',        # actual completion %
    'progress_variance',      # actual - planned %
    'cost_performance_index', # CPI = EV / AC
    'schedule_performance_index', # SPI = EV / PV
    'burn_rate_ratio',        # utilization / elapsed
    'overdue_task_count',     # number of overdue tasks
    'overdue_task_ratio'      # overdue / total tasks
]

CLASSES = ['Low', 'Medium', 'High']


def preprocess_data(csv_path):
    df = pd.read_csv(csv_path)
    
    # Binary encode project type: Road=1, Dam=0
    df['project_type_road'] = (df['project_type'] == 'Road').astype(float)
    
    X = df[FEATURE_COLS].copy()
    y_budget = df['budget_risk_level'].copy()
    y_schedule = df['schedule_risk_level'].copy()
    
    return X, y_budget, y_schedule


def train_and_evaluate():
    base_dir = os.path.dirname(__file__)
    data_path = os.path.join(base_dir, 'data', 'construction_risk_dataset.csv')
    model_dir = os.path.join(base_dir, 'models')
    os.makedirs(model_dir, exist_ok=True)
    
    print(f"Loading dataset from: {data_path}")
    X, y_budget, y_schedule = preprocess_data(data_path)
    print(f"Dataset shape: {X.shape}")
    
    # Train / Test split (80/20) with stratification
    X_train_b, X_test_b, y_train_b, y_test_b = train_test_split(
        X, y_budget, test_size=0.20, random_state=42, stratify=y_budget
    )
    
    X_train_s, X_test_s, y_train_s, y_test_s = train_test_split(
        X, y_schedule, test_size=0.20, random_state=42, stratify=y_schedule
    )
    
    # 1. Train Budget Overrun Risk Model
    print("\n" + "=" * 50)
    print("Training Budget-Overrun Risk Model (Random Forest)...")
    budget_model = RandomForestClassifier(
        n_estimators=120,
        max_depth=7,
        min_samples_split=4,
        random_state=42
    )
    budget_model.fit(X_train_b, y_train_b)
    
    y_pred_b = budget_model.predict(X_test_b)
    acc_b = accuracy_score(y_test_b, y_pred_b)
    prec_b, rec_b, f1_b, _ = precision_recall_fscore_support(y_test_b, y_pred_b, average='weighted')
    cm_b = confusion_matrix(y_test_b, y_pred_b, labels=CLASSES).tolist()
    report_b = classification_report(y_test_b, y_pred_b, labels=CLASSES, output_dict=True)
    
    print(f"Budget Model Accuracy: {acc_b:.4f}")
    print(f"Budget Model Weighted F1-Score: {f1_b:.4f}")
    print("Confusion Matrix:\n", confusion_matrix(y_test_b, y_pred_b, labels=CLASSES))
    
    # Feature importances
    budget_importances = dict(zip(FEATURE_COLS, [round(float(val), 4) for val in budget_model.feature_importances_]))
    
    # 2. Train Schedule Delay Risk Model
    print("\n" + "=" * 50)
    print("Training Schedule-Delay Risk Model (Random Forest)...")
    schedule_model = RandomForestClassifier(
        n_estimators=120,
        max_depth=7,
        min_samples_split=4,
        random_state=42
    )
    schedule_model.fit(X_train_s, y_train_s)
    
    y_pred_s = schedule_model.predict(X_test_s)
    acc_s = accuracy_score(y_test_s, y_pred_s)
    prec_s, rec_s, f1_s, _ = precision_recall_fscore_support(y_test_s, y_pred_s, average='weighted')
    cm_s = confusion_matrix(y_test_s, y_pred_s, labels=CLASSES).tolist()
    report_s = classification_report(y_test_s, y_pred_s, labels=CLASSES, output_dict=True)
    
    print(f"Schedule Model Accuracy: {acc_s:.4f}")
    print(f"Schedule Model Weighted F1-Score: {f1_s:.4f}")
    print("Confusion Matrix:\n", confusion_matrix(y_test_s, y_pred_s, labels=CLASSES))
    
    schedule_importances = dict(zip(FEATURE_COLS, [round(float(val), 4) for val in schedule_model.feature_importances_]))
    
    # 3. Save Models to Disk
    budget_model_path = os.path.join(model_dir, 'budget_risk_model.joblib')
    schedule_model_path = os.path.join(model_dir, 'schedule_risk_model.joblib')
    joblib.dump(budget_model, budget_model_path)
    joblib.dump(schedule_model, schedule_model_path)
    print(f"\nModels saved to:\n  - {budget_model_path}\n  - {schedule_model_path}")
    
    # 4. Save Metrics & Metadata for transparent FYP display
    metrics_data = {
        'metadata': {
            'author': 'Zimran Ahmad (FYP BS Computer Science)',
            'training_samples': int(len(X_train_b)),
            'test_samples': int(len(X_test_b)),
            'dataset_source': 'Synthetic Civil Engineering Benchmark Dataset (Roads & Dams)',
            'algorithm': 'Random Forest Classifier (scikit-learn)',
            'classes': CLASSES,
            'features': FEATURE_COLS
        },
        'budget_risk_model': {
            'accuracy': round(float(acc_b), 4),
            'precision_weighted': round(float(prec_b), 4),
            'recall_weighted': round(float(rec_b), 4),
            'f1_score_weighted': round(float(f1_b), 4),
            'confusion_matrix': cm_b,
            'classification_report': report_b,
            'feature_importances': budget_importances
        },
        'schedule_risk_model': {
            'accuracy': round(float(acc_s), 4),
            'precision_weighted': round(float(prec_s), 4),
            'recall_weighted': round(float(rec_s), 4),
            'f1_score_weighted': round(float(f1_s), 4),
            'confusion_matrix': cm_s,
            'classification_report': report_s,
            'feature_importances': schedule_importances
        }
    }
    
    metrics_path = os.path.join(model_dir, 'model_metrics.json')
    with open(metrics_path, 'w', encoding='utf-8') as f:
        json.dump(metrics_data, f, indent=4)
    print(f"Evaluation metrics recorded to: {metrics_path}")


if __name__ == '__main__':
    train_and_evaluate()
