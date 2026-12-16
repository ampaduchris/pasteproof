"""Deck assembly: canvas, slide frame (tracker, title, sticker, source, page
number), speaker notes, group extents, metadata."""
from __future__ import annotations

import datetime as dt
import io
import os
import re
import shutil
import tempfile
import zipfile

from lxml import etree
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.dml.color import RGBColor
from pptx.util import Emu

from . import fit, prims
from .style import SLIDE_H, SLIDE_W, Style, make_style

A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"


class Deck:
    def __init__(self, deck_spec: dict):
        self.spec = deck_spec
        self.S: Style = make_style(deck_spec)
        self.prs = Presentation()
        self.prs.slide_width = Emu(12192000)
        self.prs.slide_height = Emu(6858000)
        self._blank = self.prs.slide_layouts[6]
        self.n = 0
        self.dark = False

    # ------------------------------------------------------------- frame
    def new_slide(self, sl: dict):
        """Create a slide and draw its frame. Returns the slide."""
        S, G = self.S, self.S.grid
        slide = self.prs.slides.add_slide(self._blank)
        self.n += 1
        self.dark = bool(sl.get("dark"))
        bg_col = "navy" if self.dark else self.spec.get("background", "white")
        # explicit background: whole-slide copies keep it whatever the destination theme
        bg = slide.background.fill
        bg.solid()
        bg.fore_color.rgb = RGBColor.from_string(S.c(bg_col))
        sh = slide.shapes
        if self.dark:
            # a dark slide also carries its background as a shape, so components copied
            # together with it onto a white slide stay legible
            prims.box(sh, S, "Background", 0, 0, SLIDE_W, SLIDE_H, fill="navy", line=None)
        muted = "grey_soft" if self.dark else "grey_dark"
        title_col = "white" if self.dark else "navy"
        if sl.get("tracker"):
            prims.textbox(sh, S, "Tracker", G.ml, G.tracker_y, 8.5, G.tracker_h, sl["tracker"],
                          size=S.size["tracker"], color=muted, bold=True)
        if sl.get("sticker"):
            txt = sl["sticker"]
            w = fit.text_width_in(txt, S.size["sticker"]) + 0.24
            prims.box(sh, S, "Sticker", G.right - w, G.tracker_y - 0.03, w, 0.27, fill=None,
                      line=muted, line_w=0.75, paras=txt, size=S.size["sticker"], color=muted,
                      inset=(0.06, 0.02, 0.06, 0.02))
        if sl.get("title"):
            prims.textbox(sh, S, "Title", G.ml, G.title_y, G.content_w, G.title_h, sl["title"],
                          size=S.size["title"], color=title_col, line_spacing=0.9, font=S.title_font)
        foot = []
        if sl.get("note"):
            foot.append(f"Note: {sl['note']}")
        if sl.get("source"):
            foot.append(f"Source: {sl['source']}")
        if foot:
            prims.textbox(sh, S, "Source", G.ml, G.source_y, G.content_w - 0.8, G.source_h, foot,
                          size=S.size["source"], color=muted, space_after=1)
        if self.spec.get("page_numbers", True) and not sl.get("no_page_number"):
            prims.textbox(sh, S, "PageNo", G.right - 0.6, SLIDE_H - 0.42, 0.6, 0.2, "{page}",
                          size=S.size["page"], color="grey_soft" if self.dark else "grey_mid", align="r",
                          field=self.n)
        if sl.get("notes"):
            tf = slide.notes_slide.notes_text_frame
            tf.text = sl["notes"]
        if sl.get("transition") == "morph":
            add_morph(slide)
        return slide

    def save(self, path: str):
        for slide in self.prs.slides:
            recalc_groups(slide)
        self._theme()
        self._core()
        self.prs.save(path)
        stamp_embedded(path, self.spec.get("author", ""))

    # ------------------------------------------------------------- metadata
    def _core(self):
        cp = self.prs.core_properties
        now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0, tzinfo=None)
        author = self.spec.get("author", "")
        cp.author = author
        cp.last_modified_by = author
        cp.title = self.spec.get("title", "")
        cp.subject = ""
        cp.comments = ""
        cp.keywords = ""
        cp.category = ""
        cp.revision = 1
        cp.created = now
        cp.modified = now

    def _theme(self):
        """Point the generated file's own theme at the house font and palette, so text
        you add while editing this file matches. Pasted elements never depend on it."""
        S = self.S
        master = self.prs.slide_masters[0]
        theme_part = None
        for rel in master.part.rels.values():
            if rel.reltype.endswith("/theme"):
                theme_part = rel.target_part
        if theme_part is None:
            return
        root = etree.fromstring(theme_part.blob)
        for tag, face in (("majorFont", S.title_font), ("minorFont", S.font)):
            el = root.find(f".//{{{A_NS}}}{tag}/{{{A_NS}}}latin")
            if el is not None:
                el.set("typeface", face)
        cs = root.find(f".//{{{A_NS}}}clrScheme")
        if cs is not None:
            cs.set("name", "House")
            mapping = {"dk1": "000000", "lt1": "FFFFFF", "dk2": S.c("navy"), "lt2": S.c("grey_bg"),
                       "accent1": S.c("navy"), "accent2": S.c("blue"), "accent3": S.c("sky"),
                       "accent4": S.c("accent"), "accent5": S.c("grey_mid"), "accent6": S.c("amber"),
                       "hlink": S.c("blue"), "folHlink": S.c("grey_dark")}
            for k, v in mapping.items():
                slot = cs.find(f"{{{A_NS}}}{k}")
                if slot is None:
                    continue
                for c in list(slot):
                    slot.remove(c)
                etree.SubElement(slot, f"{{{A_NS}}}srgbClr").set("val", v)
        theme_part._blob = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


# ------------------------------------------------------------------ groups

def _xfrm_box(el):
    """Return (off_x, off_y, ext_x, ext_y) of a shape element, any kind."""
    tag = etree.QName(el).localname
    if tag == "grpSp":
        xf = el.find(qn("p:grpSpPr")).find(qn("a:xfrm"))
    elif tag == "graphicFrame":
        xf = el.find(qn("p:xfrm"))
    else:
        sp = el.find(qn("p:spPr"))
        xf = sp.find(qn("a:xfrm")) if sp is not None else None
    if xf is None:
        return None
    off, ext = xf.find(qn("a:off")), xf.find(qn("a:ext"))
    return int(off.get("x")), int(off.get("y")), int(ext.get("cx")), int(ext.get("cy"))


SHAPE_TAGS = {"sp", "grpSp", "graphicFrame", "cxnSp", "pic"}


def _recalc(grp):
    boxes = []
    for child in grp:
        if etree.QName(child).localname in SHAPE_TAGS:
            if etree.QName(child).localname == "grpSp":
                _recalc(child)
            b = _xfrm_box(child)
            if b:
                boxes.append(b)
    if not boxes:
        return
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes)
    y1 = max(b[1] + b[3] for b in boxes)
    xf = grp.find(qn("p:grpSpPr")).find(qn("a:xfrm"))
    xf.find(qn("a:off")).set("x", str(x0)); xf.find(qn("a:off")).set("y", str(y0))
    xf.find(qn("a:ext")).set("cx", str(x1 - x0)); xf.find(qn("a:ext")).set("cy", str(y1 - y0))
    xf.find(qn("a:chOff")).set("x", str(x0)); xf.find(qn("a:chOff")).set("y", str(y0))
    xf.find(qn("a:chExt")).set("cx", str(x1 - x0)); xf.find(qn("a:chExt")).set("cy", str(y1 - y0))


def recalc_groups(slide):
    tree = slide.shapes._spTree
    for child in tree:
        if etree.QName(child).localname == "grpSp":
            _recalc(child)


# ------------------------------------------------------------------ embedded workbooks

def stamp_embedded(path: str, author: str):
    """Set author fields inside every chart's embedded workbook (they travel with the chart)."""
    tmp = path + ".tmp"
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.startswith("ppt/embeddings/") and item.filename.endswith(".xlsx"):
                data = _stamp_xlsx(data, author)
            zout.writestr(item, data)
    os.replace(tmp, path)


def _stamp_xlsx(data: bytes, author: str) -> bytes:
    src = zipfile.ZipFile(io.BytesIO(data))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for it in src.infolist():
            b = src.read(it.filename)
            if it.filename == "docProps/core.xml":
                s = b.decode("utf-8")
                a = (author.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
                s = re.sub(r"<dc:creator>.*?</dc:creator>|<dc:creator/>", f"<dc:creator>{a}</dc:creator>", s)
                s = re.sub(r"<cp:lastModifiedBy>.*?</cp:lastModifiedBy>|<cp:lastModifiedBy/>",
                           f"<cp:lastModifiedBy>{a}</cp:lastModifiedBy>", s)
                b = s.encode("utf-8")
            z.writestr(it, b)
    return out.getvalue()


# ------------------------------------------------------------------ transitions

MORPH_XML = (
    '<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
    '<mc:Choice xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" Requires="p159">'
    '<p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="slow">'
    '<p159:morph option="byObject"/></p:transition></mc:Choice>'
    '<mc:Fallback><p:transition xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" spd="slow">'
    '<p:fade/></p:transition></mc:Fallback></mc:AlternateContent>'
)


def add_morph(slide):
    """Morph transition into this slide (PowerPoint 2019 / Microsoft 365). Shapes with the same
    name on consecutive slides animate between positions, sizes and colours; older
    PowerPoint versions fall back to a fade."""
    el = slide._element
    node = etree.fromstring(MORPH_XML)
    anchor = el.find(f"{{{P_NS}}}clrMapOvr")
    if anchor is None:
        anchor = el.find(f"{{{P_NS}}}cSld")
    anchor.addnext(node)
