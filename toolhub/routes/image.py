"""Rota de imagem: converter e compactar."""
import uuid

from flask import Blueprint, jsonify, request

from toolhub.config import IMAGE_FORMATS, IMAGE_INPUT_EXTS
from toolhub.errors import UserError
from toolhub.jobs import create_job, run_job
from toolhub.responses import error_response
from toolhub.services.image_service import work_image_convert
from toolhub.storage import save_upload

bp = Blueprint("image", __name__)


@bp.route("/image/convert", methods=["POST"])
def image_convert():
    file = request.files.get("file")
    fmt = request.form.get("format", "original").lower()
    if not file:
        return error_response("Nenhum arquivo foi enviado.")
    if fmt not in IMAGE_FORMATS:
        return error_response("Formato de saída inválido.")
    try:
        quality = max(1, min(100, int(request.form.get("quality", 80))))
        max_width = int(request.form.get("max_width") or 0)
    except ValueError:
        return error_response("Qualidade ou largura inválida.")
    if max_width < 0 or max_width > 20000:
        return error_response("A largura máxima deve estar entre 1 e 20000 pixels.")
    try:
        path, stem, ext = save_upload(file, uuid.uuid4().hex[:8], IMAGE_INPUT_EXTS)
    except UserError as e:
        return error_response(str(e))
    job_id = create_job("image-convert")
    run_job(job_id, work_image_convert, path, stem, ext, fmt, quality, max_width)
    return jsonify({"job_id": job_id}), 202
