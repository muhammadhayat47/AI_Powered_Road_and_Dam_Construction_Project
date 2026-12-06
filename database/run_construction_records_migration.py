"""
Safe, Idempotent Database Migration: Construction Records & Supply Chain
InfraOps AI - Construction Management System
"""

import os
import sys

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.db import query_all, query_one, execute_query


def run_migration():
    app = create_app()
    with app.app_context():
        print("Checking existing tables in database...")
        tables = query_all("SHOW TABLES;")
        table_names = {list(t.values())[0] for t in tables}
        print(f"Current tables: {sorted(list(table_names))}")

        sql_file = os.path.join(os.path.dirname(__file__), 'migrate_construction_records.sql')
        with open(sql_file, 'r', encoding='utf-8') as f:
            content = f.read()

        # Remove single-line comments first
        clean_lines = []
        for line in content.splitlines():
            stripped = line.strip()
            if not stripped.startswith('--'):
                clean_lines.append(line)
        full_sql = "\n".join(clean_lines)

        # Split into individual statements
        statements = [stmt.strip() for stmt in full_sql.split(';') if stmt.strip()]

        for stmt in statements:
            first_line = stmt.splitlines()[0]
            print(f"Executing DDL: {first_line[:60]}...")
            execute_query(stmt)

        # Verify tables created
        updated_tables = query_all("SHOW TABLES;")
        all_tables = {list(t.values())[0] for t in updated_tables}
        expected = {
            'suppliers', 'equipment', 'fuel_records', 'purchase_orders',
            'purchase_order_items', 'goods_receipts', 'goods_receipt_items',
            'supplier_invoices', 'supplier_payments', 'maintenance_records'
        }
        missing = expected - all_tables
        if missing:
            print(f"WARNING: Missing tables: {missing}")
        else:
            print("SUCCESS: All 10 new construction record tables exist and are verified.")

        # Seed initial realistic suppliers if table is empty
        sup_count = query_one("SELECT COUNT(*) as cnt FROM suppliers;")
        if sup_count and sup_count['cnt'] == 0:
            print("Seeding initial realistic suppliers...")
            seed_suppliers = [
                ('SUP-0001', 'Pakistan State Oil (PSO) Bulk Fuel', 'Tariq Mehmood', '+92-300-5551234', 'bulk.fuel@pso.com.pk', 'PSO House, Khayaban-e-Iqbal, Clifton, Karachi', 'Fuel & Lubricants', 'NTN-0786123-1', 'Net 30', 'Habib Bank Limited, A/C: 00427900123403'),
                ('SUP-0002', 'Bestway Cement Northern Region', 'Muhammad Asif', '+92-333-5123456', 'sales.north@bestway.com.pk', 'Bestway Building, 19 College Road, F-7/2, Islamabad', 'Raw Materials & Cement', 'NTN-1234567-8', 'Net 15', 'Meezan Bank Ltd, A/C: 01020103456789'),
                ('SUP-0003', 'Mughal Iron & Steel Industries', 'Hamza Mughal', '+92-321-4447890', 'orders@mughalsteel.com', '17-G, Gulberg II, Lahore', 'Steel & Rebar', 'NTN-8901234-5', 'Net 30', 'Bank Alfalah Ltd, A/C: 00231005678901'),
                ('SUP-0004', 'Allied Engineering & Heavy Equipment (CAT)', 'Kashif Abbasi', '+92-300-8889900', 'kashif.abbasi@allied-cat.com.pk', '21/42 D.H.A Phase 1, Ring Road, Peshawar', 'Equipment & Machinery', 'NTN-4567890-2', 'Net 30', 'Standard Chartered, A/C: 010023456701'),
                ('SUP-0005', 'Indus Asphalt & Bitumen Traders', 'Shahid Afridi', '+92-345-9988776', 'sales@indusasphalt.pk', 'Plot 45, Industrial Estate, Hayatabad, Peshawar', 'Bitumen & Paving', 'NTN-6789012-3', 'Net 15', 'United Bank Ltd, A/C: 09872345671234'),
            ]
            for s in seed_suppliers:
                execute_query(
                    """INSERT INTO suppliers
                       (supplier_code, name, contact_person, phone, email, address, category, tax_number, payment_terms, bank_details)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    s
                )
            print(f"Seeded {len(seed_suppliers)} suppliers.")

        # Seed initial realistic equipment if table is empty
        eq_count = query_one("SELECT COUNT(*) as cnt FROM equipment;")
        if eq_count and eq_count['cnt'] == 0:
            print("Seeding initial realistic construction equipment...")
            seed_equipment = [
                ('EQ-EXC-001', 'CAT 320D Hydraulic Excavator', 'Excavator', 'CAT320D-PK-9812', 'KPK-EX-4412', 'Caterpillar 320D 2022', 1, None, '2022-03-15', 38500000.00, 2450.0, 'Hours', 'Diesel', '2026-11-20', 'Assigned', 'Main heavy excavation machine for Karakoram Highway'),
                ('EQ-DOZ-001', 'Komatsu D85ESS-2 Crawler Bulldozer', 'Bulldozer', 'KOM-D85-7761', 'KPK-DZ-1109', 'Komatsu D85ESS 2021', 1, None, '2021-08-10', 42000000.00, 3120.0, 'Hours', 'Diesel', '2026-12-05', 'Assigned', 'Heavy earthmoving and slope clearance at Section 4'),
                ('EQ-TRK-001', 'Hino 700 Heavy Tipper Dump Truck 25T', 'Dump Truck', 'HINO-700-0932', 'Peshawar-C-8812', 'Hino 700 Series 6x4', 2, None, '2023-01-20', 18500000.00, 48200.0, 'Km', 'Diesel', '2026-11-15', 'Assigned', 'Dualization rock and aggregate hauling'),
                ('EQ-GRD-001', 'CAT 140K Motor Grader', 'Motor Grader', 'CAT-140K-5541', 'KPK-GR-3321', 'Caterpillar 140K 2022', 2, None, '2022-06-12', 29000000.00, 1890.0, 'Hours', 'Diesel', '2026-11-30', 'Assigned', 'Sub-base levelling and crown forming'),
                ('EQ-CRN-001', 'SANY STC500 50-Ton Truck Crane', 'Crane', 'SANY-STC500-221', 'LHR-CR-7766', 'SANY STC500 2023', 4, None, '2023-05-18', 55000000.00, 1420.0, 'Hours', 'Diesel', '2026-11-25', 'Assigned', 'Dam powerhouse turbine and spillway gate installation'),
                ('EQ-ROL-001', 'Dynapac CA302D Soil Compactor Roller', 'Roller / Compactor', 'DYNA-CA302-881', 'KPK-RL-5521', 'Dynapac CA302D 2022', 3, None, '2022-09-04', 16000000.00, 2180.0, 'Hours', 'Diesel', '2026-12-15', 'Available', 'Expressway embankment compaction roller'),
            ]
            for eq in seed_equipment:
                execute_query(
                    """INSERT INTO equipment
                       (equipment_code, name, type, serial_number, registration_no, make_model,
                        project_id, operator_id, purchase_date, purchase_cost, current_meter_reading,
                        meter_unit, fuel_type, maintenance_due_date, status, notes)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    eq
                )
            print(f"Seeded {len(seed_equipment)} equipment items.")

        print("Migration and initial setup completed successfully.")


if __name__ == '__main__':
    run_migration()
