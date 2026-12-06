"""
Hand-Calculated Construction Management Metric Tests
BS Computer Science FYP - Zimran Ahmad
"""

import pytest
from decimal import Decimal


def test_budget_calculations():
    approved_budget = Decimal('85000000.00')
    recorded_expenses = [
        Decimal('1850000.00'),
        Decimal('9400000.00'),
        Decimal('16200000.00'),
        Decimal('8100000.00'),
        Decimal('6800000.00'),
        Decimal('12500000.00')
    ]

    total_spent = sum(recorded_expenses)
    # Expected hand-calculated: 54,850,000.00
    assert total_spent == Decimal('54850000.00')

    remaining_budget = approved_budget - total_spent
    # Expected hand-calculated: 30,150,000.00
    assert remaining_budget == Decimal('30150000.00')

    utilization_pct = round((total_spent / approved_budget * 100), 2)
    # Expected: 64.53%
    assert utilization_pct == Decimal('64.53')


def test_earned_value_metrics():
    """
    Test Earned Value Management (EVM) metrics against hand-calculated values.
    Project: Budget = 100M, Planned Prog = 60%, Actual Prog = 45%, Spent = 70M.
    """
    budget = 100_000_000.0
    actual_prog = 45.0
    planned_prog = 60.0
    spent = 70_000_000.0

    # EV = Budget * Actual Progress
    earned_value = budget * (actual_prog / 100.0)
    assert earned_value == 45_000_000.0

    # PV = Budget * Planned Progress
    planned_value = budget * (planned_prog / 100.0)
    assert planned_value == 60_000_000.0

    # CPI = EV / AC = 45M / 70M = 0.643 (severe overrun)
    cpi = round(earned_value / spent, 3)
    assert cpi == 0.643

    # SPI = EV / PV = 45M / 60M = 0.750 (severe delay)
    spi = round(earned_value / planned_value, 3)
    assert spi == 0.750

    # Progress Variance = Actual - Planned = -15.0%
    variance = actual_prog - planned_prog
    assert variance == -15.0


def test_inventory_stock_logic():
    initial_stock = Decimal('340.00')
    min_threshold = Decimal('1000.00')

    # Initial stock is below threshold
    assert initial_stock <= min_threshold

    # Stock in delivery of 800 bags
    delivered = Decimal('800.00')
    new_stock = initial_stock + delivered
    assert new_stock == Decimal('1140.00')
    assert new_stock > min_threshold  # Alert cleared

    # Stock out consumption of 300 bags
    consumed = Decimal('300.00')
    assert consumed <= new_stock
    final_stock = new_stock - consumed
    assert final_stock == Decimal('840.00')
    assert final_stock <= min_threshold  # Alert re-triggered
