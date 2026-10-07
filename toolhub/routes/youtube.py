"""Rota do YouTube: baixar vídeo (MP4) ou áudio (MP3)."""
from flask import Blueprint, jsonify, request

from toolhub.config import YT_FORMATS, YT_URL_RE
from toolhub.jobs import create_job, run_job
from toolhub.responses import error_response
from toolhub.services.youtube_service import work_youtube

bp = Blueprint("youtube", __name__)


@bp.route("/youtube/download", methods=["POST"])
def youtube_download():
    data = request.get_json(silent=True) or {}
    url = str(data.get("url", "")).strip()
    fmt = data.get("format", "mp4")
    if not url:
        return error_response("Cole o link do vídeo para continuar.")
    if not YT_URL_RE.match(url):
        return error_response("Use um link válido do YouTube (youtube.com ou youtu.be).")
    if fmt not in YT_FORMATS:
        return error_response("Formato inválido. Escolha MP4 ou MP3.")
    job_id = create_job("youtube")
    run_job(job_id, work_youtube, url, fmt)
    return jsonify({"job_id": job_id}), 202
