import os
import re
import tempfile
import unittest

from pypdf import PdfReader
from reportlab.pdfgen import canvas

from toolhub import pdf_overlay

MAPPING = {"Test Field": "Campo de teste", "Dark Title": "Titulo escuro", "Status": "Estado"}


def build_pdf(path):
    c = canvas.Canvas(path, pagesize=(595, 842))
    c.setFillColorRGB(0.1, 0.2, 0.15)
    c.rect(40, 700, 500, 80, fill=1, stroke=0)
    c.setFillColorRGB(0.1, 0.8, 0.5)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(60, 740, "Dark Title")
    c.setFillColorRGB(0.2, 0.4, 0.9)
    c.rect(40, 600, 200, 20, fill=1, stroke=0)
    c.setStrokeColorRGB(0.5, 0.5, 0.5)
    c.rect(40, 500, 300, 40, fill=0, stroke=1)
    c.setFillColorRGB(0.8, 0.1, 0.1)
    c.setFont("Helvetica", 9)
    c.drawString(50, 515, "Test Field")
    c.drawString(250, 515, "Status")
    c.showPage()
    c.save()


def operators(path):
    data = PdfReader(path).pages[0].get_contents().get_data().decode("latin1")
    return {k: len(re.findall(r"(?m)\s" + k + r"\s", data + "\n")) for k in ("f", "S", "re")}


class OverlayTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = os.path.join(folder.name, "a.pdf")
        self.result = os.path.join(folder.name, "b.pdf")
        build_pdf(self.source)
        self.pages, self.report = pdf_overlay.translate_in_place(
            self.source, self.result, lambda t: MAPPING.get(t, t))

    def test_text_is_replaced(self):
        text = PdfReader(self.result).pages[0].extract_text()
        self.assertIn("Campo de teste", text)
        self.assertNotIn("Test Field", text)

    def test_drawings_are_kept(self):
        before, after = operators(self.source), operators(self.result)
        self.assertEqual(before["f"], after["f"])
        self.assertEqual(before["S"], after["S"])
        self.assertGreaterEqual(after["re"], before["re"])

    def test_text_color_is_kept(self):
        block = next(b for b in self.pages[0]["blocks"] if b["text"] == "Dark Title")
        self.assertAlmostEqual(block["color"][1], 0.8, places=2)
        data = PdfReader(self.result).pages[0].get_contents().get_data().decode("latin1")
        self.assertIn("0.1 0.8 0.5 rg", data)

    def test_positions_are_kept(self):
        for old, new in zip(self.pages[0]["blocks"], pdf_overlay.read_blocks(self.result)[0]["blocks"]):
            self.assertAlmostEqual(old["baseline"], new["baseline"], delta=1.0)


if __name__ == "__main__":
    unittest.main()
