"""
Flask Application Factory
AI-Powered Road and Dam Construction Project Management System
BS Computer Science FYP - Zimran Ahmad
University of Peshawar / GPCL
"""

import os
from datetime import datetime, date
from decimal import Decimal
from flask import Flask, render_template, session, g
from app.config import config_by_name
from app.db import close_db, test_connection


def create_app(config_name=None):
    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'development')

    app = Flask(__name__)
    app.config.from_object(config_by_name.get(config_name, config_by_name['default']))

    # Register Database teardown
    app.teardown_appcontext(close_db)

    # Register Blueprints
    from app.auth import bp as auth_bp
    from app.dashboard import bp as dashboard_bp
    from app.projects import bp as projects_bp
    from app.tasks import bp as tasks_bp
    from app.expenses import bp as expenses_bp
    from app.inventory import bp as inventory_bp
    from app.risk import bp as risk_bp
    from app.chatbot import bp as chatbot_bp
    from app.reports import bp as reports_bp
    from app.workforce import bp as workforce_bp
    from app.search import bp as search_bp
    from app.suppliers import bp as suppliers_bp
    from app.purchase_orders import bp as purchase_orders_bp
    from app.goods_receipts import bp as goods_receipts_bp
    from app.ai_prediction import bp as ai_prediction_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(expenses_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(risk_bp)
    app.register_blueprint(chatbot_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(workforce_bp)
    app.register_blueprint(search_bp)
    app.register_blueprint(suppliers_bp)
    app.register_blueprint(purchase_orders_bp)
    app.register_blueprint(goods_receipts_bp)
    app.register_blueprint(ai_prediction_bp)

    # Template Custom Filters
    @app.template_filter('currency')
    def currency_filter(value):
        try:
            if value is None:
                return "PKR 0.00"
            num = float(value)
            return f"PKR {num:,.2f}"
        except (ValueError, TypeError):
            return "PKR 0.00"

    @app.template_filter('millions')
    def millions_filter(value):
        try:
            if value is None:
                return "0.00 M"
            num = float(value)
            return f"{num / 1_000_000:.2f} M"
        except (ValueError, TypeError):
            return "0.00 M"

    @app.template_filter('date_fmt')
    def date_filter(value, format='%b %d, %Y'):
        if value is None:
            return "N/A"
        if isinstance(value, (datetime, date)):
            return value.strftime(format)
        try:
            parsed = datetime.strptime(str(value), '%Y-%m-%d')
            return parsed.strftime(format)
        except Exception:
            return str(value)

    # Global Template Context Injector
    @app.context_processor
    def inject_globals():
        from app.auth.permissions import has_permission
        return {
            'app_title': 'AI-Powered Road & Dam Construction Management System',
            'app_version': '1.0.0 (FYP Release)',
            'author_name': 'Zimran Ahmad',
            'university': 'University of Peshawar / GPCL',
            'current_user_role': session.get('role'),
            'current_user_name': session.get('full_name'),
            'is_authenticated': 'user_id' in session,
            'has_permission': has_permission
        }

    # Error Handlers
    @app.errorhandler(403)
    def forbidden(error):
        return render_template('errors/403.html'), 403

    @app.errorhandler(404)
    def page_not_found(error):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_server_error(error):
        return render_template('errors/500.html'), 500

    return app
