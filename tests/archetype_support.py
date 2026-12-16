"""Support for the archetype tests (REQ-100 to REQ-144) and the content tests (REQ-020 to REQ-054).

Builds a slide from an archetype's example with the package's own builder, reads it back with python-pptx and with
lxml, and offers small helpers to find shapes by name. Nothing here changes the code under test.
"""
from __future__ import annotations

import copy
import io
import re
import zipfile
from typing import Callable, Iterator

from lxml import etree
from pptx import Presentation
from pptx.util import Emu

import geometry_support as G
import golden_support as gs
import schema_support as ss
from pasteproof import validate
from pasteproof.build import build

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
}
TOL = 0.011  # inches: one hundredth, the resolution the layout code rounds to


def spec_for(archetype: str, edit: Callable[[dict], None] | None = None, **deck) -> dict:
    """The example slide of the archetype, with its content edited in place by `edit`, and deck keys set."""
    spec = ss.one(archetype)
    spec["deck"].update(deck)
    if edit:
        edit(ss.content(spec))
    return spec


def raw_for(spec: dict) -> bytes:
    return G.build_deck(spec)


def deck_for(archetype: str, edit=None, **deck) -> Presentation:
    return Presentation(io.BytesIO(raw_for(spec_for(archetype, edit, **deck))))


def multi_raw(specs: list[dict]) -> bytes:
    """One kit holding the first slide of each spec, deck keys from the first."""
    spec = {"deck": copy.deepcopy(specs[0]["deck"]), "slides": [copy.deepcopy(s["slides"][0]) for s in specs]}
    plain = validate.to_plain(validate.validate_spec(spec, base_dir=ss.EXAMPLES), ss.EXAMPLES)
    return gs.build_raw(plain)


def everything(shapes) -> Iterator:
    """Every shape, depth first, groups included."""
    for s in shapes:
        yield s
        if s.shape_type == 6:
            yield from everything(s.shapes)


def named(prs: Presentation, name: str, slide: int = 0):
    found = [s for s in everything(prs.slides[slide].shapes) if s.name == name]
    assert found, f"no shape named {name!r}; have {sorted({s.name for s in everything(prs.slides[slide].shapes)})[:40]}"
    return found[0]


def starting(prs: Presentation, prefix: str, slide: int = 0) -> list:
    return [s for s in everything(prs.slides[slide].shapes) if s.name.startswith(prefix)]


def box(shape) -> tuple[float, float, float, float]:
    """(left, top, width, height) in inches."""
    return tuple(round(Emu(v).inches, 3) for v in (shape.left, shape.top, shape.width, shape.height))


def text(shape) -> str:
    if shape.has_text_frame:
        return shape.text_frame.text
    return ""


def all_text(prs: Presentation, slide: int = 0) -> str:
    out = []
    for s in everything(prs.slides[slide].shapes):
        if getattr(s, "has_text_frame", False) and s.has_text_frame:
            out.append(s.text_frame.text)
        if getattr(s, "has_table", False) and s.has_table:
            out += [c.text for row in s.table.rows for c in row.cells]
    return "\n".join(out)


def top_names(prs: Presentation, slide: int = 0) -> list[str]:
    return [s.name for s in prs.slides[slide].shapes]


def parts(raw: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return {n: z.read(n) for n in z.namelist()}


def xml(blob: bytes):
    return etree.fromstring(blob)


def fill_of(shape) -> str | None:
    """Solid fill colour of an autoshape as six hex digits, or None."""
    el = shape._element.find(".//" + "{%s}spPr" % NS["p"])
    if el is None:
        return None
    hit = el.find("{%s}solidFill/{%s}srgbClr" % (NS["a"], NS["a"]))
    return hit.get("val") if hit is not None else None


def run_colours(shape) -> set[str]:
    return {e.get("val") for e in shape._element.iter("{%s}srgbClr" % NS["a"])}


def chart_part(raw: bytes, n: int = 1) -> etree._Element:
    return xml(parts(raw)[f"ppt/charts/chart{n}.xml"])


def numbers(el, path: str) -> list[float]:
    return [float(v.text) for v in el.iterfind(path, NS)]


def words(s: str) -> list[str]:
    return re.findall(r"\w+", s)


def xml_text(el) -> str:
    """The shape geometry of an element (preset and adjustments), without its position, for comparing two shapes."""
    geom = el.find(".//{%s}prstGeom" % NS["a"])
    if geom is None:
        geom = el.find(".//{%s}custGeom" % NS["a"])
    return etree.tostring(geom).decode() if geom is not None else ""
