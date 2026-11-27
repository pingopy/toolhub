"""Fontes e quebra de linha para o texto traduzido.

O motor de layout só conhece as 14 fontes padrão do PDF. Elas cobrem o Latin-1 (inglês, português,
espanhol, francês, alemão, italiano etc.), mas não têm letras como "ł", "ő" e "ș", nem cirílico,
grego ou japonês, chinês e coreano: esses caracteres saem como quadrados. Aqui escolhemos, pelo
idioma de destino, uma fonte que tenha as letras.

- Idiomas com letras latinas estendidas, cirílico ou grego: uma fonte TrueType com as quatro
  variações (normal, negrito, itálico e negrito-itálico; as que faltarem usam a mais próxima),
  procurada na pasta `fonts/` do projeto (ou em TOOLHUB_FONT_DIR) e depois nas fontes do sistema
  (DejaVu Sans, Liberation Sans ou Arial).
- Japonês, chinês e coreano: fontes CID do ReportLab. Não vão embutidas no PDF; o leitor usa uma
  fonte asiática instalada no aparelho.
- Árabe, hindi e tailandês: ainda não suportados (precisam de formas contextuais e, no árabe,
  de escrita da direita para a esquerda).
"""
import os
import re

from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont

from toolhub.config import BASE_DIR

CJK_FONTS = {"ja": "HeiseiKakuGo-W5", "ko": "HYGothic-Medium", "zh-cn": "STSong-Light", "zh-tw": "MSung-Light"}
UNICODE_TARGETS = {"cs", "pl", "hu", "ro", "tr", "lt", "lv", "sl", "hr", "sk", "vi", "ru", "uk", "bg", "el"}
UNSUPPORTED_TARGETS = {"ar", "hi", "th"}

FAMILIES = (
    ("DejaVuSans", ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans-Oblique.ttf", "DejaVuSans-BoldOblique.ttf")),
    ("LiberationSans", ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf",
                        "LiberationSans-Italic.ttf", "LiberationSans-BoldItalic.ttf")),
    ("Arial", ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf")),
)

CJK_CHARS = "\u3000-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff00-\uffef\uac00-\ud7af"
CJK_RE = re.compile("[" + CJK_CHARS + "]")
TOKEN_RE = re.compile("[" + CJK_CHARS + "]|[^\\s" + CJK_CHARS + "]+|\\s+")
NO_START = set("、。，．：；！？）］｝〕〉》」』】ー・ゝゞぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮ,.!?)]}%")
NO_END = set("（［｛〔〈《「『【([{")

_registered = {}


class FontUnavailable(Exception):
    """Não há fonte para o idioma de destino neste servidor."""


def font_dirs():
    windows = os.environ.get("WINDIR") or os.environ.get("SystemRoot")
    dirs = [os.environ.get("TOOLHUB_FONT_DIR"), os.path.join(BASE_DIR, "fonts"),
            os.path.join(windows, "Fonts") if windows else None,
            "/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/truetype/liberation",
            "/usr/share/fonts/TTF", "/usr/share/fonts/dejavu", "/usr/share/fonts/liberation",
            "/Library/Fonts", "/System/Library/Fonts/Supplemental"]
    return [d for d in dirs if d and os.path.isdir(d)]


def find_unicode_family():
    """Quatro caminhos (normal, negrito, itálico, negrito-itálico). Só o normal é obrigatório:
    o pacote fonts-dejavu-core, comum em servidores Linux, não traz o itálico."""
    for folder in font_dirs():
        for _, files in FAMILIES:
            found = [os.path.join(folder, name) for name in files]
            found = [p if os.path.isfile(p) else None for p in found]
            if not found[0]:
                continue
            regular, bold, italic, bold_italic = found
            bold = bold or regular
            italic = italic or regular
            return [regular, bold, italic, bold_italic or (bold if bold != regular else italic)]
    return None


def register_unicode_family():
    paths = find_unicode_family()
    if not paths:
        raise FontUnavailable("Este servidor não tem uma fonte com as letras desse idioma. "
                              "Instale a DejaVu Sans ou coloque os arquivos dela na pasta fonts/.")
    key = tuple(paths)
    if key not in _registered:
        names = []
        for style, path in zip(("R", "B", "I", "BI"), paths):
            name = "ToolhubSans-" + style
            pdfmetrics.registerFont(TTFont(name, path))
            names.append(name)
        _registered[key] = names
    return _registered[key]


def style_index(base_font):
    bold = "Bold" in base_font
    italic = "Oblique" in base_font or "Italic" in base_font
    return (1 if bold else 0) + (2 if italic else 0)


def font_map(target):
    """Devolve uma função (fonte original -> fonte do idioma), ou None se as fontes padrão bastam."""
    if target in UNSUPPORTED_TARGETS:
        raise FontUnavailable("Esse idioma de destino ainda não é suportado nos PDFs.")
    if target in CJK_FONTS:
        name = CJK_FONTS[target]
        if name not in _registered:
            pdfmetrics.registerFont(UnicodeCIDFont(name))
            _registered[name] = name
        return lambda base: name
    if target in UNICODE_TARGETS:
        names = register_unicode_family()
        return lambda base: names[style_index(base)]
    return None


def wrap_cjk(text, font, size, width):
    def measure(s):
        return pdfmetrics.stringWidth(s, font, size)

    tokens = []
    for tok in TOKEN_RE.findall(text):
        if not tok.isspace() and not CJK_RE.match(tok) and measure(tok) > width and len(tok) > 1:
            tokens.extend(tok)
        else:
            tokens.append(tok)
    lines = [""]
    for tok in tokens:
        cur = lines[-1]
        if tok.isspace():
            if cur and not cur.endswith(" "):
                lines[-1] = cur + " "
            continue
        if not cur or measure(cur + tok) <= width:
            lines[-1] = cur + tok
        elif len(tok) == 1 and tok in NO_START:
            lines[-1] = cur + tok
        else:
            keep = cur.rstrip()
            carry = ""
            if keep and keep[-1] in NO_END:
                keep, carry = keep[:-1], keep[-1]
            lines[-1] = keep
            lines.append(carry + tok)
    return [line.strip() for line in lines if line.strip()] or [text]


def split_lines(text, font, size, width):
    """Quebra o texto em linhas. Latim usa o mesmo método de antes; CJK quebra por caractere."""
    if CJK_RE.search(text):
        return wrap_cjk(text, font, size, width)
    return simpleSplit(text, font, size, width)
