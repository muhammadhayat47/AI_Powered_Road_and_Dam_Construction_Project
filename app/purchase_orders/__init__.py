from flask import Blueprint

bp = Blueprint('purchase_orders', __name__, url_prefix='/purchase-orders')

from app.purchase_orders import routes  # noqa: E402, F401
