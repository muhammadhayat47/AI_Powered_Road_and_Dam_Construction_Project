from flask import Blueprint

bp = Blueprint('ai_prediction', __name__, url_prefix='/ai-prediction')

from app.ai_prediction import routes
