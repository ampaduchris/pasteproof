"""Transfer test T3 (REQ-090 to REQ-092) and the `transfer` leg of REQ-100.

For each archetype: every top-level component of its sample slide is copied, with the parts it relates to, into a
blank presentation at the same position, one slide per component. The region of the component is rendered in both
files. The structure tests (REQ-091, REQ-092) read the target file and need no renderer. The pixel test (REQ-090)
runs in the pinned render image.
"""
from __future__ import annotations

import copy
from pathlib import Path

import pytest
from PIL import Image
from pptx import Presentation

import golden_support as gs
import render_support as R
import transfer_support as T
from pasteproof import build as build_module, render

ARCHETYPES = gs.archetypes()


def _units(slide, archetype: str) -> list[list]:
    """Components, with an overlay group travelling in the same unit as its table (REQ-092)."""
    shapes = T.components(slide)
    marker = T.OVERLAYS.get(archetype)
    if not marker:
        return [[s] for s in shapes]
    tables = [s for s in shapes if s.shape_type == 19]
    overlays = [s for s in shapes if s.shape_type == 6 and marker in s.name]
    rest = [s for s in shapes if s not in tables and s not in overlays]
    return [[s] for s in rest] + [tables + overlays]


def _box(unit) -> tuple[float, float, float, float]:
    x0 = min(s.left for s in unit)
    y0 = min(s.top for s in unit)
    x1 = max(s.left + s.width for s in unit)
    y1 = max(s.top + s.height for s in unit)
    return x0 / T.EMU, y0 / T.EMU, (x1 - x0) / T.EMU, (y1 - y0) / T.EMU


def make_transfer(archetype: str, work: Path, build) -> dict:
    """Build the source, copy every unit into its own slide of a blank file, save both. Returns what the tests need."""
    _, _, spec = gs.sample(archetype)
    source_path = work / f"{archetype}_source.pptx"
    source_path.write_bytes(build(spec))
    source = Presentation(str(source_path))
    slide = source.slides[0]
    target = T.blank_like(source)
    units = _units(slide, archetype)
    boxes = []
    for unit in units:
        t_slide = T.new_slide(target, T.background_of(slide))
        for shape in unit:
            T.copy_component(shape, slide, t_slide)
        boxes.append(_box(unit))
    target_path = work / f"{archetype}_target.pptx"
    target.save(str(target_path))
    return dict(source=source_path, target=target_path, boxes=boxes,
                charts=[bool(list(u[0]._element.iter("{%s}chart" % T.NS["c"]))) or
                        any(list(s._element.iter("{%s}chart" % T.NS["c"])) for s in u) for u in units])


def _real_build(spec: dict) -> bytes:
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "deck.pptx"
        build_module.build(copy.deepcopy(spec), str(out))
        return out.read_bytes()


@pytest.fixture(scope="module")
def structure(tmp_path_factory):
    """The transfer of all 44 archetypes, built with the font-free estimate: no renderer needed."""
    work = tmp_path_factory.mktemp("transfer_structure")
    return {a: make_transfer(a, work, gs.build_raw) for a in ARCHETYPES}


@pytest.fixture(scope="module")
def rendered(tmp_path_factory):
    R.require_renderer()
    work = tmp_path_factory.mktemp("transfer_render")
    made = {a: make_transfer(a, work, _real_build) for a in ARCHETYPES}
    files = [str(m[k]) for m in made.values() for k in ("source", "target")]
    pictures = render.render_many(files, str(R.out_dir("transfer-received")), dpi=R.DPI)
    return made, pictures


@pytest.mark.req("REQ-090")
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_transfer_extraction(archetype, rendered):
    made, pictures = rendered
    m = made[archetype]
    src = pictures[str(m["source"])]
    tgt = pictures[str(m["target"])]
    assert len(src) == 1 and len(tgt) == len(m["boxes"]), "one picture of the source, one per component of the target"
    source = Image.open(src[0]).convert("RGB")
    worst = []
    for i, (box, has_chart) in enumerate(zip(m["boxes"], m["charts"])):
        if has_chart:
            continue  # charts are compared by structure (REQ-091)
        px = R.inch_box_to_pixels(box)
        # In the source, other components may lie over this one (a full-slide background under the text). Their
        # pixels are not this component's, so they are masked in both pictures (DEV-016).
        mask = []
        for j, other in enumerate(m["boxes"]):
            if j != i:
                o = R.inch_box_to_pixels(other)
                inter = (max(o[0], px[0]) - px[0], max(o[1], px[1]) - px[1], min(o[2], px[2]) - px[0], min(o[3], px[3]) - px[1])
                if inter[2] > inter[0] and inter[3] > inter[1]:
                    mask.append(inter)
        share = R.differing_share(source.crop(px), Image.open(tgt[i]).convert("RGB").crop(px), mask)
        if share > R.TRANSFER_SHARE:
            worst.append(f"component {i + 1} at {box}: {share:.2%}")
    assert not worst, f"{archetype}: pixels differ more than {R.TRANSFER_SHARE:.1%} in " + "; ".join(worst)


@pytest.mark.req("REQ-090")
def test_transfer_pixel_check_detects_a_dependent_component(tmp_path):
    """The check can fail: two pictures that differ in a tenth of a region are over the limit."""
    a = Image.new("RGB", (100, 100), "white")
    b = a.copy()
    b.paste((0, 0, 0), (0, 0, 100, 10))
    assert R.differing_share(a, b) > R.TRANSFER_SHARE



@pytest.mark.req("REQ-091")
def test_transfer_chart_structure(structure):
    """Every chart in every archetype's sample slide arrives with the same structure and an equal workbook."""
    found = 0
    for archetype, m in structure.items():
        source = Presentation(str(m["source"])).slides[0]
        target = Presentation(str(m["target"]))
        src_charts = T.chart_parts(source)
        tgt_charts = [p for s in target.slides for p in T.chart_parts(s)]
        assert len(src_charts) == len(tgt_charts), f"{archetype}: {len(src_charts)} charts, {len(tgt_charts)} arrived"
        for sp, tp in zip(src_charts, tgt_charts):
            found += 1
            fs, ft = T.chart_facts(sp), T.chart_facts(tp)
            assert fs["kinds"] and fs["workbook"], f"{archetype}: the source chart has a kind and a workbook"
            assert fs == ft, f"{archetype}: chart structure differs in the target"
    assert found >= 3, "the sample slides hold native charts"


@pytest.mark.req("REQ-091")
def test_chart_structure_check_detects_a_change(structure):
    """The check can fail: a changed value in the target's chart part is reported."""
    m = next(m for m in structure.values() if T.chart_parts(Presentation(str(m["source"])).slides[0]))
    source = Presentation(str(m["source"])).slides[0]
    target = Presentation(str(m["target"]))
    sp = T.chart_parts(source)[0]
    tp = [p for s in target.slides for p in T.chart_parts(s)][0]
    v = tp._element.find(".//c:val//c:v", T.NS)
    v.text = str(float(v.text) + 1)
    assert T.chart_facts(sp) != T.chart_facts(tp)


# Tracker and options name their overlays from C2 (column 0 is the label); comparison names them from C1.
COLUMN_BASE = {"tracker": 1, "options": 1, "comparison": 0}


def _centre(shape, offset=(0, 0)):
    return (shape.left + shape.width / 2) / T.EMU, (shape.top + shape.height / 2) / T.EMU


@pytest.mark.req("REQ-092")
@pytest.mark.parametrize("archetype", ["tracker", "options", "comparison"])
def test_overlays_travel_with_table(archetype, structure):
    """Each overlay shape's centre lies within 0.02 inch of its cell's centre, read from the target file."""
    target = Presentation(str(structure[archetype]["target"]))
    table_slide = next(s for s in target.slides if any(sh.shape_type == 19 for sh in s.shapes))
    table = next(sh for sh in table_slide.shapes if sh.shape_type == 19)
    group = next(sh for sh in table_slide.shapes if sh.shape_type == 6 and T.OVERLAYS[archetype] in sh.name)
    xf = group._element.find("p:grpSpPr/a:xfrm", T.NS)
    assert xf.find("a:off", T.NS).attrib == xf.find("a:chOff", T.NS).attrib, "the group maps child units one to one"
    xs = [table.left]
    for c in table.table.columns:
        xs.append(xs[-1] + c.width)
    ys = [table.top]
    for r in table.table.rows:
        ys.append(ys[-1] + r.height)
    checked = 0
    for ball in group.shapes:
        r, c = (int(n) for n in ball.name.rsplit("_R", 1)[1].split("C"))
        col = c - COLUMN_BASE[archetype]  # the overlay names count from the first value column, as the code writes them
        cx, cy = (xs[col] + xs[col + 1]) / 2 / T.EMU, (ys[r] + ys[r + 1]) / 2 / T.EMU
        bx, by = _centre(ball)
        assert abs(bx - cx) <= 0.02 and abs(by - cy) <= 0.02, f"{ball.name}: ({bx:.3f}, {by:.3f}) vs cell ({cx:.3f}, {cy:.3f})"
        checked += 1
    assert checked >= 6


@pytest.mark.req("REQ-092")
def test_overlay_alignment_check_detects_a_moved_table(structure):
    """The check can fail: moving the table without its overlay breaks the 0.02 inch tolerance."""
    target = Presentation(str(structure["tracker"]["target"]))
    table_slide = next(s for s in target.slides if any(sh.shape_type == 19 for sh in s.shapes))
    table = next(sh for sh in table_slide.shapes if sh.shape_type == 19)
    group = next(sh for sh in table_slide.shapes if sh.shape_type == 6 and "_HarveyBalls" in sh.name)
    table.top = table.top + int(0.1 * T.EMU)
    ball = next(iter(group.shapes))
    ys = [table.top]
    for r in table.table.rows:
        ys.append(ys[-1] + r.height)
    r = int(ball.name.rsplit("_R", 1)[1].split("C")[0])
    assert abs(_centre(ball)[1] - (ys[r] + ys[r + 1]) / 2 / T.EMU) > 0.02
