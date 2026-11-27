"""Estilo do QR Code: validação das opções, checagem de contraste e desenho da imagem.

Sem dependência do Flask. Sem opções de estilo, o resultado é o mesmo QR Code simples
(preto sobre branco) gerado antes desta etapa.
"""
import base64
import binascii
import io
import os
import re
from dataclasses import dataclass

from toolhub.errors import UserError

SHAPES = {
    "square": "Quadrado",
    "rounded": "Arredondado",
    "circle": "Círculo",
    "gapped": "Quadrados com espaço",
    "vbars": "Barras verticais",
    "hbars": "Barras horizontais",
}
SVG_SHAPES = ("square", "circle", "gapped")
GRADIENTS = ("none", "horizontal", "vertical", "radial", "square")
SIZES = {"small": 6, "medium": 8, "large": 12, "xlarge": 16}
DEFAULT_SIZE = "medium"
FORMATS = ("png", "svg")

MAX_LOGO_B64 = 700_000
MAX_LOGO_BYTES = 512 * 1024
MAX_LOGO_SIDE = 2000
LOGO_FORMATS = ("PNG", "JPEG", "WEBP")
MAX_FRAME_TEXT = 40

MIN_CONTRAST = 3.0
WARN_CONTRAST = 4.5

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_BLACK = (0, 0, 0)
_WHITE = (255, 255, 255)

_FONT_CANDIDATES = (
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
)


@dataclass
class Style:
    shape: str = "square"
    fg: tuple = _BLACK
    bg: tuple = _WHITE
    gradient: str = "none"
    fg2: tuple = None
    size: str = DEFAULT_SIZE
    logo: object = None
    frame_text: str = ""

    @property
    def box_size(self):
        return SIZES[self.size]

    @property
    def is_default(self):
        return (
            self.shape == "square" and self.fg == _BLACK and self.bg == _WHITE
            and self.gradient == "none" and self.size == DEFAULT_SIZE
            and self.logo is None and not self.frame_text
        )

    def fg_colors(self):
        return [self.fg] + ([self.fg2] if self.gradient != "none" else [])


def _color(raw, label):
    if not isinstance(raw, str) or not _HEX.match(raw.strip()):
        raise UserError(f"{label}: use uma cor no formato #RRGGBB, por exemplo #1B4F72.")
    value = raw.strip().lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def to_hex(color):
    return "#{:02x}{:02x}{:02x}".format(*color)


def luminance(color):
    def channel(v):
        v = v / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(v) for v in color)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _decode_logo(raw):
    from PIL import Image, UnidentifiedImageError

    if not isinstance(raw, str) or not raw:
        raise UserError("O logo enviado não é válido.")
    payload = raw.split(",", 1)[1] if raw.startswith("data:") and "," in raw else raw
    if len(payload) > MAX_LOGO_B64:
        raise UserError("O logo é grande demais. Use uma imagem de até 500 KB.")
    try:
        data = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise UserError("O logo enviado não é válido.") from exc
    if len(data) > MAX_LOGO_BYTES:
        raise UserError("O logo é grande demais. Use uma imagem de até 500 KB.")
    try:
        probe = Image.open(io.BytesIO(data))
        if probe.format not in LOGO_FORMATS:
            raise UserError("O logo precisa ser PNG, JPG ou WEBP.")
        if max(probe.size) > MAX_LOGO_SIDE:
            raise UserError(f"O logo é grande demais. Use no máximo {MAX_LOGO_SIDE} px de lado.")
        probe.load()
        return probe.convert("RGBA")
    except UserError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise UserError("Não foi possível ler o logo. Verifique se a imagem não está corrompida.") from exc


def _frame_text(raw):
    if raw in (None, ""):
        return ""
    if not isinstance(raw, str):
        raise UserError("O texto da moldura deve ser um texto.")
    text = " ".join(raw.split())
    if len(text) > MAX_FRAME_TEXT:
        raise UserError(f"O texto da moldura deve ter até {MAX_FRAME_TEXT} caracteres.")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        raise UserError("O texto da moldura tem caracteres inválidos.")
    return text


def parse_style(raw, fmt):
    """Valida as opções e devolve (Style, avisos). Levanta UserError para opções inválidas."""
    if raw is None or raw == {}:
        return Style(), []
    if not isinstance(raw, dict):
        raise UserError("As opções de estilo do QR Code são inválidas.")
    style = Style()
    shape = raw.get("shape", "square")
    if shape not in SHAPES:
        raise UserError("Escolha uma das formas disponíveis para o QR Code.")
    style.shape = shape
    style.fg = _color(raw.get("fg", "#000000"), "Cor do QR Code")
    style.bg = _color(raw.get("bg", "#ffffff"), "Cor do fundo")
    size = raw.get("size", DEFAULT_SIZE)
    if size not in SIZES:
        raise UserError("Escolha um tamanho válido para o QR Code.")
    style.size = size
    gradient = raw.get("gradient", "none")
    if gradient not in GRADIENTS:
        raise UserError("Escolha um dos degradês disponíveis.")
    style.gradient = gradient
    if gradient != "none":
        if not raw.get("fg2"):
            raise UserError("Escolha a segunda cor do degradê.")
        style.fg2 = _color(raw.get("fg2"), "Segunda cor do degradê")
    style.frame_text = _frame_text(raw.get("frame_text"))
    if raw.get("logo"):
        style.logo = _decode_logo(raw["logo"])

    if fmt == "svg":
        if style.gradient != "none" or style.logo is not None or style.frame_text:
            raise UserError("Degradê, logo e moldura só estão disponíveis no formato PNG.")
        if style.shape not in SVG_SHAPES:
            raise UserError("Esta forma só está disponível no formato PNG.")

    warnings = []
    bg_lum = luminance(style.bg)
    if any(luminance(color) >= bg_lum for color in style.fg_colors()):
        raise UserError(
            "O QR Code precisa ser mais escuro que o fundo. QR Codes claros sobre fundo escuro "
            "não são lidos por todos os aparelhos."
        )
    worst = min(contrast_ratio(color, style.bg) for color in style.fg_colors())
    if worst < MIN_CONTRAST:
        raise UserError("O contraste entre as cores é baixo demais para o QR Code ser lido. Escolha cores mais distantes.")
    if worst < WARN_CONTRAST:
        warnings.append("O contraste entre as cores está baixo. Teste a leitura com o celular antes de usar.")
    if style.logo is not None:
        warnings.append("Com logo, o QR Code usa a correção de erro máxima. Teste a leitura com o celular antes de usar.")
    return style, warnings


def _drawer(shape):
    from qrcode.image.styles.moduledrawers import pil

    return {
        "square": pil.SquareModuleDrawer,
        "rounded": pil.RoundedModuleDrawer,
        "circle": pil.CircleModuleDrawer,
        "gapped": pil.GappedSquareModuleDrawer,
        "vbars": pil.VerticalBarsDrawer,
        "hbars": pil.HorizontalBarsDrawer,
    }[shape]()


def _mask(style):
    from qrcode.image.styles import colormasks as cm

    if style.gradient == "horizontal":
        return cm.HorizontalGradiantColorMask(style.bg, style.fg, style.fg2)
    if style.gradient == "vertical":
        return cm.VerticalGradiantColorMask(style.bg, style.fg, style.fg2)
    if style.gradient == "radial":
        return cm.RadialGradiantColorMask(style.bg, style.fg, style.fg2)
    if style.gradient == "square":
        return cm.SquareGradiantColorMask(style.bg, style.fg, style.fg2)
    return cm.SolidFillColorMask(style.bg, style.fg)


def _logo_plate(style):
    """Logo sobre uma placa da cor do fundo, para separá-lo dos módulos do QR Code."""
    from PIL import Image

    side = 400
    plate = Image.new("RGBA", (side, side), style.bg + (255,))
    inner = int(side * 0.8)
    logo = style.logo.copy()
    logo.thumbnail((inner, inner), Image.Resampling.LANCZOS)
    plate.alpha_composite(logo, ((side - logo.width) // 2, (side - logo.height) // 2))
    return plate.convert("RGB")


def _font(size):
    from PIL import ImageFont

    for path in _FONT_CANDIDATES:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default(size)


def _add_frame(image, style):
    from PIL import Image, ImageDraw

    qr_w = image.width
    pad = max(12, qr_w // 14)
    text_h = max(28, qr_w // 9)
    width = qr_w + pad * 2
    height = qr_w + pad * 3 + text_h
    canvas = Image.new("RGB", (width, height), style.bg)
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=pad, fill=style.fg)
    canvas.paste(image.convert("RGB"), (pad, pad))
    size = int(text_h * 0.75)
    font = _font(size)
    limit = width - pad * 2
    while size > 10 and draw.textlength(style.frame_text, font=font) > limit:
        size -= 2
        font = _font(size)
    center_y = pad * 2 + qr_w + text_h // 2
    draw.text((width // 2, center_y), style.frame_text, fill=style.bg, font=font, anchor="mm")
    return canvas


def save_image(qr, style, fmt, path):
    """Grava o QR Code no caminho indicado, simples (padrão) ou estilizado."""
    if style is None or style.is_default:
        if fmt == "svg":
            from qrcode.image.svg import SvgPathImage

            qr.make_image(image_factory=SvgPathImage).save(path)
        else:
            qr.make_image(fill_color="black", back_color="white").save(path)
        return
    if fmt == "svg":
        from qrcode.image.svg import SvgPathImage

        class StyledSvg(SvgPathImage):
            QR_PATH_STYLE = {**SvgPathImage.QR_PATH_STYLE, "fill": to_hex(style.fg)}
            background = to_hex(style.bg)

        alias = {"square": None, "circle": "circle", "gapped": "gapped-square"}[style.shape]
        options = {"module_drawer": alias} if alias else {}
        qr.make_image(image_factory=StyledSvg, **options).save(path)
        return
    from qrcode.image.styledpil import StyledPilImage

    options = {"module_drawer": _drawer(style.shape), "color_mask": _mask(style)}
    if style.logo is not None:
        options["embedded_image"] = _logo_plate(style)
    image = qr.make_image(image_factory=StyledPilImage, **options).get_image()
    if style.frame_text:
        image = _add_frame(image, style)
    image.save(path, format="PNG")
