"""The frame and house style (REQ-030 to REQ-045, section 6)."""
from __future__ import annotations

import io
import re
import subprocess
import zipfile
from pathlib import Path

import pytest
from lxml import etree
from pptx import Presentation

import archetype_support as A
import golden_support as gs
import schema_support as ss
from pasteproof.gates import quality

A_NS, P_NS = A.NS["a"], A.NS["p"]
FRAME_FREE = ["title", "divider", "big_number", "quote", "opener"]
ROOT = Path(__file__).resolve().parent.parent
GENERATORS = ("pptxgenjs", "python-pptx", "steve canny", "aspose", "openpyxl", "xlsxwriter", "docx4j")


def slide_xml(raw: bytes, n: int = 1):
    return etree.fromstring(A.parts(raw)[f"ppt/slides/slide{n}.xml"])


def with_slide_keys(archetype: str, **keys) -> bytes:
    spec = A.spec_for(archetype)
    spec["slides"][0].update(keys)
    return A.raw_for(spec)


@pytest.mark.req("REQ-030")
def test_canvas_size():
    for archetype in ("columns", "title"):
        prs = A.deck_for(archetype)
        assert (prs.slide_width, prs.slide_height) == (12192000, 6858000)
        assert round(prs.slide_width / 914400, 3) == 13.333 and round(prs.slide_height / 914400, 3) == 7.5


@pytest.mark.req("REQ-031")
def test_frame_elements():
    # a framed slide: Tracker, Title, Source (when `source` or `note` is given), PageNo, Sticker when set
    spec = A.spec_for("columns")
    spec["slides"][0].update(source="Source: fictional ledger", sticker="Draft")
    prs = Presentation(io.BytesIO(A.raw_for(spec)))
    names = A.top_names(prs)
    assert {"Tracker", "Title", "Source", "PageNo", "Sticker"} <= set(names)
    tracker, title, source = (A.box(A.named(prs, n)) for n in ("Tracker", "Title", "Source"))
    page, sticker = A.box(A.named(prs, "PageNo")), A.box(A.named(prs, "Sticker"))
    assert tracker[:2] == pytest.approx((0.55, 0.32), abs=0.01), "Tracker at y 0.32, top left"
    assert title[:2] == pytest.approx((0.55, 0.58), abs=0.01) and title[3] == pytest.approx(0.92, abs=0.01)
    assert title[2] == pytest.approx(12.233, abs=0.01), "Title spans the content width"
    assert source[1] == pytest.approx(6.74, abs=0.01) and source[0] == pytest.approx(0.55, abs=0.01)
    assert page[0] + page[2] == pytest.approx(12.78, abs=0.02) and page[1] > 6.9, "PageNo bottom right"
    assert sticker[1] < 0.6 and sticker[0] + sticker[2] == pytest.approx(12.78, abs=0.02), "Sticker top right"
    # without source, note or sticker those three are absent
    plain_spec = A.spec_for("columns")
    for key in ("sticker", "source", "note"):  # the examples carry the Illustrative sticker (REQ-152)
        plain_spec["slides"][0].pop(key, None)
    bare = A.top_names(Presentation(io.BytesIO(A.raw_for(plain_spec))))
    assert "Sticker" not in bare and "Source" not in bare
    note = A.spec_for("columns")
    note["slides"][0]["note"] = "Note: rounded"
    assert "Source" in A.top_names(Presentation(io.BytesIO(A.raw_for(note))))
    # frame-free slides: none of Tracker, Title, Sticker. DEV-014: the code adds a PageNo unless `no_page_number`.
    for archetype in FRAME_FREE:
        plain = A.top_names(A.deck_for(archetype))
        assert not {"Tracker", "Title", "Sticker"} & set(plain), archetype
        assert "PageNo" in plain, f"{archetype}: PageNo present by default (DEV-014)"
        opted_out = A.top_names(Presentation(io.BytesIO(with_slide_keys(archetype, no_page_number=True))))
        assert "PageNo" not in opted_out, archetype
    unsourced = A.spec_for("big_number")
    unsourced["slides"][0].pop("source", None)
    assert "Source" not in A.top_names(Presentation(io.BytesIO(A.raw_for(unsourced)))), "no source given, none drawn"
    assert "Source" in A.top_names(Presentation(io.BytesIO(with_slide_keys("big_number", source="Source: fictional survey"))))


@pytest.mark.req("REQ-032")
def test_frame_elements_are_text_boxes_and_no_placeholder():
    for archetype in gs.archetypes():
        raw = A.raw_for(A.spec_for(archetype))
        for name, blob in A.parts(raw).items():
            if re.fullmatch(r"ppt/slides/slide\d+\.xml", name):
                root = etree.fromstring(blob)
                assert not list(root.iter("{%s}ph" % P_NS)), f"{archetype}: a placeholder"
                for sp in root.iter("{%s}sp" % P_NS):
                    cnv = sp.find("{%s}nvSpPr/{%s}cNvSpPr" % (P_NS, P_NS))
                    nm = sp.find("{%s}nvSpPr/{%s}cNvPr" % (P_NS, P_NS)).get("name")
                    if nm in ("Tracker", "Title", "Source", "PageNo"):
                        assert cnv.get("txBox") == "1", f"{archetype}: {nm} is not an ordinary text box"


@pytest.mark.req("REQ-033")
def test_page_number_is_field():
    raw = A.multi_raw([A.spec_for("columns"), A.spec_for("process"), A.spec_for("columns")])
    for n in (1, 2, 3):
        slide = slide_xml(raw, n)
        page = [sp for sp in slide.iter("{%s}sp" % P_NS)
                if sp.find("{%s}nvSpPr/{%s}cNvPr" % (P_NS, P_NS)).get("name") == "PageNo"][0]
        fields = list(page.iter("{%s}fld" % A_NS))
        assert len(fields) == 1 and fields[0].get("type") == "slidenum", "a slide-number field"
        typed = "".join(t.text or "" for r in page.iter("{%s}r" % A_NS) for t in r.iter("{%s}t" % A_NS))
        assert typed == "", "no typed number beside the field"


def first_run(shape):
    return shape.text_frame.paragraphs[0].runs[0]


def table_sizes(prs, name):
    t = A.named(prs, name).table
    return {r.font.size.pt for row in t.rows for c in row.cells for p in c.text_frame.paragraphs for r in p.runs
            if r.font.size}


def chart_sizes(archetype: str, density: str):
    root = A.chart_part(A.raw_for(A.spec_for(archetype, density=density)))
    return {int(e.get("sz")) / 100 for e in root.iter("{%s}defRPr" % A_NS) if e.get("sz")} | \
           {int(e.get("sz")) / 100 for e in root.iter("{%s}rPr" % A_NS) if e.get("sz")}


# Rows of the table in section 6.2 as (pre-read, live) point sizes and their fonts.
# DEV-014: the title slide, the divider and the quote are listed at 22 and 24 pt Georgia. The code sets them larger.
DEPARTURES = {"title slide": (36, 36), "divider": (30, 30), "quote": (30, 36)}


@pytest.mark.req("REQ-034")
@pytest.mark.parametrize("density,col", [("pre-read", 0), ("live", 1)])
def test_type_sizes_by_density(density, col):
    pick = lambda pair: pair[col]
    spec_with_source = A.spec_for("columns", density=density)
    spec_with_source["slides"][0]["source"] = "Source: fictional ledger"
    prs = Presentation(io.BytesIO(A.raw_for(spec_with_source)))
    title, source = first_run(A.named(prs, "Title")), first_run(A.named(prs, "Source"))
    assert (title.font.name, title.font.size.pt) == ("Georgia", pick((22, 24))), "action title"
    head, body = first_run(A.named(prs, "Columns_1_Head")), first_run(A.named(prs, "Columns_1_Body"))
    assert (head.font.name, head.font.bold, head.font.size.pt) == ("Arial", True, pick((13, 17))), "panel and column headers"
    assert (body.font.name, body.font.size.pt) == ("Arial", pick((12, 16))), "body"
    assert (source.font.name, source.font.size.pt) == ("Arial", pick((8, 9))), "source"
    assert table_sizes(A.deck_for("risk_register", density=density), "RiskRegister") == {pick((10.5, 13))}, "tables"
    assert chart_sizes("chart_takeaway", density) == {pick((10, 12))}, "chart and annotation labels"
    value = first_run(A.named(A.deck_for("kpi_tiles", density=density), "KPI_1_Value"))
    assert (value.font.name, value.font.bold, value.font.size.pt) == ("Arial", True, pick((36, 44))), "headline metric"
    hero = first_run(A.named(A.deck_for("big_number", density=density), "BigNumber_Value"))
    assert (hero.font.name, hero.font.bold, hero.font.size.pt) == ("Arial", True, pick((96, 120))), "hero number"
    # the rows the code sets differently from the table (DEV-014)
    sizes = {
        "title slide": first_run(A.named(A.deck_for("title", density=density), "TitleBlock_Title")),
        "divider": first_run(A.named(A.deck_for("divider", density=density), "Divider_Title")),
        "quote": first_run(A.named(A.deck_for("quote", density=density), "Quote_Text")),
    }
    for row, run in sizes.items():
        assert (run.font.name, run.font.size.pt) == ("Georgia", pick(DEPARTURES[row])), row


@pytest.mark.req("REQ-035")
@pytest.mark.req("REQ-036")
def test_no_proprietary_font_files():
    """Only Georgia and Arial are named in any run or chart, and no font file is in the kit or the repo.

    REQ-036 also asks the pinned render image to install the substitutes: that is session 2.6 (NOT VERIFIED here).
    """
    for archetype in gs.archetypes():
        raw = A.raw_for(A.spec_for(archetype))
        faces = set()
        for name, blob in A.parts(raw).items():
            assert not re.search(r"\.(ttf|otf|woff2?|fntdata|eot)$", name, re.I), f"{archetype}: font file {name}"
            if re.fullmatch(r"ppt/(slides|charts)/[^/]+\.xml", name):
                root = etree.fromstring(blob)
                for tag in ("latin", "ea", "cs", "sym"):
                    faces |= {e.get("typeface") for e in root.iter("{%s}%s" % (A_NS, tag))}
        assert faces <= {"Arial", "Georgia"}, f"{archetype}: {sorted(faces - {'Arial', 'Georgia'})}"
    listing = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    assert [f for f in listing if re.search(r"\.(ttf|otf|woff2?|fntdata|eot)$", f, re.I)] == []


def colours_in(raw: bytes) -> dict[str, int]:
    found: dict[str, int] = {}
    for name, blob in A.parts(raw).items():
        if re.fullmatch(r"ppt/(slides|charts)/[^/]+\.xml", name):
            for e in etree.fromstring(blob).iter("{%s}srgbClr" % A_NS):
                found[e.get("val").upper()] = found.get(e.get("val").upper(), 0) + 1
    return found


@pytest.mark.req("REQ-037")
def test_palette_override_applies():
    before = colours_in(A.raw_for(A.spec_for("pricing_ladder")))
    assert before.get("0B5BD3", 0) > 0, "the accent is used on this slide"
    raw = A.raw_for(A.spec_for("pricing_ladder", palette={"accent": "FF00AA"}))
    after = colours_in(raw)
    assert "0B5BD3" not in after, "the old accent is gone everywhere"
    assert after.get("FF00AA", 0) == before["0B5BD3"], "every use of the key takes the override"
    # a chart takes it too
    chart = colours_in(A.raw_for(A.spec_for("chart_takeaway", palette={"navy": "112233"})))
    assert "0B1F3A" not in chart and "112233" in chart


@pytest.mark.req("REQ-037")
def test_override_can_fail_contrast(tmp_path):
    default = tmp_path / "default.pptx"
    default.write_bytes(A.raw_for(A.spec_for("pricing_ladder")))
    assert [i for i in quality.check(str(default)).items if i["code"] == "QC"] == []
    pale = tmp_path / "pale.pptx"
    pale.write_bytes(A.raw_for(A.spec_for("pricing_ladder", palette={"accent": "FFF3B0"})))
    assert [i for i in quality.check(str(pale)).items if i["code"] == "QC"], "a pale accent under white text is reported"


@pytest.mark.req("REQ-038")
def test_shape_language():
    def corner_radius_pt(shape) -> float | None:
        geom = shape._element.find(".//{%s}prstGeom" % A_NS)
        if geom is None or geom.get("prst") != "roundRect":
            return None
        adj = geom.find(".//{%s}gd" % A_NS)
        w, h = A.box(shape)[2:]
        return int(adj.get("fmla").split()[1]) / 100000 * min(w, h) * 72

    def shape_of(archetype, name, setting):
        return A.named(A.deck_for(archetype, shapes=setting), name)

    cards = [("kpi_tiles", "KPI_1_Bg"), ("kpi_tiles", "Commentary"), ("market_map", "MarketMap_IdeAssistants_Tile"),
             ("before_after", "BeforeAfter_Before"), ("stack", "Stack_WorkflowApps_Band")]
    for archetype, name in cards:
        assert corner_radius_pt(shape_of(archetype, name, "square")) is None, f"{name} square by default"
        assert corner_radius_pt(shape_of(archetype, name, "rounded")) == pytest.approx(4.0, abs=0.1), f"{name} 4 pt"
    for setting in ("square", "rounded"):
        pill = shape_of("market_map", "MarketMap_IdeAssistants_Player1", setting)
        geom = pill._element.find(".//{%s}prstGeom" % A_NS)
        assert geom.get("prst") == "roundRect" and geom.find(".//{%s}gd" % A_NS).get("fmla") == "val 50000", "pill"
        assert corner_radius_pt(A.named(A.deck_for("columns", shapes=setting, ), "Title")) is None
        sticker_spec = A.spec_for("columns", shapes=setting)
        sticker_spec["slides"][0]["sticker"] = "Draft"
        sticker = A.named(Presentation(io.BytesIO(A.raw_for(sticker_spec))), "Sticker")
        assert corner_radius_pt(sticker) is None, "the sticker frame stays square"
        # charts and tables are graphic frames, not autoshapes, so they have no corner to round
        table_slide = slide_xml(A.raw_for(A.spec_for("risk_register", shapes=setting)))
        assert not [g for g in table_slide.iter("{%s}graphicFrame" % P_NS) if g.find(".//{%s}prstGeom" % A_NS) is not None]
        chart_root = A.chart_part(A.raw_for(A.spec_for("chart_takeaway", shapes=setting)))
        rounded = chart_root.find(".//c:roundedCorners", A.NS)
        assert rounded is None or rounded.get("val") in ("0", "false"), "the chart's own corners stay square"


def line_widths(raw: bytes, prefix: str) -> set[int]:
    root = slide_xml(raw)
    widths = set()
    for cx in root.iter("{%s}cxnSp" % P_NS):
        if cx.find("{%s}nvCxnSpPr/{%s}cNvPr" % (P_NS, P_NS)).get("name").startswith(prefix):
            widths.add(int(cx.find(".//{%s}ln" % A_NS).get("w")))
    return widths


@pytest.mark.req("REQ-039")
def test_hairline_weight():
    assert line_widths(A.raw_for(A.spec_for("exec_summary")), "ExecSummary_Rule") == {6350}, "0.5 pt in pre-read"
    assert line_widths(A.raw_for(A.spec_for("roadmap")), "Roadmap_Row") == {6350}


@pytest.mark.req("REQ-039")
def test_hairline_weight_live():
    assert line_widths(A.raw_for(A.spec_for("exec_summary", density="live")), "ExecSummary_Rule") == {9525}, "0.75 pt"


@pytest.mark.req("REQ-040")
def test_icons_are_freeforms():
    icons = 0
    for archetype in ("flywheel", "stack"):
        prs = A.deck_for(archetype)
        found = [s for s in A.everything(prs.slides[0].shapes) if s.name.endswith("_Icon")]
        assert found, archetype
        for icon in found:
            icons += 1
            assert icon.shape_type == 5 and icon._element.find(".//{%s}custGeom" % A_NS) is not None, "a freeform"
        assert not [s for s in A.everything(prs.slides[0].shapes) if s.shape_type == 13], "no picture on an icon slide"
        assert not [n for n in A.parts(A.raw_for(A.spec_for(archetype))) if n.startswith("ppt/media/")]
    assert icons >= 6
    licences = " ".join(p.read_text(errors="ignore") for p in (ROOT / "LICENSES").iterdir() if p.is_file())
    assert re.search(r"ISC|MIT|Lucide", licences), "the icon set's licence text ships under LICENSES/"


@pytest.mark.req("REQ-041")
def test_pictures_only_where_allowed():
    """Over one slide of every archetype: the only picture is the product_frame screenshot.

    DEV-014: REQ-041 also allows `Photo_` and `Logo_` pictures on a `custom` slide, but `custom` has no picture
    component, so none can be placed.
    """
    pictures: dict[str, list[str]] = {}
    for archetype in gs.archetypes():
        prs = A.deck_for(archetype)
        found = [s.name for s in A.everything(prs.slides[0].shapes) if s.shape_type == 13]
        if found:
            pictures[archetype] = found
    assert pictures == {"product_frame": ["Image_Screenshot"]}


@pytest.mark.req("REQ-042")
def test_backgrounds():
    for archetype in gs.archetypes():
        for dark in (False, True):
            raw = with_slide_keys(archetype, dark=dark)
            root = slide_xml(raw)
            assert root.find(".//{%s}bg" % P_NS) is not None, f"{archetype}: no explicit background"
            prs = Presentation(io.BytesIO(raw))
            full = [s for s in prs.slides[0].shapes if s.name == "Background"]
            if dark:
                assert len(full) == 1, f"{archetype}: dark slide needs a Background shape"
                assert A.box(full[0]) == pytest.approx((0, 0, 13.333, 7.5), abs=0.01), "full canvas"
            elif archetype not in ("big_number", "opener"):
                assert not full, f"{archetype}: light slide has no Background shape"


@pytest.mark.req("REQ-043")
def test_morph_transition_written():
    plain = A.parts(with_slide_keys("columns"))["ppt/slides/slide1.xml"]
    morph = A.parts(with_slide_keys("columns", transition="morph"))["ppt/slides/slide1.xml"]
    assert b"morph" not in plain.lower()
    assert re.search(rb"<p159:morph|<p14:morph|morph", morph), "the Morph transition is on the slide"
    root = etree.fromstring(morph)
    assert [e for e in root.iter() if isinstance(e.tag, str) and e.tag.endswith("}morph")], "a morph element"
    # the schema puts the transition after the colour-map override and before the timing, so PowerPoint opens it
    children = [c.tag.split("}")[1] for c in root if isinstance(c.tag, str)]
    holder = [c for c in root if isinstance(c.tag, str) and any(e.tag.endswith("}morph") for e in c.iter())][0]
    assert children.index("clrMapOvr") < root.index(holder), children
    assert children[0] == "cSld"
    # only the slide that asks for it
    spec = [A.spec_for("columns"), A.spec_for("columns")]
    spec[1]["slides"][0]["transition"] = "morph"
    raw = A.multi_raw(spec)
    assert b"morph" not in A.parts(raw)["ppt/slides/slide1.xml"].lower()
    assert b"morph" in A.parts(raw)["ppt/slides/slide2.xml"].lower()


@pytest.mark.req("REQ-044")
def test_speaker_notes():
    prs = Presentation(io.BytesIO(with_slide_keys("columns", notes="Say this first.\nThen this.")))
    notes = prs.slides[0].notes_slide.notes_text_frame.text
    assert notes == "Say this first.\nThen this."
    silent = Presentation(io.BytesIO(A.raw_for(A.spec_for("columns"))))
    assert not silent.slides[0].has_notes_slide or silent.slides[0].notes_slide.notes_text_frame.text == ""


@pytest.mark.req("REQ-045")
def test_properties_carry_only_author():
    author = "Test Author"
    raw = A.raw_for(A.spec_for("chart_takeaway", author=author))
    parts = A.parts(raw)
    for blob in [parts["docProps/core.xml"]] + [
            zipfile.ZipFile(io.BytesIO(b)).read("docProps/core.xml") for n, b in parts.items() if n.endswith(".xlsx")]:
        root = etree.fromstring(blob)
        names = {e.text for e in root if e.tag.endswith("}creator") or e.tag.endswith("}lastModifiedBy")}
        assert names == {author}, names
        assert not [g for g in GENERATORS if g in blob.decode().lower()]
    for n, b in parts.items():
        if n.startswith("docProps/") and n.endswith(".xml"):
            assert not [g for g in GENERATORS if g in b.decode().lower()], n
