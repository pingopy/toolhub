"""Traducao de PDF com reflow (issue #22): edita a pagina original, move blocos e desenhos.

Fluxo: le blocos de texto (pdfminer) e desenhos (operadores do conteudo), traduz, calcula
crescimento de texto, desloca o que esta abaixo (X e tamanho preservados), continua o excesso na
pagina seguinte e escreve tudo de volta. Paginas com operadores nao suportados caem no modo
"no lugar" (sem reflow).
"""
import io
import re
import statistics
from dataclasses import dataclass, field

from pdfminer.high_level import extract_pages
from pdfminer.layout import LAParams, LTChar, LTTextBox, LTTextLine
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, NameObject
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from toolhub.pdf_fonts import split_lines
from toolhub.pdf_overlay import _font, _rgb

HEADER_BAND = 0.06
FOOTER_BAND = 0.07
MIN_SHRINK = 0.8
TOL = 1.5
PATH_OPS = {b"m", b"l", b"c", b"v", b"y", b"h", b"re"}
PAINT_OPS = {b"f", b"F", b"f*", b"S", b"s", b"B", b"B*", b"b", b"b*"}
STATE_OPS = {b"rg": "fill", b"g": "fill", b"k": "fill", b"RG": "stroke", b"G": "stroke",
             b"K": "stroke", b"w": "w", b"J": "J", b"j": "j", b"M": "M", b"d": "d"}


@dataclass
class El:
    kind: str
    x0: float
    y0: float
    x1: float
    y1: float
    page: int = 0
    fixed: bool = False
    col: int = -1
    data: dict = field(default_factory=dict)


@dataclass
class Placed:
    el: El
    top: float
    height: float
    lines: list = None
    size: float = 0.0
    action: str = "same"


def _fmt(o):
    if isinstance(o, str):
        return str(o)
    if isinstance(o, (list, ArrayObject)):
        return "[" + " ".join(_fmt(x) for x in o) + "]"
    value = float(o)
    return ("%.4f" % value).rstrip("0").rstrip(".") or "0"


def _op(operands, op):
    return " ".join([_fmt(x) for x in operands] + [op.decode()])


def parse_drawings(page):
    ops = page.get_contents().operations
    state, stack, path, pts, drawings, unsafe = {}, [], [], [], [], []
    i = 0
    while i < len(ops):
        operands, op = ops[i]
        if op == b"BT":
            while ops[i][1] != b"ET":
                if ops[i][1] in STATE_OPS:
                    state[STATE_OPS[ops[i][1]]] = _op(*ops[i])
                i += 1
        elif op == b"q":
            window = [o[1] for o in ops[i + 1:i + 4]]
            if window == [b"cm", b"Do", b"Q"]:
                a, b, c, d, e, f = [float(x) for x in ops[i + 1][0]]
                if abs(b) < 1e-6 and abs(c) < 1e-6:
                    box = (min(e, e + a), min(f, f + d), max(e, e + a), max(f, f + d))
                    drawings.append(dict(kind="image", bbox=box, raw=(a, d, e, f, _fmt(ops[i + 2][0][0]))))
                    i += 4
                    continue
            stack.append(dict(state))
        elif op == b"Q":
            state = stack.pop() if stack else {}
        elif op in STATE_OPS:
            state[STATE_OPS[op]] = _op(operands, op)
        elif op in PATH_OPS:
            path.append(_op(operands, op))
            nums = [float(x) for x in operands]
            pts += list(zip(nums[0::2], nums[1::2])) if op != b"re" else [
                (nums[0], nums[1]), (nums[0] + nums[2], nums[1] + nums[3])]
        elif op in PAINT_OPS:
            if pts:
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                drawings.append(dict(kind="shape", bbox=(min(xs), min(ys), max(xs), max(ys)),
                                     state=" ".join(state.values()), path=" ".join(path), paint=op.decode()))
            path, pts = [], []
        elif op == b"n":
            path, pts = [], []
        elif op == b"cm" and [round(float(x), 4) for x in operands] == [1, 0, 0, 1, 0, 0]:
            pass
        else:
            unsafe.append(op.decode())
        i += 1
    return drawings, sorted(set(unsafe))


def read_blocks(path):
    pages = []
    for layout in extract_pages(path, laparams=LAParams(line_margin=0.5)):
        blocks = []
        for e in layout:
            if isinstance(e, LTTextBox):
                lines = [l for l in e if isinstance(l, LTTextLine)]
                first = [c for c in lines[0] if isinstance(c, LTChar)][0]
                pitch = (lines[0].bbox[3] - lines[1].bbox[3]) if len(lines) > 1 else first.size * 1.2
                blocks.append(dict(text=" ".join(l.get_text().strip() for l in lines), bbox=e.bbox,
                                   font=_font(first.fontname), size=first.size, baseline=first.matrix[5],
                                   color=_rgb(first.graphicstate.ncolor), pitch=pitch, nlines=len(lines)))
        pages.append(dict(W=layout.width, H=layout.height, blocks=blocks))
    return pages


def _is_fixed(x0, y0, x1, y1, W, H):
    return y0 >= H * (1 - HEADER_BAND) or y1 <= H * FOOTER_BAND or (y1 - y0) >= 0.9 * H


def build_elements(number, info, drawings):
    W, H = info["W"], info["H"]
    els = []
    for b in info["blocks"]:
        x0, y0, x1, y1 = b["bbox"]
        els.append(El("text", x0, y0, x1, y1, number, _is_fixed(x0, y0, x1, y1, W, H), data=b))
    for d in drawings:
        x0, y0, x1, y1 = d["bbox"]
        els.append(El(d["kind"], x0, y0, x1, y1, number, _is_fixed(x0, y0, x1, y1, W, H), data=d))
    detect_columns(els)
    return els


def detect_columns(els):
    paras = [e for e in els if e.kind == "text" and not e.fixed and e.data["nlines"] >= 2 and e.x1 - e.x0 > 100]
    cols = []
    for a in paras:
        for b in paras:
            overlap = min(a.y1, b.y1) - max(a.y0, b.y0)
            if a.x1 + 8 <= b.x0 and overlap > 0.3 * min(a.y1 - a.y0, b.y1 - b.y0):
                for e in (a, b):
                    if not any(abs(c[0] - e.x0) < 6 for c in cols):
                        cols.append([e.x0, e.x1])
    cols.sort()
    for e in els:
        for k, (c0, c1) in enumerate(cols):
            if not e.fixed and e.x0 >= c0 - 3 and e.x1 <= c1 + 3:
                e.col = k


def _align(e, W):
    if e.data.get("nlines", 1) > 1:
        return "left"
    if abs((e.x0 + e.x1) / 2 - W / 2) < 4:
        return "center"
    if e.x0 > W / 2 and abs(e.x1 - (W - 43)) < 12:
        return "right"
    return "left"


def available_width(e, els, W):
    same_row = [o for o in els if o is not e and o.kind == "text"
                and min(o.y1, e.y1) - max(o.y0, e.y0) > 0.5 * min(o.y1 - o.y0, e.y1 - e.y0)]
    left = max([o.x1 + 4 for o in same_row if o.x1 <= e.x0 + 1] or [0.0])
    right = min([o.x0 - 4 for o in same_row if o.x0 >= e.x1 - 1] or [W - 30.0])
    holders = [s for s in els if s.kind == "shape" and s.x0 <= e.x0 + 1 and s.x1 >= e.x1 - 1
               and s.y0 <= e.y0 + 1 and s.y1 >= e.y1 - 1 and not s.fixed]
    if holders:
        s = min(holders, key=lambda s: (s.x1 - s.x0) * (s.y1 - s.y0))
        right = min(right, s.x1 - min(e.x0 - s.x0, 8.0))
    align = _align(e, W)
    if align == "left":
        return max(right - e.x0, e.x1 - e.x0)
    if align == "right":
        return max(e.x1 - max(left, 0), e.x1 - e.x0)
    center = (e.x0 + e.x1) / 2
    return max(2 * min(center - left, right - center), e.x1 - e.x0)


def fit_text(text, b, width, avail):
    font, size = b["font"], b["size"]
    if b["nlines"] > 1:
        return split_lines(text, font, size, width), size, "wrap"
    if stringWidth(text, font, size) <= avail:
        return [text], size, "same"
    s = size
    while s > size * MIN_SHRINK:
        s -= 0.25
        if stringWidth(text, font, s) <= avail:
            return [text], s, "shrunk"
    return split_lines(text, font, size, avail), size, "wrap"


def renumber(text, src_no, src_total, new_no, new_total):
    nums = re.findall(r"\d+", text)
    if len(nums) >= 2 and int(nums[0]) == src_no and int(nums[1]) == src_total:
        out = re.sub(r"\d+", str(new_no), text, count=1)
        return re.sub(r"(\d+)(?!.*\d)", str(new_total), out, count=1)
    if len(nums) == 1 and int(nums[0]) == src_no:
        return re.sub(r"\d+", str(new_no), text, count=1)
    return text


def plan_growth(body, all_els, W, translate):
    placed, bands = {}, []
    for e in body:
        if e.kind != "text":
            continue
        b = e.data
        lines, size, action = fit_text(translate(b["text"]), b, e.x1 - e.x0, available_width(e, all_els, W))
        grow = max(0, len(lines) - b["nlines"]) * b["pitch"]
        placed[id(e)] = (lines, size, action)
        if grow > 0:
            bands.append(dict(top=e.y1, bot=e.y0, delta=grow, col=e.col))
    merged = []
    for band in sorted(bands, key=lambda x: -x["top"]):
        for m in merged:
            if m["col"] == band["col"] and band["top"] >= m["bot"] - TOL and band["bot"] <= m["top"] + TOL:
                m["top"], m["bot"], m["delta"] = max(m["top"], band["top"]), min(m["bot"], band["bot"]), max(m["delta"], band["delta"])
                break
        else:
            merged.append(dict(band))
    return placed, merged


def place_body(body, all_els, W, translate, extra_shift=0.0):
    texts, bands = plan_growth(body, all_els, W, translate)
    out = []
    for e in body:
        shift = stretch = 0.0
        for band in bands:
            if band["col"] != -1 and e.col != -1 and band["col"] != e.col:
                continue
            if e.y1 <= band["bot"] + TOL:
                shift += band["delta"]
            elif e.kind == "shape" and e.y0 <= band["bot"] + TOL and e.y1 > band["bot"] + TOL:
                stretch += band["delta"]
        if e.kind == "text":
            lines, size, action = texts[id(e)]
            n_extra = (len(lines) - e.data["nlines"]) * e.data["pitch"]
            out.append(Placed(e, e.y1 - shift - extra_shift, (e.y1 - e.y0) + max(0, n_extra), lines, size, action))
        else:
            out.append(Placed(e, e.y1 - shift - extra_shift, (e.y1 - e.y0) + stretch))
    return out


def text_fits(p, limit):
    b = p.el.data
    base = p.top - (p.el.y1 - b["baseline"])
    fit = 0
    for k in range(len(p.lines)):
        if base - k * b["pitch"] - 0.25 * p.size >= limit:
            fit = k + 1
        else:
            break
    return fit, base


def cut_overflow(placed, limit):
    keep, carry = [], []
    for p in sorted(placed, key=lambda p: -p.top):
        if p.el.kind == "text":
            fit, base = text_fits(p, limit)
            if fit == len(p.lines):
                keep.append(p)
            elif fit == 0:
                carry.append(p)
            else:
                b = p.el.data
                keep.append(Placed(p.el, p.top, fit * b["pitch"], p.lines[:fit], p.size, p.action))
                rest_base = base - fit * b["pitch"]
                carry.append(Placed(p.el, rest_base + (p.el.y1 - b["baseline"]),
                                    (len(p.lines) - fit) * b["pitch"], p.lines[fit:], p.size, p.action))
        elif p.top - p.height < limit and (p.el.kind == "image" or p.height <= 150):
            carry.append(p)
        else:
            keep.append(p)
    return keep, carry


def emit_drawing(p, new_top):
    d, e = p.el.data, p.el
    if d["kind"] == "image":
        a, hgt, x, y, name = d["raw"]
        ny = new_top - (e.y1 - y)
        return "q %s 0 0 %s %s %s cm %s Do Q" % (_fmt(a), _fmt(hgt), _fmt(x), _fmt(ny), name)
    h = e.y1 - e.y0
    sy = (p.height / h) if h > 0.01 else 1.0
    ty = new_top - sy * e.y1
    return "q %s 1 0 0 %s 0 %s cm %s %s Q" % (d["state"], _fmt(sy), _fmt(ty), d["path"], d["paint"])


def draw_text(c, p, W, y_top):
    e, b = p.el, p.el.data
    c.setFillColorRGB(*b["color"])
    size = p.size or b["size"]
    c.setFont(b["font"], size)
    align = _align(e, W)
    base = y_top - (e.y1 - b["baseline"])
    for k, line in enumerate(p.lines):
        w = stringWidth(line, b["font"], size)
        x = e.x0 if align == "left" else (e.x1 - w if align == "right" else (e.x0 + e.x1) / 2 - w / 2)
        c.drawString(x, base - k * b["pitch"], line)


def footer_limit(fixed):
    tops = [e.y1 for e in fixed if e.y1 < 200]
    return max(tops) + 8 if tops else 40.0


def typical_gap(body):
    ordered = sorted(body, key=lambda e: -e.y1)
    gaps = [a.y0 - b.y1 for a, b in zip(ordered, ordered[1:]) if a.y0 - b.y1 > 0]
    return statistics.median(gaps) if gaps else 12.0


def translate_pdf(src, dst, translate, font_for=None):
    blocks = read_blocks(src)
    if font_for:
        for info in blocks:
            for b in info["blocks"]:
                b["font"] = font_for(b["font"])
    reader, writer = PdfReader(src), PdfWriter()
    n = len(blocks)
    clones = [writer.add_page(reader.pages[i]) for i in range(n)]
    pages_els, unsafe_pages = [], {}
    for i in range(n):
        drawings, unsafe = parse_drawings(reader.pages[i])
        if unsafe:
            unsafe_pages[i] = unsafe
        pages_els.append(build_elements(i, blocks[i], drawings))
    outputs, carry, report = [], [], dict(unsafe=unsafe_pages, actions=[], pages_added=0)
    body_top_default = max([e.y1 for els in pages_els for e in els if not e.fixed] or [800])

    def run_page(i, carried):
        els = pages_els[i]
        W = blocks[i]["W"]
        fixed = [e for e in els if e.fixed]
        body = [e for e in els if not e.fixed]
        limit = footer_limit(fixed)
        if i in unsafe_pages:
            placed = place_body(body, els, W, translate)
            for p in placed:
                p.top = p.el.y1
            return dict(i=i, fixed=fixed, placed=placed, legacy=True), []
        body_top = max([e.y1 for e in body] or [body_top_default])
        extra = 0.0
        shifted_carried = []
        if carried:
            ref = max(p.top for p in carried)
            shifted_carried = [Placed(p.el, body_top - (ref - p.top), p.height, p.lines, p.size, p.action) for p in carried]
            extra = max(0.0, body_top - min(p.top - p.height for p in shifted_carried) + typical_gap(body))
        placed = place_body(body, els, W, translate, extra) + shifted_carried
        keep, carry_out = cut_overflow(placed, limit)
        return dict(i=i, fixed=fixed, placed=keep, legacy=False), carry_out

    for i in range(n):
        page, carry = run_page(i, carry)
        outputs.append(page)
    guard = 0
    while carry and guard < 50:
        guard += 1
        i = n - 1
        els = pages_els[i]
        fixed = [e for e in els if e.fixed]
        limit = footer_limit(fixed)
        body_top = max([e.y1 for e in els if not e.fixed] or [body_top_default])
        ref = max(p.top for p in carry)
        moved = [Placed(p.el, body_top - (ref - p.top), p.height, p.lines, p.size, p.action) for p in carry]
        keep, carry = cut_overflow(moved, limit)
        outputs.append(dict(i=i, fixed=fixed, placed=keep, legacy=False, extra=True))
    total = len(outputs)
    report["pages_added"] = total - n
    for _ in range(total - n):
        writer.add_blank_page(blocks[-1]["W"], blocks[-1]["H"])
    for k, out in enumerate(outputs):
        i, W, H = out["i"], blocks[out["i"]]["W"], blocks[out["i"]]["H"]
        page = writer.pages[k]
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=(W, H))
        chunks = []
        for e in out["fixed"]:
            if e.kind == "text":
                b = e.data
                text = renumber(b["text"], i + 1, n, k + 1, total)
                lines, size, _ = fit_text(translate(text), b, e.x1 - e.x0, available_width(e, pages_els[i], W))
                draw_text(c, Placed(e, e.y1, e.y1 - e.y0, lines[:1], size), W, e.y1)
            elif not out["legacy"]:
                chunks.append(emit_drawing(Placed(e, e.y1, e.y1 - e.y0), e.y1))
        for p in out["placed"]:
            if out["legacy"] and p.el.kind != "text":
                continue
            if p.el.kind == "text":
                draw_text(c, p, W, p.top)
                report["actions"].append((k + 1, p.action, p.lines[0][:30] if p.lines else ""))
            else:
                chunks.append(emit_drawing(p, p.top))
        c.showPage()
        c.save()
        buf.seek(0)
        stream = DecodedStreamObject()
        if out["legacy"]:
            original = clones[i].get_contents().get_data().decode("latin1")
            stream.set_data(re.sub(r"BT\b.*?\bET\b", "", original, flags=re.S).encode("latin1"))
        else:
            stream.set_data("\n".join(chunks).encode("latin1"))
        page[NameObject("/Contents")] = writer._add_object(stream)
        if out.get("extra") or k >= n:
            res = clones[out["i"]].get("/Resources")
            if res is not None:
                page[NameObject("/Resources")] = res
        page.merge_page(PdfReader(buf).pages[0])
    with open(dst, "wb") as f:
        writer.write(f)
    return report
