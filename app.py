
import os
import subprocess
import uuid
from flask import Flask, request, render_template, send_from_directory, jsonify

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(DOWNLOAD_DIR, exist_ok=True)


@app.route("/")
def index():
    return render_template("index.html")


# ---------- PDF: compress ----------
@app.route("/pdf/compress", methods=["POST"])
def pdf_compress():
    file = request.files.get("file")
    if not file:
        return jsonify({"error": "Nenhum arquivo enviado"}), 400

    uid = uuid.uuid4().hex[:8]
    input_path = os.path.join(UPLOAD_DIR, f"{uid}_{file.filename}")
    output_name = f"compressed_{uid}.pdf"
    output_path = os.path.join(DOWNLOAD_DIR, output_name)
    file.save(input_path)

    try:
        import pikepdf
        pdf = pikepdf.open(input_path)
        pdf.save(output_path, compress_streams=True, object_stream_mode=pikepdf.ObjectStreamMode.generate)
        pdf.close()
    except Exception as e:
        return jsonify({"error": f"Falha ao compactar: {e}"}), 500
    finally:
        if os.path.exists(input_path):
            os.remove(input_path)

    size_before = os.path.getsize(input_path) if os.path.exists(input_path) else None
    size_after = os.path.getsize(output_path)
    return jsonify({
        "success": True,
        "download_url": f"/download/{output_name}",
        "size_after_kb": round(size_after / 1024, 1)
    })


# ---------- PDF: merge ----------
@app.route("/pdf/merge", methods=["POST"])
def pdf_merge():
    files = request.files.getlist("files")
    if not files or len(files) < 2:
        return jsonify({"error": "Envie ao menos 2 arquivos PDF"}), 400

    from pypdf import PdfWriter
    writer = PdfWriter()
    saved_paths = []
    for f in files:
        p = os.path.join(UPLOAD_DIR, f"{uuid.uuid4().hex[:6]}_{f.filename}")
        f.save(p)
        saved_paths.append(p)
        writer.append(p)

    uid = uuid.uuid4().hex[:8]
    output_name = f"merged_{uid}.pdf"
    output_path = os.path.join(DOWNLOAD_DIR, output_name)
    with open(output_path, "wb") as out_f:
        writer.write(out_f)
    writer.close()

    for p in saved_paths:
        os.remove(p)

    return jsonify({"success": True, "download_url": f"/download/{output_name}"})


# ---------- YouTube downloader ----------
@app.route("/youtube/download", methods=["POST"])
def youtube_download():
    data = request.get_json(force=True)
    url = data.get("url", "").strip()
    fmt = data.get("format", "mp4")  # mp4 or mp3
    if not url:
        return jsonify({"error": "URL vazia"}), 400

    uid = uuid.uuid4().hex[:8]
    out_template = os.path.join(DOWNLOAD_DIR, f"yt_{uid}_%(title).60s.%(ext)s")

    try:
        import yt_dlp
        ydl_opts = {
            "outtmpl": out_template,
            "quiet": True,
            "noplaylist": True,
            "cookiefile": "cookies.txt",
        }
        if fmt == "mp3":
            ydl_opts.update({
                "format": "bestaudio/best",
                "postprocessors": [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }],
            })
        else:
            ydl_opts.update({"format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/mp4"})

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            if fmt == "mp3":
                filename = os.path.splitext(filename)[0] + ".mp3"

        final_name = os.path.basename(filename)
        return jsonify({"success": True, "download_url": f"/download/{final_name}", "title": info.get("title")})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ---------- Video converter ----------
@app.route("/video/convert", methods=["POST"])
def video_convert():
    file = request.files.get("file")
    target_format = request.form.get("format", "mp4")
    if not file:
        return jsonify({"error": "Nenhum arquivo enviado"}), 400

    uid = uuid.uuid4().hex[:8]
    input_path = os.path.join(UPLOAD_DIR, f"{uid}_{file.filename}")
    output_name = f"converted_{uid}.{target_format}"
    output_path = os.path.join(DOWNLOAD_DIR, output_name)
    file.save(input_path)

    cmd = ["ffmpeg", "-y", "-i", input_path, output_path]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            return jsonify({"error": result.stderr[-800:]}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if os.path.exists(input_path):
            os.remove(input_path)

    return jsonify({"success": True, "download_url": f"/download/{output_name}"})


@app.route("/download/<filename>")
def download(filename):
    return send_from_directory(DOWNLOAD_DIR, filename, as_attachment=True)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)
