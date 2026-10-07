"""ToolHub: fábrica da aplicação Flask."""
import logging

from flask import Flask

from toolhub import config
from toolhub.responses import register_error_handlers
from toolhub.routes import register_blueprints


def create_app():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    config.ensure_dirs()

    app = Flask(
        __name__,
        template_folder=config.TEMPLATE_DIR,
        static_folder=config.STATIC_DIR,
    )
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_CONTENT_LENGTH

    register_error_handlers(app)
    register_blueprints(app)
    return app
