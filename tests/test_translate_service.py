import os
import tempfile
import threading
import unittest
from unittest import mock

from pypdf import PdfWriter
from reportlab.pdfgen import canvas

from toolhub import jobs, pdf_fonts, storage
from toolhub.errors import UserError
from toolhub.nvidia_translate import LANGUAGES, TranslationError, TranslationLimitError
from toolhub.services import translate_service as service


class FakeTranslator:
    error = None
    gate = None
    entered = None
    prepared = 0

    def prepare_pages(self, pages, progress=None):
        FakeTranslator.prepared += 1
        if FakeTranslator.entered:
            FakeTranslator.entered.set()
        if FakeTranslator.gate:
            FakeTranslator.gate.wait(5)
        if FakeTranslator.error:
            raise FakeTranslator.error
        for number in range(1, len(pages) + 1):
            if progress:
                progress(number, len(pages))

    def __call__(self, text):
        return "<pt>" + text


class FakeLayout:
    blocks = [{"blocks": [{"text": "Hello"}]}]
    fail_after_write = False
    font_for = "unset"

    @staticmethod
    def read_blocks(path):
        return FakeLayout.blocks

    @staticmethod
    def translate_pdf(src, dst, translate, font_for=None):
        FakeLayout.font_for = font_for
        with open(dst, "wb") as f:
            f.write(b"%PDF-fake " + translate("Hello").encode())
        if FakeLayout.fail_after_write:
            raise TranslationError("falha na NVIDIA (status 500)")
        return {"pages_added": 0, "unsafe": {}}


def real_pdf(path, pages=1, password=None):
    if pages == 1 and not password:
        c = canvas.Canvas(path)
        c.drawString(72, 700, "Hello")
        c.save()
        return
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(200, 200)
    if password:
        writer.encrypt(password)
    with open(path, "wb") as f:
        writer.write(f)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.up, self.down = os.path.join(folder.name, "up"), os.path.join(folder.name, "down")
        os.makedirs(self.up)
        os.makedirs(self.down)
        FakeTranslator.error = FakeTranslator.gate = FakeTranslator.entered = None
        FakeTranslator.prepared = 0
        FakeLayout.blocks = [{"blocks": [{"text": "Hello"}]}]
        FakeLayout.fail_after_write = False
        FakeLayout.font_for = "unset"
        for patcher in (mock.patch.object(storage, "UPLOAD_DIR", self.up),
                        mock.patch.object(storage, "DOWNLOAD_DIR", self.down),
                        mock.patch.object(service, "DOWNLOAD_DIR", self.down),
                        mock.patch.object(service, "load_layout", lambda: FakeLayout),
                        mock.patch.object(service, "make_translator", lambda s, t: FakeTranslator())):
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_work(self, path, source="en", target="pt-br", stem="doc_pt-br"):
        job_id = jobs.create_job("pdf-translate")
        return job_id, service.work_pdf_translate(job_id, path, "doc", source, target, stem)

    def make_input(self, **kw):
        path = os.path.join(self.up, "in.pdf")
        real_pdf(path, **kw)
        return path

    def test_translates_and_reports_progress(self):
        path = self.make_input()
        calls, real = [], jobs.update_job
        with mock.patch.object(service, "update_job", lambda job_id, **f: (calls.append(f), real(job_id, **f))):
            job_id, result = self.run_work(path)
        self.assertTrue(result["filename"].endswith("_doc_pt-br.pdf"))
        self.assertEqual(result["title"], "doc_pt-br.pdf")
        self.assertIn("Inglês", result["note"])
        self.assertIn("Português (Brasil)", result["note"])
        self.assertTrue(result["download_url"].startswith("/download/"))
        output = os.path.join(self.down, result["filename"])
        self.assertTrue(os.path.exists(output))
        with open(output, "rb") as handle:
            self.assertIn(b"<pt>Hello", handle.read())
        self.assertFalse(os.path.exists(path))
        stages = [c["stage"] for c in calls if "stage" in c]
        self.assertEqual(stages[:2], ["Lendo o PDF", "Aguardando a vez"])
        self.assertIn("Traduzindo", stages)
        self.assertEqual(stages[-1], "Montando o PDF traduzido")
        percents = [c["progress"] for c in calls if "progress" in c]
        self.assertEqual(percents, sorted(percents))

    def test_latin_target_keeps_standard_fonts(self):
        self.run_work(self.make_input())
        self.assertIsNone(FakeLayout.font_for)

    def test_cjk_target_gets_a_cjk_font_and_a_note(self):
        _, result = self.run_work(self.make_input(), target="ja")
        self.assertEqual(FakeLayout.font_for("Helvetica-Bold"), "HeiseiKakuGo-W5")
        self.assertIn("fonte do leitor", result["note"])

    def test_missing_unicode_font_fails_before_translating(self):
        with mock.patch.object(pdf_fonts, "find_unicode_family", lambda: None):
            with self.assertRaisesRegex(UserError, "fonte"):
                self.run_work(self.make_input(), target="pl")
        self.assertEqual(FakeTranslator.prepared, 0)
        self.assertEqual(os.listdir(self.down), [])

    def test_rejects_too_many_pages_and_cleans_up(self):
        path = self.make_input(pages=3)
        with mock.patch.object(service, "MAX_TRANSLATE_PAGES", 2):
            with self.assertRaisesRegex(UserError, "3 páginas"):
                self.run_work(path)
        self.assertFalse(os.path.exists(path))
        self.assertEqual(os.listdir(self.down), [])

    def test_rejects_password_protected_pdf(self):
        path = self.make_input(pages=2, password="segredo")
        with self.assertRaisesRegex(UserError, "senha"):
            self.run_work(path)

    def test_rejects_pdf_without_text(self):
        FakeLayout.blocks = [{"blocks": []}, {"blocks": []}]
        with self.assertRaisesRegex(UserError, "texto selecionável"):
            self.run_work(self.make_input())

    def test_maps_translation_errors_to_friendly_messages(self):
        cases = [(TranslationError("NVIDIA_API_KEY nao configurada"), "não está configurada"),
                 (TranslationError("falha na NVIDIA (status 429)"), "sobrecarregado"),
                 (TranslationError("resposta invalida da NVIDIA"), "falhou"),
                 (TranslationLimitError("limite"), "texto demais")]
        for error, expected in cases:
            FakeTranslator.error = error
            with self.assertRaisesRegex(UserError, expected):
                self.run_work(self.make_input())
            self.assertEqual(os.listdir(self.down), [])

    def test_partial_output_is_removed_when_assembly_fails(self):
        FakeLayout.fail_after_write = True
        with self.assertRaises(UserError):
            self.run_work(self.make_input())
        self.assertEqual(os.listdir(self.down), [])

    def test_only_one_translation_runs_at_a_time(self):
        FakeTranslator.gate, FakeTranslator.entered = threading.Event(), threading.Event()
        first_path = self.make_input()
        second_path = os.path.join(self.up, "second.pdf")
        real_pdf(second_path)
        results = {}

        def run(name, path):
            job_id = jobs.create_job("pdf-translate")
            results[name] = job_id
            service.work_pdf_translate(job_id, path, "doc", "en", "pt-br", name)

        first = threading.Thread(target=run, args=("first", first_path))
        first.start()
        self.assertTrue(FakeTranslator.entered.wait(5))
        FakeTranslator.entered = None
        second = threading.Thread(target=run, args=("second", second_path))
        second.start()
        for _ in range(100):
            if "second" in results and jobs.get_job(results["second"])["stage"] == "Aguardando a vez":
                break
            threading.Event().wait(0.02)
        self.assertEqual(jobs.get_job(results["second"])["stage"], "Aguardando a vez")
        FakeTranslator.gate.set()
        first.join(5)
        second.join(5)
        self.assertEqual(len(os.listdir(self.down)), 2)


class LanguageTests(unittest.TestCase):
    def test_every_supported_language_has_a_display_name(self):
        self.assertEqual(set(service.LANGUAGE_NAMES), set(LANGUAGES))

    def test_font_groups_only_name_supported_languages(self):
        groups = pdf_fonts.UNICODE_TARGETS | set(pdf_fonts.CJK_FONTS) | pdf_fonts.UNSUPPORTED_TARGETS
        self.assertLessEqual(groups, set(LANGUAGES))

    def test_validate_languages(self):
        self.assertEqual(service.validate_languages("EN", "pt_BR"), ("en", "pt-br"))
        for source, target in (("en", "en"), ("xx", "pt-br"), ("", "pt-br"), (None, None)):
            with self.assertRaises(UserError):
                service.validate_languages(source, target)

    def test_rejects_targets_that_need_complex_scripts(self):
        for target in ("ar", "hi", "th"):
            with self.assertRaisesRegex(UserError, "Ainda não"):
                service.validate_languages("en", target)
        self.assertEqual(service.validate_languages("ar", "en"), ("ar", "en"))


if __name__ == "__main__":
    unittest.main()
