"""Compactar e mesclar PDFs.

A compactação só mexe nas imagens grandes. Texto, fontes e vetores permanecem
como estão, para a leitura não ficar borrada. O piso é JPEG 50 e 1700 px no lado
maior, próximo de 150 dpi numa página A4.
"""
import io
import os
import shutil
import uuid

from toolhub.config import DOWNLOAD_DIR
from toolhub.errors import UserError
from toolhub.jobs import update_job
from toolhub.storage import download_url_for, remove_quietly

MIN_PIXELS = 40_000
MIN_SAVINGS_RATIO = 0.03
UNCHANGED = "Não foi possível reduzir sem perder qualidade. O arquivo original foi mantido."


def _clamp_ratio(raw):
    try:
        ratio = int(float(raw))
    except (TypeError, ValueError):
        ratio = 40
    return max(0, min(100, ratio))


def profile(ratio):
    """0 mantém as imagens. 100 usa o menor tamanho ainda legível."""
    t = _clamp_ratio(ratio) / 100
    quality = round(88 - t * 38)
    max_side = round(2800 - t * 1100)
    return quality, max_side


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
        if image.get("/SMask") is not None or image.get("/Mask") is not None:
            return False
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
    pil.save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def _replace(image, data, pil):
    import pikepdf

    image = _stream(image)
    image.write(data, filter=pikepdf.Name("/DCTDecode"))
    image.Width = pil.width
    image.Height = pil.height
    image.BitsPerComponent = 8
    image.ColorSpace = pikepdf.Name("/DeviceGray" if pil.mode == "L" else "/DeviceRGB")
    for key in ("/DecodeParms", "/Decode"):
        if key in image:
            del image[key]


def measure(path, ratio=100):
    """Tamanho atual e menor tamanho estimado no perfil pedido."""
    size = os.path.getsize(path)
    quality, max_side = profile(ratio)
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
    return {
        "size": size,
        "min_size": max(1, size - savings),
        "can_reduce": savings >= max(50_000, int(size * MIN_SAVINGS_RATIO)),
    }


def analyze_pdf(path):
    return measure(path, 100)


def work_pdf_compress(job_id, input_path, stem, ratio=40):
    import pikepdf

    ratio = _clamp_ratio(ratio)
    update_job(job_id, stage="Lendo PDF", progress=10)
    size_before = os.path.getsize(input_path)
    output_name = f"{uuid.uuid4().hex[:8]}_{stem}_compactado.pdf"
    output_path = os.path.join(DOWNLOAD_DIR, output_name)
    note = ""
    try:
        quality, max_side = profile(ratio)
        with _open(input_path) as pdf:
            images = [image for image in _images(pdf) if _eligible(image)] if ratio else []
            total = max(1, len(images))
            for index, image in enumerate(images, start=1):
                update_job(
                    job_id, stage="Compactando imagens",
                    progress=15 + int(index / total * 65),
                    detail=f"Imagem {index} de {len(images)}",
                )
                raw = _raw_len(image)
                try:
                    pil = _prepare(image, max_side)
                except Exception:
                    continue
                if pil is None or raw <= 0:
                    continue
                data = _jpeg(pil, quality)
                if len(data) < int(raw * 0.97):
                    _replace(image, data, pil)
            update_job(job_id, stage="Gerando PDF", progress=88, detail="")
            pdf.save(
                output_path, compress_streams=True,
                object_stream_mode=pikepdf.ObjectStreamMode.generate,
            )
        size_after = os.path.getsize(output_path)
        if size_after >= size_before:
            remove_quietly(output_path)
            shutil.copy2(input_path, output_path)
            size_after = os.path.getsize(output_path)
            note = UNCHANGED
    except Exception:
        remove_quietly(output_path)
        raise
    finally:
        remove_quietly(input_path)
    result = {
        "filename": output_name,
        "download_url": download_url_for(output_name),
        "size_before": size_before,
        "size_after": size_after,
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
