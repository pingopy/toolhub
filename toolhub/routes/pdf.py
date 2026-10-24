"""Rotas de PDF: compactar e mesclar."""
import uuid

from flask import Blueprint, jsonify, request

from toolhub.config import PDF_INPUT_EXTS
from toolhub.errors import UserError
from toolhub.jobs import create_job, run_job
from toolhub.responses import error_response
from toolhub.services.pdf_service import analyze_pdf, work_pdf_compress, work_pdf_merge
from toolhub.storage import remove_quietly, save_upload

bp = Blueprint("pdf", __name__)


@bp.route("/pdf/analyze", methods=["POST"])
def pdf_analyze():
    file = request.files.get("file")
    if not file:
        return error_response("Nenhum arquivo foi enviado.")
    path = None
    try:
        path, _, _ = save_upload(file, uuid.uuid4().hex[:8], PDF_INPUT_EXTS)
        return jsonify(analyze_pdf(path))
    except UserError as exc:
        return error_response(str(exc))
    except Exception:
        return error_response("Não foi possível ler este PDF.")
    finally:
        remove_quietly(path)


@bp.route("/pdf/compress", methods=["POST"])
def pdf_compress():
    file = request.files.get("file")
    if not file:
        return error_response("Nenhum arquivo foi enviado.")
    try:
        ratio = max(0, min(100, int(float(request.form.get("target_ratio", 40)))))
    except (TypeError, ValueError):
        return error_response("O tamanho desejado é inválido.")
    try:
        path, stem, _ = save_upload(file, uuid.uuid4().hex[:8], PDF_INPUT_EXTS)
    except UserError as exc:
        return error_response(str(exc))
    job_id = create_job("pdf-compress")
    run_job(job_id, work_pdf_compress, path, stem, ratio)
    return jsonify({"job_id": job_id}), 202


@bp.route("/pdf/merge", methods=["POST"])
def pdf_merge():
    files = request.files.getlist("files")
    if len(files) < 2:
        return error_response("Envie pelo menos 2 arquivos PDF para mesclar.")
    paths = []
    try:
        for item in files:
            path, _, _ = save_upload(item, uuid.uuid4().hex[:6], PDF_INPUT_EXTS)
            paths.append(path)
    except UserError as exc:
        remove_quietly(*paths)
        return error_response(str(exc))
    job_id = create_job("pdf-merge")
    run_job(job_id, work_pdf_merge, paths)
    return jsonify({"job_id": job_id}), 202
