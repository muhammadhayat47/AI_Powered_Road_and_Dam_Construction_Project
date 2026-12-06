from flask import Blueprint

bp = Blueprint('risk', __name__, url_prefix='/risk')

from app.risk import routes  # noqa: E402, F401
