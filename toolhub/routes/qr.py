"""Geração de QR Code sem acessar a URL informada."""
from flask import Blueprint, jsonify, request

from toolhub.errors import UserError
from toolhub.jobs import create_job, run_job
from toolhub.qr_style import parse_style
from toolhub.responses import error_response
from toolhub.services.qr_service import work_qr_generate

bp = Blueprint("qr", __name__)


@bp.route("/qr/generate", methods=["POST"])
def qr_generate():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response("Envie os dados do QR Code em JSON.")
    text = data.get("text")
    fmt = data.get("format", "png")
    name = data.get("output_name", "")
    if not isinstance(text, str) or not text.strip():
        return error_response("Informe um texto ou link para gerar o QR Code.")
    if len(text.encode("utf-8")) > 2300:
        return error_response("O conteúdo é muito longo. Reduza o texto ou use um link menor.")
    if not isinstance(fmt, str) or fmt not in {"png", "svg"}:
        return error_response("Escolha PNG ou SVG como formato de saída.")
    if not isinstance(name, str) or len(name) > 100:
        return error_response("O nome do arquivo deve ter até 100 caracteres.")
    try:
        style, warnings = parse_style(data.get("style"), fmt)
    except UserError as exc:
        return error_response(str(exc))
    job_id = create_job("qr-generate")
    run_job(job_id, work_qr_generate, text, fmt, name, style, warnings)
    return jsonify({"job_id": job_id}), 202
