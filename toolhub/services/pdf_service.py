"""Compactar e mesclar PDFs.

O medidor escolhe um tamanho alvo. A ferramenta procura o resultado mais próximo
desse alvo, sem reduzir além do necessário.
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
RASTER_NOTE = "A qualidade das páginas foi reduzida para chegar perto do tamanho pedido."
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
    found = shutil.which("gs") or shutil.which("gswin64c") or shutil.which("gswin32c")
    if found:
        return found
    roots = [
        r"C:\Program Files\gs",
        r"C:\Program Files (x86)\gs",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\gs"),
    ]
    hits = []
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        for dirpath, _, filenames in os.walk(root):
            for name in ("gswin64c.exe", "gswin32c.exe", "gs.exe"):
                if name in filenames:
                    hits.append(os.path.join(dirpath, name))
    return hits[-1] if hits else None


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


def _run(cmd):
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=180, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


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
    return _run(cmd) and os.path.isfile(dest) and os.path.getsize(dest) > 0


def _raster_pdf(src, dest, dpi, quality):
    """Regrava as páginas como imagem. O texto deixa de ser vetorial."""
    binary = _gs_bin()
    if not binary:
        return False
    from PIL import Image

    with tempfile.TemporaryDirectory() as tmp:
        pattern = os.path.join(tmp, "p-%d.jpg")
        cmd = [
            binary, "-sDEVICE=jpeg", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-dQUIET",
            f"-r{int(dpi)}", f"-dJPEGQ={int(quality)}", f"-sOutputFile={pattern}", src,
        ]
        if not _run(cmd):
            return False
        pages = sorted(name for name in os.listdir(tmp) if name.lower().endswith(".jpg"))
        if not pages:
            return False
        images = [Image.open(os.path.join(tmp, name)).convert("RGB") for name in pages]
        try:
            images[0].save(
                dest, "PDF", save_all=True, append_images=images[1:], resolution=float(dpi),
            )
        finally:
            for image in images:
                image.close()
    return os.path.isfile(dest) and os.path.getsize(dest) > 0


def _probe(path, writer, *args):
    fd, dest = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)
    try:
        if writer(path, dest, *args):
            return os.path.getsize(dest)
    finally:
        remove_quietly(dest)
    return None


def measure(path):
    """Tamanho atual e menor tamanho, aceitando perda de qualidade."""
    quality, max_side = STEPS[-1]
    size, savings = _pillow_savings(path, quality, max_side)
    min_size = max(1, size - savings)
    if _gs_bin() and size <= 80 * 1024 * 1024:
        probed = _probe(path, _raster_pdf, 36, 20)
        if probed:
            min_size = min(min_size, probed)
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


def _closer(size, best, target):
    if best is None:
        return True
    return abs(size - target) < abs(best - target)


def _near(size, target):
    return size is not None and abs(size - target) / max(target, 1) <= 0.12


def _keep_closer(attempt, best_path, best_size, target):
    size = os.path.getsize(attempt)
    if _closer(size, best_size, target):
        shutil.move(attempt, best_path)
        return size
    remove_quietly(attempt)
    return best_size


def _quality_for(dpi):
    return max(30, min(85, int(24 + dpi * 0.3)))


def _search_dpi(job_id, src, attempt, output, target, runner, stage, best_size):
    low, high = 72, 240
    for step in range(6):
        if low > high:
            break
        dpi = (low + high) // 2
        update_job(
            job_id, stage=stage, progress=28 + step * 10,
            detail=f"Buscando cerca de {_fmt(target)}",
        )
        if not runner(src, attempt, dpi, _quality_for(dpi)):
            remove_quietly(attempt)
            high = dpi - 12
            continue
        size = os.path.getsize(attempt)
        best_size = _keep_closer(attempt, output, best_size, target)
        if _near(size, target):
            break
        if size > target:
            high = dpi - 12
        else:
            low = dpi + 12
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
    best_kind = ""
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
                    progress=10 + int(index / len(STEPS) * 18),
                    detail=f"Buscando cerca de {_fmt(target)}",
                )
                try:
                    _save_pillow(input_path, attempt_path, quality, max_side)
                except Exception:
                    remove_quietly(attempt_path)
                    continue
                previous = best_size
                best_size = _keep_closer(attempt_path, output_path, best_size, target)
                if best_size != previous:
                    best_kind = "pillow"
                if _near(best_size, target):
                    break
            if not _near(best_size, target) and _gs_bin():
                previous = best_size
                best_size = _search_dpi(
                    job_id, input_path, attempt_path, output_path, target,
                    _gs_run, "Ajustando a resolução", best_size,
                )
                if best_size != previous:
                    best_kind = "gs"
            if not _near(best_size, target) and _gs_bin():
                previous = best_size
                best_size = _search_dpi(
                    job_id, input_path, attempt_path, output_path, target,
                    _raster_pdf, "Reduzindo a qualidade", best_size,
                )
                if best_size != previous:
                    best_kind = "raster"
        if best_size is None or best_size >= size_before:
            remove_quietly(output_path)
            shutil.copy2(input_path, output_path)
            best_size = os.path.getsize(output_path)
            note = UNCHANGED if _gs_bin() else UNCHANGED + " O Ghostscript não foi encontrado."
        elif best_kind == "raster":
            note = RASTER_NOTE
        if best_size and target and best_size < target * 0.85 and best_size < size_before:
            note = f"Ficou em {_fmt(best_size)}, abaixo dos {_fmt(target)} pedidos. O ajuste mais leve ainda ficava grande demais."
        elif best_size and target and best_size > target * 1.12 and best_size < size_before:
            extra = "" if _gs_bin() else " O Ghostscript não foi encontrado no Windows."
            note = f"O arquivo ficou em {_fmt(best_size)}, acima dos {_fmt(target)} pedidos.{extra}"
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
