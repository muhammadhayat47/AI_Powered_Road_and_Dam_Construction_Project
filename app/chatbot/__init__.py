from flask import Blueprint

bp = Blueprint('chatbot', __name__, url_prefix='/chatbot')

from app.chatbot import routes  # noqa: E402, F401
