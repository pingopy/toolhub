import logging
import os
import re
import subprocess
import tempfile
import threading
import time
import uuid
from urllib.parse import quote

from flask import Flask, jsonify, render_template, request, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024 * 1024  # 2 GB

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("toolhub")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
COOKIES_PATH = os.path.join(BASE_DIR, "cookies.txt")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

FILE_TTL_SECONDS = 2 * 60 * 60  # precisa bater com FILE_TTL_MS do front
CONVERT_TIMEOUT_SECONDS = 30 * 60

VIDEO_FORMATS = {"mp4", "webm", "avi", "mov", "mkv", "mp3"}
IMAGE_FORMATS = {"jpg", "png", "webp", "original"}
YT_FORMATS = {"mp4", "mp3"}
YT_URL_RE = re.compile(r"^https?://([a-z0-9-]+\.)?(youtube\.com|youtu\.be)/", re.I)

JOBS = {}
JOBS_LOCK = threading.Lock()


class UserError(Exception):
    """Erro com mensagem segura para exibir ao usuario final."""


# ---------------------------------------------------------------- erros amigaveis
def friendly_error(exc):
    if isinstance(exc, UserError):
        return str(exc)

    name = type(exc).__name__
    msg = str(exc).lower()

    if name == "PasswordError" or "password" in msg:
        return "O PDF está protegido por senha. Remova a senha e tente novamente."
    if name in ("PdfError", "PdfReadError", "PdfStreamError") or "pdf" in msg and "invalid" in msg:
        return "O arquivo PDF parece estar corrompido ou não é um PDF válido."
    if name == "UnidentifiedImageError":
        return "Não foi possível ler essa imagem. Verifique se o arquivo não está corrompido."
    if isinstance(exc, FileNotFoundError) and ("ffmpeg" in msg or "ffprobe" in msg):
        return "O ffmpeg não está instalado no servidor."

    if "sign in to confirm" in msg or "not a bot" in msg:
        return "O YouTube pediu verificação. Atualize o cookies.txt e tente novamente."
    if "private video" in msg:
        return "Este vídeo é privado e não pode ser baixado."
    if "video unavailable" in msg or "has been removed" in msg:
        return "Este vídeo não está disponível."
    if "unsupported url" in msg:
        return "Esse link não é suportado."
    if "429" in msg or "too many requests" in msg:
        return "Muitas requisições ao YouTube. Aguarde alguns minutos e tente de novo."
    if "ffmpeg" in msg:
        return "Falha ao processar a mídia. O ffmpeg não está disponível ou o arquivo é incompatível."
    if "timed out" in msg or "network" in msg or "connection" in msg or "unable to download" in msg:
        return "Falha de conexão durante o download. Tente novamente em instantes."

    return "Algo deu errado ao processar o arquivo. Tente novamente."


def error_response(message, status=400):
    return jsonify({"error": message}), status


@app.errorhandler(RequestEntityTooLarge)
def too_large(_):
    return error_response("O arquivo é grande demais. O limite é de 2 GB.", 413)


# ---------------------------------------------------------------- jobs
def cleanup_old():
    now = time.time()
    for folder in (DOWNLOAD_DIR, UPLOAD_DIR):
        for entry in os.scandir(folder):
            try:
                if entry.is_file() and now - entry.stat().st_mtime > FILE_TTL_SECONDS:
                    os.remove(entry.path)
            except OSError:
                pass
    with JOBS_LOCK:
        for job_id in [j for j, v in JOBS.items() if now - v["created"] > FILE_TTL_SECONDS]:
            del JOBS[job_id]


def create_job(kind):
    cleanup_old()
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


def public_job(job):
    hidden = {"created"}
    return {k: v for k, v in job.items() if k not in hidden}


def download_url_for(filename):
    return f"/download/{quote(filename)}"


# ---------------------------------------------------------------- uploads
def save_upload(file_storage, uid, allowed_ext):
    original = secure_filename(file_storage.filename or "") or "arquivo"
    stem, ext = os.path.splitext(original)
    ext = ext.lower().lstrip(".")
    if ext not in allowed_ext:
        raise UserError(f"Formato não suportado. Use: {', '.join(sorted(allowed_ext)).upper()}.")
    path = os.path.join(UPLOAD_DIR, f"{uid}_{original}")
    file_storage.save(path)
    return path, stem or "arquivo", ext


def remove_quietly(*paths):
    for p in paths:
        try:
            if p and os.path.exists(p):
                os.remove(p)
        except OSError:
            pass


# ---------------------------------------------------------------- rotas
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/jobs/<job_id>")
def job_status(job_id):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        data = public_job(job) if job else None
    if not data:
        return error_response("Esta tarefa expirou ou não existe mais. Tente novamente.", 404)
    return jsonify(data)


# ---------- PDF: compactar
def work_pdf_compress(job_id, input_path, stem):
    import pikepdf

    update_job(job_id, stage="Lendo PDF", progress=15)
    size_before = os.path.getsize(input_path)
    output_name = f"{uuid.uuid4().hex[:8]}_{stem}_compactado.pdf"
    output_path = os.path.join(DOWNLOAD_DIR, output_name)
    try:
        with pikepdf.open(input_path) as pdf:
            update_job(job_id, stage="Compactando", progress=50)
            pdf.save(output_path, compress_streams=True,
                     object_stream_mode=pikepdf.ObjectStreamMode.generate)
    finally:
        remove_quietly(input_path)
    return {"filename": output_name, "download_url": download_url_for(output_name),
            "size_before": size_before, "size_after": os.path.getsize(output_path)}


@app.route("/pdf/compress", methods=["POST"])
def pdf_compress():
    file = request.files.get("file")
    if not file:
        return error_response("Nenhum arquivo foi enviado.")
    uid = uuid.uuid4().hex[:8]
    try:
        path, stem, _ = save_upload(file, uid, {"pdf"})
    except UserError as e:
        return error_response(str(e))
    job_id = create_job("pdf-compress")
    run_job(job_id, work_pdf_compress, path, stem)
    return jsonify({"job_id": job_id}), 202


# ---------- PDF: mesclar
def work_pdf_merge(job_id, paths):
    from pypdf import PdfWriter

    writer = PdfWriter()
    try:
        for i, p in enumerate(paths, start=1):
            update_job(job_id, stage=f"Adicionando arquivo {i} de {len(paths)}",
                       progress=int(i / (len(paths) + 1) * 90))
            writer.append(p)
        output_name = f"{uuid.uuid4().hex[:8]}_mesclado.pdf"
        output_path = os.path.join(DOWNLOAD_DIR, output_name)
        update_job(job_id, stage="Gerando PDF final", progress=92)
        with open(output_path, "wb") as out_f:
            writer.write(out_f)
    finally:
        writer.close()
        remove_quietly(*paths)
    return {"filename": output_name, "download_url": download_url_for(output_name),
            "size_after": os.path.getsize(output_path)}


@app.route("/pdf/merge", methods=["POST"])
def pdf_merge():
    files = request.files.getlist("files")
    if len(files) < 2:
        return error_response("Envie pelo menos 2 arquivos PDF para mesclar.")
    paths = []
    try:
        for f in files:
            path, _, _ = save_upload(f, uuid.uuid4().hex[:6], {"pdf"})
            paths.append(path)
    except UserError as e:
        remove_quietly(*paths)
        return error_response(str(e))
    job_id = create_job("pdf-merge")
    run_job(job_id, work_pdf_merge, paths)
    return jsonify({"job_id": job_id}), 202


# ---------- YouTube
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

    out_template = os.path.join(DOWNLOAD_DIR, f"yt_{uuid.uuid4().hex[:8]}_%(title).60s.%(ext)s")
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


@app.route("/youtube/download", methods=["POST"])
def youtube_download():
    data = request.get_json(silent=True) or {}
    url = str(data.get("url", "")).strip()
    fmt = data.get("format", "mp4")
    if not url:
        return error_response("Cole o link do vídeo para continuar.")
    if not YT_URL_RE.match(url):
        return error_response("Use um link válido do YouTube (youtube.com ou youtu.be).")
    if fmt not in YT_FORMATS:
        return error_response("Formato inválido. Escolha MP4 ou MP3.")
    job_id = create_job("youtube")
    run_job(job_id, work_youtube, url, fmt)
    return jsonify({"job_id": job_id}), 202


# ---------- Video: converter (com progresso real via ffmpeg -progress)
def probe_duration(path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", path],
            capture_output=True, text=True, timeout=30)
        return float(out.stdout.strip())
    except (ValueError, subprocess.SubprocessError, FileNotFoundError):
        return None


def work_video_convert(job_id, input_path, stem, fmt):
    output_name = f"{uuid.uuid4().hex[:8]}_{stem}.{fmt}"
    output_path = os.path.join(DOWNLOAD_DIR, output_name)
    size_before = os.path.getsize(input_path)
    duration = probe_duration(input_path)

    cmd = ["ffmpeg", "-y", "-i", input_path, "-progress", "pipe:1", "-nostats"]
    if fmt == "mp3":
        cmd += ["-vn"]
    cmd.append(output_path)

    update_job(job_id, stage="Convertendo", progress=0 if duration else None)
    deadline = time.time() + CONVERT_TIMEOUT_SECONDS
    try:
        with tempfile.TemporaryFile() as err_file:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err_file, text=True)
            for line in proc.stdout:
                if time.time() > deadline:
                    proc.kill()
                    raise UserError("A conversão demorou demais e foi cancelada.")
                key, _, value = line.strip().partition("=")
                if key == "out_time_us" and duration and value.isdigit():
                    pct = min(99, int(int(value) / 1_000_000 / duration * 100))
                    update_job(job_id, progress=pct)
                elif key == "speed" and value not in ("", "N/A"):
                    update_job(job_id, detail=f"velocidade {value}")
            proc.wait()
            if proc.returncode != 0:
                err_file.seek(0)
                log.error("ffmpeg falhou: %s", err_file.read().decode(errors="ignore")[-800:])
                raise UserError("Não foi possível converter este arquivo. "
                                "Verifique se o formato é compatível.")
    finally:
        remove_quietly(input_path)
    return {"filename": output_name, "download_url": download_url_for(output_name),
            "size_before": size_before, "size_after": os.path.getsize(output_path)}


@app.route("/video/convert", methods=["POST"])
def video_convert():
    file = request.files.get("file")
    fmt = request.form.get("format", "mp4").lower()
    if not file:
        return error_response("Nenhum arquivo foi enviado.")
    if fmt not in VIDEO_FORMATS:
        return error_response("Formato de saída inválido.")
    uid = uuid.uuid4().hex[:8]
    try:
        path, stem, _ = save_upload(
            file, uid, {"mp4", "mkv", "avi", "mov", "webm", "flv", "wmv", "m4v", "mpg", "mpeg", "3gp"})
    except UserError as e:
        return error_response(str(e))
    job_id = create_job("video-convert")
    run_job(job_id, work_video_convert, path, stem, fmt)
    return jsonify({"job_id": job_id}), 202


# ---------- Imagem: converter / compactar
def work_image_convert(job_id, input_path, stem, src_ext, fmt, quality, max_width):
    from PIL import Image, ImageOps

    size_before = os.path.getsize(input_path)
    target = src_ext if fmt == "original" else fmt
    target = "jpg" if target == "jpeg" else target
    if target not in {"jpg", "png", "webp"}:
        target = "jpg"
    output_name = f"{uuid.uuid4().hex[:8]}_{stem}.{target}"
    output_path = os.path.join(DOWNLOAD_DIR, output_name)
    try:
        update_job(job_id, stage="Abrindo imagem", progress=20)
        with Image.open(input_path) as img:
            img = ImageOps.exif_transpose(img)
            if max_width and img.width > max_width:
                ratio = max_width / img.width
                update_job(job_id, stage="Redimensionando", progress=50)
                img = img.resize((max_width, int(img.height * ratio)), Image.LANCZOS)
            update_job(job_id, stage="Salvando", progress=75)
            if target == "jpg":
                if img.mode in ("RGBA", "LA", "P"):
                    img = img.convert("RGBA")
                    bg = Image.new("RGB", img.size, (255, 255, 255))
                    bg.paste(img, mask=img.split()[-1])
                    img = bg
                else:
                    img = img.convert("RGB")
                img.save(output_path, "JPEG", quality=quality, optimize=True)
            elif target == "webp":
                img.save(output_path, "WEBP", quality=quality, method=6)
            else:
                img.save(output_path, "PNG", optimize=True)
    finally:
        remove_quietly(input_path)
    return {"filename": output_name, "download_url": download_url_for(output_name),
            "size_before": size_before, "size_after": os.path.getsize(output_path)}


@app.route("/image/convert", methods=["POST"])
def image_convert():
    file = request.files.get("file")
    fmt = request.form.get("format", "original").lower()
    if not file:
        return error_response("Nenhum arquivo foi enviado.")
    if fmt not in IMAGE_FORMATS:
        return error_response("Formato de saída inválido.")
    try:
        quality = max(1, min(100, int(request.form.get("quality", 80))))
        max_width = int(request.form.get("max_width") or 0)
    except ValueError:
        return error_response("Qualidade ou largura inválida.")
    if max_width < 0 or max_width > 20000:
        return error_response("A largura máxima deve estar entre 1 e 20000 pixels.")
    try:
        path, stem, ext = save_upload(file, uuid.uuid4().hex[:8], {"jpg", "jpeg", "png", "webp"})
    except UserError as e:
        return error_response(str(e))
    job_id = create_job("image-convert")
    run_job(job_id, work_image_convert, path, stem, ext, fmt, quality, max_width)
    return jsonify({"job_id": job_id}), 202


@app.route("/download/<path:filename>")
def download(filename):
    return send_from_directory(DOWNLOAD_DIR, filename, as_attachment=True)


if __name__ == "__main__":
    app.run(
        host=os.environ.get("TOOLHUB_HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", 5000)),
        debug=os.environ.get("FLASK_DEBUG") == "1",
        use_reloader=False,
        threaded=True,
    )
