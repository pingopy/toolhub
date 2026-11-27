"""Traduzir PDF: valida, traduz página a página com a NVIDIA e monta o PDF final.

Usa a API gratuita da NVIDIA (limite de requisições por minuto por chave). Por isso só uma
tradução roda por vez; as outras esperam a vez na fila.
"""
import logging
import os
import threading
import uuid

from pypdf import PdfReader

from toolhub import pdf_fonts
from toolhub.config import DOWNLOAD_DIR, MAX_TRANSLATE_BYTES, MAX_TRANSLATE_PAGES
from toolhub.errors import UserError
from toolhub.jobs import update_job
from toolhub.nvidia_translate import NvidiaTranslator, TranslationError, TranslationLimitError, normalize
from toolhub.storage import download_url_for, remove_quietly

log = logging.getLogger("toolhub")

# Nomes exibidos ao usuário. A lista do front (static/js/tools.js) precisa ter os mesmos códigos.
LANGUAGE_NAMES = {
    "en": "Inglês", "cs": "Tcheco", "da": "Dinamarquês", "de": "Alemão", "el": "Grego",
    "es-es": "Espanhol (Espanha)", "es-us": "Espanhol (América Latina)", "fi": "Finlandês",
    "fr": "Francês", "hu": "Húngaro", "it": "Italiano", "lt": "Lituano", "lv": "Letão",
    "nl": "Holandês", "no": "Norueguês", "pl": "Polonês", "pt-pt": "Português (Portugal)",
    "pt-br": "Português (Brasil)", "ro": "Romeno", "ru": "Russo", "sk": "Eslovaco", "sv": "Sueco",
    "zh-cn": "Chinês (simplificado)", "zh-tw": "Chinês (tradicional)", "ja": "Japonês",
    "hi": "Hindi", "ko": "Coreano", "et": "Estoniano", "sl": "Esloveno", "bg": "Búlgaro",
    "uk": "Ucraniano", "hr": "Croata", "ar": "Árabe", "vi": "Vietnamita", "tr": "Turco",
    "id": "Indonésio", "th": "Tailandês",
}

TRANSLATION_SLOT = threading.Semaphore(1)


def load_layout():
    from toolhub import pdf_layout
    return pdf_layout


def make_translator(source, target):
    return NvidiaTranslator(source, target)


def validate_languages(source, target):
    try:
        src, dst = normalize(source or ""), normalize(target or "")
    except ValueError:
        raise UserError("Idioma não suportado. Escolha um idioma da lista.")
    if src == dst:
        raise UserError("O idioma de origem e o de destino são iguais.")
    if dst in pdf_fonts.UNSUPPORTED_TARGETS:
        raise UserError("Ainda não é possível traduzir PDFs para esse idioma: árabe, hindi e tailandês "
                        "precisam de recursos de escrita que a ferramenta não tem.")
    return src, dst


def check_pdf(path):
    if os.path.getsize(path) > MAX_TRANSLATE_BYTES:
        raise UserError(f"O PDF passa de {MAX_TRANSLATE_BYTES // (1024 * 1024)} MB, o limite desta ferramenta.")
    reader = PdfReader(path)
    if reader.is_encrypted:
        raise UserError("O PDF está protegido por senha. Remova a senha e tente novamente.")
    pages = len(reader.pages)
    if pages > MAX_TRANSLATE_PAGES:
        raise UserError(f"O PDF tem {pages} páginas. O limite é de {MAX_TRANSLATE_PAGES}, "
                        "porque a tradução usa uma API gratuita com limite de uso.")
    return pages


def translation_message(exc):
    text = str(exc)
    if isinstance(exc, TranslationLimitError):
        return "O PDF tem texto demais para esta ferramenta. Tente um arquivo menor."
    if "NVIDIA_API_KEY" in text:
        return "A tradução não está configurada neste servidor."
    if "429" in text:
        return "O serviço de tradução está sobrecarregado. Tente novamente em alguns minutos."
    return "O serviço de tradução falhou. Tente novamente em instantes."


def build_note(source, target, report):
    note = f"Traduzido de {LANGUAGE_NAMES[source]} para {LANGUAGE_NAMES[target]} com a API gratuita da NVIDIA. Revise o resultado."
    if report.get("pages_added"):
        note += f" O texto traduzido ocupou mais espaço e o PDF ganhou {report['pages_added']} página(s)."
    if report.get("unsafe"):
        note += (f" {len(report['unsafe'])} página(s) tem recursos gráficos que não pudemos reposicionar, "
                 "então o texto foi trocado sem mover os blocos.")
    if target in pdf_fonts.CJK_FONTS:
        note += (" As letras asiáticas usam a fonte do leitor de PDF. Se aparecerem quadrados, "
                 "abra o arquivo no Chrome, no Edge ou no Adobe Reader.")
    return note


def work_pdf_translate(job_id, input_path, stem, source, target, output_stem):
    output_name = f"{uuid.uuid4().hex}_{output_stem}.pdf"
    output_path = os.path.join(DOWNLOAD_DIR, output_name)
    try:
        size_before = os.path.getsize(input_path)
        update_job(job_id, stage="Lendo o PDF", progress=2)
        pages = check_pdf(input_path)
        layout = load_layout()
        blocks = layout.read_blocks(input_path)
        if not any(page["blocks"] for page in blocks):
            raise UserError("Este PDF não tem texto selecionável (parece digitalizado). "
                            "A tradução de PDFs digitalizados ainda não é suportada.")
        try:
            font_for = pdf_fonts.font_map(target)
        except pdf_fonts.FontUnavailable as exc:
            raise UserError(str(exc))
        update_job(job_id, stage="Aguardando a vez", progress=3,
                   detail="Outra tradução está em andamento.")
        with TRANSLATION_SLOT:
            translator = make_translator(source, target)
            update_job(job_id, stage="Traduzindo", progress=5, detail=f"0 de {pages} páginas")

            def progress(done, total):
                update_job(job_id, progress=5 + int(85 * done / max(total, 1)),
                           detail=f"{done} de {total} páginas com texto")

            try:
                translator.prepare_pages([[b["text"] for b in page["blocks"]] for page in blocks],
                                         progress=progress)
                update_job(job_id, stage="Montando o PDF traduzido", progress=92, detail="")
                report = layout.translate_pdf(input_path, output_path, translator, font_for=font_for)
            except TranslationError as exc:
                log.error("Tradução falhou no job %s: %s", job_id, exc)
                raise UserError(translation_message(exc))
        return {"filename": output_name, "download_url": download_url_for(output_name),
                "size_before": size_before, "size_after": os.path.getsize(output_path),
                "title": f"{output_stem}.pdf", "note": build_note(source, target, report)}
    except Exception:
        remove_quietly(output_path)
        raise
    finally:
        remove_quietly(input_path)
