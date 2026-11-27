"""Rota de tradução de PDF."""
import uuid

from flask import Blueprint, jsonify, request

from toolhub.config import PDF_INPUT_EXTS
from toolhub.errors import UserError
from toolhub.jobs import create_job, run_job
from toolhub.responses import error_response
from toolhub.services.translate_service import validate_languages, work_pdf_translate
from toolhub.storage import clean_output_stem, save_upload

bp = Blueprint("pdf_translate", __name__)


@bp.route("/pdf/translate", methods=["POST"])
def pdf_translate():
    file = request.files.get("file")
    if not file:
        return error_response("Nenhum arquivo foi enviado.")
    try:
        source, target = validate_languages(request.form.get("source"), request.form.get("target"))
        path, stem, _ = save_upload(file, uuid.uuid4().hex[:8], PDF_INPUT_EXTS)
    except UserError as exc:
        return error_response(str(exc))
    output_stem = clean_output_stem(request.form.get("output_name"), f"{stem}_{target}", strip_exts=("pdf",))
    job_id = create_job("pdf-translate")
    run_job(job_id, work_pdf_translate, path, stem, source, target, output_stem)
    return jsonify({"job_id": job_id}), 202
