"""Ponto de entrada do ToolHub.

Uso local:      python app.py
Uso em produção: gunicorn app:app

Em desenvolvimento, as variáveis (como NVIDIA_API_KEY) podem ficar no arquivo .env, que não vai
para o Git. Em produção, use as variáveis de ambiente do servidor: o que já estiver definido no
ambiente tem prioridade sobre o .env.
"""
import os

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

if load_dotenv:
    load_dotenv()

from toolhub import create_app  # noqa: E402

app = create_app()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("TOOLHUB_HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", 5000)),
        debug=os.environ.get("FLASK_DEBUG") == "1",
        use_reloader=False,
        threaded=True,
    )
