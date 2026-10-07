"""Rota de imagem: converter e compactar."""
from flask import Blueprint, jsonify, request

from toolhub.config import IMAGE_FORMATS, IMAGE_INPUT_EXTS
from toolhub.errors import UserError
from toolhub.jobs import create_job, run_job
from toolhub.responses import error_response
from toolhub.services.image_service import work_image_convert
from toolhub.sources import resolve_source

bp = Blueprint("image", __name__)


@bp.route("/image/convert", methods=["POST"])
def image_convert():
    file = request.files.get("file")
    source_job_id = request.form.get("source_job_id", "").strip()
    fmt = request.form.get("format", "original").lower()
    if not file and not source_job_id:
        return error_response("Nenhum arquivo foi enviado.")
    if fmt not in IMAGE_FORMATS:
        return error_response("Formato de saída inválido.")
    try:
        quality = max(1, min(100, int(request.form.get("quality", 80))))
        max_width = int(request.form.get("max_width") or 0)
        target_height = int(request.form.get("target_height") or 0)
    except ValueError:
        return error_response("Qualidade, largura ou resolução inválida.")
    if max_width < 0 or max_width > 20000:
        return error_response("A largura máxima deve estar entre 1 e 20000 pixels.")
    if target_height < 0 or target_height > 20000:
        return error_response("A resolução-alvo deve estar entre 1 e 20000 pixels.")
    output_name = request.form.get("output_name", "").strip()
    try:
        path, stem, ext = resolve_source(file, source_job_id, IMAGE_INPUT_EXTS)
    except UserError as e:
        return error_response(str(e))
    job_id = create_job("image-convert")
    run_job(job_id, work_image_convert, path, stem, ext, fmt, quality, max_width, target_height, output_name)
    return jsonify({"job_id": job_id}), 202
