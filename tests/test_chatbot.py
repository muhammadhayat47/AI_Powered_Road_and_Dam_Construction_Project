"""
Controlled Construction Assistant Chatbot Tests
BS Computer Science FYP - Zimran Ahmad
"""

import pytest
from app import create_app
from app.chatbot.assistant import process_chat_message


@pytest.fixture
def app_ctx():
    app = create_app('testing')
    with app.app_context():
        yield app


def test_budget_inquiry(app_ctx):
    res = process_chat_message("What is the remaining budget?")
    assert res['intent'] == 'budget'
    assert "Financial Summary" in res['reply'] or "PKR" in res['reply']


def test_overdue_tasks_inquiry(app_ctx):
    res = process_chat_message("Which tasks are overdue?")
    assert res['intent'] == 'overdue_tasks'
    assert "Overdue" in res['reply'] or "No overdue" in res['reply']


def test_low_stock_inquiry(app_ctx):
    res = process_chat_message("Which materials are below minimum stock?")
    assert res['intent'] == 'low_stock'
    assert "Low-Stock" in res['reply'] or "Optimal" in res['reply']


def test_specific_project_mention(app_ctx):
    from app.db import query_one
    project = query_one("SELECT name FROM projects ORDER BY id ASC LIMIT 1")
    project_name = project['name'] if project else "Karakoram Highway"
    res = process_chat_message(f"What is the budget for {project_name}?")
    assert res['intent'] == 'budget'
    assert project_name in res['reply']


def test_help_inquiry(app_ctx):
    res = process_chat_message("Help, what can you do?")
    assert res['intent'] == 'help'
    assert "Capabilities" in res['reply'] or "Support" in res['reply']


def test_fallback_out_of_scope(app_ctx):
    res = process_chat_message("Tell me the weather in Paris tomorrow")
    assert res['intent'] == 'fallback'
    assert "specifically designed" in res['reply'] or "not recognize" in res['reply']


def test_sql_injection_safety(app_ctx):
    # Malicious injection attempt in natural language
    nasty_input = "Show me budget '; DROP TABLE users; --"
    res = process_chat_message(nasty_input)
    # The assistant routes through parameterized function or fallback without executing arbitrary SQL
    assert res is not None
    assert isinstance(res['reply'], str)


def test_workforce_summary_inquiry(app_ctx):
    res = process_chat_message("How many workers do we have?")
    assert res['intent'] == 'workforce_summary'
    assert "Workforce & Personnel Summary" in res['reply']


def test_roman_urdu_workforce_inquiry(app_ctx):
    res = process_chat_message("Site par kitne labour hain?")
    assert res['intent'] == 'workforce_summary'
    assert "Workforce & Personnel Summary" in res['reply']


def test_attendance_inquiry(app_ctx):
    res = process_chat_message("Show daily attendance record")
    assert res['intent'] == 'attendance'
    assert "Attendance" in res['reply']


def test_designations_inquiry(app_ctx):
    res = process_chat_message("List available designations and roles")
    assert res['intent'] == 'designations'
    assert "Designations & Roles" in res['reply']


def test_personnel_lookup_masked_for_non_admin(app_ctx):
    # Lookup as non-admin: must mask CNIC and not leak sensitive data
    res = process_chat_message("Find worker Hashir", user_role="Site Supervisor")
    assert res['intent'] == 'personnel_lookup'
    assert "Hashir" in res['reply']
    # If CNIC exists, it must be masked
    assert "Masked for privacy" in res['reply'] or "—" in res['reply']


def test_direct_project_overview_and_portfolio(app_ctx):
    res = process_chat_message("Tell me about all projects")
    assert res['intent'] == 'portfolio_overview'
    assert "Portfolio Overview" in res['reply']

    from app.db import query_one
    proj = query_one("SELECT name FROM projects ORDER BY id ASC LIMIT 1")
    if proj:
        res_one = process_chat_message(f"Tell me about {proj['name']}")
        assert res_one['intent'] == 'project_overview'
        assert proj['name'] in res_one['reply']


def test_direct_suppliers_po_expenses_inventory(app_ctx):
    res_sup = process_chat_message("Show suppliers")
    assert res_sup['intent'] == 'suppliers'
    assert "Suppliers & Vendors" in res_sup['reply']

    res_po = process_chat_message("How many purchase orders do we have?")
    assert res_po['intent'] == 'procurement'
    assert "Purchase Orders" in res_po['reply']

    res_exp = process_chat_message("Show recent expenses")
    assert res_exp['intent'] == 'expenses'
    assert "Expense Summary" in res_exp['reply']

    res_inv = process_chat_message("Show inventory")
    assert res_inv['intent'] == 'inventory_overview'
    assert "Material Inventory Overview" in res_inv['reply']


