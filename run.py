"""
Application Entry Point
AI-Powered Road and Dam Construction Project Management System
BS Computer Science Final Year Project - Zimran Ahmad
University of Peshawar / GPCL
"""

import os
from app import create_app

app = create_app(os.getenv('FLASK_ENV', 'development'))

if __name__ == '__main__':
    port = int(os.getenv('PORT', 5050))
    debug = os.getenv('FLASK_DEBUG', '1') == '1'
    print("=" * 65)
    print("AI-Powered Road and Dam Construction Project Management System")
    print("BS Computer Science Final Year Project (FYP)")
    print(f"Server starting on http://127.0.0.1:{port} (Debug={debug})")
    print("=" * 65)
    app.run(host='127.0.0.1', port=port, debug=debug)
