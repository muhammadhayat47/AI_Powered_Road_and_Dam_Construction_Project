"""
Construction Assistant Chatbot Routes
"""

from flask import render_template, request, jsonify, session
from app.chatbot import bp
from app.auth.utils import login_required
from app.auth.permissions import permission_required
from app.chatbot.assistant import process_chat_message
from app.db import query_all


@bp.route('/')
@login_required
@permission_required('chatbot', 'view')
def index():
    projects = query_all("SELECT id, name, code, type FROM projects ORDER BY name ASC")
    return render_template('chatbot/index.html', projects=projects)


@bp.route('/ask', methods=['POST'])
@login_required
@permission_required('chatbot', 'view')
def ask():
    data = request.get_json(silent=True) or request.form
    message = data.get('message', '').strip()
    project_id = data.get('project_id')
    try:
        project_id = int(project_id) if project_id else None
    except (ValueError, TypeError):
        project_id = None

    result = process_chat_message(
        message,
        selected_project_id=project_id,
        user_role=session.get('role')
    )
    return jsonify(result)
