"""
Database Seeding and Setup Script
AI-Powered Road and Dam Construction Project Management System
Author: Zimran Ahmad - University of Peshawar / GPCL FYP
"""

import os
import sys
import mysql.connector
from dotenv import load_dotenv

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_PORT = int(os.getenv('DB_PORT', 3306))
DB_USER = os.getenv('DB_USER', 'root')
DB_PASSWORD = os.getenv('DB_PASSWORD', 'khan2566')
DB_NAME = os.getenv('DB_NAME', 'road_dam_db')


def run_sql_file(cursor, file_path):
    print(f"Executing: {os.path.basename(file_path)}...")
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Split commands by semicolon, taking care of multiline blocks
    statements = []
    current = []
    in_comment = False

    for line in content.splitlines():
        trimmed = line.strip()
        if not trimmed or trimmed.startswith('--') or trimmed.startswith('/*'):
            continue
        current.append(line)
        if trimmed.endswith(';'):
            stmt = '\n'.join(current).strip()
            if stmt:
                # remove trailing semicolon for mysql connector execution
                if stmt.endswith(';'):
                    stmt = stmt[:-1]
                statements.append(stmt)
            current = []

    for stmt in statements:
        if stmt.strip():
            cursor.execute(stmt)


def seed_database():
    print("=" * 65)
    print("AI-Powered Road and Dam Construction Project Management System")
    print("Database Initializer and Data Seeder")
    print("=" * 65)
    print(f"Connecting to MySQL at {DB_HOST}:{DB_PORT} as '{DB_USER}'...")

    try:
        # Step 1: Connect to server without specific DB to create DB if needed
        conn = mysql.connector.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD
        )
        cursor = conn.cursor()

        print(f"Creating database '{DB_NAME}' if not exists...")
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
        cursor.execute(f"USE `{DB_NAME}`;")

        # Step 2: Execute schema.sql
        base_dir = os.path.dirname(__file__)
        schema_path = os.path.join(base_dir, 'schema.sql')
        sample_path = os.path.join(base_dir, 'sample_data.sql')

        run_sql_file(cursor, schema_path)
        print("Schema created successfully.")

        # Step 3: Execute sample_data.sql
        run_sql_file(cursor, sample_path)
        conn.commit()
        print("Sample data populated successfully.")

        # Step 4: Verify record counts
        tables = ['users', 'projects', 'tasks', 'expenses', 'materials', 'material_transactions', 'risk_assessments']
        print("\n--- Database Verification Counts ---")
        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM `{table}`;")
            count = cursor.fetchone()[0]
            print(f"  * Table '{table}': {count} records")

        cursor.close()
        conn.close()
        print("\n[SUCCESS] Database initialization completed without errors!")
        return True

    except mysql.connector.Error as err:
        print(f"\n[ERROR] MySQL Error: {err}")
        return False
    except Exception as ex:
        print(f"\n[ERROR] Unexpected error: {ex}")
        return False


if __name__ == '__main__':
    success = seed_database()
    sys.exit(0 if success else 1)
