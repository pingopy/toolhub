import base64
import io
import os
import tempfile
import unittest
from unittest import mock

from flask import Flask
from PIL import Image

from toolhub import jobs, qr_style, storage
from toolhub.routes import qr
from toolhub.services import qr_service as service


def logo_data():
    buffer = io.BytesIO()
    Image.new("RGB", (120, 120), (220, 20, 60)).save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


class QrPreviewTests(unittest.TestCase):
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
        self.client = app.test_client()

    def post(self, **fields):
        payload = {"text": "https://exemplo.com", "format": "png"}
        payload.update(fields)
        return self.client.post("/qr/preview", json=payload)

    def test_returns_the_png_without_saving_anything(self):
        response = self.post(style={"shape": "rounded", "fg": "#1b4f72"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/png")
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(Image.open(io.BytesIO(response.data)).format, "PNG")
        self.assertEqual(os.listdir(self.down), [])

    def test_without_style_it_is_the_simple_qr_code(self):
        self.assertEqual(self.post().data, service.render_qr_bytes("https://exemplo.com", "png", None))

    def test_svg_preview_uses_the_chosen_colors(self):
        response = self.post(format="svg", style={"shape": "circle", "fg": "#1b4f72", "bg": "#fff3e0"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/svg+xml")
        self.assertIn(b"#1b4f72", response.data)
        self.assertIn(b"#fff3e0", response.data)

    def test_preview_is_identical_to_the_generated_file(self):
        raw = {"shape": "circle", "gradient": "radial", "fg": "#0b3d91", "fg2": "#7b1fa2", "frame_text": "Oi"}
        style, warnings = qr_style.parse_style(raw, "png")
        job_id = jobs.create_job("qr-generate")
        result = service.work_qr_generate(job_id, "https://exemplo.com", "png", "x", style, warnings)
        with open(os.path.join(self.down, result["filename"]), "rb") as f:
            saved = f.read()
        self.assertEqual(self.post(style=raw).data, saved)

    def test_invalid_requests_return_a_friendly_error(self):
        cases = [
            self.post(style={"shape": "estrela"}),
            self.post(style={"fg": "#ffffff", "bg": "#000000"}),
            self.post(format="svg", style={"gradient": "radial", "fg2": "#000000"}),
            self.post(text="  "),
            self.post(format="gif"),
            self.post(text="x" * 1500, style={"logo": logo_data()}),
        ]
        for response in cases:
            self.assertEqual(response.status_code, 400)
            self.assertIn("error", response.get_json())
        self.assertIn("logo", cases[-1].get_json()["error"])

    def test_unexpected_failure_returns_500_with_a_message(self):
        with mock.patch.object(qr, "render_qr_bytes", side_effect=RuntimeError("boom")):
            response = self.post()
        self.assertEqual(response.status_code, 500)
        self.assertIn("pré-visualização", response.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
