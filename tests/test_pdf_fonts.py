import os
import tempfile
import unittest

from pdfminer.high_level import extract_text
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from toolhub import pdf_fonts, pdf_layout

TITLE = "Temperature alert report"
BODY = "If the temperature is below 5 degrees or above 30 degrees, the system sends an alert to the operator on duty."
TRANSLATIONS = {
    "pl": {TITLE: "Raport alarmu temperatury", BODY: "Jeśli temperatura spadnie poniżej 5 stopni, system wyśle alarm. Zażółć gęślą jaźń."},
    "ru": {TITLE: "Отчёт о температурных тревогах", BODY: "Если температура ниже 5 градусов, система отправляет оповещение дежурному оператору."},
    "ja": {TITLE: "温度アラートレポート", BODY: "温度が5度未満または30度を超える場合、システムは当番のオペレーターにアラートを送信します。"},
}


def make_source(path):
    page = canvas.Canvas(path, pagesize=A4)
    page.setFont("Helvetica-Bold", 18)
    page.drawString(56, 760, TITLE)
    page.setFont("Helvetica", 11)
    page.drawString(56, 720, "If the temperature is below 5 degrees or above 30 degrees,")
    page.drawString(56, 706, "the system sends an alert to the operator on duty.")
    page.save()


class WrapTests(unittest.TestCase):
    def test_latin_text_wraps_like_before(self):
        text = "Hello brave new world of text that needs a few lines"
        self.assertEqual(pdf_fonts.split_lines(text, "Helvetica", 11, 90), simpleSplit(text, "Helvetica", 11, 90))

    def test_cjk_text_wraps_by_character_within_the_width(self):
        font = pdf_fonts.CJK_FONTS["ja"]
        pdf_fonts.font_map("ja")
        text = "温度が5度未満または30度を超える場合、システムは当番のオペレーターにアラートを送信します。詳細は https://example.com.br/ajuda を参照してください。"
        lines = pdf_fonts.split_lines(text, font, 11, 200)
        self.assertGreater(len(lines), 2)
        for line in lines:
            self.assertLessEqual(stringWidth(line, font, 11), 200 + 11)
            self.assertNotIn(line[0], pdf_fonts.NO_START)
        self.assertEqual("".join(lines).replace(" ", ""), text.replace(" ", ""))

    def test_long_word_in_cjk_text_is_broken(self):
        font = pdf_fonts.CJK_FONTS["ja"]
        pdf_fonts.font_map("ja")
        lines = pdf_fonts.split_lines("リンク https://example.com/" + "a" * 80, font, 11, 120)
        self.assertGreater(len(lines), 2)


class FontMapTests(unittest.TestCase):
    def test_standard_fonts_are_enough_for_latin1_languages(self):
        for target in ("pt-br", "en", "es-es", "fr", "de", "it", "nl", "sv", "et", "id"):
            self.assertIsNone(pdf_fonts.font_map(target))

    def test_unsupported_targets_raise(self):
        for target in ("ar", "hi", "th"):
            with self.assertRaises(pdf_fonts.FontUnavailable):
                pdf_fonts.font_map(target)

    def test_cjk_targets_use_cid_fonts(self):
        for target, name in pdf_fonts.CJK_FONTS.items():
            self.assertEqual(pdf_fonts.font_map(target)("Helvetica"), name)

    def test_style_index(self):
        self.assertEqual([pdf_fonts.style_index(n) for n in ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique", "Times-Italic")],
                         [0, 1, 2, 3, 2])

    def test_missing_font_family_is_reported(self):
        original = pdf_fonts.find_unicode_family
        pdf_fonts.find_unicode_family = lambda: None
        try:
            with self.assertRaisesRegex(pdf_fonts.FontUnavailable, "fonte"):
                pdf_fonts.font_map("pl")
        finally:
            pdf_fonts.find_unicode_family = original


class LayoutWithFontsTests(unittest.TestCase):
    def translate(self, target):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        src, dst = os.path.join(folder.name, "src.pdf"), os.path.join(folder.name, "out.pdf")
        make_source(src)
        mapping = TRANSLATIONS[target]
        pdf_layout.translate_pdf(src, dst, lambda text: mapping.get(text, text), font_for=pdf_fonts.font_map(target))
        return extract_text(dst)

    def test_japanese_text_is_kept_as_real_characters(self):
        text = self.translate("ja")
        self.assertIn("温度アラートレポート", text)
        self.assertIn("アラートを送信します", text.replace("\n", ""))

    @unittest.skipUnless(pdf_fonts.find_unicode_family(), "nenhuma fonte Unicode encontrada")
    def test_polish_and_russian_letters_are_not_lost(self):
        self.assertIn("Zażółć gęślą jaźń", self.translate("pl").replace("\n", " "))
        self.assertIn("Отчёт о температурных тревогах", self.translate("ru"))


if __name__ == "__main__":
    unittest.main()
