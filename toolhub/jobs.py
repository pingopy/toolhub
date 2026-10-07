"""Controle de jobs em memória (criar, atualizar, executar em thread, consultar)."""
import logging
import threading
import time
import uuid

from toolhub.config import FILE_TTL_SECONDS
from toolhub.errors import friendly_error
from toolhub.storage import cleanup_files

log = logging.getLogger("toolhub")

JOBS = {}
JOBS_LOCK = threading.Lock()


def cleanup_expired_jobs():
    now = time.time()
    with JOBS_LOCK:
        for job_id in [j for j, v in JOBS.items() if now - v["created"] > FILE_TTL_SECONDS]:
            del JOBS[job_id]


def create_job(kind):
    cleanup_files()
    cleanup_expired_jobs()
    job_id = uuid.uuid4().hex
    with JOBS_LOCK:
        JOBS[job_id] = {
            "id": job_id, "kind": kind, "status": "queued", "progress": 0,
            "stage": "Na fila", "detail": "", "download_url": None, "filename": None,
            "title": None, "size_before": None, "size_after": None, "error": None,
            "created": time.time(),
        }
    return job_id


def update_job(job_id, **fields):
    with JOBS_LOCK:
        JOBS[job_id].update(fields)


def get_job(job_id):
    """Retorna os dados públicos do job (sem campos internos) ou None."""
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            return None
        return {k: v for k, v in job.items() if k != "created"}


def run_job(job_id, worker, *args):
    def target():
        update_job(job_id, status="running", stage="Iniciando", progress=0)
        try:
            result = worker(job_id, *args) or {}
            update_job(job_id, status="done", progress=100, stage="Concluído", detail="", **result)
        except Exception as exc:  # noqa: BLE001
            log.exception("Job %s falhou", job_id)
            update_job(job_id, status="error", error=friendly_error(exc), detail="")

    threading.Thread(target=target, daemon=True).start()
