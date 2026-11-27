import io
import os
import tempfile
import time
import unittest
from unittest import mock

from flask import Flask
from reportlab.pdfgen import canvas

from toolhub import storage
from toolhub.routes import api, pdf_translate
from toolhub.services import translate_service as service


class FakeTranslator:
    def prepare_pages(self, pages, progress=None):
        for number in range(1, len(pages) + 1):
            if progress:
                progress(number, len(pages))

    def __call__(self, text):
        return "<pt>" + text


class FakeLayout:
    @staticmethod
    def read_blocks(path):
        return [{"blocks": [{"text": "Hello"}]}]

    @staticmethod
    def translate_pdf(src, dst, translate, font_for=None):
        with open(dst, "wb") as f:
            f.write(b"%PDF-fake " + translate("Hello").encode())
        return {"pages_added": 0, "unsafe": {}}


def pdf_bytes():
    buffer = io.BytesIO()
    page = canvas.Canvas(buffer)
    page.drawString(72, 700, "Hello")
    page.save()
    return buffer.getvalue()


class TranslateRouteTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.up, self.down = os.path.join(folder.name, "up"), os.path.join(folder.name, "down")
        os.makedirs(self.up)
        os.makedirs(self.down)
        for patcher in (mock.patch.object(storage, "UPLOAD_DIR", self.up),
                        mock.patch.object(storage, "DOWNLOAD_DIR", self.down),
                        mock.patch.object(service, "DOWNLOAD_DIR", self.down),
                        mock.patch.object(service, "load_layout", lambda: FakeLayout),
                        mock.patch.object(service, "make_translator", lambda s, t: FakeTranslator())):
            patcher.start()
            self.addCleanup(patcher.stop)
        app = Flask(__name__)
        app.register_blueprint(pdf_translate.bp)
        app.register_blueprint(api.bp)
        self.client = app.test_client()

    def post(self, **fields):
        data = {"source": "en", "target": "pt-br"}
        data.update(fields)
        if data.get("file") is None:
            data.pop("file", None)
        return self.client.post("/pdf/translate", data=data, content_type="multipart/form-data")

    def upload(self, name="doc.pdf", **fields):
        return self.post(file=(io.BytesIO(pdf_bytes()), name), **fields)

    def wait_for(self, job_id):
        for _ in range(250):
            job = self.client.get("/api/jobs/" + job_id).get_json()
            if job["status"] in ("done", "error"):
                return job
            time.sleep(0.02)
        self.fail("o job não terminou")

    def test_translates_and_returns_download(self):
        response = self.upload()
        self.assertEqual(response.status_code, 202)
        job = self.wait_for(response.get_json()["job_id"])
        self.assertEqual(job["status"], "done")
        self.assertTrue(job["filename"].endswith("_doc_pt-br.pdf"))
        self.assertTrue(os.path.exists(os.path.join(self.down, job["filename"])))
        self.assertEqual(os.listdir(self.up), [])

    def test_uses_custom_output_name_without_extension(self):
        job = self.wait_for(self.upload(output_name="meu arquivo.pdf").get_json()["job_id"])
        self.assertTrue(job["filename"].endswith("_meu_arquivo.pdf"))
        self.assertEqual(job["title"], "meu_arquivo.pdf")

    def test_rejects_invalid_requests_without_leaving_uploads(self):
        cases = [self.upload(target="xx"), self.upload(target="en", source="en"), self.upload(target="ar"),
                 self.upload(name="doc.txt"), self.post(file=None)]
        for response in cases:
            self.assertEqual(response.status_code, 400)
            self.assertIn("error", response.get_json())
        self.assertEqual(os.listdir(self.up), [])

    def test_job_reports_friendly_error(self):
        class Broken(FakeLayout):
            @staticmethod
            def read_blocks(path):
                return [{"blocks": []}]
        with mock.patch.object(service, "load_layout", lambda: Broken):
            job = self.wait_for(self.upload().get_json()["job_id"])
        self.assertEqual(job["status"], "error")
        self.assertIn("texto selecionável", job["error"])


if __name__ == "__main__":
    unittest.main()
