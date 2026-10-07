"""Rota de vídeo: converter formato e extrair áudio."""
import uuid

from flask import Blueprint, jsonify, request

from toolhub.config import VIDEO_FORMATS, VIDEO_INPUT_EXTS
from toolhub.errors import UserError
from toolhub.jobs import create_job, run_job
from toolhub.responses import error_response
from toolhub.services.video_service import work_video_convert
from toolhub.storage import save_upload

bp = Blueprint("video", __name__)


@bp.route("/video/convert", methods=["POST"])
def video_convert():
    file = request.files.get("file")
    fmt = request.form.get("format", "mp4").lower()
    if not file:
        return error_response("Nenhum arquivo foi enviado.")
    if fmt not in VIDEO_FORMATS:
        return error_response("Formato de saída inválido.")
    uid = uuid.uuid4().hex[:8]
    try:
        path, stem, _ = save_upload(file, uid, VIDEO_INPUT_EXTS)
    except UserError as e:
        return error_response(str(e))
    job_id = create_job("video-convert")
    run_job(job_id, work_video_convert, path, stem, fmt)
    return jsonify({"job_id": job_id}), 202
