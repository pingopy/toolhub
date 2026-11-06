"""Download de vídeo/áudio do YouTube com yt-dlp."""
import logging
import os
import uuid

from toolhub.config import COOKIES_PATH, DOWNLOAD_DIR
from toolhub.jobs import update_job
from toolhub.storage import download_url_for, remove_quietly

log = logging.getLogger("toolhub")


def cleanup_youtube_files(prefix):
    """Remove somente arquivos com o prefixo exclusivo deste processamento."""
    try:
        with os.scandir(DOWNLOAD_DIR) as entries:
            for entry in entries:
                if entry.name.startswith(prefix) and entry.is_file(follow_symlinks=False):
                    remove_quietly(entry.path)
    except OSError:
        log.warning("Não foi possível concluir a limpeza do YouTube: %s", prefix, exc_info=True)


def work_youtube(job_id, url, fmt):
    import yt_dlp

    expected_streams = 1 if fmt == "mp3" else 2
    state = {"done": 0}

    def hook(d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            pct = (d.get("downloaded_bytes", 0) / total) if total else None
            progress = None
            if pct is not None:
                progress = int((state["done"] + pct) / expected_streams * 90)
            speed = d.get("_speed_str", "").strip()
            eta = d.get("_eta_str", "").strip()
            detail = " · ".join(x for x in (speed, f"faltam {eta}" if eta else "") if x)
            update_job(job_id, stage="Baixando do YouTube", progress=progress, detail=detail)
        elif d["status"] == "finished":
            state["done"] += 1

    def pp_hook(d):
        if d["status"] == "started":
            update_job(job_id, stage="Finalizando arquivo", progress=94, detail="")

    prefix = f"yt_{uuid.uuid4().hex}_"
    out_template = os.path.join(DOWNLOAD_DIR, prefix + "%(title).60s.%(ext)s")
    opts = {
        "outtmpl": out_template, "quiet": True, "no_warnings": True, "noprogress": True,
        "noplaylist": True, "progress_hooks": [hook], "postprocessor_hooks": [pp_hook],
    }
    if os.path.exists(COOKIES_PATH):
        opts["cookiefile"] = COOKIES_PATH
    if fmt == "mp3":
        opts.update({
            "format": "bestaudio/best",
            "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3",
                                "preferredquality": "192"}],
        })
    else:
        opts.update({"format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                     "merge_output_format": "mp4"})

    try:
        update_job(job_id, stage="Buscando informações do vídeo", progress=None)
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            downloads = info.get("requested_downloads") or []
            filepath = downloads[0]["filepath"] if downloads else ydl.prepare_filename(info)
            if fmt == "mp3":
                filepath = os.path.splitext(filepath)[0] + ".mp3"

        name = os.path.basename(filepath)
        return {"filename": name, "download_url": download_url_for(name),
                "title": info.get("title"), "size_after": os.path.getsize(filepath)}
    except Exception:
        cleanup_youtube_files(prefix)
        raise
