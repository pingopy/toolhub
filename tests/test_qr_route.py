import base64
import io
import os
import tempfile
import time
import unittest
from unittest import mock

from flask import Flask
from PIL import Image

from toolhub import storage
from toolhub.routes import api, qr
from toolhub.services import qr_service as service


def logo_data():
    buffer = io.BytesIO()
    Image.new("RGB", (120, 120), (220, 20, 60)).save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


class QrRouteTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.up, self.down = os.path.join(folder.name, "up"), os.path.join(folder.name, "down")
        os.makedirs(self.up)
        os.makedirs(self.down)
        for patcher in (mock.patch.object(storage, "UPLOAD_DIR", self.up),
                        mock.patch.object(storage, "DOWNLOAD_DIR", self.down),
                        mock.patch.object(service, "DOWNLOAD_DIR", self.down)):
            patcher.start()
            self.addCleanup(patcher.stop)
        app = Flask(__name__)
        app.register_blueprint(qr.bp)
        app.register_blueprint(api.bp)
        self.client = app.test_client()

    def post(self, **fields):
        payload = {"text": "https://exemplo.com", "format": "png"}
        payload.update(fields)
        return self.client.post("/qr/generate", json=payload)

    def wait_for(self, job_id):
        for _ in range(250):
            job = self.client.get("/api/jobs/" + job_id).get_json()
            if job["status"] in ("done", "error"):
                return job
            time.sleep(0.02)
        self.fail("o job não terminou")

    def test_request_without_style_still_works(self):
        response = self.post()
        self.assertEqual(response.status_code, 202)
        job = self.wait_for(response.get_json()["job_id"])
        self.assertEqual(job["status"], "done")
        self.assertTrue(os.path.exists(os.path.join(self.down, job["filename"])))

    def test_styled_request_creates_a_new_file(self):
        style = {"shape": "rounded", "fg": "#1b4f72", "bg": "#ffffff", "size": "large"}
        job = self.wait_for(self.post(style=style).get_json()["job_id"])
        self.assertEqual(job["status"], "done")
        self.assertTrue(job["filename"].endswith(".png"))

    def test_full_style_with_gradient_logo_and_frame(self):
        style = {"shape": "circle", "gradient": "radial", "fg": "#0b3d91", "fg2": "#7b1fa2",
                 "logo": logo_data(), "frame_text": "Escaneie para abrir"}
        job = self.wait_for(self.post(style=style).get_json()["job_id"])
        self.assertEqual(job["status"], "done")
        self.assertIn("logo", job["note"])

    def test_low_contrast_is_delivered_with_a_warning(self):
        job = self.wait_for(self.post(style={"fg": "#777777"}).get_json()["job_id"])
        self.assertEqual(job["status"], "done")
        self.assertIn("contraste", job["note"])

    def test_invalid_style_is_rejected_without_creating_files(self):
        cases = [
            {"shape": "estrela"},
            {"fg": "azul"},
            {"fg": "#ffffff", "bg": "#000000"},
            {"fg": "#bbbbbb", "bg": "#ffffff"},
            {"gradient": "radial"},
            {"logo": "isto não é base64!"},
            "texto",
        ]
        for style in cases:
            with self.subTest(style=style):
                response = self.post(style=style)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.get_json())
        self.assertEqual(os.listdir(self.down), [])

    def test_png_only_options_are_rejected_for_svg(self):
        for style in ({"gradient": "radial", "fg2": "#000000"}, {"logo": logo_data()},
                      {"frame_text": "Oi"}, {"shape": "rounded"}):
            with self.subTest(style=list(style)):
                response = self.post(format="svg", style=style)
                self.assertEqual(response.status_code, 400)
        job = self.wait_for(self.post(format="svg", style={"shape": "circle", "fg": "#1b4f72"}).get_json()["job_id"])
        self.assertTrue(job["filename"].endswith(".svg"))

    def test_text_too_long_for_logo_is_a_friendly_job_error(self):
        job = self.wait_for(self.post(text="x" * 1500, style={"logo": logo_data()}).get_json()["job_id"])
        self.assertEqual(job["status"], "error")
        self.assertIn("logo", job["error"])

    def test_existing_validations_are_unchanged(self):
        self.assertEqual(self.post(text="  ").status_code, 400)
        self.assertEqual(self.post(text="x" * 2301).status_code, 400)
        self.assertEqual(self.post(format="gif").status_code, 400)
        self.assertEqual(self.post(output_name="n" * 101).status_code, 400)


if __name__ == "__main__":
    unittest.main()
