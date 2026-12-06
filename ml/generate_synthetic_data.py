"""
Synthetic Construction Project Dataset Generator for AI/ML Risk Modeling
BS Computer Science Final Year Project - Zimran Ahmad
University of Peshawar / GPCL

NOTICE: This script generates a synthetic dataset simulating civil construction indicators
(specifically for Road and Dam infrastructure projects) for training and evaluating
scikit-learn classification models. In accordance with academic honesty standards,
this data is synthetic and used strictly for demonstrating machine learning workflows.
"""

import os
import numpy as np
import pandas as pd

np.random.seed(42)

def generate_construction_dataset(num_samples=1200):
    records = []
    
    project_types = ['Road', 'Dam']
    
    for i in range(num_samples):
        p_type = np.random.choice(project_types, p=[0.55, 0.45])
        
        # Budget in PKR (Road: 40M - 180M, Dam: 80M - 350M)
        if p_type == 'Road':
            budget = np.random.uniform(40_000_000, 180_000_000)
            planned_duration_days = np.random.randint(180, 730)
            road_length_km = np.random.uniform(15.0, 90.0)
            dam_capacity_mcm = 0.0
        else:
            budget = np.random.uniform(80_000_000, 350_000_000)
            planned_duration_days = np.random.randint(360, 1460)
            road_length_km = 0.0
            dam_capacity_mcm = np.random.uniform(50.0, 1500.0)
            
        # Schedule elapsed ratio (0.05 to 1.0)
        elapsed_ratio = np.random.uniform(0.08, 0.98)
        
        # Planned progress normally tracks elapsed time with some noise
        planned_prog = min(100.0, max(5.0, elapsed_ratio * 100.0 + np.random.normal(0, 5)))
        
        # Efficiency profile: 60% on track, 25% delayed/overrun, 15% accelerated
        profile = np.random.choice(['healthy', 'troubled', 'ahead'], p=[0.58, 0.28, 0.14])
        
        if profile == 'healthy':
            actual_prog = min(100.0, max(0.0, planned_prog + np.random.uniform(-6, 4)))
            # Budget utilization matches progress reasonably well
            utilization = min(1.2, max(0.05, (actual_prog / 100.0) * np.random.uniform(0.92, 1.10)))
            overdue_task_ratio = np.random.uniform(0.0, 0.15)
            overdue_task_count = int(np.random.poisson(0.8))
        elif profile == 'troubled':
            # Severe lag in actual progress
            actual_prog = min(100.0, max(0.0, planned_prog - np.random.uniform(12, 35)))
            # High expenditure despite low progress
            utilization = min(1.4, max(0.15, (planned_prog / 100.0) * np.random.uniform(1.15, 1.45)))
            overdue_task_ratio = np.random.uniform(0.20, 0.65)
            overdue_task_count = int(np.random.poisson(4.5))
        else: # ahead
            actual_prog = min(100.0, max(0.0, planned_prog + np.random.uniform(4, 15)))
            utilization = min(1.0, max(0.05, (actual_prog / 100.0) * np.random.uniform(0.85, 0.98)))
            overdue_task_ratio = np.random.uniform(0.0, 0.08)
            overdue_task_count = 0

        actual_spent = budget * utilization
        earned_value = budget * (actual_prog / 100.0)
        planned_value = budget * (planned_prog / 100.0)
        
        progress_variance = round(actual_prog - planned_prog, 2)
        
        # Earned Value Management Metrics
        cpi = (earned_value / actual_spent) if actual_spent > 0 else 1.0
        cpi = round(min(2.5, max(0.1, cpi)), 3)
        
        spi = (earned_value / planned_value) if planned_value > 0 else 1.0
        spi = round(min(2.5, max(0.1, spi)), 3)
        
        burn_rate_ratio = round((utilization / elapsed_ratio), 3) if elapsed_ratio > 0 else 1.0
        
        # Ground-truth categorization for Budget Risk
        # Based on Earned Value Theory and Cost Overrun indices:
        if cpi < 0.82 or (utilization > 0.85 and actual_prog < 65) or burn_rate_ratio > 1.30:
            budget_risk = 'High'
        elif cpi < 0.95 or burn_rate_ratio > 1.08 or (utilization - (actual_prog / 100.0)) > 0.12:
            budget_risk = 'Medium'
        else:
            budget_risk = 'Low'
            
        # Ground-truth categorization for Schedule Delay Risk
        # Based on SPI, progress variance, and overdue tasks:
        if spi < 0.80 or progress_variance < -15.0 or overdue_task_ratio > 0.25 or overdue_task_count >= 3:
            schedule_risk = 'High'
        elif spi < 0.93 or progress_variance < -6.0 or overdue_task_ratio > 0.10 or overdue_task_count >= 1:
            schedule_risk = 'Medium'
        else:
            schedule_risk = 'Low'
            
        records.append({
            'project_type': p_type,
            'approved_budget': round(budget, 2),
            'road_length_km': round(road_length_km, 2),
            'dam_capacity_mcm': round(dam_capacity_mcm, 2),
            'planned_duration_days': planned_duration_days,
            'elapsed_ratio': round(elapsed_ratio, 3),
            'planned_progress': round(planned_prog, 2),
            'actual_progress': round(actual_prog, 2),
            'progress_variance': progress_variance,
            'budget_utilization': round(utilization * 100, 2),
            'cost_performance_index': cpi,
            'schedule_performance_index': spi,
            'burn_rate_ratio': burn_rate_ratio,
            'overdue_task_count': overdue_task_count,
            'overdue_task_ratio': round(overdue_task_ratio, 3),
            'budget_risk_level': budget_risk,
            'schedule_risk_level': schedule_risk
        })

    df = pd.DataFrame(records)
    return df

if __name__ == '__main__':
    data_dir = os.path.join(os.path.dirname(__file__), 'data')
    os.makedirs(data_dir, exist_ok=True)
    out_csv = os.path.join(data_dir, 'construction_risk_dataset.csv')
    
    print("Generating synthetic construction risk dataset...")
    df = generate_construction_dataset(num_samples=1200)
    df.to_csv(out_csv, index=False)
    print(f"Dataset successfully created with {len(df)} samples.")
    print(f"Saved to: {out_csv}")
    print("\nBudget Risk Distribution:\n", df['budget_risk_level'].value_counts(normalize=True))
    print("\nSchedule Risk Distribution:\n", df['schedule_risk_level'].value_counts(normalize=True))
