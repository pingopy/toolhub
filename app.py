"""Ponto de entrada do ToolHub.

Uso local:      python app.py
Uso em produção: gunicorn app:app
"""
import os

from toolhub import create_app

app = create_app()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("TOOLHUB_HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", 5000)),
        debug=os.environ.get("FLASK_DEBUG") == "1",
        use_reloader=False,
        threaded=True,
    )
