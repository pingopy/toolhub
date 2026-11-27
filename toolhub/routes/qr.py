"""Geração de QR Code sem acessar a URL informada."""
import logging

from flask import Blueprint, Response, jsonify, request

from toolhub.errors import UserError
from toolhub.jobs import create_job, run_job
from toolhub.qr_style import parse_style
from toolhub.responses import error_response
from toolhub.services.qr_service import render_qr_bytes, work_qr_generate

bp = Blueprint("qr", __name__)
log = logging.getLogger("toolhub")


def _parse_request():
    """Valida o JSON. Devolve ((texto, formato, nome, estilo, avisos), None) ou (None, resposta de erro)."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, error_response("Envie os dados do QR Code em JSON.")
    text = data.get("text")
    fmt = data.get("format", "png")
    name = data.get("output_name", "")
    if not isinstance(text, str) or not text.strip():
        return None, error_response("Informe um texto ou link para gerar o QR Code.")
    if len(text.encode("utf-8")) > 2300:
        return None, error_response("O conteúdo é muito longo. Reduza o texto ou use um link menor.")
    if not isinstance(fmt, str) or fmt not in {"png", "svg"}:
        return None, error_response("Escolha PNG ou SVG como formato de saída.")
    if not isinstance(name, str) or len(name) > 100:
        return None, error_response("O nome do arquivo deve ter até 100 caracteres.")
    try:
        style, warnings = parse_style(data.get("style"), fmt)
    except UserError as exc:
        return None, error_response(str(exc))
    return (text, fmt, name, style, warnings), None


@bp.route("/qr/generate", methods=["POST"])
def qr_generate():
    parsed, failure = _parse_request()
    if failure:
        return failure
    text, fmt, name, style, warnings = parsed
    job_id = create_job("qr-generate")
    run_job(job_id, work_qr_generate, text, fmt, name, style, warnings)
    return jsonify({"job_id": job_id}), 202


@bp.route("/qr/preview", methods=["POST"])
def qr_preview():
    """Pré-visualização em tempo real: devolve a imagem na hora, sem criar job nem gravar arquivo."""
    parsed, failure = _parse_request()
    if failure:
        return failure
    text, fmt, _name, style, _warnings = parsed
    try:
        payload = render_qr_bytes(text, fmt, style)
    except UserError as exc:
        return error_response(str(exc))
    except Exception:  # noqa: BLE001
        log.exception("Falha ao gerar a pré-visualização do QR Code")
        return error_response("Não foi possível gerar a pré-visualização.", 500)
    mimetype = "image/svg+xml" if fmt == "svg" else "image/png"
    return Response(payload, mimetype=mimetype, headers={"Cache-Control": "no-store"})
