"""Support for transfer test T3 (REQ-090 to REQ-092).

Copies each top-level component of a built slide, with the parts it relates to (chart, workbook, image), into a
blank presentation at the same position, using python-pptx only. Nothing here changes the code under test.
"""
from __future__ import annotations

import copy
import io
from typing import Iterator

from lxml import etree
from pptx import Presentation
from pptx.opc.constants import CONTENT_TYPE as CT, RELATIONSHIP_TYPE as RT
from pptx.opc.packuri import PackURI
from pptx.parts.chart import ChartPart

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
R_EMBED = "{%s}embed" % NS["r"]
R_ID = "{%s}id" % NS["r"]
EMU = 914400
OVERLAYS = {"tracker": "_HarveyBalls", "options": "_HarveyBalls", "comparison": "_Marks"}


def blank_like(source: Presentation) -> Presentation:
    prs = Presentation()
    prs.slide_width, prs.slide_height = source.slide_width, source.slide_height
    return prs


def new_slide(prs: Presentation, background=None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    for ph in list(slide.placeholders):
        ph._element.getparent().remove(ph._element)
    if background is not None:
        cSld = slide._element.find("p:cSld", NS)
        cSld.insert(0, copy.deepcopy(background))
    return slide


def background_of(slide):
    return slide._element.find("p:cSld/p:bg", NS)


def components(slide) -> list:
    """Top-level shapes of the slide, in order."""
    return list(slide.shapes)


def _chart_count(prs) -> int:
    return sum(1 for p in prs.part.package.iter_parts() if str(p.partname).startswith("/ppt/charts/chart"))


def _copy_chart(src_part: ChartPart, target_slide) -> str:
    package = target_slide.part.package
    n = _chart_count(package.presentation_part.presentation) + 1
    partname = PackURI(f"/ppt/charts/chart{n}.xml")
    new = ChartPart.load(partname, CT.DML_CHART, package, src_part.blob)
    # `blob` of a chart part serialises its element; the workbook is a separate part related to it.
    xlsx = src_part.chart_workbook.xlsx_part
    if xlsx is not None:
        ext = new._element.find("c:externalData", NS)  # points at the source's relationship id; drop and re-add
        if ext is not None:
            new._element.remove(ext)
        new.chart_workbook.update_from_xlsx_blob(xlsx.blob)
    return target_slide.part.relate_to(new, RT.CHART)


def copy_component(shape, source_slide, target_slide):
    """Copy one top-level shape with its related parts into the target slide. Returns the new element."""
    el = copy.deepcopy(shape._element)
    for blip in el.iter("{%s}blip" % NS["a"]):
        rid = blip.get(R_EMBED)
        if rid:
            image = source_slide.part.related_part(rid)
            _, new_rid = target_slide.part.get_or_add_image_part(io.BytesIO(image.blob))
            blip.set(R_EMBED, new_rid)
    for ch in el.iter("{%s}chart" % NS["c"]):
        rid = ch.get(R_ID)
        ch.set(R_ID, _copy_chart(source_slide.part.related_part(rid), target_slide))
    # A slide-number field shows the number of the slide it is on. Freeze it to the source's text so the
    # comparison is of the component, not of the target's slide number.
    for fld in list(el.iter("{%s}fld" % NS["a"])):
        if fld.get("type") == "slidenum":
            run = etree.Element("{%s}r" % NS["a"])
            for child in fld:
                if etree.QName(child).localname in ("rPr", "t"):
                    run.append(copy.deepcopy(child))
            fld.getparent().replace(fld, run)
    target_slide.shapes._spTree.append(el)
    return el


def walk_shapes(shapes) -> Iterator:
    for s in shapes:
        yield s
        if s.shape_type == 6:
            yield from walk_shapes(s.shapes)


def chart_parts(slide) -> list[ChartPart]:
    """Every chart part the slide's shapes reference, in document order."""
    out = []
    for ch in slide._element.iter("{%s}chart" % NS["c"]):
        out.append(slide.part.related_part(ch.get(R_ID)))
    return out


def chart_facts(part: ChartPart) -> dict:
    """What REQ-091 compares: kind, categories, series values and colours, fonts, label settings, workbook cells."""
    root = part._element
    plot = root.find(".//c:plotArea", NS)
    kinds = [etree.QName(e).localname for e in plot if etree.QName(e).localname.endswith("Chart")]
    series = []
    for ser in root.iterfind(".//c:ser", NS):
        series.append(dict(
            name=[t.text for t in ser.findall("c:tx//c:v", NS)],
            cats=[t.text for t in ser.findall("c:cat//c:v", NS)],
            vals=[t.text for t in ser.findall("c:val//c:v", NS)],
            xs=[t.text for t in ser.findall("c:xVal//c:v", NS)],
            ys=[t.text for t in ser.findall("c:yVal//c:v", NS)],
            colours=[c.get("val") for c in ser.findall("c:spPr//a:srgbClr", NS)],
            labels=etree.tostring(ser.find("c:dLbls", NS)).decode() if ser.find("c:dLbls", NS) is not None else "",
        ))
    fonts = sorted({f.get("typeface") for f in root.iterfind(".//a:latin", NS)})
    return dict(kinds=kinds, series=series, fonts=fonts, workbook=workbook_cells(part))


def workbook_cells(part: ChartPart) -> dict:
    from test_content_charts import workbook_cells as read_cells
    xlsx = part.chart_workbook.xlsx_part
    return read_cells(xlsx.blob) if xlsx is not None else {}
