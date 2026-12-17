"""Charts and tables in the kit (REQ-020, REQ-024, REQ-025, REQ-026; section 5.3 and 5.4).

REQ-021 to REQ-023 are tested in tests/test_schema.py and tests/test_gate_transfer.py.
"""
from __future__ import annotations

import io
import math
import re
import zipfile

import pytest
from lxml import etree

import archetype_support as A
import golden_support as gs
import schema_support as ss

SS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
KINDS = ["column", "bar", "stacked_column", "stacked_bar", "stacked100_column", "stacked100_bar", "line", "pie", "doughnut"]


def workbook_cells(blob: bytes) -> dict[str, object]:
    """Cell reference to value for the first sheet of an .xlsx, read without any spreadsheet library."""
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names = z.namelist()
        shared = []
        if "xl/sharedStrings.xml" in names:
            root = etree.fromstring(z.read("xl/sharedStrings.xml"))
            shared = ["".join(si.itertext()) for si in root.iterfind("{%s}si" % SS)]
        sheet = etree.fromstring(z.read("xl/worksheets/sheet1.xml"))
    cells: dict[str, object] = {}
    for c in sheet.iter("{%s}c" % SS):
        v = c.find("{%s}v" % SS)
        inline = c.find("{%s}is" % SS)
        if c.get("t") == "s" and v is not None:
            cells[c.get("r")] = shared[int(v.text)]
        elif inline is not None:
            cells[c.get("r")] = "".join(inline.itertext())
        elif v is not None:
            cells[c.get("r")] = float(v.text)
    return cells


def embedded_workbooks(raw: bytes) -> list[tuple[str, bytes, etree._Element]]:
    """(chart part, workbook bytes, chart xml) for every chart in the kit."""
    parts = A.parts(raw)
    out = []
    for name in sorted(parts):
        if re.fullmatch(r"ppt/charts/chart\d+\.xml", name):
            rels = etree.fromstring(parts[name.replace("charts/", "charts/_rels/") + ".rels"])
            targets = [r.get("Target") for r in rels.iterfind("{%s}Relationship" % RELS) if r.get("Target").endswith(".xlsx")]
            assert targets, f"{name} has no embedded workbook"
            path = "ppt/" + targets[0].replace("../", "")
            out.append((name, parts[path], etree.fromstring(parts[name])))
    return out


def plotted(chart: etree._Element) -> tuple[list[str], dict[str, list[float]]]:
    """Categories and (series name -> values) as the chart itself caches them."""
    series: dict[str, list[float]] = {}
    cats: list[str] = []
    for ser in chart.iter("{%s}ser" % A.NS["c"]):
        name = ser.find("c:tx//c:v", A.NS).text
        series[name] = [float(v.text) for v in ser.iterfind(".//c:val//c:v", A.NS)]
        cats = [v.text for v in ser.iterfind(".//c:cat//c:v", A.NS)]
    return cats, series


def chart_spec(kind: str) -> dict:
    two = {"name": "Second", "values": [4.0, 5.5, 6.25]}
    spec = {"kind": kind, "categories": ["North", "Centre", "South"],
            "series": [{"name": "First", "values": [1.5, 2.0, 3.25]}]}
    if kind not in ("pie", "doughnut"):
        spec["series"].append(two)
    return spec


@pytest.mark.req("REQ-020")
@pytest.mark.parametrize("kind", KINDS)
def test_chart_is_native_with_workbook(kind):
    spec = chart_spec(kind)
    raw = A.raw_for(A.spec_for("chart_takeaway", lambda c: c.update(chart=spec)))
    books = embedded_workbooks(raw)
    assert len(books) == 1, "one native chart part with one embedded workbook"
    _, blob, chart = books[0]
    cells = workbook_cells(blob)
    cats, series = plotted(chart)
    # DEV-014: bar charts store their categories last to first, so that the first one is drawn at the top. The
    # workbook is in the same order. Every value still sits next to its own category.
    flip = kind.endswith("bar")
    order = list(range(len(spec["categories"])))[::-1] if flip else list(range(len(spec["categories"])))
    assert cats == [spec["categories"][i] for i in order]
    assert series == {s["name"]: [s["values"][i] for i in order] for s in spec["series"]}, "the chart plots the spec's values"
    for row, i in enumerate(order, 2):
        assert cells[f"A{row}"] == spec["categories"][i]
    for col, s in zip("BCDEF", spec["series"]):
        assert cells[f"{col}1"] == s["name"]
        assert [cells[f"{col}{row}"] for row in range(2, 2 + len(order))] == [s["values"][i] for i in order], \
            "workbook cells equal the spec's values"


@pytest.mark.req("REQ-020")
def test_waterfall_chart_workbook_holds_the_plotted_data():
    raw = A.raw_for(A.spec_for("waterfall"))
    _, blob, chart = embedded_workbooks(raw)[0]
    cells = workbook_cells(blob)
    cats, series = plotted(chart)
    steps = ss.content(ss.one("waterfall"))["steps"]
    assert cats == [s["label"] for s in steps]
    for col, values in zip("BCD", series.values()):
        assert [cells[f"{col}{r}"] for r in range(2, 2 + len(values))] == pytest.approx(values), "cells equal the plot"
    assert list(series.values())[1] == pytest.approx([abs(s["value"]) for s in steps])


def annotation_texts(spec_edit, categories=("2022", "2023", "2024", "2025", "2026"), values=(1.1, 1.9, 2.6, 3.3, 4.8),
                     kind="column"):
    chart = {"kind": kind, "categories": list(categories), "series": [{"name": "S", "values": list(values)}],
             "annotations": spec_edit}
    prs = A.deck_for("chart_takeaway", lambda c: c.update(chart=chart))
    return [A.text(s) for s in A.everything(prs.slides[0].shapes) if s.name.endswith("_Label")
            and ("Cagr" in s.name or "Delta" in s.name)]


def signed(x: float, decimals: int, suffix: str = "") -> str:
    return f"{x:+.{decimals}f}{suffix}"


@pytest.mark.req("REQ-024")
def test_annotation_arithmetic():
    """Six worked examples, each computed here from the formula, not read from the code."""
    first, last = 1.1, 4.8
    cagr_4 = (last / first) ** (1 / 4) - 1  # 0.44525...: four periods between 2022 and 2026
    assert round(cagr_4 * 100, 1) == 44.5
    cases = [
        ({"type": "cagr", "from": "2022", "to": "2026", "decimals": 1}, signed(cagr_4 * 100, 1, "%")),
        ({"type": "cagr", "from": "2022", "to": "2026", "decimals": 0}, signed(cagr_4 * 100, 0, "%")),
        ({"type": "cagr", "from": "2022", "to": "2026", "periods": 2, "decimals": 1},
         signed(((last / first) ** (1 / 2) - 1) * 100, 1, "%")),
        ({"type": "cagr", "from": "2023", "to": "2025", "decimals": 1},
         signed(((3.3 / 1.9) ** (1 / 2) - 1) * 100, 1, "%")),
        ({"type": "delta", "from": "2022", "to": "2026", "format": "pct"}, signed((last - first) / first * 100, 0, "%")),
        ({"type": "delta", "from": "2022", "to": "2026", "format": "abs"}, signed(last - first, 1)),
    ]
    for annotation, expected in cases:
        labels = annotation_texts([annotation])
        assert len(labels) == 1, annotation
        assert labels[0].replace("CAGR", "").replace("–", "-").replace("−", "-").strip() == expected, (annotation, labels)
    # a given `label` wins over the arithmetic
    assert annotation_texts([{"type": "cagr", "from": "2022", "to": "2026", "label": "Growth story"}]) == ["Growth story"]
    assert annotation_texts([{"type": "delta", "from": "2022", "to": "2026", "label": "Big jump"}]) == ["Big jump"]
    # a fall is shown with a minus sign
    fall = annotation_texts([{"type": "delta", "from": "2022", "to": "2026", "format": "abs"}],
                            values=(4.8, 3.0, 2.0, 1.5, 1.1))
    assert fall[0].replace("–", "-").replace("−", "-") == "-3.7"
    # a rate with no real value is rejected by the validator (exit 2, rule named), never drawn as +0.0%
    from pasteproof.validate import SpecError, validate_spec
    for values in ((0, 10, 20, 30, 40), (-5, 10, 20, 30, 40), (10, 5, 0, -2, -2)):
        chart = {"kind": "column", "categories": ["2022", "2023", "2024", "2025", "2026"],
                 "series": [{"name": "S", "values": list(values)}],
                 "annotations": [{"type": "cagr", "from": "2022", "to": "2026"}]}
        spec = A.spec_for("chart_takeaway", lambda c: c.update(chart=chart))
        with pytest.raises(SpecError) as e:
            validate_spec(spec, base_dir=ss.EXAMPLES)
        assert any("'cagr' needs a start value above 0" in f for f in e.value.findings), (values, e.value.findings)
    # an end value of exactly 0 is allowed: the rate is -100%
    chart = {"kind": "column", "categories": ["2022", "2023", "2024"],
             "series": [{"name": "S", "values": [4, 2, 0]}],
             "annotations": [{"type": "cagr", "from": "2022", "to": "2024"}]}
    assert annotation_texts(chart["annotations"], categories=chart["categories"], values=(4, 2, 0))
    # a given label skips the rule: the owner wrote the text
    chart["series"][0]["values"] = [0, 2, 3]
    chart["annotations"][0]["label"] = "n/a"
    validate_spec(A.spec_for("chart_takeaway", lambda c: c.update(chart=chart)), base_dir=ss.EXAMPLES)


@pytest.mark.req("REQ-025")
def test_end_labels():
    chart = {"kind": "line", "categories": ["Q1", "Q2", "Q3"], "labels": False, "end_labels": True,
             "number_format": "0.0",
             "series": [{"name": "Leader", "values": [4.1, 4.9, 5.8]}, {"name": "Challenger", "values": [3.2, 3.6, 3.8]}]}
    raw = A.raw_for(A.spec_for("chart_takeaway", lambda c: c.update(chart=chart)))
    xml = A.chart_part(raw)
    assert xml.find(".//c:legend", A.NS) is None, "end labels remove the legend"
    prs = A.deck_for("chart_takeaway", lambda c: c.update(chart=chart))
    text = A.all_text(prs)
    assert "Leader" in text and "Challenger" in text
    ends = [A.text(s) for s in A.everything(prs.slides[0].shapes) if "End" in s.name and A.text(s)]
    joined = " ".join(ends)
    for name, last in (("Leader", "5.8"), ("Challenger", "3.8")):
        assert name in joined and last in joined, f"series name and last value for {name}: {ends}"
    # with the flag off and two series, the legend is back
    plain = dict(chart, end_labels=False)
    raw2 = A.raw_for(A.spec_for("chart_takeaway", lambda c: c.update(chart=plain)))
    assert A.chart_part(raw2).find(".//c:legend", A.NS) is not None


@pytest.mark.req("REQ-026")
def test_table_cells_are_explicit():
    """Every table in every archetype's kit: explicit fill, four borders, margins on each cell; no table style."""
    A_NS = A.NS["a"]
    tables = 0
    for archetype in gs.archetypes():
        raw = A.raw_for(A.spec_for(archetype))
        parts = A.parts(raw)
        for name, blob in parts.items():
            if not re.fullmatch(r"ppt/slides/slide\d+\.xml", name):
                continue
            root = etree.fromstring(blob)
            for tbl in root.iter("{%s}tbl" % A_NS):
                tables += 1
                pr = tbl.find("{%s}tblPr" % A_NS)
                assert pr is None or pr.find("{%s}tableStyleId" % A_NS) is None, f"{archetype}: a table style"
                for tc in tbl.iter("{%s}tc" % A_NS):
                    cell = tc.find("{%s}tcPr" % A_NS)
                    assert cell is not None, f"{archetype}: cell without properties"
                    assert cell.find("{%s}solidFill" % A_NS) is not None or cell.find("{%s}noFill" % A_NS) is not None, \
                        f"{archetype}: cell without an explicit fill"
                    for side in ("lnL", "lnR", "lnT", "lnB"):
                        assert cell.find("{%s}%s" % (A_NS, side)) is not None, f"{archetype}: no {side}"
                    for margin in ("marL", "marR", "marT", "marB"):
                        assert cell.get(margin) is not None, f"{archetype}: no {margin}"
    assert tables >= 8, "the archetypes with tables were all reached"


def _hex_fills(el) -> list[str]:
    return [e.get("val") for e in el.iterfind(".//a:srgbClr", A.NS)]


def _built_chart(kind, series, categories, focus):
    chart = {"kind": kind, "categories": categories, "series": series, "focus": focus}
    return A.chart_part(A.raw_for(A.spec_for("chart_takeaway", lambda c: c.update(chart=chart))))


@pytest.mark.req("REQ-022")
@pytest.mark.parametrize("kind", ["column", "line"])
def test_focus_colours(kind):
    """The named series is drawn in the accent and every other series in data grey; one series, the named points."""
    accent, grey = "0B5BD3", "BCC3CC"
    cats = ["2022", "2023", "2024"]
    two = [{"name": "Helix", "values": [1, 2, 3]}, {"name": "Peers", "values": [2, 2, 2]}]
    for named, other in (("Helix", "Peers"), ("Peers", "Helix")):
        xml = _built_chart(kind, two, cats, [named])
        by_name = {ser.find("c:tx//c:v", A.NS).text: ser for ser in xml.iterfind(".//c:ser", A.NS)}
        sp = lambda ser: ser.find("c:spPr", A.NS)
        assert set(_hex_fills(sp(by_name[named]))) == {accent}, (kind, named)
        assert set(_hex_fills(sp(by_name[other]))) == {grey}, (kind, other)
    # one series: the named category (point) is accent, the rest grey
    one = [{"name": "Helix", "values": [1, 2, 3]}]
    xml = _built_chart(kind, one, cats, ["2023"])
    ser = xml.find(".//c:ser", A.NS)
    if kind == "column":
        assert set(_hex_fills(ser.find("c:spPr", A.NS))) == {grey}
        dpt = {d.find("c:idx", A.NS).get("val"): set(_hex_fills(d)) for d in ser.iterfind("c:dPt", A.NS)}
        assert dpt == {"1": {accent}}
    else:
        assert set(_hex_fills(ser.find("c:spPr", A.NS))) == {grey}
        dpt = {d.find("c:idx", A.NS).get("val"): set(_hex_fills(d.find("c:marker", A.NS)))
               for d in ser.iterfind("c:dPt", A.NS)}
        assert dpt == {"1": {accent}}


@pytest.mark.req("REQ-023")
def test_annotations_in_chart_group():
    """Every annotation kind is drawn as native shapes that are children of the chart's own group."""
    cats = ["2022", "2023", "2024", "2025", "2026"]
    annotations = [{"type": "cagr", "from": "2022", "to": "2026"},
                   {"type": "delta", "from": "2022", "to": "2026"},
                   {"type": "band", "from": "2023", "to": "2024"},
                   {"type": "ref_line", "value": 3},
                   {"type": "callout", "category": "2025", "text": "Launch"}]
    markers = {"cagr": "_Cagr", "delta": "_Delta", "band": "_Band", "ref_line": "_RefLine", "callout": "_Callout"}
    for kind in ("column", "line"):
        for ann in annotations:
            chart = {"kind": kind, "categories": cats,
                     "series": [{"name": "S", "values": [1.1, 1.9, 2.6, 3.3, 4.8]}], "annotations": [ann]}
            prs = A.deck_for("chart_takeaway", lambda c: c.update(chart=chart))
            tag = markers[ann["type"]]
            tops = list(prs.slides[0].shapes)
            assert not [s for s in tops if tag in s.name], (kind, ann["type"], "an annotation shape sits at top level")
            holders = [g for g in tops if g.shape_type == 6 and g.name.startswith("Chart_")]
            assert len(holders) == 1, (kind, ann["type"], [s.name for s in tops])
            inside = [s.name for s in A.everything(holders[0].shapes) if tag in s.name]
            assert inside, (kind, ann["type"], "no annotation shape inside the chart group")
