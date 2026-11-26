import logging
import os
import re
import tempfile
import unittest

from pdfminer.high_level import extract_pages
from pdfminer.layout import LTCurve, LTLine, LTRect, LTTextBox
from pypdf import PdfReader
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

from toolhub import pdf_layout

logging.disable(logging.WARNING)
LOREM = "Lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. "


def paragraph(c, x, top, width, text, size=10, pitch=13):
    c.setFillColorRGB(0.1, 0.1, 0.1)
    c.setFont("Helvetica", size)
    y = top - size
    for line in simpleSplit(text, "Helvetica", size, width):
        c.drawString(x, y, line)
        y -= pitch
    return y + pitch - 3


def chrome(c, k, n):
    c.setFillColorRGB(0.1, 0.2, 0.15)
    c.rect(0, 800, 595, 42, fill=1, stroke=0)
    c.setFillColorRGB(0.8, 0.9, 0.3)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(40, 817, "HEADER BRAND")
    c.setStrokeColorRGB(0.4, 0.4, 0.4)
    c.line(40, 45, 555, 45)
    c.setFont("Helvetica", 8)
    c.drawString(40, 30, "Footer note text")
    c.drawRightString(555, 30, "Page %d of %d" % (k, n))


def make_overflow(path):
    c = canvas.Canvas(path, pagesize=(595, 842))
    for k in (1, 2):
        chrome(c, k, 2)
        c.setFillColorRGB(0.1, 0.4, 0.2)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(40, 770, "Title of page %d" % k)
        y = paragraph(c, 40, 750, 515, (LOREM + "Paragraph A%d. " % k) * 4)
        c.setFillColorRGB(0.2, 0.5, 0.9)
        c.rect(40, y - 30, 200, 16, fill=1, stroke=0)
        y -= 44
        if k == 1:
            for r in range(1, 7):
                c.setFillColorRGB(0.93, 0.95, 0.97)
                c.rect(40, y - 18, 515, 18, fill=1, stroke=0)
                c.setFillColorRGB(0.2, 0.2, 0.2)
                c.setFont("Helvetica", 8)
                for ci, x in enumerate((46, 200, 360)):
                    c.drawString(x, y - 12, "Cell r%dc%d" % (r, ci + 1))
                y -= 18
            paragraph(c, 40, y - 14, 515, (LOREM + "Paragraph B. ") * 6)
        else:
            paragraph(c, 40, y, 515, (LOREM + "Paragraph C. ") * 3)
        c.showPage()
    c.save()


def make_columns(path):
    c = canvas.Canvas(path, pagesize=(595, 842))
    chrome(c, 1, 1)
    left = paragraph(c, 40, 740, 240, (LOREM + "Left column text. ") * 4)
    right = paragraph(c, 315, 740, 240, (LOREM + "Right column text. ") * 4)
    c.setFillColorRGB(0.9, 0.4, 0.2)
    c.rect(40, left - 30, 240, 14, fill=1, stroke=0)
    c.rect(315, right - 30, 240, 14, fill=1, stroke=0)
    paragraph(c, 40, left - 50, 240, "Left note below the bar. " * 3)
    paragraph(c, 315, right - 50, 240, "Right note below the bar. " * 3)
    c.showPage()
    c.save()


def make_table(path):
    c = canvas.Canvas(path, pagesize=(595, 842))
    chrome(c, 1, 1)
    y, xs = 700, (46, 160, 290, 430)
    for r in range(5):
        c.setFillColorRGB(0.9, 0.93, 0.97)
        c.rect(40, y - 20, 515, 20, fill=1, stroke=0)
        c.setFillColorRGB(0.1, 0.1, 0.1)
        c.setFont("Helvetica", 9)
        for ci, x in enumerate(xs):
            c.drawString(x, y - 14, "Item %d%d" % (r, ci))
        y -= 20
    c.showPage()
    c.save()


def geometry(path):
    pages = []
    for page in extract_pages(path):
        texts = [(e.bbox, e.get_text().strip()) for e in page if isinstance(e, LTTextBox)]
        shapes = [e.bbox for e in page if isinstance(e, (LTRect, LTCurve, LTLine))]
        pages.append(dict(texts=texts, shapes=shapes, W=page.width, H=page.height))
    return pages


def overlap(a, b):
    return a[0] < b[2] - 0.5 and a[2] > b[0] + 0.5 and a[1] < b[3] - 0.5 and a[3] > b[1] + 0.5


def body_words(pages):
    return sorted(w for p in pages for b, t in p["texts"] if 45 < b[1] and b[3] < 800 for w in t.split())


class LayoutTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name

    def run_layout(self, maker, translate):
        src, dst = os.path.join(self.dir, "a.pdf"), os.path.join(self.dir, "b.pdf")
        maker(src)
        report = pdf_layout.translate_pdf(src, dst, translate)
        return report, geometry(src), geometry(dst)

    def assert_no_text_overlap(self, pages):
        for p in pages:
            for i, (a, _) in enumerate(p["texts"]):
                for b, _ in p["texts"][i + 1:]:
                    self.assertFalse(overlap(a, b))

    def test_overflow_continues_on_new_pages(self):
        def translate(t):
            if t.startswith("Lorem"):
                return (t + " ") * 9
            return re.sub(r"Page (\d+) of (\d+)", r"Pagina \1 de \2", t)
        report, before, after = self.run_layout(make_overflow, translate)
        self.assertGreater(len(after), len(before))
        expected = sorted(w for p in before for b, t in p["texts"] if 45 < b[1] and b[3] < 800
                          for w in translate(" ".join(t.split())).split())
        self.assertEqual(expected, body_words(after))
        for number, page in enumerate(after, 1):
            footer = [t for b, t in page["texts"] if b[1] < 40]
            self.assertIn("Pagina %d de %d" % (number, len(after)), footer)
            self.assertTrue(any(b[3] > 800 for b, _ in page["texts"]))
            self.assertTrue(all(b[1] >= 50 for b, _ in page["texts"] if b[1] > 40))
        self.assert_no_text_overlap(after)
        self.assertEqual({(round(s[0]), round(s[2])) for p in before for s in p["shapes"]},
                         {(round(s[0]), round(s[2])) for p in after for s in p["shapes"]})
        self.assertEqual(sum(len(p["shapes"]) for p in before) + 2 * (len(after) - len(before)),
                         sum(len(p["shapes"]) for p in after))

    def test_columns_shift_independently(self):
        report, before, after = self.run_layout(
            make_columns, lambda t: (t + " ") * 2 if "Left column" in t else t)

        def tops(page, left):
            return sorted(round(s[3]) for s in page["shapes"] if 100 < s[1] < 790 and (s[0] < 200) == left)
        self.assertEqual(tops(before[0], False), tops(after[0], False))
        self.assertLess(tops(after[0], True)[0], tops(before[0], True)[0])
        self.assert_no_text_overlap(after)

    def test_wide_text_shrinks_or_wraps_and_rows_follow(self):
        report, before, after = self.run_layout(
            make_table, lambda t: t + " com descricao traduzida bem mais longa" if t.endswith("2") else t)
        self.assertTrue(any(a in ("wrap", "shrunk") for _, a, _ in report["actions"]))
        self.assert_no_text_overlap(after)
        self.assertEqual({(round(s[0]), round(s[2])) for s in before[0]["shapes"]},
                         {(round(s[0]), round(s[2])) for s in after[0]["shapes"]})

    def test_unsupported_operators_fall_back_without_losing_text(self):
        src, dst = os.path.join(self.dir, "a.pdf"), os.path.join(self.dir, "b.pdf")
        c = canvas.Canvas(src, pagesize=(595, 842))
        c.setFillAlpha(0.5)
        c.rect(40, 600, 300, 60, fill=1, stroke=0)
        c.setFillAlpha(1)
        c.drawString(50, 630, "Alpha text")
        c.showPage()
        c.save()
        report = pdf_layout.translate_pdf(src, dst, lambda t: "Texto alfa" if t == "Alpha text" else t)
        self.assertIn(0, report["unsafe"])
        self.assertIn("Texto alfa", PdfReader(dst).pages[0].extract_text())


if __name__ == "__main__":
    unittest.main()
