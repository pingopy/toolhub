"""Helpers de resposta HTTP e handlers globais de erro."""
from flask import jsonify
from werkzeug.exceptions import RequestEntityTooLarge


def error_response(message, status=400):
    return jsonify({"error": message}), status


def register_error_handlers(app):
    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_):
        return error_response("O arquivo é grande demais. O limite é de 2 GB.", 413)
