import base64
import io
import os
import tempfile
import unittest

import qrcode
from PIL import Image

from toolhub import qr_style as qs
from toolhub.errors import UserError

TEXT = "https://exemplo.com/promo?x=1&nome=João"


def make_qr(style=None, text=TEXT):
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H if style and style.logo else qrcode.constants.ERROR_CORRECT_M,
        box_size=style.box_size if style else 8, border=4,
    )
    qr.add_data(text.encode("utf-8"))
    qr.make(fit=True)
    return qr


def logo_data(color=(220, 20, 60), size=200):
    buffer = io.BytesIO()
    Image.new("RGB", (size, size), color).save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


class QrStyleTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name

    def path(self, name):
        return os.path.join(self.dir, name)

    def render(self, raw, fmt="png", name=None):
        style, warnings = qs.parse_style(raw, fmt)
        qr = make_qr(style)
        path = self.path(name or "qr." + fmt)
        qs.save_image(qr, style, fmt, path)
        return style, qr, path, warnings

    def wrong_modules(self, qr, path, style, skip_center=False):
        """Compara o centro de cada módulo da imagem com a matriz do QR Code."""
        with Image.open(path) as source:
            image = source.convert("RGB")
        box, border, n = style.box_size, 4, len(qr.modules)
        wrong = 0
        for row in range(n):
            for col in range(n):
                if skip_center and abs(row - n / 2) < n * 0.28 and abs(col - n / 2) < n * 0.28:
                    continue
                pixel = image.getpixel((int((col + border + 0.5) * box), int((row + border + 0.5) * box)))
                dark = sum(pixel) / 3 < 150
                light = sum(pixel) / 3 > 190
                if (qr.modules[row][col] and not dark) or (not qr.modules[row][col] and not light):
                    wrong += 1
        return wrong

    def test_no_options_means_the_simple_qr_code(self):
        for raw in (None, {}):
            style, warnings = qs.parse_style(raw, "png")
            self.assertTrue(style.is_default)
            self.assertEqual(warnings, [])

    def test_default_output_is_identical_to_the_original_generator(self):
        from qrcode.image.svg import SvgPathImage
        qr = make_qr()
        qr.make_image(fill_color="black", back_color="white").save(self.path("old.png"))
        qr.make_image(image_factory=SvgPathImage).save(self.path("old.svg"))
        qs.save_image(qr, qs.Style(), "png", self.path("new.png"))
        qs.save_image(qr, None, "svg", self.path("new.svg"))
        for ext in ("png", "svg"):
            with open(self.path("old." + ext), "rb") as old, open(self.path("new." + ext), "rb") as new:
                self.assertEqual(old.read(), new.read())

    def test_every_shape_keeps_the_module_grid(self):
        for shape in qs.SHAPES:
            with self.subTest(shape=shape):
                style, qr, path, _ = self.render({"shape": shape, "fg": "#1b4f72"})
                self.assertEqual(self.wrong_modules(qr, path, style), 0)

    def test_gradients_keep_the_grid_and_change_color(self):
        for gradient in ("horizontal", "vertical", "radial", "square"):
            with self.subTest(gradient=gradient):
                style, qr, path, _ = self.render(
                    {"gradient": gradient, "fg": "#0b3d91", "fg2": "#7b1fa2", "shape": "rounded"})
                self.assertEqual(self.wrong_modules(qr, path, style), 0)
                with Image.open(path) as source:
                    colors = [c for _, c in source.convert("RGB").getcolors(maxcolors=100000) if sum(c) < 400]
                self.assertGreater(len(colors), 20)

    def test_sizes_change_the_image_dimensions(self):
        sizes = {}
        for name in qs.SIZES:
            style, qr, path, _ = self.render({"size": name})
            with Image.open(path) as image:
                sizes[name] = image.width
        self.assertEqual(sorted(sizes.values()), [sizes[n] for n in ("small", "medium", "large", "xlarge")])

    def test_svg_uses_the_chosen_colors_and_shape(self):
        _, _, plain, _ = self.render({"shape": "square", "fg": "#1b4f72", "bg": "#fff3e0"}, "svg", "a.svg")
        _, _, round_path, _ = self.render({"shape": "circle", "fg": "#1b4f72", "bg": "#fff3e0"}, "svg", "b.svg")
        with open(plain, encoding="utf-8") as f:
            text = f.read()
        with open(round_path, encoding="utf-8") as f:
            other = f.read()
        self.assertIn("#1b4f72", text)
        self.assertIn("#fff3e0", text)
        self.assertNotEqual(text, other)

    def test_logo_sits_in_the_center_and_leaves_the_rest_readable(self):
        style, qr, path, warnings = self.render({"logo": logo_data(), "fg": "#222222"})
        with Image.open(path) as source:
            image = source.convert("RGB")
        center = image.getpixel((image.width // 2, image.height // 2))
        self.assertGreater(center[0], 180)
        self.assertLess(center[1], 80)
        self.assertEqual(self.wrong_modules(qr, path, style, skip_center=True), 0)
        self.assertTrue(any("logo" in w.lower() for w in warnings))

    def test_frame_adds_the_caption_area(self):
        plain = qs.parse_style({"fg": "#1b4f72"}, "png")[0]
        framed, qr, path, _ = self.render({"fg": "#1b4f72", "frame_text": "  Escaneie   para abrir "})
        self.assertEqual(framed.frame_text, "Escaneie para abrir")
        with Image.open(path) as source:
            image = source.convert("RGB")
        self.assertGreater(image.height, image.width)
        self.assertEqual(image.getpixel((image.width // 2, 3)), (0x1b, 0x4f, 0x72))
        self.assertEqual(plain.frame_text, "")

    def test_rejects_invalid_options(self):
        cases = {
            "forma": {"shape": "estrela"},
            "cor": {"fg": "azul"},
            "cor curta": {"fg": "#fff"},
            "fundo": {"bg": 12},
            "tamanho": {"size": "gigante"},
            "degradê": {"gradient": "diagonal", "fg2": "#000000"},
            "sem segunda cor": {"gradient": "radial"},
            "segunda cor": {"gradient": "radial", "fg2": "vermelho"},
            "moldura longa": {"frame_text": "x" * 41},
            "moldura com controle": {"frame_text": "oi\x00"},
            "moldura não texto": {"frame_text": 5},
            "logo vazio de sentido": {"logo": "isto não é base64!"},
            "logo corrompido": {"logo": base64.b64encode(b"nao sou imagem").decode()},
            "logo grande": {"logo": "A" * (qs.MAX_LOGO_B64 + 1)},
        }
        for label, raw in cases.items():
            with self.subTest(label), self.assertRaises(UserError):
                qs.parse_style(raw, "png")
        with self.assertRaises(UserError):
            qs.parse_style("texto", "png")

    def test_logo_must_be_png_jpg_or_webp(self):
        buffer = io.BytesIO()
        Image.new("P", (20, 20)).save(buffer, "GIF")
        with self.assertRaises(UserError):
            qs.parse_style({"logo": base64.b64encode(buffer.getvalue()).decode()}, "png")

    def test_gradient_logo_frame_and_some_shapes_need_png(self):
        for raw in ({"gradient": "radial", "fg2": "#000000"}, {"logo": logo_data()},
                    {"frame_text": "Oi"}, {"shape": "rounded"}, {"shape": "vbars"}):
            with self.subTest(raw=list(raw)), self.assertRaises(UserError):
                qs.parse_style(raw, "svg")

    def test_contrast_rules(self):
        self.assertAlmostEqual(qs.contrast_ratio((0, 0, 0), (255, 255, 255)), 21.0, places=1)
        with self.assertRaises(UserError):
            qs.parse_style({"fg": "#ffffff", "bg": "#000000"}, "png")
        with self.assertRaises(UserError):
            qs.parse_style({"fg": "#ffffff", "bg": "#ffffff"}, "png")
        with self.assertRaises(UserError):
            qs.parse_style({"fg": "#bbbbbb", "bg": "#ffffff"}, "png")
        _, warnings = qs.parse_style({"fg": "#777777", "bg": "#ffffff"}, "png")
        self.assertEqual(len(warnings), 1)
        _, warnings = qs.parse_style({"fg": "#1b4f72", "bg": "#ffffff"}, "png")
        self.assertEqual(warnings, [])

    def test_every_gradient_color_is_checked_against_the_background(self):
        with self.assertRaises(UserError):
            qs.parse_style({"gradient": "horizontal", "fg": "#000000", "fg2": "#dddddd"}, "png")


if __name__ == "__main__":
    unittest.main()
