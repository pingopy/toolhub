"""Rotas de PDF: compactar e mesclar."""
import uuid

from flask import Blueprint, jsonify, request

from toolhub.config import PDF_INPUT_EXTS
from toolhub.errors import UserError
from toolhub.jobs import create_job, run_job
from toolhub.responses import error_response
from toolhub.services.pdf_service import work_pdf_compress, work_pdf_merge
from toolhub.sources import resolve_source
from toolhub.storage import remove_quietly, save_upload

bp = Blueprint("pdf", __name__)


@bp.route("/pdf/compress", methods=["POST"])
def pdf_compress():
    file = request.files.get("file")
    source_job_id = request.form.get("source_job_id", "").strip()
    if not file and not source_job_id:
        return error_response("Nenhum arquivo foi enviado.")
    try:
        path, stem, _ = resolve_source(file, source_job_id, PDF_INPUT_EXTS)
    except UserError as e:
        return error_response(str(e))
    job_id = create_job("pdf-compress")
    run_job(job_id, work_pdf_compress, path, stem)
    return jsonify({"job_id": job_id}), 202


@bp.route("/pdf/merge", methods=["POST"])
def pdf_merge():
    files = request.files.getlist("files")
    source_job_id = request.form.get("source_job_id", "").strip()
    if len(files) + (1 if source_job_id else 0) < 2:
        return error_response("Envie pelo menos 2 arquivos PDF para mesclar.")
    paths = []
    try:
        if source_job_id:
            path, _, _ = resolve_source(None, source_job_id, PDF_INPUT_EXTS)
            paths.append(path)
        for f in files:
            path, _, _ = save_upload(f, uuid.uuid4().hex[:6], PDF_INPUT_EXTS)
            paths.append(path)
    except UserError as e:
        remove_quietly(*paths)
        return error_response(str(e))
    job_id = create_job("pdf-merge")
    run_job(job_id, work_pdf_merge, paths)
    return jsonify({"job_id": job_id}), 202
