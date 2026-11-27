"""Geração local de QR Code estático para texto UTF-8 ou URL, simples ou personalizado."""
import io
import os
import uuid

from toolhub.config import DOWNLOAD_DIR
from toolhub.errors import UserError
from toolhub.jobs import update_job
from toolhub.qr_style import save_image
from toolhub.storage import clean_output_stem, download_url_for, remove_quietly


def build_qr(text, style=None):
    """Monta a matriz do QR Code. Com logo usa a correção de erro máxima (H)."""
    import qrcode
    from qrcode.exceptions import DataOverflowError

    with_logo = style is not None and style.logo is not None
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H if with_logo else qrcode.constants.ERROR_CORRECT_M,
        box_size=style.box_size if style is not None else 8, border=4,
    )
    qr.add_data(text.encode("utf-8"))
    try:
        qr.make(fit=True)
    except (DataOverflowError, ValueError) as exc:
        # Com fit=True a biblioteca levanta ValueError (versão 41) quando o texto não cabe.
        if with_logo:
            raise UserError("Com logo, o QR Code comporta menos texto. Reduza o texto ou remova o logo.") from exc
        raise UserError("O conteúdo excede a capacidade do QR Code. Reduza o texto.") from exc
    return qr


def render_qr_bytes(text, fmt, style=None):
    """Gera o QR Code em memória, sem gravar arquivo (usado na pré-visualização)."""
    buffer = io.BytesIO()
    save_image(build_qr(text, style), style, fmt, buffer)
    return buffer.getvalue()


def work_qr_generate(job_id, text, fmt, output_name, style=None, warnings=()):
    update_job(job_id, stage="Gerando QR Code", progress=20)
    qr = build_qr(text, style)
    stem = clean_output_stem(output_name, "qr-code", strip_exts=("png", "svg"))
    title = f"{stem}.{fmt}"
    filename = f"{uuid.uuid4().hex}_{title}"
    path = os.path.join(DOWNLOAD_DIR, filename)
    update_job(job_id, stage="Salvando QR Code", progress=80)
    try:
        save_image(qr, style, fmt, path)
        result = {
            "filename": filename, "title": title,
            "download_url": download_url_for(filename),
            "size_after": os.path.getsize(path),
        }
        if warnings:
            result["note"] = " ".join(warnings)
        return result
    except Exception:
        remove_quietly(path)
        raise
