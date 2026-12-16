"""Gate 1, the transfer check (REQ-060 to REQ-062)."""
from __future__ import annotations

import hashlib

import pytest
from lxml import etree
from pptx import Presentation

from gate_support import AUTHOR, PLAYGROUND, Deck, base_deck_bytes, inch, q, replace_in_workbook, sample_deck_spec
from golden_support import build_raw
from pasteproof.gates import transfer

CHART = "ppt/charts/chart1.xml"
WORKBOOK = "ppt/embeddings/Microsoft_Excel_Sheet1.xlsx"


def probe(d: Deck, name: str = "Probe", x: float = 1.0, y: float = 4.5, w: float = 4.0, h: float = 0.5, **kw):
    return d.add_text(name, x, y, w, h, **kw)


def run_pr(d: Deck, name: str = "Probe"):
    return d.shape(name).find(".//" + q("a:rPr"))


def para_pr(d: Deck, name: str = "Probe"):
    return d.shape(name).find(".//" + q("a:pPr"))


def drop(parent, tag: str) -> None:
    parent.remove(parent.find(q(tag)))


# Each fixture breaks one rule on top of a clean deck that holds a probe text box and a probe table.
def m_sz(d):
    sz = d.xml("ppt/presentation.xml").find(q("p:sldSz"))
    sz.set("cx", "9144000")


def m_ph(d):
    probe(d)
    etree.SubElement(d.shape("Probe").find(".//" + q("p:nvPr")), q("p:ph"), type="body", idx="1")


def m_st(d):
    probe(d)
    style = etree.fromstring(
        '<p:style xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:lnRef idx="1"><a:srgbClr val="000000"/>'
        '</a:lnRef><a:fillRef idx="1"><a:srgbClr val="000000"/></a:fillRef><a:effectRef idx="0"><a:srgbClr '
        'val="000000"/></a:effectRef><a:fontRef idx="minor"><a:srgbClr val="000000"/></a:fontRef></p:style>')
    sp = d.shape("Probe")
    sp.insert(list(sp).index(sp.find(q("p:txBody"))), style)


def m_tc(d):
    probe(d)
    sp_pr = d.shape("Probe").find(q("p:spPr"))
    fill = etree.Element(q("a:solidFill"))
    etree.SubElement(fill, q("a:schemeClr"), val="accent1")
    sp_pr.replace(sp_pr.find(q("a:noFill")), fill)


def m_tf(d):
    probe(d)
    run_pr(d).find(q("a:latin")).set("typeface", "+mn-lt")


def m_r1(d):
    probe(d)
    del run_pr(d).attrib["sz"]


def m_p1(d):
    probe(d)
    drop(para_pr(d), "a:buNone")


def m_p2(d):
    probe(d)
    drop(para_pr(d), "a:lnSpc")


def m_af_error(d):
    probe(d)
    body = d.shape("Probe").find(".//" + q("a:bodyPr"))
    body.replace(body.find(q("a:noAutofit")), etree.Element(q("a:normAutofit")))


def m_af_warn(d):
    probe(d)
    drop(d.shape("Probe").find(".//" + q("a:bodyPr")), "a:noAutofit")


def m_of(d):
    probe(d, h=0.1)


def m_mw(d):
    probe(d, w=1.2, h=1.5, text="Pneumonoultramicroscopicsilicovolcanoconiosis")


def m_n1(d):
    probe(d, name="TextBox 12")


def m_n2(d):
    probe(d)
    probe(d, x=7.0)


def m_img(d):
    for nv in d.xml("ppt/slides/slide3.xml").iter(q("p:cNvPr")):
        if nv.get("name") == "Image_Screenshot":
            nv.set("name", "Screenshot")
            return
    raise KeyError("Image_Screenshot")


def m_tg(d):
    gf = d.add_table("Grid", 1.0, 4.5, 4.0, 0.6)
    grp = etree.fromstring(
        '<p:grpSp xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><p:nvGrpSpPr><p:cNvPr id="9000" '
        'name="Grid_Group"/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="{x}" y="{y}"/>'
        '<a:ext cx="{cx}" cy="{cy}"/><a:chOff x="{x}" y="{y}"/><a:chExt cx="{cx}" cy="{cy}"/></a:xfrm></p:grpSpPr>'
        '</p:grpSp>'.format(x=inch(1.0), y=inch(4.5), cx=inch(4.0), cy=inch(0.6)))
    gf.getparent().replace(gf, grp)
    grp.append(gf)


def table(d, **kw):
    return d.add_table("Grid", **{"x": 1.0, "y": 4.5, "w": 4.0, "h": 0.6, **kw})


def m_ts(d):
    tbl = table(d).find(".//" + q("a:tblPr"))
    etree.SubElement(tbl, q("a:tableStyleId")).text = "{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"


def m_tf2(d):
    tc = table(d).find(".//" + q("a:tcPr"))
    tc.remove(tc.find(q("a:solidFill")))


def m_tb(d):
    tc = table(d).find(".//" + q("a:tcPr"))
    tc.remove(tc.find(q("a:lnL")))


def m_to_warn(d):
    table(d, y=6.2)


def m_to_error(d):
    table(d, y=7.1, h=0.2)


def m_ob(d):
    probe(d, x=13.0, w=1.0)


def m_mg(d):
    probe(d, x=0.1)


def m_mg_right(d):
    probe(d, x=12.5, w=0.6)


def m_mg_top(d):
    probe(d, y=0.1)


def m_ov(d):
    probe(d, name="ProbeA")
    probe(d, name="ProbeB", x=1.5)


def chart_text(d) -> str:
    return d.blobs[CHART].decode("utf-8")


def m_cc(d):
    ser_fill = d.xml(CHART).find(".//" + q("c:ser") + "/" + q("c:spPr") + "/" + q("a:solidFill"))
    ser_fill.clear()
    etree.SubElement(ser_fill, q("a:schemeClr"), val="accent1")


def m_cf(d):
    for lat in d.xml(CHART).iter(q("a:latin")):
        lat.set("typeface", "+mn-lt")


def m_cf2(d):
    for tx in d.xml(CHART).findall(q("c:txPr")):
        for lat in list(tx.iter(q("a:latin"))):
            lat.getparent().remove(lat)


def m_cs(d):
    for ser in d.xml(CHART).iter(q("c:ser")):
        ser.remove(ser.find(q("c:spPr")))
        for pt in ser.findall(q("c:dPt")):
            ser.remove(pt)


def m_wb(d):
    replace_in_workbook(d, WORKBOOK, "docProps/core.xml", "</cp:coreProperties>",
                        "<dc:description>made with python-pptx</dc:description></cp:coreProperties>")


def m_md(d):
    d.blobs["docProps/core.xml"] = d.blobs["docProps/core.xml"].replace(
        b"</cp:coreProperties>", b"<dc:description>made with python-pptx</dc:description></cp:coreProperties>")


def m_fn(d):
    probe(d)
    run_pr(d).find(q("a:latin")).set("typeface", "Calibri")


# id, rule code, level, fixture, codes the fixture cannot avoid raising as well, author the gate is told to expect
CASES = [
    ("SZ", "SZ", "ERROR", m_sz, set(), AUTHOR),
    ("PH", "PH", "ERROR", m_ph, set(), AUTHOR),
    ("ST", "ST", "ERROR", m_st, set(), AUTHOR),
    ("TC", "TC", "ERROR", m_tc, set(), AUTHOR),
    ("TF", "TF", "ERROR", m_tf, {"FN"}, AUTHOR),
    ("R1", "R1", "ERROR", m_r1, set(), AUTHOR),
    ("P1", "P1", "WARN", m_p1, set(), AUTHOR),
    ("P2", "P2", "WARN", m_p2, set(), AUTHOR),
    ("AF-error", "AF", "ERROR", m_af_error, set(), AUTHOR),
    ("AF-warn", "AF", "WARN", m_af_warn, set(), AUTHOR),
    ("OF", "OF", "ERROR", m_of, set(), AUTHOR),
    ("MW", "MW", "WARN", m_mw, set(), AUTHOR),
    ("N1", "N1", "ERROR", m_n1, set(), AUTHOR),
    ("N2", "N2", "WARN", m_n2, set(), AUTHOR),
    ("IMG", "IMG", "WARN", m_img, set(), AUTHOR),
    ("TG", "TG", "ERROR", m_tg, set(), AUTHOR),
    ("TS", "TS", "ERROR", m_ts, set(), AUTHOR),
    ("TF2", "TF2", "ERROR", m_tf2, set(), AUTHOR),
    ("TB", "TB", "WARN", m_tb, set(), AUTHOR),
    ("TO-warn", "TO", "WARN", m_to_warn, set(), AUTHOR),
    ("TO-error", "TO", "ERROR", m_to_error, set(), AUTHOR),
    ("OB", "OB", "ERROR", m_ob, set(), AUTHOR),
    ("MG", "MG", "WARN", m_mg, set(), AUTHOR),
    ("MG-right", "MG", "WARN", m_mg_right, set(), AUTHOR),
    ("MG-top", "MG", "WARN", m_mg_top, set(), AUTHOR),
    ("OV", "OV", "WARN", m_ov, set(), AUTHOR),
    ("CC", "CC", "ERROR", m_cc, set(), AUTHOR),
    ("CF", "CF", "ERROR", m_cf, set(), AUTHOR),
    ("CF2", "CF2", "WARN", m_cf2, set(), AUTHOR),
    ("CS", "CS", "WARN", m_cs, set(), AUTHOR),
    ("WB", "WB", "ERROR", m_wb, set(), AUTHOR),
    ("WB2", "WB2", "WARN", lambda d: None, set(), "Someone Else"),
    ("MD", "MD", "WARN", m_md, set(), AUTHOR),
    ("FN", "FN", "WARN", m_fn, set(), AUTHOR),
]
SPEC_CODES = {"SZ", "PH", "ST", "TC", "TF", "R1", "P1", "P2", "AF", "OF", "MW", "N1", "N2", "IMG", "TG", "TS", "TF2",
              "TB", "TO", "OB", "MG", "OV", "CC", "CF", "CF2", "CS", "WB", "WB2", "MD", "FN"}


def run_gate(d: Deck, tmp_path, author: str = AUTHOR):
    return transfer.check(str(d.save(tmp_path / "fixture.pptx")), author)


def clean_deck() -> Deck:
    return Deck(base_deck_bytes())


@pytest.mark.req("REQ-060")
def test_every_spec_rule_has_a_fixture():
    assert {c[1] for c in CASES} == SPEC_CODES


@pytest.mark.req("REQ-060")
def test_clean_deck_yields_no_finding(tmp_path):
    d = clean_deck()
    probe(d)
    table(d, y=5.3)
    assert run_gate(d, tmp_path).items == []


@pytest.mark.req("REQ-060")
@pytest.mark.parametrize("case_id,code,level,mutate,extras,author", CASES, ids=[c[0] for c in CASES])
def test_transfer_rules(tmp_path, case_id, code, level, mutate, extras, author):
    d = clean_deck()
    mutate(d)
    findings = run_gate(d, tmp_path, author).items
    got = {(f["code"], f["level"]) for f in findings}
    assert (code, level) in got, f"{case_id}: expected {code} {level}, got {sorted(got)}"
    assert {c for c, _ in got} == {code} | extras, f"{case_id}: other rules fired: {sorted(got)}"


@pytest.mark.req("REQ-060")
def test_gate_reports_slide_shape_and_code(tmp_path):
    d = clean_deck()
    m_ph(d)
    (finding,) = run_gate(d, tmp_path).items
    assert (finding["level"], finding["slide"], finding["shape"], finding["code"]) == ("ERROR", 4, "Probe", "PH")


@pytest.mark.req("REQ-060")
def test_gate_exits_1_on_error_and_0_on_warning(tmp_path):
    from typer.testing import CliRunner

    from pasteproof.cli import app

    err, warn = clean_deck(), clean_deck()
    m_ph(err)
    m_mg(warn)
    runner = CliRunner()
    assert runner.invoke(app, ["check", "transfer", str(err.save(tmp_path / "e.pptx"))]).exit_code == 1
    warn_path = str(warn.save(tmp_path / "w.pptx"))
    assert runner.invoke(app, ["check", "transfer", warn_path]).exit_code == 0
    assert runner.invoke(app, ["check", "transfer", warn_path, "--strict"]).exit_code == 1


@pytest.mark.req("REQ-061")
def test_sample_deck_passes_gate_1(tmp_path):
    """The sample deck of session 2.7 does not exist yet. This one holds every archetype, from the three examples."""
    spec = sample_deck_spec()
    assert len(spec["slides"]) == 44
    out = tmp_path / "sample.pptx"
    out.write_bytes(build_raw(spec))
    assert transfer.check(str(out), spec["deck"]["author"]).items == []


def make_foreign_file(path) -> None:
    """A file made directly with python-pptx: a placeholder slide, a theme-coloured box, python-pptx in its properties."""
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.dml import MSO_THEME_COLOR

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "A title"
    box = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, 914400, 914400)
    box.fill.solid()
    box.fill.fore_color.theme_color = MSO_THEME_COLOR.ACCENT_1
    prs.core_properties.comments = "made with python-pptx"
    prs.save(path)


@pytest.mark.req("REQ-062")
def test_gate_1_on_foreign_file_and_read_only(tmp_path):
    path = tmp_path / "foreign.pptx"
    make_foreign_file(path)
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    codes = {f["code"] for f in transfer.check(str(path)).items}
    assert {"PH", "ST", "SZ"} <= codes, codes
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["foreign.pptx"]

