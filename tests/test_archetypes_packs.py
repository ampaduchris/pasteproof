"""Each operations and advisory archetype's own rule (REQ-114 to REQ-125, section 12.2)."""
from __future__ import annotations

import copy

import pytest

import archetype_support as A
import schema_support as ss
from test_archetypes_core import AMBER, GREEN, NAVY, RED, cell_fills, rejected

ACCENT = "0B5BD3"


def luminance(hex6: str) -> float:
    r, g, b = (int(hex6[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def table(prs, name):
    return A.named(prs, name).table


def cell_text(prs, name, r, c):
    return table(prs, name).cell(r, c).text


def chart_values(raw: bytes, series: int):
    x = A.chart_part(raw)
    ser = list(x.iter("{%s}ser" % A.NS["c"]))[series]
    return ([v.text for v in ser.iterfind(".//c:cat//c:v", A.NS)],
            [float(v.text) for v in ser.iterfind(".//c:val//c:v", A.NS)])


@pytest.mark.req("REQ-114")
def test_value_bridge_end_value():
    content = ss.content(ss.one("value_bridge"))
    total = content["start"]["value"] + sum(lv["value"] for lv in content["levers"])
    assert "value" not in content["end"], "the example omits the end value"
    raw = A.raw_for(A.spec_for("value_bridge"))
    cats, bars = chart_values(raw, 1)
    assert cats[0] == content["start"]["label"] and cats[-1] == content["end"]["label"]
    assert cats[1:-1] == [lv["label"] for lv in content["levers"]]
    assert bars[0] == content["start"]["value"] and bars[-1] == pytest.approx(total), "end = start + levers"
    # given and equal: accepted. Given and different by more than the rounding: rejected.
    given = A.raw_for(A.spec_for("value_bridge", lambda c: c["end"].update(value=round(total, 1))))
    assert chart_values(given, 1)[1][-1] == pytest.approx(total)
    far = ss.one("value_bridge")
    ss.content(far)["end"]["value"] = total + 3
    assert any("differs from start plus levers" in f for f in rejected(far))


@pytest.mark.req("REQ-115")
def test_hundred_day_cells_match_phases():
    content = ss.content(ss.one("hundred_day_plan"))
    prs = A.deck_for("hundred_day_plan")
    t = table(prs, "HundredDayPlan")
    assert [c.text for c in t.rows[0].cells][1:] == ["Days 1–30", "Days 31–60", "Days 61–100"], "default phases"
    assert len(t.rows) == len(content["workstreams"]) + 1 and len(content["workstreams"]) <= 6
    for r, ws in enumerate(content["workstreams"], 1):
        assert len(ws["cells"]) == len(t.columns) - 1, "one cell per phase"
        assert t.cell(r, 0).text == ws["name"]
    four = A.deck_for("hundred_day_plan", lambda c: (c.update(phases=["A", "B", "C", "D"]),
                                                    [w["cells"].append(["x"]) for w in c["workstreams"]]))
    assert len(table(four, "HundredDayPlan").columns) == 5
    short = ss.one("hundred_day_plan")
    ss.content(short)["workstreams"][0]["cells"].pop()
    assert any("cells for" in f for f in rejected(short))
    over = ss.one("hundred_day_plan")
    ss.content(over)["workstreams"] = ss.content(over)["workstreams"] * 2
    rejected(over)


@pytest.mark.req("REQ-116")
def test_status_has_text_not_colour_alone():
    def edit(c):
        c["rows"] = c["rows"][:3]
        for row, (status, label) in zip(c["rows"], (("R", "Late"), ("A", "At risk"), ("G", "On track"))):
            row["status"], row["status_label"] = status, label
    prs = A.deck_for("tsa_map", edit)
    t = table(prs, "TSAMap")
    fills = cell_fills(t)
    status_col = len(t.columns) - 1
    assert [fills[r][status_col] for r in (1, 2, 3)] == [RED, AMBER, GREEN]
    assert [t.cell(r, status_col).text for r in (1, 2, 3)] == ["Late", "At risk", "On track"], "the label is text"
    assert len(ss.content(ss.one("tsa_map"))["rows"]) <= 8
    for edit_bad in (lambda c: c["rows"][0].update(status="X"), lambda c: c.update(rows=c["rows"] * 3)):
        spec = ss.one("tsa_map")
        edit_bad(ss.content(spec))
        rejected(spec)


@pytest.mark.req("REQ-117")
def test_pricing_ladder_highlight():
    content = ss.content(ss.one("pricing_ladder"))
    prs = A.deck_for("pricing_ladder", lambda c: c["tiers"][1].update(tag="Most chosen"))
    tiers = [A.named(prs, f"Tier_{t['name']}") for t in content["tiers"]]
    xs = [A.box(t)[0] for t in tiers]
    assert xs == sorted(xs), "left to right in the given order"
    accent_in = [ACCENT in A.run_colours(t) or any(fill_is(s, ACCENT) for s in A.everything(t.shapes)) for t in tiers]
    assert accent_in == [t.get("highlight", False) for t in content["tiers"]], "only the highlighted tier uses the accent"
    assert "Most chosen" in A.all_text(prs)
    plain = A.deck_for("pricing_ladder", lambda c: [t.pop("highlight", None) for t in c["tiers"]])
    assert not any(fill_is(s, ACCENT) for s in A.everything(plain.slides[0].shapes) if s.name.startswith("Tier_"))
    for n in (1, 6):
        spec = ss.one("pricing_ladder")
        tiers_ = ss.content(spec)["tiers"]
        ss.content(spec)["tiers"] = [copy.deepcopy(tiers_[i % len(tiers_)]) for i in range(n)]
        rejected(spec)


def fill_is(shape, colour: str) -> bool:
    return A.fill_of(shape) == colour if shape.shape_type == 1 else False


@pytest.mark.req("REQ-118")
def test_segmentation_heat():
    def edit(c):
        c["attributes"] = ["a1", "a2", "a3", "a4", "a5", "a6"]
        seg = c["segments"][0]
        seg["values"] = ["v"] * 6
        seg["heat"] = [1, 2, 3, 4, 5, None]
        seg["priority"] = "High"
        c["segments"] = [seg, dict(copy.deepcopy(seg), name="Second", priority="Low")]
    prs = A.deck_for("segmentation", edit)
    fills = cell_fills(table(prs, "Segmentation"))
    heat = [fills[1][c] for c in range(1, 7)]
    assert None not in heat[:5] and len(set(heat[:5])) == 5, "five steps, five shades"
    lums = [luminance(h) for h in heat[:5]]
    assert lums == sorted(lums, reverse=True), "a higher heat is darker"
    assert heat[5] is None, "null leaves the cell unshaded"
    last = len(fills[1]) - 1
    assert fills[1][last] and not fills[2][last], "a priority starting with H is highlighted, Low is not"
    content = ss.content(ss.one("segmentation"))
    over = ss.one("segmentation")
    ss.content(over)["segments"][0]["heat"][0] = 6
    rejected(over)
    assert len(content["segments"][0]["values"]) == len(content["attributes"])
    short = ss.one("segmentation")
    ss.content(short)["segments"][0]["values"].pop()
    rejected(short)


@pytest.mark.req("REQ-119")
def test_market_sizing_three_levels():
    content = ss.content(ss.one("market_sizing"))
    prs = A.deck_for("market_sizing")
    circles = [A.box(A.named(prs, f"MarketSizing_{n}")) for n in ("Tam", "Sam", "Som")]
    assert len(content["levels"]) == 3
    assert circles[0][2] > circles[1][2] > circles[2][2], "largest first, nested"
    for outer, inner in zip(circles, circles[1:]):
        assert outer[0] <= inner[0] and outer[1] <= inner[1]
        assert inner[0] + inner[2] <= outer[0] + outer[2] + 0.01 and inner[1] + inner[3] <= outer[1] + outer[3] + 0.01
    for level in content["levels"]:
        assert level["value"] in A.all_text(prs)
    for n in (2, 4):
        spec = ss.one("market_sizing")
        levels = ss.content(spec)["levels"]
        ss.content(spec)["levels"] = [copy.deepcopy(levels[i % 3]) for i in range(n)]
        rejected(spec)


@pytest.mark.req("REQ-120")
def test_benchmark_sort_and_highlight():
    items = ss.content(ss.one("benchmark"))["items"]
    order = {}
    for mode in (None, "desc", "asc", "none"):
        raw = A.raw_for(A.spec_for("benchmark", lambda c, m=mode: c.update(sort=m) if m else c.pop("sort", None)))
        cats, values = chart_values(raw, 0)
        orientation = A.chart_part(raw).find(".//c:catAx/c:scaling/c:orientation", A.NS).get("val")
        # a bar chart draws its first category at the bottom unless the axis is reversed: read top to bottom
        order[mode] = values if orientation == "maxMin" else values[::-1]
    reference = [i["value"] for i in items]
    assert order[None] == sorted(reference, reverse=True) == order["desc"], "descending by default"
    assert order["asc"] == sorted(reference)
    assert order["none"] == reference, "unsorted on request keeps the given order"
    assert len(items) <= 12
    bad = ss.one("benchmark")
    ss.content(bad)["highlight"] = "Nobody"
    assert any("highlight 'Nobody'" in f for f in rejected(bad))
    wide = ss.one("benchmark")
    ss.content(wide)["items"] = [dict(label=f"P{i}", value=i) for i in range(13)]
    rejected(wide)


@pytest.mark.req("REQ-121")
def test_heatmap_scale():
    content = ss.content(ss.one("maturity_heatmap"))

    def edit(c):
        c["dimensions"] = ["d1", "d2", "d3", "d4", "d5"]
        c["capabilities"] = [dict(name="Row", scores=[1, 2, 3, 4, 5])]
        c["show_numbers"] = True
    prs = A.deck_for("maturity_heatmap", edit)
    t = table(prs, "MaturityHeatmap")
    fills = cell_fills(t)[1]
    assert len(set(fills[1:6])) == 5 and None not in fills[1:6], "a five-step scale"
    lums = [luminance(f) for f in fills[1:6]]
    assert lums == sorted(lums, reverse=True)
    assert [t.cell(1, c).text for c in range(1, 6)] == ["1", "2", "3", "4", "5"], "show_numbers prints the number"
    hidden = A.deck_for("maturity_heatmap", lambda c: (edit(c), c.update(show_numbers=False)))
    assert [table(hidden, "MaturityHeatmap").cell(1, c).text for c in range(1, 6)] == [""] * 5
    assert len(content["capabilities"]) <= 8 and len(content["dimensions"]) <= 6
    for edit_bad in (lambda c: c["capabilities"][0]["scores"].__setitem__(0, 0),
                     lambda c: c["capabilities"][0]["scores"].__setitem__(0, 6)):
        spec = ss.one("maturity_heatmap")
        edit_bad(ss.content(spec))
        rejected(spec)


@pytest.mark.req("REQ-122")
def test_raci_one_accountable():
    content = ss.content(ss.one("raci"))
    prs = A.deck_for("raci")
    t = table(prs, "RACI")
    for r, act in enumerate(content["activities"], 1):
        letters = [t.cell(r, c).text for c in range(1, len(content["roles"]) + 1)]
        assert letters == act["assignments"]
        assert letters.count("A") == 1, "exactly one accountable"
    blank = A.deck_for("raci", lambda c: c["activities"][0]["assignments"].__setitem__(4, ""))
    assert table(blank, "RACI").cell(1, 5).text == "", "empty is allowed"
    for edit_bad in (lambda a: a["assignments"].__setitem__(1, "A"),
                     lambda a: a.update(assignments=["I"] * len(a["assignments"])),
                     lambda a: a["assignments"].__setitem__(0, "Z"),
                     lambda a: a["assignments"].pop()):
        spec = ss.one("raci")
        edit_bad(ss.content(spec)["activities"][0])
        rejected(spec)


@pytest.mark.req("REQ-123")
def test_risk_register_fields():
    content = ss.content(ss.one("risk_register"))
    prs = A.deck_for("risk_register")
    t = table(prs, "RiskRegister")
    assert [c.text for c in t.rows[0].cells] == ["Risk", "Impact", "Likelihood", "Mitigation", "Owner", "Status"]
    assert len(t.rows) == len(content["rows"]) + 1 and len(content["rows"]) <= 7
    fills = cell_fills(t)
    for r, row in enumerate(content["rows"], 1):
        assert [t.cell(r, c).text for c in range(5)] == [row["risk"], row["impact"], row["likelihood"],
                                                         row["mitigation"], row["owner"]]
        assert t.cell(r, 5).text == row["status_label"], "the status cell carries its label as text"
        assert fills[r][5] == {"R": RED, "A": AMBER, "G": GREEN}[row["status"]]
    short = A.deck_for("risk_register", lambda c: c["rows"][0].update(impact="H", likelihood="L"))
    assert table(short, "RiskRegister").cell(1, 1).text in ("H", "High")
    for edit_bad in (lambda c: c["rows"][0].update(impact="Severe"), lambda c: c.update(rows=c["rows"] * 3)):
        spec = ss.one("risk_register")
        edit_bad(ss.content(spec))
        rejected(spec)


@pytest.mark.req("REQ-124")
def test_share_bar_fraction():
    content = ss.content(ss.one("interview_synthesis"))
    prs = A.deck_for("interview_synthesis")
    assert 2 <= len(content["themes"]) <= 6
    for i, theme in enumerate(content["themes"], 1):
        assert 1 <= len(theme["quotes"]) <= 3 and theme["implication"] in A.text(A.named(prs, f"Theme_{i}_Implication"))
        track, bar = A.box(A.named(prs, f"Theme_{i}_ShareTrack")), A.box(A.named(prs, f"Theme_{i}_ShareBar"))
        n, m = [int(w) for w in theme["share"].split() if w.isdigit()][:2]
        assert bar[2] / track[2] == pytest.approx(n / m, abs=0.01), theme["share"]
    plain = A.deck_for("interview_synthesis", lambda c: c["themes"][0].update(share="most of them"))
    assert not [s for s in A.everything(plain.slides[0].shapes) if s.name == "Theme_1_ShareBar"], "no bar without n of m"
    for n in (1, 7):
        spec = ss.one("interview_synthesis")
        themes = ss.content(spec)["themes"]
        ss.content(spec)["themes"] = [copy.deepcopy(themes[i % len(themes)]) for i in range(n)]
        rejected(spec)


@pytest.mark.req("REQ-125")
def test_status_report_fields():
    content = ss.content(ss.one("status_report"))
    prs = A.deck_for("status_report")
    t = table(prs, "StatusReport")
    assert [c.text.split()[0] for c in t.rows[0].cells] == ["Workstream", "Status", "Progress", "Next", "Decisions"]
    assert len(t.rows) == len(content["rows"]) + 1 and len(content["rows"]) <= 6
    fills = cell_fills(t)
    for r, row in enumerate(content["rows"], 1):
        assert t.cell(r, 0).text == row["workstream"]
        assert t.cell(r, 1).text == row["status_label"], "the status cell carries its label as text"
        assert fills[r][1] == {"R": RED, "A": AMBER, "G": GREEN}[row["status"]]
        for c, key in ((2, "progress"), (3, "next_steps")):
            for line in ([row[key]] if isinstance(row[key], str) else row[key]):
                assert line in t.cell(r, c).text
    over = ss.one("status_report")
    ss.content(over)["rows"] = ss.content(over)["rows"] * 2
    rejected(over)
