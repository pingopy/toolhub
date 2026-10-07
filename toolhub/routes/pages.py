"""Página inicial e download de arquivos gerados."""
from flask import Blueprint, render_template, send_from_directory

from toolhub.config import DOWNLOAD_DIR

bp = Blueprint("pages", __name__)


@bp.route("/")
def index():
    return render_template("index.html")


@bp.route("/download/<path:filename>")
def download(filename):
    return send_from_directory(DOWNLOAD_DIR, filename, as_attachment=True)
