"""Primitives: every shape, line and text run written with explicit values.

Rules enforced here (and re-checked by transfer_check.py):
- no placeholders, no theme colours, no theme fonts, no <p:style> references
- every run carries font, size, colour, bold, italic, language
- every paragraph carries alignment, spacing and an explicit bullet state
- every text body carries insets, wrap, anchor and noAutofit
- every shape carries an explicit fill and line (or explicit none)
- every shape gets a meaningful, unique name
"""
from __future__ import annotations

import uuid

from lxml import etree
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

from . import fit
from .style import Style

EMU_IN = 914400

SHAPES = {
    "rect": MSO_SHAPE.RECTANGLE,
    "rounded": MSO_SHAPE.ROUNDED_RECTANGLE,
    "ellipse": MSO_SHAPE.OVAL,
    "chevron": MSO_SHAPE.CHEVRON,
    "pentagon": MSO_SHAPE.PENTAGON,
    "diamond": MSO_SHAPE.DIAMOND,
    "right_arrow": MSO_SHAPE.RIGHT_ARROW,
    "down_arrow": MSO_SHAPE.DOWN_ARROW,
    "triangle": MSO_SHAPE.ISOSCELES_TRIANGLE,
    "pie": MSO_SHAPE.PIE,
}

ALIGN = {"l": "l", "left": "l", "c": "ctr", "center": "ctr", "ctr": "ctr", "r": "r", "right": "r", "j": "just"}
ANCHOR = {"t": "t", "top": "t", "m": "ctr", "ctr": "ctr", "middle": "ctr", "b": "b", "bottom": "b"}


def emu(inches: float) -> int:
    return int(round(inches * EMU_IN))


def sub(parent, tag: str, **attrs):
    el = etree.SubElement(parent, qn(tag))
    for k, v in attrs.items():
        el.set(k, str(v))
    return el


def _strip_style(shape_el):
    st = shape_el.find(qn("p:style"))
    if st is not None:
        shape_el.remove(st)


# ---------------------------------------------------------------- fill & line

def _spPr(shape_el):
    return shape_el.find(qn("p:spPr"))


def set_fill_line(shape_el, S: Style, fill=None, line=None, line_w=0.75, dash=None,
                  head=None, tail=None, no_fill_allowed=True):
    """Write explicit fill + line into spPr, in schema order."""
    spPr = _spPr(shape_el)
    for tag in ("a:noFill", "a:solidFill", "a:gradFill", "a:blipFill", "a:pattFill", "a:grpFill",
                "a:ln", "a:effectLst"):
        for el in spPr.findall(qn(tag)):
            spPr.remove(el)
    geom = spPr.find(qn("a:prstGeom"))
    if geom is None:
        geom = spPr.find(qn("a:custGeom"))
    idx = list(spPr).index(geom) + 1 if geom is not None else len(spPr)
    new = []
    if no_fill_allowed or fill is not None:
        f = etree.Element(qn("a:solidFill" if fill else "a:noFill"))
        if fill:
            sub(f, "a:srgbClr", val=S.c(fill))
        new.append(f)
    ln = etree.Element(qn("a:ln"))
    if line:
        ln.set("w", str(int(round(line_w * 12700))))
        ln.set("cap", "flat")
        sf = sub(ln, "a:solidFill")
        sub(sf, "a:srgbClr", val=S.c(line))
        sub(ln, "a:prstDash", val=dash or "solid")
        sub(ln, "a:miter", lim="800000")
        if head:
            sub(ln, "a:headEnd", type=head, w="med", len="med")
        if tail:
            sub(ln, "a:tailEnd", type=tail, w="med", len="med")
    else:
        sub(ln, "a:noFill")
    new.append(ln)
    new.append(etree.Element(qn("a:effectLst")))
    for i, el in enumerate(new):
        spPr.insert(idx + i, el)


# ---------------------------------------------------------------- text

def _rpr(parent, tag, S: Style, size, color, bold=False, italic=False, underline=False, baseline=None, font=None):
    el = sub(parent, tag, lang=S.lang, sz=int(round(size * 100)), b="1" if bold else "0",
             i="1" if italic else "0", dirty="0")
    if underline:
        el.set("u", "sng")
    if baseline:
        el.set("baseline", str(int(baseline)))
    sf = sub(el, "a:solidFill")
    sub(sf, "a:srgbClr", val=color)
    face = font or S.font
    sub(el, "a:latin", typeface=face)
    sub(el, "a:ea", typeface=face)
    sub(el, "a:cs", typeface=face)
    return el


def _runs_from_markup(text: str, S: Style, base_color: str, base_bold: bool):
    """'**x**' -> bold run, '{{x}}' -> bold accent run."""
    import re
    out = []
    for part in re.split(r"(\*\*.+?\*\*|\{\{.+?\}\})", str(text)):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            out.append((part[2:-2], True, base_color))
        elif part.startswith("{{") and part.endswith("}}"):
            out.append((part[2:-2], True, S.c("accent")))
        else:
            out.append((part, base_bold, base_color))
    return out or [("", base_bold, base_color)]


def norm_paras(paras, defaults: dict) -> list[dict]:
    """Normalise a str | list[str|dict] into a list of paragraph dicts."""
    if paras is None:
        paras = []
    if isinstance(paras, (str, dict)):
        paras = [paras]
    out = []
    for p in paras:
        d = dict(defaults)
        if isinstance(p, str):
            d["text"] = p
        else:
            d.update(p)
        # a newline starts a new paragraph with the same formatting
        lines = str(d.get("text", "")).split("\n")
        for ln in lines:
            out.append(dict(d, text=ln))
    return out


BULLET_INDENT = {0: (0.17, -0.17), 1: (0.38, -0.17), 2: (0.58, -0.17)}


def write_text(shape, S: Style, paras, *, size=None, color="ink", bold=False, italic=False,
               align="l", anchor="t", inset=(0, 0, 0, 0), line_spacing=1.0, space_before=0,
               space_after=None, bullet=False, bullet_color=None, vert=None, field=None, font=None) -> float:
    """Replace the shape's text body with explicitly formatted paragraphs.
    Returns the estimated rendered height (inches) of the text block."""
    size = size or S.size["body"]
    if space_after is None:
        space_after = round(size * 0.5)
    txBody = shape.text_frame._txBody
    for child in list(txBody):
        txBody.remove(child)
    bp = sub(txBody, "a:bodyPr", wrap="square", lIns=emu(inset[0]), tIns=emu(inset[1]),
             rIns=emu(inset[2]), bIns=emu(inset[3]), rtlCol="0", anchor=ANCHOR[anchor], anchorCtr="0")
    if vert:
        bp.set("vert", vert)
    sub(bp, "a:noAutofit")
    sub(txBody, "a:lstStyle")

    defaults = dict(size=size, color=color, bold=bold, italic=italic, align=align,
                    line_spacing=line_spacing, space_before=space_before, space_after=space_after,
                    bullet=bullet, level=0, font=font or S.font)
    plist = norm_paras(paras, defaults)
    if not plist:
        plist = [dict(defaults, text="")]
    measure = []
    for i, p in enumerate(plist):
        col = S.c(p["color"])
        a_p = sub(txBody, "a:p")
        pPr = sub(a_p, "a:pPr", algn=ALIGN[p["align"]], rtl="0")
        bul = p.get("bullet")
        lvl = int(p.get("level", 0))
        indent_in = 0.0
        if bul:
            marL, ind = BULLET_INDENT.get(lvl, BULLET_INDENT[2])
            pPr.set("marL", str(emu(marL)))
            pPr.set("indent", str(emu(ind)))
            indent_in = marL
        else:
            pPr.set("marL", "0")
            pPr.set("indent", "0")
        ls = sub(pPr, "a:lnSpc")
        sub(ls, "a:spcPct", val=int(round(p["line_spacing"] * 100000)))
        sb = sub(pPr, "a:spcBef")
        sub(sb, "a:spcPts", val=int(round(p["space_before"] * 100)))
        sa = sub(pPr, "a:spcAft")
        sub(sa, "a:spcPts", val=int(round((p["space_after"] if i < len(plist) - 1 else 0) * 100)))
        if bul:
            bc = sub(pPr, "a:buClr")
            sub(bc, "a:srgbClr", val=S.c(bullet_color) if bullet_color else col)
            sub(pPr, "a:buSzPct", val="100000")
            sub(pPr, "a:buFont", typeface=S.font)
            if bul == "num":
                sub(pPr, "a:buAutoNum", type="arabicPeriod")
            else:
                sub(pPr, "a:buChar", char="•" if lvl == 0 else "–")
        else:
            sub(pPr, "a:buNone")
        runs = _runs_from_markup(p.get("text", ""), S, col, p["bold"])
        segs = []
        for text, b, rc in runs:
            if field and "{page}" in text:
                pre, post = text.split("{page}", 1)
                if pre:
                    r = sub(a_p, "a:r"); _rpr(r, "a:rPr", S, p["size"], rc, b, p["italic"], font=p["font"]); sub(r, "a:t").text = pre
                fld = sub(a_p, "a:fld", id="{" + str(uuid.uuid4()).upper() + "}", type="slidenum")
                _rpr(fld, "a:rPr", S, p["size"], rc, b, p["italic"], font=p["font"])
                sub(fld, "a:t").text = str(field)
                if post:
                    r = sub(a_p, "a:r"); _rpr(r, "a:rPr", S, p["size"], rc, b, p["italic"], font=p["font"]); sub(r, "a:t").text = post
                segs.append((text.replace("{page}", str(field)), b))
                continue
            r = sub(a_p, "a:r")
            _rpr(r, "a:rPr", S, p["size"], rc, b, p["italic"], font=p["font"])
            t = sub(r, "a:t")
            t.text = text
            if text != text.strip():
                t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            segs.append((text, b))
        _rpr(a_p, "a:endParaRPr", S, p["size"], col, p["bold"], p["italic"], font=p["font"])
        measure.append(dict(segments=segs, size=p["size"], line_spacing=p["line_spacing"],
                            space_before=p["space_before"], space_after=p["space_after"],
                            indent_in=indent_in, font=p["font"]))
    w = getattr(shape, "width", None)
    if w is None:  # table cell: measured by the table builder instead
        return 0.0
    width = w / EMU_IN - inset[0] - inset[2]
    return fit.block_height_in(measure, width) + inset[1] + inset[3]


def measure_paras(S: Style, paras, width_in, *, size=None, bold=False, bullet=False, line_spacing=1.0,
                  space_after=None, inset=(0, 0, 0, 0), font=None) -> float:
    """Height a set of paragraphs would need in a box of the given width (inches)."""
    size = size or S.size["body"]
    if space_after is None:
        space_after = round(size * 0.5)
    defaults = dict(size=size, bold=bold, bullet=bullet, level=0, line_spacing=line_spacing,
                    space_before=0, space_after=space_after, font=font or S.font)
    m = []
    for p in norm_paras(paras, defaults):
        segs = [(t, b or p["bold"]) for t, b in fit.strip_markup(str(p.get("text", "")))]
        ind = BULLET_INDENT.get(int(p.get("level", 0)), BULLET_INDENT[2])[0] if p.get("bullet") else 0
        m.append(dict(segments=segs, size=p["size"], line_spacing=p["line_spacing"],
                      space_before=p.get("space_before", 0), space_after=p["space_after"], indent_in=ind,
                      font=p.get("font") or S.font))
    return fit.block_height_in(m, width_in - inset[0] - inset[2]) + inset[1] + inset[3]


# ---------------------------------------------------------------- shapes

def textbox(container, S: Style, name, x, y, w, h, paras, *, fill=None, line=None, line_w=0.75, **text_kw):
    sh = container.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    sh.name = name
    set_fill_line(sh._element, S, fill=fill, line=line, line_w=line_w)
    need = write_text(sh, S, paras, **text_kw)
    sh._need_h = need
    return sh


def box(container, S: Style, name, x, y, w, h, *, shape="rect", fill=None, line=None, line_w=0.75,
        dash=None, paras=None, adj=None, inset=(0.08, 0.05, 0.08, 0.05), anchor="ctr", align="c",
        size=None, color="ink", bold=False, card=False, **text_kw):
    """card=True marks panels, tiles and cards: they follow the deck's shape language
    (square for MBB, 4pt radius for tech). Everything else keeps its own geometry."""
    if card and shape == "rect" and S.radius > 0:
        shape = "rounded"
        adj = {"adj": int(min(50000, S.radius / max(0.01, min(w, h)) * 100000))}
    sh = container.add_shape(SHAPES[shape], Inches(x), Inches(y), Inches(w), Inches(h))
    sh.name = name
    _strip_style(sh._element)
    if adj:
        av = sh._element.spPr.find(qn("a:prstGeom")).find(qn("a:avLst"))
        for child in list(av):
            av.remove(child)
        for k, v in adj.items():
            sub(av, "a:gd", name=k, fmla=f"val {int(v)}")
    set_fill_line(sh._element, S, fill=fill, line=line, line_w=line_w, dash=dash)
    sh._need_h = write_text(sh, S, paras if paras is not None else "", size=size, color=color, bold=bold,
                            align=align, anchor=anchor, inset=inset, **text_kw)
    return sh


def line(container, S: Style, name, x1, y1, x2, y2, *, color="grey_mid", width=0.75, dash=None,
         head=None, tail=None):
    cx = container.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    cx.name = name
    _strip_style(cx._element)
    set_fill_line(cx._element, S, fill=None, line=color, line_w=width, dash=dash, head=head, tail=tail,
                  no_fill_allowed=False)
    return cx


def connect(container, S: Style, name, a, a_site, b, b_site, *, kind="elbow", color="grey_mid", width=0.75,
            tail=None):
    """Connector glued to two shapes; it follows them when you move the boxes.
    Sites on rectangles: 0 top, 1 left, 2 bottom, 3 right."""
    ctype = MSO_CONNECTOR.ELBOW if kind == "elbow" else MSO_CONNECTOR.STRAIGHT
    cx = container.add_connector(ctype, a.left, a.top, b.left, b.top)
    cx.begin_connect(a, a_site)
    cx.end_connect(b, b_site)
    cx.name = name
    _strip_style(cx._element)
    set_fill_line(cx._element, S, fill=None, line=color, line_w=width, tail=tail, no_fill_allowed=False)
    return cx


def group(container, name):
    g = container.add_group_shape()
    g.name = name
    return g


def harvey(container, S: Style, name, cx, cy, d, level, *, color="navy"):
    """Harvey ball 0..4 (quarters) built from two native shapes in a named group."""
    level = max(0, min(4, int(round(level))))
    g = group(container, name)
    x, y = cx - d / 2, cy - d / 2
    box(g.shapes, S, f"{name}_Ring", x, y, d, d, shape="ellipse", fill="white", line=color, line_w=1.0)
    if level == 4:
        box(g.shapes, S, f"{name}_Fill", x, y, d, d, shape="ellipse", fill=color, line=color, line_w=1.0)
    elif level > 0:
        end = {1: 0, 2: 5400000, 3: 10800000}[level]
        box(g.shapes, S, f"{name}_Fill", x, y, d, d, shape="pie", fill=color, line=None,
            adj={"adj1": 16200000, "adj2": end})
    return g


def rag_color(S: Style, status: str) -> str:
    s = (status or "").strip().upper()[:1]
    return {"R": S.c("red"), "A": S.c("amber"), "G": S.c("green")}.get(s, S.c("grey_mid"))


def badge(container, S: Style, name, x, y, d, text, *, fill="navy", color="white", size=None):
    return box(container, S, name, x, y, d, d, shape="ellipse", fill=fill, line=None, paras=str(text),
               size=size or S.size["label"], color=color, bold=True, inset=(0, 0, 0, 0))


# ---------------------------------------------------------------- freeform + icons

def freeform(container, S: Style, name, x, y, w, h, subpaths, vb_w, vb_h, *, fill=None, line=None,
             line_w=0.75, cap="rnd", join="round"):
    """Native custom-geometry shape. subpaths: lists of ['M',x,y] / ['L',x,y] /
    ['C',x1,y1,x2,y2,x,y] / ['Z'] in a vb_w x vb_h coordinate box mapped onto (x, y, w, h)."""
    sh = container.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.name = name
    _strip_style(sh._element)
    spPr = sh._element.spPr
    pg = spPr.find(qn("a:prstGeom"))
    idx = list(spPr).index(pg)
    spPr.remove(pg)
    cg = etree.Element(qn("a:custGeom"))
    for t in ("a:avLst", "a:gdLst", "a:ahLst", "a:cxnLst"):
        sub(cg, t)
    sub(cg, "a:rect", l="0", t="0", r="r", b="b")
    pl = sub(cg, "a:pathLst")
    W, H = int(round(vb_w * 1000)), int(round(vb_h * 1000))
    f = lambda v: str(int(round(float(v) * 1000)))  # noqa: E731
    for spth in subpaths:
        closed = any(c[0] == "Z" for c in spth)
        path = sub(pl, "a:path", w=str(W), h=str(H))
        if not (fill and closed):
            path.set("fill", "none")
        for c in spth:
            if c[0] == "M":
                pt = sub(sub(path, "a:moveTo"), "a:pt", x=f(c[1]), y=f(c[2]))
            elif c[0] == "L":
                sub(sub(path, "a:lnTo"), "a:pt", x=f(c[1]), y=f(c[2]))
            elif c[0] == "C":
                cb = sub(path, "a:cubicBezTo")
                for i in range(3):
                    sub(cb, "a:pt", x=f(c[1 + 2 * i]), y=f(c[2 + 2 * i]))
            elif c[0] == "Z":
                sub(path, "a:close")
    spPr.insert(idx, cg)
    set_fill_line(sh._element, S, fill=fill, line=line, line_w=line_w)
    ln = spPr.find(qn("a:ln"))
    if line and ln is not None:
        ln.set("cap", cap)
        miter = ln.find(qn("a:miter"))
        if miter is not None and join == "round":
            ln.replace(miter, etree.Element(qn("a:round")))
    write_text(sh, S, "", inset=(0, 0, 0, 0))
    return sh


_ICONS = None


def icon_names():
    global _ICONS
    if _ICONS is None:
        import json
        import os
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons.json")) as fh:
            _ICONS = json.load(fh)["icons"]
    return _ICONS


def icon(container, S: Style, name, key, x, y, size, *, color="navy", stroke=None):
    """Lucide icon as an editable, recolourable native shape. Stroke scales with size
    (2/24 of the icon), with a floor of the deck hairline."""
    icons = icon_names()
    if key not in icons:
        import difflib
        near = difflib.get_close_matches(key, list(icons), n=5)
        raise ValueError(f"unknown icon {key!r}; close matches: {near} (browse names at lucide.dev)")
    w_pt = stroke or max(S.hair, size * 72 * 2 / 24)
    return freeform(container, S, name, x, y, size, size, icons[key], 24, 24, line=color, line_w=w_pt)


def icon_badge(container, S: Style, name, key, x, y, d, *, fill="navy_tint", color="navy"):
    """Icon centred on a square or rounded tile (never a coloured circle: that is an AI-deck tell)."""
    g = group(container, name)
    box(g.shapes, S, f"{name}_Tile", x, y, d, d, fill=fill, line=None, card=True)
    pad = d * 0.22
    icon(g.shapes, S, f"{name}_Icon", key, x + pad, y + pad, d - 2 * pad, color=color)
    return g
