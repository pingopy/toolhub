import io
import os
import tempfile
import unittest

from pdfminer.high_level import extract_pages
from pdfminer.layout import LTFigure, LTTextBox
from PIL import Image
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfgen import canvas

from toolhub import pdf_reflow

BODY = ("Lorem ipsum dolor sit amet, consectetur adipiscing elit. " * 12).strip()
LONG = {"Title": "Titulo", BODY: BODY + " " + BODY[: len(BODY) // 2]}
HUGE = {"Title": "Titulo", BODY: (BODY + " ") * 6}


def build_pdf(path):
    figure = io.BytesIO()
    Image.new("RGB", (600, 400), (70, 120, 180)).save(figure, "PNG")
    figure.seek(0)
    c = canvas.Canvas(path, pagesize=(612, 792))
    c.setFont("Helvetica", 26)
    c.drawCentredString(306, 732, "Title")
    y = 682
    c.setFont("Helvetica", 11)
    for line in simpleSplit(BODY, "Helvetica", 11, 468):
        y -= 14
        c.drawString(72, y, line)
    y -= 18
    c.drawImage(ImageReader(figure), 130, y - 234, 351, 234)
    c.showPage()
    c.setFont("Helvetica", 26)
    c.drawCentredString(306, 732, "Title")
    c.save()


def figures(path):
    found = []
    for number, page in enumerate(extract_pages(path), 1):
        found += [(number, tuple(round(v) for v in e.bbox)) for e in page if isinstance(e, LTFigure)]
    return found


class ReflowTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.source = os.path.join(self.folder.name, "source.pdf")
        self.result = os.path.join(self.folder.name, "result.pdf")
        build_pdf(self.source)

    def run_reflow(self, mapping):
        pages = pdf_reflow.extract(self.source)
        laid_out = pdf_reflow.reflow(pages, lambda text: mapping.get(text, text))
        pdf_reflow.render(laid_out, self.result)
        return laid_out

    def test_identity_keeps_figure_position(self):
        self.run_reflow({})
        self.assertEqual(figures(self.source), figures(self.result))

    def test_growth_moves_figure_down_only(self):
        self.run_reflow(LONG)
        (_, before), = figures(self.source)
        (_, after), = figures(self.result)
        self.assertEqual((before[0], before[2]), (after[0], after[2]))
        self.assertEqual(before[3] - before[1], after[3] - after[1])
        self.assertLess(after[1], before[1])

    def test_overflow_goes_to_next_page_with_fixed_header(self):
        laid_out = self.run_reflow(HUGE)
        self.assertGreaterEqual(len(laid_out), 2)
        self.assertTrue(laid_out[1]["items"])
        pages = list(extract_pages(self.result))
        self.assertEqual(len(pages), len(laid_out))
        for page in pages:
            headers = [e for e in page if isinstance(e, LTTextBox) and e.y0 > 712]
            self.assertEqual(len(headers), 1)
            self.assertIn("Titulo", headers[0].get_text())
            for e in page:
                self.assertGreaterEqual(e.y0, pdf_reflow.BOTTOM_MARGIN - 1)

    def test_original_text_is_not_left_behind(self):
        self.run_reflow(LONG)
        text = " ".join(e.get_text() for page in extract_pages(self.result) for e in page if isinstance(e, LTTextBox))
        self.assertNotIn("Title", text.replace("Titulo", ""))


if __name__ == "__main__":
    unittest.main()
