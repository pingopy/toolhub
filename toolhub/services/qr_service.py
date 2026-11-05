"""Geração local de QR Code estático para texto UTF-8 ou URL."""
import os
import uuid

from toolhub.config import DOWNLOAD_DIR
from toolhub.errors import UserError
from toolhub.jobs import update_job
from toolhub.storage import clean_output_stem, download_url_for, remove_quietly


def work_qr_generate(job_id, text, fmt, output_name):
    import qrcode
    from qrcode.exceptions import DataOverflowError
    from qrcode.image.svg import SvgPathImage

    update_job(job_id, stage="Gerando QR Code", progress=20)
    qr = qrcode.QRCode(
        version=None, error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8, border=4,
    )
    qr.add_data(text.encode("utf-8"))
    try:
        qr.make(fit=True)
    except DataOverflowError as exc:
        raise UserError("O conteúdo excede a capacidade do QR Code. Reduza o texto.") from exc
    stem = clean_output_stem(output_name, "qr-code", strip_exts=("png", "svg"))
    title = f"{stem}.{fmt}"
    filename = f"{uuid.uuid4().hex}_{title}"
    path = os.path.join(DOWNLOAD_DIR, filename)
    update_job(job_id, stage="Salvando QR Code", progress=80)
    try:
        if fmt == "svg":
            qr.make_image(image_factory=SvgPathImage).save(path)
        else:
            qr.make_image(fill_color="black", back_color="white").save(path)
        return {
            "filename": filename, "title": title,
            "download_url": download_url_for(filename),
            "size_after": os.path.getsize(path),
        }
    except Exception:
        remove_quietly(path)
        raise
