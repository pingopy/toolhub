"""Compactar e mesclar PDFs."""
import os
import uuid

from toolhub.config import DOWNLOAD_DIR
from toolhub.jobs import update_job
from toolhub.storage import download_url_for, remove_quietly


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
