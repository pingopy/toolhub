"""Compactar e mesclar PDFs.

Só as imagens grandes são regravadas. Texto e vetores permanecem nítidos.
O medidor escolhe um tamanho alvo. A ferramenta começa leve e reforça até
caber nesse alvo, ou até o piso (JPEG 26 e 560 px; com Ghostscript, 60 dpi).
"""
import io
import os
import shutil
import subprocess
import tempfile
import uuid

from toolhub.config import DOWNLOAD_DIR
from toolhub.errors import UserError
from toolhub.jobs import update_job
from toolhub.storage import download_url_for, remove_quietly

MIN_PIXELS = 40_000
MIN_SAVINGS_RATIO = 0.03
UNCHANGED = "Não foi possível reduzir sem perder qualidade. O arquivo original foi mantido."
# Da esquerda do medidor para a direita: mais redução, imagens menores.
STEPS = (
    (86, 2600),
    (76, 1900),
    (66, 1500),
    (56, 1200),
    (46, 980),
    (38, 800),
    (32, 680),
    (26, 560),
)
GS_STEPS = ((140, 55), (110, 45), (90, 38), (72, 32), (60, 28))


def _clamp_ratio(raw):
    try:
        ratio = int(float(raw))
    except (TypeError, ValueError):
        ratio = 40
    return max(0, min(100, ratio))


def _fmt(n):
    if n >= 1024 * 1024:
        value = n / (1024 * 1024)
        return f"{value:.1f} MB" if value < 10 else f"{value:.0f} MB"
    if n >= 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n} B"


def _gs_bin():
    return shutil.which("gs") or shutil.which("gswin64c") or shutil.which("gswin32c")


def _open(path):
    import pikepdf

    try:
        return pikepdf.open(path)
    except pikepdf.PasswordError as exc:
        raise UserError("O PDF está protegido por senha. Remova a senha e tente novamente.") from exc
    except pikepdf.PdfError as exc:
        raise UserError("O arquivo PDF parece estar corrompido ou não é um PDF válido.") from exc


def _stream(image):
    return image.obj if hasattr(image, "obj") else image


def _images(pdf):
    seen = set()
    found = []

    def visit(resources):
        if resources is None:
            return
        try:
            xobjects = resources.get("/XObject")
        except Exception:
            return
        if not xobjects:
            return
        for obj in xobjects.values():
            key = getattr(obj, "objgen", None)
            if key in seen:
                continue
            seen.add(key)
            subtype = str(obj.get("/Subtype", ""))
            if subtype == "/Image":
                found.append(obj)
            elif subtype == "/Form":
                visit(obj.get("/Resources"))

    for page in pdf.pages:
        visit(page.get("/Resources"))
    return found


def _raw_len(image):
    try:
        return len(_stream(image).read_raw_bytes())
    except Exception:
        return 0


def _eligible(image):
    image = _stream(image)
    try:
        if image.get("/ImageMask"):
            return False
        if int(image.get("/BitsPerComponent", 8) or 8) < 8:
            return False
        width = int(image.get("/Width", 0) or 0)
        height = int(image.get("/Height", 0) or 0)
        return width * height >= MIN_PIXELS
    except Exception:
        return False


def _prepare(image, max_side):
    import pikepdf
    from PIL import Image

    pil = pikepdf.PdfImage(_stream(image)).as_pil_image()
    if pil.mode in ("RGBA", "LA") or (pil.mode == "P" and "transparency" in pil.info):
        return None
    if pil.mode == "CMYK":
        pil = pil.convert("RGB")
    elif pil.mode not in ("RGB", "L"):
        pil = pil.convert("RGB")
    if max(pil.size) > max_side:
        resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS")
        pil.thumbnail((max_side, max_side), resample)
    return pil


def _jpeg(pil, quality):
    buf = io.BytesIO()
    pil.save(buf, format="JPEG", quality=int(quality), optimize=True)
    return buf.getvalue()


def _replace(image, data, pil):
    import pikepdf

    image = _stream(image)
    image.write(data, filter=pikepdf.Name("/DCTDecode"))
    image.Width = pil.width
    image.Height = pil.height
    image.BitsPerComponent = 8
    image.ColorSpace = pikepdf.Name("/DeviceGray" if pil.mode == "L" else "/DeviceRGB")
    for key in ("/DecodeParms", "/Decode", "/SMask", "/Mask"):
        if key in image:
            del image[key]


def _pillow_savings(path, quality, max_side):
    size = os.path.getsize(path)
    savings = 0
    with _open(path) as pdf:
        for image in _images(pdf):
            if not _eligible(image):
                continue
            raw = _raw_len(image)
            if raw <= 0:
                continue
            try:
                pil = _prepare(image, max_side)
            except Exception:
                continue
            if pil is None:
                continue
            new_len = len(_jpeg(pil, quality))
            if new_len < raw:
                savings += raw - new_len
    return size, savings


def _gs_run(src, dest, dpi, quality):
    binary = _gs_bin()
    if not binary:
        return False
    cmd = [
        binary, "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.4",
        "-dNOPAUSE", "-dQUIET", "-dBATCH", "-dSAFER",
        "-dDetectDuplicateImages=true", "-dCompressFonts=true", "-dSubsetFonts=true",
        "-dDownsampleColorImages=true", "-dDownsampleGrayImages=true", "-dDownsampleMonoImages=true",
        "-dColorImageDownsampleType=/Bicubic", "-dGrayImageDownsampleType=/Bicubic",
        "-dMonoImageDownsampleType=/Subsample",
        "-dColorImageDownsampleThreshold=1.0", "-dGrayImageDownsampleThreshold=1.0",
        "-dMonoImageDownsampleThreshold=1.0",
        f"-dColorImageResolution={int(dpi)}", f"-dGrayImageResolution={int(dpi)}",
        f"-dMonoImageResolution={min(300, int(dpi) * 2)}",
        "-dAutoFilterColorImages=false", "-dColorImageFilter=/DCTEncode",
        "-dAutoFilterGrayImages=false", "-dGrayImageFilter=/DCTEncode",
        f"-dJPEGQ={int(quality)}", f"-sOutputFile={dest}", src,
    ]
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=180, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0 and os.path.isfile(dest) and os.path.getsize(dest) > 0


def measure(path):
    """Tamanho atual e menor tamanho no piso mais forte."""
    quality, max_side = STEPS[-1]
    size, savings = _pillow_savings(path, quality, max_side)
    min_size = max(1, size - savings)
    if _gs_bin() and size <= 80 * 1024 * 1024:
        fd, probe = tempfile.mkstemp(suffix=".pdf")
        os.close(fd)
        try:
            if _gs_run(path, probe, GS_STEPS[-1][0], GS_STEPS[-1][1]):
                min_size = min(min_size, os.path.getsize(probe))
        finally:
            remove_quietly(probe)
    return {
        "size": size,
        "min_size": min_size,
        "can_reduce": (size - min_size) >= max(50_000, int(size * MIN_SAVINGS_RATIO)),
    }


def analyze_pdf(path):
    return measure(path)


def _save_pillow(src, dest, quality, max_side):
    import pikepdf

    with _open(src) as pdf:
        for image in _images(pdf):
            if not _eligible(image):
                continue
            raw = _raw_len(image)
            try:
                pil = _prepare(image, max_side)
            except Exception:
                continue
            if pil is None or raw <= 0:
                continue
            data = _jpeg(pil, quality)
            if len(data) < raw:
                _replace(image, data, pil)
        pdf.save(dest, compress_streams=True, object_stream_mode=pikepdf.ObjectStreamMode.generate)
    return os.path.getsize(dest)


def _keep_if_better(attempt, best_path, best_size):
    size = os.path.getsize(attempt)
    if best_size is None or size < best_size:
        shutil.move(attempt, best_path)
        return size
    remove_quietly(attempt)
    return best_size


def work_pdf_compress(job_id, input_path, stem, ratio=40):
    ratio = _clamp_ratio(ratio)
    update_job(job_id, stage="Lendo PDF", progress=8)
    size_before = os.path.getsize(input_path)
    output_name = f"{uuid.uuid4().hex[:8]}_{stem}_compactado.pdf"
    output_path = os.path.join(DOWNLOAD_DIR, output_name)
    attempt_path = output_path + ".try"
    note = ""
    best_size = None
    try:
        info = measure(input_path)
        target = size_before if ratio == 0 else round(
            size_before - (size_before - info["min_size"]) * (ratio / 100)
        )
        target = max(info["min_size"], min(size_before, target))
        if ratio > 0:
            for index, (quality, max_side) in enumerate(STEPS, start=1):
                update_job(
                    job_id, stage="Ajustando para o tamanho pedido",
                    progress=12 + int(index / (len(STEPS) + len(GS_STEPS)) * 70),
                    detail=f"Buscando cerca de {_fmt(target)}",
                )
                try:
                    _save_pillow(input_path, attempt_path, quality, max_side)
                except Exception:
                    remove_quietly(attempt_path)
                    continue
                best_size = _keep_if_better(attempt_path, output_path, best_size)
                if best_size <= target:
                    break
        if ratio > 0 and (best_size is None or best_size > target) and _gs_bin():
            for index, (dpi, quality) in enumerate(GS_STEPS, start=1):
                update_job(
                    job_id, stage="Reforçando a compactação",
                    progress=80 + int(index / len(GS_STEPS) * 12),
                    detail=f"Buscando cerca de {_fmt(target)}",
                )
                if not _gs_run(input_path, attempt_path, dpi, quality):
                    remove_quietly(attempt_path)
                    continue
                best_size = _keep_if_better(attempt_path, output_path, best_size)
                if best_size <= target:
                    break
        if best_size is None or best_size >= size_before:
            remove_quietly(output_path)
            shutil.copy2(input_path, output_path)
            best_size = os.path.getsize(output_path)
            note = UNCHANGED
        elif best_size > target:
            extra = "" if _gs_bin() else " Para chegar mais perto, instale o Ghostscript no servidor."
            note = f"O menor arquivo ficou em {_fmt(best_size)}, acima dos {_fmt(target)} pedidos.{extra}"
        update_job(job_id, stage="Gerando PDF", progress=96, detail="")
    except Exception:
        remove_quietly(output_path, attempt_path)
        raise
    finally:
        remove_quietly(input_path, attempt_path)
    result = {
        "filename": output_name,
        "download_url": download_url_for(output_name),
        "size_before": size_before,
        "size_after": best_size,
    }
    if note:
        result["note"] = note
    return result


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
