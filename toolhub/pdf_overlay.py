"""Traducao de PDF (issue #22): troca o texto na propria pagina original.

Mantem desenhos, fundos, bordas e imagens; remove os blocos de texto e escreve a traducao
na mesma posicao, fonte, tamanho e cor. Ainda sem reflow, sem NVIDIA e so com fontes padrao.
"""
import io
import re

from pdfminer.high_level import extract_pages
from pdfminer.layout import LAParams, LTChar, LTCurve, LTFigure, LTLine, LTRect, LTTextBox, LTTextLine
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

SAFE_FONTS = {"Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique",
              "Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic",
              "Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique"}


def _font(name):
    name = name.split("+")[-1]
    return name if name in SAFE_FONTS else "Helvetica"


def _rgb(color):
    if isinstance(color, (int, float)):
        color = (color,)
    color = tuple(color or (0,))
    if len(color) == 1:
        return (color[0],) * 3
    if len(color) == 3:
        return color
    if len(color) == 4:
        c, m, y, k = color
        return ((1 - c) * (1 - k), (1 - m) * (1 - k), (1 - y) * (1 - k))
    return (0, 0, 0)


def read_blocks(path):
    pages = []
    for layout in extract_pages(path, laparams=LAParams(line_margin=0.3)):
        blocks, shapes = [], []
        for e in layout:
            if isinstance(e, LTTextBox):
                lines = [l for l in e if isinstance(l, LTTextLine)]
                chars = [c for c in lines[0] if isinstance(c, LTChar)]
                first = chars[0]
                pitch = (lines[0].bbox[3] - lines[1].bbox[3]) if len(lines) > 1 else first.size * 1.2
                blocks.append(dict(text=" ".join(l.get_text().strip() for l in lines), bbox=e.bbox,
                                   font=_font(first.fontname), size=first.size, baseline=first.matrix[5],
                                   color=_rgb(first.graphicstate.ncolor), pitch=pitch, nlines=len(lines)))
            elif isinstance(e, (LTRect, LTCurve, LTLine, LTFigure)):
                shapes.append(e.bbox)
        pages.append(dict(W=layout.width, H=layout.height, blocks=blocks, shapes=shapes))
    return pages


def _align(b, width):
    x0, _, x1, _ = b["bbox"]
    if abs((x0 + x1) / 2 - width / 2) < 4:
        return "center"
    if x0 > width / 2 and abs(x1 - (width - 43)) < 12:
        return "right"
    return "left"


def translate_in_place(src, dst, translate):
    pages = read_blocks(src)
    reader, writer, report = PdfReader(src), PdfWriter(), []
    for number, info in enumerate(pages):
        page = writer.add_page(reader.pages[number])
        data = page.get_contents().get_data().decode("latin1")
        stream = DecodedStreamObject()
        stream.set_data(re.sub(r"BT\b.*?\bET\b", "", data, flags=re.S).encode("latin1"))
        page[NameObject("/Contents")] = writer._add_object(stream)
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=(info["W"], info["H"]))
        for b in info["blocks"]:
            x0, y0, x1, y1 = b["bbox"]
            text, width = translate(b["text"]), x1 - x0
            lines = simpleSplit(text, b["font"], b["size"], width) if b["nlines"] > 1 else [text]
            c.setFillColorRGB(*b["color"])
            c.setFont(b["font"], b["size"])
            align = _align(b, info["W"])
            for k, line in enumerate(lines):
                w = c.stringWidth(line, b["font"], b["size"])
                x = x0 if align == "left" else (x1 - w if align == "right" else (x0 + x1) / 2 - w / 2)
                c.drawString(x, b["baseline"] - k * b["pitch"], line)
            new_w = max(c.stringWidth(l, b["font"], b["size"]) for l in lines)
            report.append(dict(page=number + 1, text=text[:40], lines_old=b["nlines"], lines_new=len(lines),
                               wider=new_w > width * 1.02, bbox=b["bbox"],
                               new_bottom=b["baseline"] - (len(lines) - 1) * b["pitch"] - b["size"] * 0.25))
        c.showPage()
        c.save()
        buf.seek(0)
        page.merge_page(PdfReader(buf).pages[0])
    with open(dst, "wb") as f:
        writer.write(f)
    return pages, report
