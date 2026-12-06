"""
Safe, Idempotent Database Migration: Identity Fields for Personnel
InfraOps AI - Construction Management System
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.db import query_all, execute_query


def run_migration():
    app = create_app()
    with app.app_context():
        print("Checking existing columns in 'personnel' table...")
        columns_info = query_all("SHOW COLUMNS FROM personnel;")
        existing_cols = {col['Field'] for col in columns_info}
        print(f"Existing columns: {sorted(list(existing_cols))}")

        # Check and add columns
        to_add = []
        if 'cnic' not in existing_cols:
            to_add.append("ADD COLUMN cnic VARCHAR(15) NULL AFTER emergency_contact")
        if 'passport_number' not in existing_cols:
            to_add.append("ADD COLUMN passport_number VARCHAR(20) NULL AFTER cnic")
        if 'passport_expiry' not in existing_cols:
            to_add.append("ADD COLUMN passport_expiry DATE NULL AFTER passport_number")
        if 'nationality' not in existing_cols:
            to_add.append("ADD COLUMN nationality VARCHAR(50) NULL DEFAULT 'Pakistani' AFTER passport_expiry")

        if to_add:
            stmt = "ALTER TABLE personnel " + ", ".join(to_add)
            print(f"Executing: {stmt}")
            execute_query(stmt)
            print("Added missing identity columns successfully.")
        else:
            print("All identity columns already exist.")

        # Check and add unique indexes
        index_info = query_all("SHOW INDEX FROM personnel;")
        existing_indexes = {idx['Key_name'] for idx in index_info}

        if 'uq_personnel_cnic' not in existing_indexes:
            print("Adding unique index: uq_personnel_cnic")
            execute_query("ALTER TABLE personnel ADD UNIQUE KEY uq_personnel_cnic (cnic);")
            print("Created uq_personnel_cnic.")

        if 'uq_personnel_passport' not in existing_indexes:
            print("Adding unique index: uq_personnel_passport")
            execute_query("ALTER TABLE personnel ADD UNIQUE KEY uq_personnel_passport (passport_number);")
            print("Created uq_personnel_passport.")

        # Final verification
        updated_cols = query_all("SHOW COLUMNS FROM personnel;")
        print("Updated columns:")
        for col in updated_cols:
            if col['Field'] in {'cnic', 'passport_number', 'passport_expiry', 'nationality'}:
                print(f"  - {col['Field']}: {col['Type']} (Null={col['Null']}, Default={col['Default']})")

        print("Migration complete and verified.")


if __name__ == '__main__':
    run_migration()
