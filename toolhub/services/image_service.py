"""Converter e compactar imagens."""
import os
import uuid

from toolhub.config import DOWNLOAD_DIR
from toolhub.jobs import update_job
from toolhub.storage import clean_output_stem, download_url_for, remove_quietly

_KNOWN_EXTS = {"jpg", "jpeg", "png", "webp"}


def work_image_convert(job_id, input_path, stem, src_ext, fmt, quality, max_width, target_height=0, output_name=""):
    """Converte/compacta a imagem.

    target_height: resolução-alvo pelo lado menor (ex.: 720 para "720p"). Funciona
    para fotos horizontais e em retrato. Só reduz, nunca amplia. 0 = não redimensiona.
    max_width: largura máxima em pixels, mantido por compatibilidade. 0 = sem limite.
    output_name: nome final desejado, sem extensão. Vazio = usa o nome original.
    """
    from PIL import Image, ImageOps

    size_before = os.path.getsize(input_path)
    target = src_ext if fmt == "original" else fmt
    target = "jpg" if target == "jpeg" else target
    if target not in {"jpg", "png", "webp"}:
        target = "jpg"
    stem = clean_output_stem(output_name or stem, stem, _KNOWN_EXTS)
    final_name = f"{stem}.{target}"
    output_name = f"{uuid.uuid4().hex[:8]}_{final_name}"
    output_path = os.path.join(DOWNLOAD_DIR, output_name)
    try:
        update_job(job_id, stage="Abrindo imagem", progress=20)
        with Image.open(input_path) as img:
            img = ImageOps.exif_transpose(img)
            width_before, height_before = img.size
            if target_height:
                short_side = min(img.width, img.height)
                if short_side > target_height:
                    update_job(job_id, stage="Redimensionando", progress=40)
                    ratio = target_height / short_side
                    new_size = (max(1, round(img.width * ratio)), max(1, round(img.height * ratio)))
                    img = img.resize(new_size, Image.LANCZOS)
            if max_width and img.width > max_width:
                ratio = max_width / img.width
                update_job(job_id, stage="Redimensionando", progress=50)
                img = img.resize((max_width, int(img.height * ratio)), Image.LANCZOS)
            width_after, height_after = img.size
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
    return {"filename": output_name, "title": final_name, "download_url": download_url_for(output_name),
            "size_before": size_before, "size_after": os.path.getsize(output_path),
            "width_before": width_before, "height_before": height_before,
            "width_after": width_after, "height_after": height_after}
