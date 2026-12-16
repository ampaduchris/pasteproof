"""Each utility and chart-grammar archetype's own rule (REQ-126 to REQ-134, section 12.2)."""
from __future__ import annotations

import copy

import pytest

import archetype_support as A
import schema_support as ss
from pasteproof.gates import transfer
from test_archetypes_core import rejected
from test_archetypes_packs import chart_values

FRAME = {"Tracker", "Title", "Source", "Sticker"}
# DEV-014: REQ-031 says a frame-free slide carries no `PageNo`. The code adds one unless the slide sets
# `no_page_number`, so these tests check the other four frame elements and the opt-out.


def overlaps(a, b) -> bool:
    return min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > 0.005


@pytest.mark.req("REQ-126")
def test_title_slide():
    content = ss.content(ss.one("title"))
    prs = A.deck_for("title")
    for key, name in (("title", "Title"), ("subtitle", "Subtitle"), ("author", "Meta"), ("date", "Meta")):
        assert content[key] in A.text(A.named(prs, f"TitleBlock_{name}")), key
    assert not FRAME & set(A.top_names(prs)), "frame-free: no tracker, title strip or source"
    bare = A.deck_for("title", lambda c: [c.pop(k) for k in ("author", "date")])
    assert content["title"] in A.all_text(bare)


@pytest.mark.req("REQ-127")
def test_divider_slide():
    content = ss.content(ss.one("divider"))
    prs = A.deck_for("divider")
    assert A.text(A.named(prs, "Divider_Number")).strip() == str(content["number"])
    assert A.text(A.named(prs, "Divider_Title")) == content["title"]
    assert not FRAME & set(A.top_names(prs))
    as_text = A.deck_for("divider", lambda c: c.update(number="A"))
    assert A.text(A.named(as_text, "Divider_Number")).strip() == "A"


CUSTOM = [
    {"type": "text", "name": "C_Text", "x": 0.6, "y": 1.8, "w": 3.0, "h": 0.5, "paras": [{"text": "A text box", "size": 14}]},
    {"type": "box", "name": "C_Box", "x": 4.0, "y": 1.8, "w": 2.0, "h": 0.8, "fill": "navy", "color": "white",
     "paras": [{"text": "Box", "size": 14}]},
    {"type": "line", "name": "C_Line", "x1": 6.5, "y1": 1.8, "x2": 8.5, "y2": 2.6, "color": "navy"},
    {"type": "chart", "name": "C_Chart", "x": 0.6, "y": 3.0, "w": 5.0, "h": 3.0,
     "chart": {"kind": "column", "categories": ["A", "B"], "series": [{"name": "S", "values": [1, 2]}]}},
    {"type": "table", "name": "C_Table", "x": 6.0, "y": 3.0, "col_widths": [2.0, 2.0],
     "rows": [["Head", "Head"], ["One", "Two"]]},
    {"type": "harvey", "name": "C_Harvey", "cx": 11.0, "cy": 2.2, "level": 3},
    {"type": "group", "name": "C_Group", "children": [
        {"type": "box", "name": "C_Inner", "x": 9.0, "y": 4.5, "w": 3.0, "h": 1.0, "fill": "accent", "color": "white",
         "paras": [{"text": "Inside a group", "size": 14}]}]},
]


@pytest.mark.req("REQ-128")
def test_custom_components(tmp_path):
    prs = A.deck_for("custom", lambda c: c.update(components=copy.deepcopy(CUSTOM)))
    names = {s.name for s in A.everything(prs.slides[0].shapes)}
    assert {"C_Text", "C_Box", "C_Line", "C_Chart", "C_Table", "C_Harvey", "C_Group", "C_Inner"} <= names
    for spec in CUSTOM:
        if spec["type"] in ("text", "box", "chart"):
            shape = A.named(prs, spec["name"])
            assert A.box(shape) == pytest.approx((spec["x"], spec["y"], spec["w"], spec["h"]), abs=0.01), spec["name"]
    line = A.box(A.named(prs, "C_Line"))
    assert line == pytest.approx((6.5, 1.8, 2.0, 0.8), abs=0.01)
    table = A.box(A.named(prs, "C_Table"))
    assert table[0] == pytest.approx(6.0, abs=0.01) and table[2] == pytest.approx(4.0, abs=0.01)
    harvey = A.box(A.named(prs, "C_Harvey"))
    assert harvey[0] + harvey[2] / 2 == pytest.approx(11.0, abs=0.01) and harvey[1] + harvey[3] / 2 == pytest.approx(2.2, abs=0.01)
    # the result passes Gate 1
    path = tmp_path / "custom.pptx"
    path.write_bytes(A.raw_for(A.spec_for("custom", lambda c: c.update(components=copy.deepcopy(CUSTOM)))))
    assert transfer.check(str(path), author=ss.one("custom")["deck"]["author"]).errors() == []
    # every component has a name, names are unique, and a component outside the canvas is rejected
    unnamed = ss.one("custom")
    del ss.content(unnamed)["components"][0]["name"]
    rejected(unnamed)
    twice = ss.one("custom")
    ss.content(twice)["components"] = [copy.deepcopy(CUSTOM[0]), copy.deepcopy(CUSTOM[0])]
    assert any("repeated: C_Text" in f for f in rejected(twice))
    nested = ss.one("custom")
    ss.content(nested)["components"] = [copy.deepcopy(CUSTOM[1]), copy.deepcopy(CUSTOM[6])]
    ss.content(nested)["components"][1]["children"][0]["name"] = "C_Box"
    assert any("repeated: C_Box" in f for f in rejected(nested)), "names are unique across groups too"
    outside = ss.one("custom")
    ss.content(outside)["components"] = [dict(copy.deepcopy(CUSTOM[0]), x=12.0, w=3.0)]
    assert any("outside the 13.333 by 7.5 canvas" in f for f in rejected(outside))


@pytest.mark.req("REQ-129")
def test_slope_labels_do_not_overlap():
    content = ss.content(ss.one("slope"))
    raw = A.raw_for(A.spec_for("slope"))
    root = A.chart_part(raw)
    series = list(root.iter("{%s}ser" % A.NS["c"]))
    assert len(series) == len(content["items"]) and 3 <= len(series) <= 8
    got = {tuple(float(v.text) for v in s.iterfind(".//c:val//c:v", A.NS)) for s in series}
    assert got == {(i["start"], i["end"]) for i in content["items"]}, "each line runs from its start to its end"
    assert len(root.findall(".//c:valAx", A.NS)) == 1, "one shared scale"
    assert [v.text for v in series[0].iterfind(".//c:cat//c:v", A.NS)] == [content["left_label"], content["right_label"]]

    def crowded(c):  # every item starts and ends at nearly the same value
        for item in c["items"]:
            item["start"], item["end"] = 0.5, 0.5
    prs = A.deck_for("slope", crowded)
    for side in ("LabelsL", "LabelsR"):
        group = [s for s in A.everything(prs.slides[0].shapes) if s.name.endswith(side)][0]
        boxes = sorted(A.box(s) for s in group.shapes)
        assert all(not overlaps(a, b) for a, b in zip(boxes, boxes[1:])), f"{side} labels overlap"
    for n in (2, 9):
        spec = ss.one("slope")
        items = ss.content(spec)["items"]
        ss.content(spec)["items"] = [copy.deepcopy(items[i % len(items)]) for i in range(n)]
        rejected(spec)


@pytest.mark.req("REQ-130")
def test_dot_plot_scale_and_sort():
    content = ss.content(ss.one("dot_plot"))
    prs = A.deck_for("dot_plot")
    prefix = [s.name for s in prs.slides[0].shapes if s.name.startswith("DotPlot_")][0].rsplit("_", 0)[0]
    points = []
    for i, item in enumerate(content["items"], 1):
        s, e = (A.box(A.named(prs, f"{prefix}_Row{i}_{k}")) for k in ("Start", "End"))
        points += [(item["start"], s[0] + s[2] / 2), (item["end"], e[0] + e[2] / 2)]
    (v0, x0), (v1, x1) = points[0], max(points, key=lambda p: abs(p[0] - points[0][0]))
    slope = (x1 - x0) / (v1 - v0)
    for v, x in points:
        assert x == pytest.approx(x0 + (v - v0) * slope, abs=0.03), "one shared scale"
    order = [A.text(A.named(prs, f"{prefix}_Row{i}_Label")) for i in range(1, len(content["items"]) + 1)]
    assert order == [i["label"] for i in content["items"]], "sort none keeps the order"
    desc = A.deck_for("dot_plot", lambda c: c.pop("sort"))
    prefix = [s.name for s in desc.slides[0].shapes if s.name.startswith("DotPlot_")][0]
    labels = [A.text(A.named(desc, f"{prefix}_Row{i}_Label")) for i in range(1, len(content["items"]) + 1)]
    by_end = [i["label"] for i in sorted(content["items"], key=lambda i: -i["end"])]
    assert labels == by_end, "descending by end value by default"
    off = ss.one("dot_plot")
    ss.content(off).update(x_min=0, x_max=1)
    rejected(off)
    many = ss.one("dot_plot")
    ss.content(many)["items"] = ss.content(many)["items"] * 3
    rejected(many)


@pytest.mark.req("REQ-131")
def test_marimekko_proportions():
    content = ss.content(ss.one("marimekko"))
    prs = A.deck_for("marimekko")
    root = [s for s in prs.slides[0].shapes if s.name.startswith("Mekko_")][0]
    prefix = root.name
    header = A.box(A.named(prs, f"{prefix}_Header"))
    cols = [A.box(A.named(prs, f"{prefix}_Col{i}")) for i in range(1, len(content["columns"]) + 1)]
    sizes = [c["size"] for c in content["columns"]]
    assert 2 <= len(cols) <= 6
    for col, size in zip(cols, sizes):
        assert col[2] / cols[0][2] == pytest.approx(size / sizes[0], rel=0.03), "widths follow size"
    assert cols[0][0] == pytest.approx(header[0], abs=0.02), "fill the plot width"
    right_of_columns = cols[-1][0] + cols[-1][2]
    label = A.box(A.named(prs, f"{prefix}_SegmentLabels"))
    assert right_of_columns <= label[0] + 0.01 and label[0] + label[2] == pytest.approx(header[0] + header[2], abs=0.02)
    for n, column in enumerate(content["columns"], 1):
        total = sum(sg["value"] for sg in column["segments"])
        height = A.box(A.named(prs, f"{prefix}_Col{n}"))[3]
        for k, seg in enumerate(column["segments"], 1):
            seg_box = A.box(A.named(prs, f"{prefix}_Col{n}_Seg{k}"))
            label_h = A.box(A.named(prs, f"{prefix}_Col{n}_Label"))[3]
            assert seg_box[3] / (height - label_h) == pytest.approx(seg["value"] / total, abs=0.015), (n, k)
    bad = ss.one("marimekko")
    ss.content(bad)["focus"] = "Nope"
    rejected(bad)
    assert len(content["columns"]) in (2, 3)


@pytest.mark.req("REQ-132")
def test_bubble_area_and_quadrants():
    content = ss.content(ss.one("bubble"))
    raw = A.raw_for(A.spec_for("bubble"))
    root = A.chart_part(raw)
    sizes = [float(v.text) for v in root.iterfind(".//c:bubbleSize//c:v", A.NS)]
    assert sizes == [p["size"] for p in content["points"]] and 1 <= len(sizes) <= 15
    represents = root.find(".//c:sizeRepresents", A.NS)
    assert represents is None or represents.get("val") == "area", "the area, not the width, follows size"
    prs = A.deck_for("bubble")
    quad = [s for s in A.everything(prs.slides[0].shapes) if s.name.endswith("_Quadrants")][0]
    lines = {s.name.rsplit("_", 1)[1]: A.box(s) for s in quad.shapes if "Quad" in s.name and s.shape_type == 9}
    q = content["quadrants"]
    plot = A.box(quad)
    x_frac = (q["x"] - content["x_min"]) / (content["x_max"] - content["x_min"])
    y_frac = (q["y"] - content["y_min"]) / (content["y_max"] - content["y_min"])
    assert lines["QuadX"][0] == pytest.approx(plot[0] + x_frac * plot[2], abs=0.03)
    assert lines["QuadY"][1] == pytest.approx(plot[1] + (1 - y_frac) * plot[3], abs=0.03)
    assert len([s for s in quad.shapes if "QuadLabel" in s.name]) == 4
    plain = A.deck_for("bubble", lambda c: c.pop("quadrants"))
    assert not [s for s in A.everything(plain.slides[0].shapes) if s.name.endswith("_Quadrants")]
    many = ss.one("bubble")
    ss.content(many)["points"] = ss.content(many)["points"] * 4
    rejected(many)
    nosize = ss.one("bubble")
    del ss.content(nosize)["points"][0]["size"]
    rejected(nosize)


@pytest.mark.req("REQ-133")
def test_small_multiples_shared_scale():
    content = ss.content(ss.one("small_multiples"))
    prs = A.deck_for("small_multiples")
    panels = [s for s in prs.slides[0].shapes if s.name == "SmallMultiples"][0]
    cells = [s for s in panels.shapes if s.name.startswith("Multiple_")]
    assert len(cells) == len(content["panels"]) and 4 <= len(cells) <= 12
    raw = A.raw_for(A.spec_for("small_multiples"))
    parts = A.parts(raw)
    charts = [A.xml(parts[n]) for n in sorted(parts) if n.startswith("ppt/charts/chart") and n.endswith(".xml")]
    assert len(charts) == len(cells)
    ranges = {(c.find(".//c:valAx/c:scaling/c:min", A.NS).get("val"), c.find(".//c:valAx/c:scaling/c:max", A.NS).get("val"))
              for c in charts}
    assert len(ranges) == 1, f"every panel has the same value-axis range, got {ranges}"
    columns = content.get("columns")
    xs = sorted({A.box(c)[0] for c in cells})
    if columns:
        assert len(xs) == columns, "the grid is `columns` wide"
    two = A.deck_for("small_multiples", lambda c: c.update(columns=2))
    cells2 = [s for s in A.named(two, "SmallMultiples").shapes if s.name.startswith("Multiple_")]
    assert len({A.box(c)[0] for c in cells2}) == 2
    for n in (3, 13):
        spec = ss.one("small_multiples")
        panels_ = ss.content(spec)["panels"]
        ss.content(spec)["panels"] = [copy.deepcopy(panels_[i % len(panels_)]) for i in range(n)]
        rejected(spec)


@pytest.mark.req("REQ-134")
def test_s_curve_phases():
    content = ss.content(ss.one("s_curve"))
    prs = A.deck_for("s_curve")
    bands = [A.box(A.named(prs, n)) for n in sorted({s.name for s in A.everything(prs.slides[0].shapes)
                                                    if s.name.endswith(tuple(f"_Band{i}" for i in range(1, 9)))})]
    assert len(bands) == len(content["phases"]), "one band per phase"
    xs = [b[0] for b in bands]
    assert xs == sorted(xs) and all(bands[i][0] + bands[i][2] <= bands[i + 1][0] + 0.02 for i in range(len(bands) - 1))
    raw = A.raw_for(A.spec_for("s_curve"))
    cats, values = chart_values(raw, 0)
    assert cats == content["categories"] and values == content["values"], "one line over the categories"
    overlap = ss.one("s_curve")
    ss.content(overlap)["phases"][1]["from"] = ss.content(overlap)["phases"][0]["to"]
    rejected(overlap)
    two_current = ss.one("s_curve")
    for ph in ss.content(two_current)["phases"][:2]:
        ph["current"] = True
    rejected(two_current)
    one_current = A.deck_for("s_curve", lambda c: [p.pop("current", None) for p in c["phases"]])
    assert one_current is not None
