"""
Database Layer for MySQL Parameterized Access
AI-Powered Road and Dam Construction Project Management System
"""

import mysql.connector
from mysql.connector import Error, pooling
from flask import current_app, g


_pool = None


def get_db_pool():
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name=current_app.config.get('DB_POOL_NAME', 'road_dam_pool'),
            pool_size=current_app.config.get('DB_POOL_SIZE', 5),
            pool_reset_session=True,
            host=current_app.config.get('DB_HOST', 'localhost'),
            port=current_app.config.get('DB_PORT', 3306),
            user=current_app.config.get('DB_USER', 'root'),
            password=current_app.config.get('DB_PASSWORD', 'khan2566'),
            database=current_app.config.get('DB_NAME', 'road_dam_db'),
            charset='utf8mb4',
            use_unicode=True,
            autocommit=False
        )
    return _pool


def get_db():
    """Get or create request-scoped MySQL connection."""
    if 'db_conn' not in g:
        try:
            pool = get_db_pool()
            g.db_conn = pool.get_connection()
        except Error:
            # Fallback to direct connection if pooling exhausted or unavailable
            g.db_conn = mysql.connector.connect(
                host=current_app.config.get('DB_HOST', 'localhost'),
                port=current_app.config.get('DB_PORT', 3306),
                user=current_app.config.get('DB_USER', 'root'),
                password=current_app.config.get('DB_PASSWORD', 'khan2566'),
                database=current_app.config.get('DB_NAME', 'road_dam_db'),
                charset='utf8mb4',
                use_unicode=True,
                autocommit=False
            )
    return g.db_conn


def close_db(e=None):
    """Close request-scoped database connection."""
    conn = g.pop('db_conn', None)
    if conn is not None and conn.is_connected():
        conn.close()


def query_all(query, params=None):
    """Execute a parameterized SELECT query and return all rows as list of dicts."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(query, params or ())
        rows = cursor.fetchall()
        return rows
    finally:
        cursor.close()


def query_one(query, params=None):
    """Execute a parameterized SELECT query and return a single row as dict or None."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(query, params or ())
        row = cursor.fetchone()
        return row
    finally:
        cursor.close()


def execute_query(query, params=None, commit=True):
    """Execute a parameterized INSERT, UPDATE, or DELETE query."""
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(query, params or ())
        last_id = cursor.lastrowid
        rowcount = cursor.rowcount
        if commit:
            conn.commit()
        return {'lastrowid': last_id, 'rowcount': rowcount}
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()


def execute_many(query, seq_of_params, commit=True):
    """Execute parameterized query with multiple parameter sets."""
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.executemany(query, seq_of_params)
        rowcount = cursor.rowcount
        if commit:
            conn.commit()
        return {'rowcount': rowcount}
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()


def test_connection(app):
    """Utility to test database connectivity at startup."""
    with app.app_context():
        try:
            row = query_one("SELECT 1 AS alive, DATABASE() AS db_name;")
            return row and row.get('alive') == 1
        except Exception as e:
            app.logger.error(f"Database connection error: {e}")
            return False
