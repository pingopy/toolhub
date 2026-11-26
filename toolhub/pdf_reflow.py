"""PROTOTIPO (issue #22): reflow vertical de PDF com texto traduzido.

Nao integrado a rotas nem a NVIDIA. Usa pdfminer.six, pypdf e reportlab.
Limitacoes: sem colunas, sem tabelas/vetores, so fontes padrao do PDF, sem regra de orfas.
"""
import io
from dataclasses import dataclass

from pdfminer.high_level import extract_pages
from pdfminer.layout import LAParams, LTChar, LTFigure, LTTextBox, LTTextLine
from pypdf import PdfReader
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfgen import canvas

HEADER_BAND = 0.10
FOOTER_BAND = 0.07
BOTTOM_MARGIN = 50.0
SAFE_FONTS = {"Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique",
              "Times-Roman", "Times-Bold", "Times-Italic", "Times-BoldItalic",
              "Courier", "Courier-Bold", "Courier-Oblique", "Courier-BoldOblique"}


@dataclass
class Element:
    kind: str
    x0: float
    x1: float
    top: float
    bottom: float
    text: str = ""
    font: str = "Helvetica"
    size: float = 11.0
    pitch: float = 14.0
    line_h: float = 11.0
    base_off: float = 9.0
    image_index: int = -1


def _font(name):
    name = name.split("+")[-1]
    return name if name in SAFE_FONTS else "Helvetica"


def extract(path):
    pages, reader = [], PdfReader(path)
    for number, layout in enumerate(extract_pages(path, laparams=LAParams(line_margin=0.3))):
        height, width = layout.height, layout.width
        fixed, flow, images = [], [], 0
        for e in sorted(layout, key=lambda o: -o.bbox[3]):
            if isinstance(e, LTTextBox):
                lines = [line for line in e if isinstance(line, LTTextLine)]
                chars = [c for c in lines[0] if isinstance(c, LTChar)]
                size = chars[0].size
                pitch = (lines[0].bbox[3] - lines[1].bbox[3]) if len(lines) > 1 else size * 1.2
                element = Element("text", e.x0, e.x1, e.y1, e.y0,
                                  " ".join(line.get_text().strip() for line in lines),
                                  _font(chars[0].fontname), size, pitch, lines[0].height,
                                  lines[0].bbox[3] - chars[0].matrix[5])
                outside = e.y0 > height * (1 - HEADER_BAND) or e.y1 < height * FOOTER_BAND
                (fixed if outside else flow).append(element)
            elif isinstance(e, LTFigure):
                flow.append(Element("image", e.x0, e.x1, e.y1, e.y0, image_index=images))
                images += 1
        pages.append(dict(W=width, H=height, fixed=fixed, flow=flow,
                          images=[image.data for image in reader.pages[number].images]))
    return pages


def _items(page, translate):
    flow = page["flow"]
    gaps = [p.bottom - c.top for p, c in zip(flow, flow[1:])]
    typical = sorted(gaps)[len(gaps) // 2] if gaps else 12.0
    right = max([e.x1 for e in flow if e.kind == "text"] or [page["W"] - 72])
    items = []
    for index, e in enumerate(flow):
        item = dict(el=e, gap=(flow[index - 1].bottom - e.top) if index else 0.0,
                    typical=typical, cont=False, lines=None)
        if e.kind == "text":
            item["lines"] = simpleSplit(translate(e.text), e.font, e.size, right - e.x0)
        else:
            item["data"] = page["images"][e.image_index]
        items.append(item)
    return items


def _fill(page, queue, body_top):
    cursor, carry, first = body_top, [], True
    for item in queue:
        if carry:
            carry.append(item)
            continue
        e = item["el"]
        if not first and not item["cont"]:
            cursor -= item["gap"]
        if e.kind == "image":
            height = e.top - e.bottom
            if cursor - height < BOTTOM_MARGIN and not first:
                carry.append(dict(item, gap=0.0))
                continue
            page["items"].append(dict(item, y_top=cursor))
            cursor -= height
        else:
            lines, fit = item["lines"], 0
            for k in range(len(lines)):
                if cursor - (k * e.pitch + e.line_h) >= BOTTOM_MARGIN or (first and k == 0):
                    fit = k + 1
                else:
                    break
            page["items"].append(dict(item, lines=lines[:fit], y_top=cursor))
            if fit < len(lines):
                carry.append(dict(item, lines=lines[fit:], cont=True, gap=0.0))
                continue
            cursor -= (len(lines) - 1) * e.pitch + e.line_h
        first = False
    return carry


def reflow(pages, translate):
    body_top = min(p["flow"][0].top for p in pages if p["flow"])
    out, carry = [], []
    for source in pages:
        own = _items(source, translate)
        if carry and own:
            own[0]["gap"] = own[0]["typical"]
        top = source["flow"][0].top if source["flow"] else body_top
        page = dict(W=source["W"], H=source["H"], items=[],
                    fixed=[(e, translate(e.text)) for e in source["fixed"]])
        carry = _fill(page, carry + own, top)
        out.append(page)
    while carry:
        page = dict(W=out[-1]["W"], H=out[-1]["H"], fixed=out[-1]["fixed"], items=[])
        carry = _fill(page, carry, body_top)
        out.append(page)
    return out


def render(pages, path):
    c = canvas.Canvas(path)
    for page in pages:
        c.setPageSize((page["W"], page["H"]))
        for e, text in page["fixed"]:
            c.setFont(e.font, e.size)
            width = c.stringWidth(text, e.font, e.size)
            c.drawString((e.x0 + e.x1) / 2 - width / 2, e.top - e.base_off, text)
        for item in page["items"]:
            e = item["el"]
            if e.kind == "image":
                c.drawImage(ImageReader(io.BytesIO(item["data"])), e.x0,
                            item["y_top"] - (e.top - e.bottom), e.x1 - e.x0, e.top - e.bottom)
            else:
                c.setFont(e.font, e.size)
                for k, line in enumerate(item["lines"]):
                    c.drawString(e.x0, item["y_top"] - k * e.pitch - e.base_off, line)
        c.showPage()
    c.save()
