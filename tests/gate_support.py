"""Support for the gate tests (REQ-060 to REQ-085) and the geometry properties (REQ-099).

Builds a small clean deck with the package's own builder, then edits its XML so that a fixture breaks one rule at a
time. Nothing here changes the code under test.
"""
from __future__ import annotations

import copy
import io
import json
import zipfile
from functools import lru_cache
from pathlib import Path

from lxml import etree

from golden_support import EXAMPLES, SAMPLE_SOURCES, build_raw, sample
from pasteproof.deckkit.archetypes import REGISTRY

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
}
EMU = 914400
# Slides 1 to 4 of the base deck: a table, a chart, a picture, and a frame-free slide with room to spare.
BASE_ARCHETYPES = ("tracker", "chart_takeaway", "product_frame", "divider")
PLAYGROUND = "ppt/slides/slide4.xml"
AUTHOR = "Chris Ampadu"


def q(tag: str) -> str:
    pre, local = tag.split(":")
    return f"{{{NS[pre]}}}{local}"


def inch(v: float) -> int:
    return int(round(v * EMU))


@lru_cache(maxsize=1)
def base_deck_bytes() -> bytes:
    """A clean four-slide deck built by the package."""
    specs = [sample(a)[2] for a in BASE_ARCHETYPES]
    spec = {"deck": specs[0]["deck"], "slides": [s["slides"][0] for s in specs], "_base_dir": specs[0]["_base_dir"]}
    return build_raw(spec)


def probe_text_deck(folder: Path, text: str) -> Path:
    """The clean deck with one extra text box on the last slide, saved in `folder`."""
    d = Deck(base_deck_bytes())
    d.add_text("Probe", 1.0, 4.5, 4.0, 0.5, text=text)
    return d.save(folder / "probe.pptx")


def sample_deck_spec() -> dict:
    """One deck spec that holds every archetype once, assembled from the three example specs.

    Stands in for the sample deck of session 2.7. The deck-level keys come from the first example.
    """
    seen: dict[str, dict] = {}
    deck: dict | None = None
    for name in SAMPLE_SOURCES:
        spec = json.loads((EXAMPLES / name).read_text(encoding="utf-8"))
        deck = deck if deck is not None else spec.get("deck", {})
        for slide in spec["slides"]:
            seen.setdefault(slide["archetype"], copy.deepcopy(slide))
    missing = sorted(set(REGISTRY) - set(seen))
    if missing:
        raise LookupError(f"no example slide for {missing}")
    return {"deck": deck, "slides": [seen[a] for a in sorted(seen)], "_base_dir": str(EXAMPLES)}


class Deck:
    """A .pptx held as parts. Edit the parsed XML of any part, then `save`."""

    def __init__(self, raw: bytes):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            self.order = z.namelist()
            self.blobs = {n: z.read(n) for n in self.order}
        self.trees: dict[str, etree._Element] = {}

    def xml(self, name: str):
        if name not in self.trees:
            self.trees[name] = etree.fromstring(self.blobs[name])
        return self.trees[name]

    def spTree(self, part: str = PLAYGROUND):
        return self.xml(part).find(q("p:cSld") + "/" + q("p:spTree"))

    def shape(self, name: str, part: str = PLAYGROUND):
        """The first shape (anywhere in the tree) whose name is `name`."""
        for nv in self.xml(part).iter(q("p:cNvPr")):
            if nv.get("name") == name:
                return nv.getparent().getparent()
        raise KeyError(name)

    def add_text(self, name: str, x: float, y: float, w: float, h: float, text: str = "Check", size: float = 12,
                 color: str = "262626", fill: str | None = None, bold: bool = False):
        sp = etree.fromstring(_TEXT_SHAPE.format(id=_next_id(self), name=name, x=inch(x), y=inch(y), cx=inch(w),
                                                  cy=inch(h), text=text, sz=int(round(size * 100)), color=color,
                                                  b=int(bold)))
        if fill is not None:
            sp_pr = sp.find(q("p:spPr"))
            solid = etree.Element(q("a:solidFill"))
            etree.SubElement(solid, q("a:srgbClr"), val=fill)
            sp_pr.replace(sp_pr.find(q("a:noFill")), solid)
        self.spTree().append(sp)
        return sp

    def add_table(self, name: str, x: float, y: float, w: float, h: float, row_h: float = 0.3):
        gf = etree.fromstring(_TABLE.format(id=_next_id(self), name=name, x=inch(x), y=inch(y), cx=inch(w),
                                            cy=inch(h), col=inch(w / 2), row=inch(row_h)))
        self.spTree().append(gf)
        return gf

    def save(self, path: Path) -> Path:
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for n in self.order:
                body = self.blobs[n]
                if n in self.trees:
                    body = etree.tostring(self.trees[n], xml_declaration=True, encoding="UTF-8", standalone=True)
                z.writestr(n, body)
        return path


def _next_id(deck: Deck) -> int:
    ids = [int(e.get("id")) for e in deck.xml(PLAYGROUND).iter(q("p:cNvPr"))]
    return max(ids) + 1


def replace_in_workbook(deck: Deck, workbook: str, member: str, old: str, new: str) -> None:
    """Edit one text member of an embedded workbook (itself a zip)."""
    with zipfile.ZipFile(io.BytesIO(deck.blobs[workbook])) as src:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst:
            for info in src.infolist():
                body = src.read(info.filename)
                if info.filename == member:
                    text = body.decode("utf-8")
                    if old not in text:
                        raise KeyError(old)
                    body = text.replace(old, new).encode("utf-8")
                dst.writestr(info, body)
    deck.blobs[workbook] = buf.getvalue()


_RUN_PR = ('<a:rPr lang="en-GB" sz="{sz}" b="{b}" i="0" dirty="0"><a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
           '<a:latin typeface="Arial"/><a:ea typeface="Arial"/><a:cs typeface="Arial"/></a:rPr>')
_PARA_PR = ('<a:pPr marL="0" indent="0"><a:lnSpc><a:spcPct val="100000"/></a:lnSpc><a:spcBef><a:spcPts val="0"/>'
            '</a:spcBef><a:spcAft><a:spcPts val="0"/></a:spcAft><a:buNone/></a:pPr>')
_NSDECL = ('xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
           'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"')
_TEXT_SHAPE = (
    '<p:sp ' + _NSDECL + '><p:nvSpPr><p:cNvPr id="{id}" name="{name}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
    '<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/>'
    '</a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></p:spPr><p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" '
    'rIns="0" bIns="0" rtlCol="0" anchor="t"><a:noAutofit/></a:bodyPr><a:lstStyle/><a:p>' + _PARA_PR +
    '<a:r>' + _RUN_PR + '<a:t>{text}</a:t></a:r></a:p></p:txBody></p:sp>')
_LN = '<a:{side} w="6350"><a:solidFill><a:srgbClr val="BFBFBF"/></a:solidFill></a:{side}>'
_CELL = ('<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p>' + _PARA_PR + '<a:r>' + _RUN_PR.format(sz=1000, b=0, color='262626') +
         '<a:t>Cell</a:t></a:r></a:p></a:txBody><a:tcPr marL="45720" marR="45720" marT="22860" marB="22860">' +
         "".join(_LN.format(side=s) for s in ("lnL", "lnR", "lnT", "lnB")) +
         '<a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill></a:tcPr></a:tc>')
_TABLE = (
    '<p:graphicFrame ' + _NSDECL + '><p:nvGraphicFramePr><p:cNvPr id="{id}" name="{name}"/><p:cNvGraphicFramePr>'
    '<a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="{x}" '
    'y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></p:xfrm><a:graphic><a:graphicData '
    'uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl><a:tblPr/><a:tblGrid><a:gridCol w="{col}"/>'
    '<a:gridCol w="{col}"/></a:tblGrid>' +
    ('<a:tr h="{row}">' + _CELL * 2 + '</a:tr>') * 2 + '</a:tbl></a:graphicData></a:graphic></p:graphicFrame>')
