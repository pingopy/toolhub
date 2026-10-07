"""Página inicial e download de arquivos gerados."""
import os
import re

from flask import Blueprint, render_template, send_from_directory

from toolhub.config import DOWNLOAD_DIR

bp = Blueprint("pages", __name__)

# Prefixo interno de 8 caracteres hexadecimais que garante nomes únicos em disco.
_INTERNAL_PREFIX = re.compile(r"^[0-9a-f]{8}_")


@bp.route("/")
def index():
    return render_template("index.html")


@bp.route("/download/<path:filename>")
def download(filename):
    base = os.path.basename(filename)
    download_name = _INTERNAL_PREFIX.sub("", base, count=1) or base
    return send_from_directory(DOWNLOAD_DIR, filename, as_attachment=True, download_name=download_name)
