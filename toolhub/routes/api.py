"""API de acompanhamento de jobs."""
from flask import Blueprint, jsonify

from toolhub.jobs import get_job
from toolhub.responses import error_response

bp = Blueprint("api", __name__)


@bp.route("/api/jobs/<job_id>")
def job_status(job_id):
    data = get_job(job_id)
    if not data:
        return error_response("Esta tarefa expirou ou não existe mais. Tente novamente.", 404)
    return jsonify(data)
