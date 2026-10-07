"""Arquivos: uploads, limpeza por TTL e URLs de download."""
import os
import time
from urllib.parse import quote

from werkzeug.utils import secure_filename

from toolhub.config import DOWNLOAD_DIR, FILE_TTL_SECONDS, UPLOAD_DIR
from toolhub.errors import UserError


def save_upload(file_storage, uid, allowed_ext):
    original = secure_filename(file_storage.filename or "") or "arquivo"
    stem, ext = os.path.splitext(original)
    ext = ext.lower().lstrip(".")
    if ext not in allowed_ext:
        raise UserError(f"Formato não suportado. Use: {', '.join(sorted(allowed_ext)).upper()}.")
    path = os.path.join(UPLOAD_DIR, f"{uid}_{original}")
    file_storage.save(path)
    return path, stem or "arquivo", ext


def clean_output_stem(raw, fallback, strip_exts=()):
    """Nome final escolhido pela pessoa, sem extensão.

    Sanitiza com secure_filename, remove uma extensão conhecida repetida no fim
    (ex.: "foto.jpg" vira "foto") e limita o tamanho. Se sobrar vazio, usa fallback.
    """
    name = secure_filename((raw or "").strip())
    stem, ext = os.path.splitext(name)
    if ext.lower().lstrip(".") in strip_exts:
        name = stem
    name = name.strip("._-")[:100]
    return name or fallback


def remove_quietly(*paths):
    for p in paths:
        try:
            if p and os.path.exists(p):
                os.remove(p)
        except OSError:
            pass


def cleanup_files():
    now = time.time()
    for folder in (DOWNLOAD_DIR, UPLOAD_DIR):
        for entry in os.scandir(folder):
            try:
                if entry.is_file() and now - entry.stat().st_mtime > FILE_TTL_SECONDS:
                    os.remove(entry.path)
            except OSError:
                pass


def download_url_for(filename):
    return f"/download/{quote(filename)}"
