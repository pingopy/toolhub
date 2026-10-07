"""Origem do arquivo de entrada: upload novo ou resultado de um job anterior."""
import os
import re
import shutil
import uuid

from werkzeug.utils import secure_filename

from toolhub.config import DOWNLOAD_DIR, UPLOAD_DIR
from toolhub.errors import UserError
from toolhub.jobs import get_job
from toolhub.storage import save_upload

UNAVAILABLE = "O arquivo anterior não está mais disponível. Envie o arquivo novamente."
_UID_PREFIX = re.compile(r"^[0-9a-f]{8}_")


def _copy_job_result(job_id, uid, allowed_ext):
    job = get_job(job_id)
    if not job or job.get("status") != "done" or not job.get("filename"):
        raise UserError(UNAVAILABLE)
    src = os.path.join(DOWNLOAD_DIR, os.path.basename(job["filename"]))
    if not os.path.isfile(src):
        raise UserError(UNAVAILABLE)

    real_ext = os.path.splitext(src)[1].lower().lstrip(".")
    if real_ext not in allowed_ext:
        raise UserError("Esse arquivo não pode ser usado nesta ferramenta.")

    display = secure_filename(job.get("title") or _UID_PREFIX.sub("", os.path.basename(src))) or "arquivo"
    suffix = f".{real_ext}"
    stem = display[: -len(suffix)] if display.lower().endswith(suffix) else display
    stem = stem or "arquivo"

    dest = os.path.join(UPLOAD_DIR, f"{uid}_{stem}{suffix}")
    shutil.copy2(src, dest)
    return dest, stem, real_ext


def resolve_source(file, source_job_id, allowed_ext):
    """Devolve (caminho, nome sem extensão, extensão) a partir de um upload ou de um job."""
    uid = uuid.uuid4().hex[:8]
    if file:
        return save_upload(file, uid, allowed_ext)
    if source_job_id:
        return _copy_job_result(source_job_id, uid, allowed_ext)
    raise UserError("Nenhum arquivo foi enviado.")
