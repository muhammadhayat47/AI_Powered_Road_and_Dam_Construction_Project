"""Workforce Management Blueprint."""
from flask import Blueprint

bp = Blueprint('workforce', __name__, url_prefix='/workforce')

from app.workforce import routes  # noqa: F401, E402
