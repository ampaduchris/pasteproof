"""Each core archetype's own rule (REQ-101 to REQ-113, section 12.2). The five common tests are in
test_archetypes_common.py and test_goldens.py. Every test reads the built slide back and compares it with the rule in
the spec, not with the code."""
from __future__ import annotations

import copy

import pytest

import archetype_support as A
import schema_support as ss
from pasteproof.validate import SpecError, validate_spec

NAVY, BLUE, RED, AMBER, GREEN = "0B1F3A", "5B7290", "C8373B", "F0A202", "17663F"


def rejected(spec) -> list[str]:
    with pytest.raises(SpecError) as e:
        validate_spec(copy.deepcopy(spec), base_dir=ss.EXAMPLES)
    return e.value.findings


def cell_fills(table) -> list[list[str | None]]:
    out = []
    for row in table._tbl.tr_lst:
        cells = []
        for tc in row.tc_lst:
            hit = tc.find(".//" + "{%s}tcPr/{%s}solidFill/{%s}srgbClr" % (A.NS["a"], A.NS["a"], A.NS["a"]))
            cells.append(hit.get("val") if hit is not None else None)
        out.append(cells)
    return out


@pytest.mark.req("REQ-101")
def test_exec_summary_forms():
    items = ss.content(ss.one("exec_summary"))["items"]
    prs = A.deck_for("exec_summary")
    rows = A.starting(prs, "ExecSummary_Row")
    rows = [r for r in rows if r.name.count("_") == 1]
    assert len(rows) == len(items) and 3 <= len(items) <= 5
    for i, item in enumerate(items, 1):
        assert item["headline"] in A.text(A.named(prs, f"ExecSummary_Text{i}"))
        assert ("text" in item) != ("points" in item), "each item has text or points, not both"
    # the situation, complication, resolution form
    scr = {"situation": "Margin fell.", "complication": "Discounts grew.", "resolution": "Add a deal desk."}

    def to_scr(c):
        del c["items"]
        c["scr"] = scr
    prs = A.deck_for("exec_summary", to_scr)
    labels = [A.text(s) for s in A.starting(prs, "ExecSummary_Label")]
    assert labels == ["Situation", "Complication", "Resolution"]
    # exactly one of the two forms
    both = ss.one("exec_summary")
    ss.content(both)["scr"] = scr
    assert any("items" in f and "scr" in f for f in rejected(both)), "both forms must be rejected"
    neither = ss.one("exec_summary")
    ss.content(neither).clear()
    rejected(neither)


@pytest.mark.req("REQ-102")
def test_chart_takeaway_widths():
    spec = ss.one("chart_takeaway")
    content = ss.content(spec)
    assert 2 <= len(content["takeaways"]) <= 4
    prs = A.deck_for("chart_takeaway")
    panel = A.named(prs, "Takeaways")
    chart_group = [s for s in prs.slides[0].shapes if s.name.startswith("Chart_")][0]
    assert A.box(panel)[2] == pytest.approx(3.9, abs=0.01), "default panel_width is 3.9"
    assert A.box(chart_group)[0] + A.box(chart_group)[2] < A.box(panel)[0], "the panel sits beside the chart"
    assert content["chart_title"] in A.text(A.starting(prs, "Chart_")[1]) and content["unit"] in A.text(A.starting(prs, "Chart_")[1])
    assert any(s.shape_type == 3 for s in A.everything(prs.slides[0].shapes)), "one native chart"
    wide = A.deck_for("chart_takeaway", lambda c: c.update(panel_width=3.0))
    assert A.box(A.named(wide, "Takeaways"))[2] == pytest.approx(3.0, abs=0.01)
    bare = A.deck_for("chart_takeaway", lambda c: c.pop("takeaways"))
    assert "Takeaways" not in A.top_names(bare)
    group = [s for s in bare.slides[0].shapes if s.name.startswith("Chart_")][0]
    assert A.box(group)[2] == pytest.approx(12.23, abs=0.02), "without takeaways the chart spans the content width"


def waterfall_series(raw: bytes):
    x = A.chart_part(raw)
    sers = list(x.iter("{%s}ser" % A.NS["c"]))
    base = [float(v.text) for v in sers[0].iterfind(".//c:val//c:v", A.NS)]
    value = [float(v.text) for v in sers[1].iterfind(".//c:val//c:v", A.NS)]
    colours = {int(d.find("c:idx", A.NS).get("val")): d.find(".//a:srgbClr", A.NS).get("val")
               for d in sers[1].iterfind("c:dPt", A.NS)}
    return base, value, colours


@pytest.mark.req("REQ-103")
def test_waterfall_running_total():
    steps = ss.content(ss.one("waterfall"))["steps"]
    base, value, colours = waterfall_series(A.raw_for(A.spec_for("waterfall")))
    running = None
    for i, step in enumerate(steps):
        if step.get("total"):
            assert base[i] == 0.0, "a total starts at the axis minimum (0 here)"
            assert value[i] == pytest.approx(step["value"])
            assert colours[i] == NAVY
            running = step["value"]
        else:
            end = running + step["value"]
            assert base[i] == pytest.approx(min(running, end)), "a step starts where the previous one ended"
            assert value[i] == pytest.approx(abs(step["value"]))
            assert colours[i] == (BLUE if step["value"] > 0 else RED)
            running = end
    # a total starts at the axis minimum when one is set: the bar's base is cut by the value axis
    raw = A.raw_for(A.spec_for("waterfall", lambda c: c.update(axis_min=30)))
    base2, value2, _ = waterfall_series(raw)
    axis = A.chart_part(raw).find(".//c:valAx/c:scaling/c:min", A.NS)
    assert float(axis.get("val")) == 30.0
    assert base2[0] <= 30.0 and base2[-1] <= 30.0 and base2[0] + value2[0] == pytest.approx(38.4)
    # a running total below the axis minimum is rejected
    low = ss.one("waterfall")
    ss.content(low)["axis_min"] = 36
    assert any("below the axis minimum" in f for f in rejected(low))


@pytest.mark.req("REQ-104")
def test_two_by_two_positions():
    content = ss.content(ss.one("two_by_two"))
    prs = A.deck_for("two_by_two")
    quads = [A.named(prs, f"Matrix_Q{i}") for i in range(1, 5)]
    assert [A.text(q).splitlines()[0] for q in quads] == [q["title"] for q in content["quadrants"]]
    (x1, y1, *_), (x2, y2, *_), (x3, y3, *_), (x4, y4, *_) = [A.box(q) for q in quads]
    assert x1 == x3 and x2 == x4 and y1 == y2 and y3 == y4 and x1 < x2 and y1 < y3, "TL, TR, BL, BR"
    area = A.box(A.named(prs, "Matrix_Quadrants"))
    assert len(content["items"]) <= 10
    for i, item in enumerate(content["items"], 1):
        dot = A.box(A.named(prs, f"Matrix_Dot{i}"))
        cx, cy = dot[0] + dot[2] / 2, dot[1] + dot[3] / 2
        assert cx == pytest.approx(area[0] + item["x"] * area[2], abs=0.03), item["label"]
        assert cy == pytest.approx(area[1] + area[3] - item["y"] * area[3], abs=0.03), "0, 0 is bottom left"
    for bad in (-0.1, 1.1):
        spec = ss.one("two_by_two")
        ss.content(spec)["items"][0]["x"] = bad
        rejected(spec)


@pytest.mark.req("REQ-105")
def test_issue_tree_connectors():
    content = ss.content(ss.one("issue_tree"))
    prs = A.deck_for("issue_tree")
    group = [s for s in prs.slides[0].shapes if s.name == "IssueTree"]
    assert len(group) == 1, "root, branches and leaves are one group"
    inside = {s.name for s in A.everything(group[0].shapes)}
    branches = content["children"]
    leaves = sum(len(b["children"]) for b in branches)
    assert "IssueTree_Root" in inside and 2 <= len(branches) <= 4 and leaves <= 9
    links = [s for s in A.everything(group[0].shapes) if s.name.startswith("IssueTree_Link")]
    assert len(links) == len(branches) + leaves, "one connector per parent-child pair"
    boxes = {s.name: A.box(s) for s in A.everything(group[0].shapes) if "_Link" not in s.name and s.shape_type != 6}
    for link in links:
        lx, ly, lw, lh = A.box(link)
        right_edges = [b[0] + b[2] for b in boxes.values()]
        left_edges = [b[0] for b in boxes.values()]
        assert any(abs(lx - r) < 0.03 for r in right_edges), f"{link.name} starts at a parent's right edge"
        assert any(abs(lx + lw - l) < 0.03 for l in left_edges), f"{link.name} ends at a child's left edge"


@pytest.mark.req("REQ-106")
def test_roadmap_scale():
    content = ss.content(ss.one("roadmap"))
    prs = A.deck_for("roadmap")
    periods = [A.box(A.named(prs, f"Roadmap_Period{i}")) for i in range(1, len(content["periods"]) + 1)]
    x0, pw = periods[0][0], periods[0][2] + (periods[1][0] - periods[0][0] - periods[0][2])
    assert len(content["rows"]) <= 7
    bars = [(r, b, n) for r, row in enumerate(content["rows"], 1) for n, b in enumerate(row["bars"], 1)]
    ref = None
    for r, bar, n in bars:
        left, _, width, _ = A.box(A.named(prs, f"Roadmap_Row{r}_Bar{n}"))
        if ref is None:
            ref = (left, bar["start"])
        # linear placement: the offset between two bars follows the offset between their starts
        assert left - ref[0] == pytest.approx((bar["start"] - ref[1]) * pw, abs=0.06), (r, n)
        assert width == pytest.approx((bar["end"] - bar["start"]) * pw, abs=0.12), (r, n)
    for r, row in enumerate(content["rows"], 1):
        for n, m in enumerate(row.get("milestones", []), 1):
            mx, _, mw, _ = A.box(A.named(prs, f"Roadmap_Row{r}_Milestone{n}"))
            assert mx + mw / 2 == pytest.approx(x0 + m["at"] * pw, abs=0.06), "milestones use the same scale"
    today = A.box(A.named(prs, "Roadmap_TodayLine"))
    assert today[0] == pytest.approx(x0 + content["today"] * pw, abs=0.06)
    for edit in (lambda b: b.update(start=b["end"]), lambda b: b.update(end=len(content["periods"]) + 1),
                 lambda b: b.update(start=-0.5)):
        spec = ss.one("roadmap")
        edit(ss.content(spec)["rows"][0]["bars"][0])
        rejected(spec)


@pytest.mark.req("REQ-107")
def test_tracker_harvey_levels():
    content = ss.content(ss.one("tracker"))
    prs = A.deck_for("tracker")
    table = A.named(prs, "HarveyTracker")
    assert len(table.table.rows) == len(content["rows"]) + 1 and len(content["rows"]) <= 8 and len(content["columns"]) <= 7
    group = A.named(prs, "HarveyTracker_HarveyBalls")
    balls = {s.name.rsplit("_", 1)[1]: s for s in group.shapes}
    assert len(balls) == sum(len(r["scores"]) for r in content["rows"])
    sig = {}
    for r, row in enumerate(content["rows"], 1):
        for c, level in enumerate(row["scores"], 2):
            ball = balls[f"R{r}C{c}"]
            fill = [s for s in ball.shapes if s.name.endswith("_Fill")]
            sig.setdefault(level, set()).add("".join(A.xml_text(f._element) for f in fill))
    assert all(len(v) == 1 for v in sig.values()), "equal levels draw equal balls"
    assert len({next(iter(v)) for v in sig.values()}) == len(sig), "different levels draw different balls"
    # overlay centred on the cells: the ball is centred in its column
    cols = table.table.columns
    left = A.box(table)[0]
    first = A.box(balls["R1C2"])
    col_left = left + sum(cols[i].width for i in range(1)) / 914400
    assert first[0] + first[2] / 2 == pytest.approx(
        left + sum(cols[i].width for i in range(1)) / 914400 + cols[1].width / 914400 / 2, abs=0.03)
    legend = [s for s in A.everything(prs.slides[0].shapes) if "Legend" in s.name and "Swatch" not in s.name and s.shape_type != 6]
    assert A.starting(prs, "HarveyTracker_Legend") or legend, "a legend is drawn"
    bad = ss.one("tracker")
    ss.content(bad)["rows"][0]["scores"][0] = 5
    rejected(bad)


@pytest.mark.req("REQ-108")
def test_process_order():
    content = ss.content(ss.one("process"))
    prs = A.deck_for("process")
    steps = [A.named(prs, f"Process_Step{i}") for i in range(1, len(content["steps"]) + 1)]
    assert 3 <= len(steps) <= 6
    xs = [A.box(s)[0] for s in steps]
    assert xs == sorted(xs) and len(set(xs)) == len(xs), "left to right, in the given order"
    for i, step in enumerate(content["steps"], 1):
        head = A.text(A.named(prs, f"Process_Step{i}_Head"))
        assert step["title"] in head
        # DEV-014: the spec says "numbered when `numbered` is set"; the code numbers unless `numbered` is false.
        assert head.strip().startswith(str(i)) == content.get("numbered", True)
    plain = A.deck_for("process", lambda c: c.update(numbered=False))
    assert not A.text(A.named(plain, "Process_Step1_Head")).strip()[0].isdigit()
    reversed_ = A.deck_for("process", lambda c: c["steps"].reverse())
    assert content["steps"][-1]["title"] in A.text(A.named(reversed_, "Process_Step1_Head"))


@pytest.mark.req("REQ-109")
def test_options_score_kinds():
    content = ss.content(ss.one("options"))
    n_opt, n_crit = len(content["options"]), len(content["criteria"])
    prs = A.deck_for("options")
    balls = [s for s in A.named(prs, "Options_HarveyBalls").shapes]
    assert len(balls) == n_opt * n_crit, "numbers 0 to 4 are drawn as Harvey balls in one overlay group"
    assert len(A.named(prs, "Options").table.rows) >= n_crit + 1 and 2 <= n_opt <= 5

    def to_text(c):
        for o in c["options"]:
            o["scores"] = [f"S{i}" for i in range(len(o["scores"]))]
    text_deck = A.deck_for("options", to_text)
    assert "Options_HarveyBalls" not in {s.name for s in A.everything(text_deck.slides[0].shapes)}
    assert "S0" in A.all_text(text_deck), "text scores are printed"
    mixed = ss.one("options")
    ss.content(mixed)["options"][0]["scores"][0] = "text"
    assert any("mix of numbers and text" in f for f in rejected(mixed))
    high = ss.one("options")
    ss.content(high)["options"][0]["scores"][0] = 5
    rejected(high)
    # the recommended option is highlighted: its header cell is filled differently from every other option's
    recommended = [i for i, o in enumerate(content["options"]) if o.get("recommended")]
    assert len(recommended) == 1
    fills = cell_fills(A.named(prs, "Options").table)
    column = recommended[0] + 1
    others = {fills[r][c] for r in range(len(fills)) for c in range(1, n_opt + 1) if c != column}
    assert any(fills[r][column] not in others for r in range(len(fills))), "the recommended column is tinted"


@pytest.mark.req("REQ-110")
def test_before_after_sides():
    content = ss.content(ss.one("before_after"))
    prs = A.deck_for("before_after")
    before, after = A.named(prs, "BeforeAfter_Before"), A.named(prs, "BeforeAfter_After")
    assert A.box(before)[0] + A.box(before)[2] <= A.box(after)[0], "before on the left, after on the right"
    for shape, side in ((before, content["before"]), (after, content["after"])):
        assert A.text(shape).splitlines()[0] == side["title"]
        for point in side["points"]:
            assert point in A.text(shape)
        assert len(side["points"]) <= 6
    over = ss.one("before_after")
    ss.content(over)["after"]["points"] = ["x"] * 7
    rejected(over)


def delta_colour(good, direction):
    def edit(c):
        c["tiles"] = c["tiles"][:2]
        for t in c["tiles"]:
            t["delta_dir"] = direction
            if good is None:
                t.pop("good", None)
            else:
                t["good"] = good
    prs = A.deck_for("kpi_tiles", edit)
    return A.run_colours(A.named(prs, "KPI_1_Delta"))


@pytest.mark.req("REQ-111")
def test_kpi_good_overrides_direction():
    for direction in ("up", "down"):
        assert delta_colour(True, direction) == {GREEN}, direction
        assert delta_colour(False, direction) == {RED}, direction
    neutral = {d: delta_colour(None, d) for d in ("up", "down")}
    assert neutral["up"] == neutral["down"] and not (neutral["up"] & {GREEN, RED}), "null is neutral either way"
    assert len(ss.content(ss.one("kpi_tiles"))["tiles"]) in (2, 3)
    for n in (1, 4):
        spec = ss.one("kpi_tiles")
        tiles = ss.content(spec)["tiles"]
        ss.content(spec)["tiles"] = [tiles[i % len(tiles)] for i in range(n)]
        rejected(spec)


@pytest.mark.req("REQ-112")
def test_org_chart_lines():
    content = ss.content(ss.one("org_chart"))
    prs = A.deck_for("org_chart")
    units = content["root"]["children"]
    assert len(units) <= 5 and all(len(u.get("children", [])) <= 4 for u in units)
    root = A.box(A.named(prs, "OrgChart_Root"))
    drop = A.box(A.named(prs, "OrgChart_RootDrop"))
    assert drop[0] == pytest.approx(root[0] + root[2] / 2, abs=0.02) and drop[1] == pytest.approx(root[1] + root[3], abs=0.02)
    bus = A.box(A.named(prs, "OrgChart_Bus"))
    for i, unit in enumerate(units, 1):
        head = A.box(A.named(prs, f"OrgChart_Unit{i}_Head"))
        stem = A.box(A.named(prs, f"OrgChart_Drop{i}"))
        assert stem[0] == pytest.approx(head[0] + head[2] / 2, abs=0.02), "a line from the bus to each unit head"
        assert bus[0] - 0.02 <= stem[0] <= bus[0] + bus[2] + 0.02
        spine = A.box(A.named(prs, f"OrgChart_Unit{i}_Spine"))
        for j, sub in enumerate(unit.get("children", []), 1):
            tick = A.box(A.named(prs, f"OrgChart_Unit{i}_Tick{j}"))
            node = A.box(A.named(prs, f"OrgChart_Unit{i}_Sub{j}"))
            assert tick[0] == pytest.approx(spine[0], abs=0.02) and tick[0] + tick[2] == pytest.approx(node[0], abs=0.02)
            assert tick[1] == pytest.approx(node[1] + node[3] / 2, abs=0.02), "a line along every reporting line"
            assert A.text(A.named(prs, f"OrgChart_Unit{i}_Sub{j}")).startswith(sub["name"])
    for edit in (lambda c: c["root"]["children"].extend(c["root"]["children"][:2]),
                 lambda c: c["root"]["children"][0]["children"].extend(c["root"]["children"][0]["children"][:2])):
        spec = ss.one("org_chart")
        edit(ss.content(spec))
        rejected(spec)


@pytest.mark.req("REQ-113")
def test_columns_equal_width():
    content = ss.content(ss.one("columns"))
    for n in (2, 3, 4):
        def resize(c, n=n):
            c["columns"] = [copy.deepcopy(c["columns"][i % len(c["columns"])]) for i in range(n)]
            for col in c["columns"]:
                col["points"] = col["points"][:2]
        prs = A.deck_for("columns", resize)
        boxes = [A.box(A.named(prs, f"Columns_{i}")) for i in range(1, n + 1)]
        widths = [b[2] for b in boxes]
        assert max(widths) - min(widths) <= 0.02, (n, widths)
        gaps = [boxes[i + 1][0] - boxes[i][0] - boxes[i][2] for i in range(n - 1)]
        assert max(gaps) - min(gaps) <= 0.02
        assert boxes[0][0] + sum(widths) + sum(gaps) == pytest.approx(boxes[0][0] + 12.23, abs=0.05), "fills the width"
    prs = A.deck_for("columns")
    for i, col in enumerate(content["columns"], 1):
        assert col["header"] in A.all_text(prs)
    for n in (1, 5):
        spec = ss.one("columns")
        cols = ss.content(spec)["columns"]
        ss.content(spec)["columns"] = [cols[i % len(cols)] for i in range(n)]
        rejected(spec)
