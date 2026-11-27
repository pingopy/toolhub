import base64
import io
import os
import tempfile
import time
import unittest
from unittest import mock

from PIL import Image

from toolhub import jobs, qr_style, storage
from toolhub.services import qr_service as service


def logo_data():
    buffer = io.BytesIO()
    Image.new("RGB", (120, 120), (220, 20, 60)).save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


class QrServiceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.down = os.path.join(folder.name, "down")
        self.up = os.path.join(folder.name, "up")
        os.makedirs(self.down)
        os.makedirs(self.up)
        for patcher in (mock.patch.object(storage, "UPLOAD_DIR", self.up),
                        mock.patch.object(storage, "DOWNLOAD_DIR", self.down),
                        mock.patch.object(service, "DOWNLOAD_DIR", self.down)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_job(self, text, fmt="png", raw_style=None, name=""):
        style, warnings = qr_style.parse_style(raw_style, fmt)
        job_id = jobs.create_job("qr-generate")
        jobs.run_job(job_id, service.work_qr_generate, text, fmt, name, style, warnings)
        for _ in range(500):
            job = jobs.get_job(job_id)
            if job["status"] in ("done", "error"):
                return job
            time.sleep(0.02)
        self.fail("o job não terminou")

    def test_without_style_creates_the_simple_file(self):
        job = self.run_job("https://exemplo.com", name="meu qr.png")
        self.assertEqual(job["status"], "done")
        self.assertEqual(job["title"], "meu_qr.png")
        self.assertIsNone(job.get("note"))
        self.assertTrue(os.path.exists(os.path.join(self.down, job["filename"])))

    def test_styled_png_and_svg_are_created(self):
        png = self.run_job("https://exemplo.com", raw_style={"shape": "circle", "fg": "#1b4f72"})
        svg = self.run_job("https://exemplo.com", "svg", {"shape": "gapped", "fg": "#1b4f72"})
        self.assertEqual((png["status"], svg["status"]), ("done", "done"))
        self.assertTrue(png["filename"].endswith(".png"))
        self.assertTrue(svg["filename"].endswith(".svg"))

    def test_warnings_become_the_job_note(self):
        job = self.run_job("https://exemplo.com", raw_style={"fg": "#777777"})
        self.assertEqual(job["status"], "done")
        self.assertIn("contraste", job["note"])

    def test_text_that_does_not_fit_with_logo_gets_a_friendly_error(self):
        job = self.run_job("x" * 1500, raw_style={"logo": logo_data()})
        self.assertEqual(job["status"], "error")
        self.assertIn("logo", job["error"])
        self.assertEqual(os.listdir(self.down), [])

    def test_text_that_does_not_fit_gets_a_friendly_error(self):
        job = self.run_job("x" * 3000)
        self.assertEqual(job["status"], "error")
        self.assertIn("excede a capacidade", job["error"])

    def test_failure_while_saving_removes_the_partial_file(self):
        def broken(qr, style, fmt, path):
            with open(path, "wb") as f:
                f.write(b"parcial")
            raise OSError("disco cheio")
        with mock.patch.object(service, "save_image", broken):
            job = self.run_job("https://exemplo.com")
        self.assertEqual(job["status"], "error")
        self.assertEqual(os.listdir(self.down), [])


if __name__ == "__main__":
    unittest.main()
