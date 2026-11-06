"""Converter vídeo e extrair áudio com ffmpeg (progresso real via -progress)."""
import logging
import os
import subprocess
import tempfile
import threading
import uuid

from toolhub.config import CONVERT_TIMEOUT_SECONDS, DOWNLOAD_DIR
from toolhub.errors import UserError
from toolhub.jobs import update_job
from toolhub.storage import download_url_for, remove_quietly

log = logging.getLogger("toolhub")


def probe_duration(path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", path],
            capture_output=True, text=True, timeout=30)
        return float(out.stdout.strip())
    except (ValueError, subprocess.SubprocessError, FileNotFoundError):
        return None


def run_ffmpeg(cmd, err_file, duration, job_id):
    """O watchdog encerra o processo mesmo com readline ou wait bloqueados."""
    expired = threading.Event()
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err_file, text=True)

    def expire():
        if proc.poll() is None:
            expired.set()
            try:
                proc.kill()
            except ProcessLookupError:
                pass

    timer = threading.Timer(CONVERT_TIMEOUT_SECONDS, expire)
    timer.daemon = True
    timer.start()
    try:
        for line in proc.stdout:
            key, _, value = line.strip().partition("=")
            if key == "out_time_us" and duration and value.isdigit():
                pct = min(99, int(int(value) / 1_000_000 / duration * 100))
                update_job(job_id, progress=pct)
            elif key == "speed" and value not in ("", "N/A"):
                update_job(job_id, detail=f"velocidade {value}")
        proc.wait()
    finally:
        timer.cancel()
        timer.join()
        try:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
        finally:
            proc.stdout.close()
    if expired.is_set():
        raise UserError("A conversão demorou demais e foi cancelada.")
    if proc.returncode != 0:
        err_file.seek(0)
        log.error("ffmpeg falhou: %s", err_file.read().decode(errors="ignore")[-800:])
        raise UserError("Não foi possível converter este arquivo. "
                        "Verifique se o formato é compatível.")


def work_video_convert(job_id, input_path, stem, fmt):
    output_name = f"{uuid.uuid4().hex[:8]}_{stem}.{fmt}"
    output_path = os.path.join(DOWNLOAD_DIR, output_name)
    try:
        size_before = os.path.getsize(input_path)
        duration = probe_duration(input_path)
        cmd = ["ffmpeg", "-y", "-i", input_path, "-progress", "pipe:1", "-nostats"]
        if fmt == "mp3":
            cmd += ["-vn"]
        cmd.append(output_path)
        update_job(job_id, stage="Convertendo", progress=0 if duration else None)
        try:
            with tempfile.TemporaryFile() as err_file:
                run_ffmpeg(cmd, err_file, duration, job_id)
        except UserError as exc:
            if str(exc) == "A conversão demorou demais e foi cancelada.":
                remove_quietly(output_path)
            raise
        return {"filename": output_name, "download_url": download_url_for(output_name),
                "size_before": size_before, "size_after": os.path.getsize(output_path)}
    finally:
        remove_quietly(input_path)
