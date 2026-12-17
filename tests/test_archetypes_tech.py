"""Each technology-diagram and hero archetype's own rule (REQ-135 to REQ-144, section 12.2)."""
from __future__ import annotations

import copy
import math
from pathlib import Path

import pytest
from PIL import Image

import archetype_support as A
import schema_support as ss
from test_archetypes_core import cell_fills, rejected
from test_archetypes_packs import table

FRAME = {"Tracker", "Title", "Source", "Sticker"}


def resized(content_list, n):
    return [copy.deepcopy(content_list[i % len(content_list)]) for i in range(n)]


def angle_from(centre, shape) -> tuple[float, float]:
    b = A.box(shape)
    x, y = b[0] + b[2] / 2 - centre[0], b[1] + b[3] / 2 - centre[1]
    return math.degrees(math.atan2(x, -y)) % 360, math.hypot(x, y)  # clockwise from twelve o'clock


@pytest.mark.req("REQ-135")
def test_flywheel_geometry():
    for n in (3, 4, 6):
        prs = A.deck_for("flywheel", lambda c, n=n: c.update(nodes=resized(c["nodes"], n)))
        hub = A.box(A.named(prs, "Flywheel_Hub"))
        centre = (hub[0] + hub[2] / 2, hub[1] + hub[3] / 2)
        nodes = [angle_from(centre, A.named(prs, f"Flywheel_Node{i}")) for i in range(1, n + 1)]
        radii = [r for _, r in nodes]
        assert max(radii) - min(radii) < 0.02, "nodes lie on one circle around the centre label"
        step = 360 / n
        for i, (a, _) in enumerate(nodes):
            assert (a - nodes[0][0] - i * step + 180) % 360 - 180 == pytest.approx(0, abs=1.0), f"evenly spaced, n={n}"
        for i in range(1, n + 1):
            arrow = A.named(prs, f"Flywheel_Arrow{i}")
            a, r = angle_from(centre, arrow)
            expected = (nodes[i - 1][0] + step / 2) % 360
            assert (a - expected + 180) % 360 - 180 == pytest.approx(0, abs=1.0), "an arrow between each node and the next"
            # the triangle points up at rotation 0; pointing clockwise along the circle at angle a needs a + 90
            assert (arrow.rotation - (expected + 90) + 180) % 360 - 180 == pytest.approx(0, abs=1.0), "clockwise"
    assert "Usage-data flywheel" in A.text(A.named(A.deck_for("flywheel"), "Flywheel_Hub"))
    for n in (2, 7):
        spec = ss.one("flywheel")
        ss.content(spec)["nodes"] = resized(ss.content(spec)["nodes"], n)
        rejected(spec)


@pytest.mark.req("REQ-136")
def test_stack_order():
    content = ss.content(ss.one("stack"))
    prs = A.deck_for("stack")
    layers = [s for s in A.starting(prs, "Stack_") if s.shape_type == 6 and s.name.count("_") == 1]
    ys = [A.box(s)[1] for s in layers]
    assert len(layers) == len(content["layers"]) and ys == sorted(ys) and len(set(ys)) == len(ys), "top to bottom"
    for layer, shape in zip(content["layers"], layers):
        label = [s for s in shape.shapes if s.name.endswith("_Label")][0]
        assert layer["name"] in A.text(label)
        items = [s for s in shape.shapes if "_Item" in s.name]
        assert len(items) == len(layer["items"]) and len(items) <= 6
        for item, spec_item in zip(items, layer["items"]):
            assert (spec_item if isinstance(spec_item, str) else spec_item["name"]) in A.text(item)
    reversed_ = A.deck_for("stack", lambda c: c["layers"].reverse())
    first = [s for s in A.starting(reversed_, "Stack_") if s.shape_type == 6 and s.name.count("_") == 1][0]
    assert content["layers"][-1]["name"] in A.text([s for s in first.shapes if s.name.endswith("_Label")][0])
    for n in (1, 6):
        spec = ss.one("stack")
        ss.content(spec)["layers"] = resized(ss.content(spec)["layers"], n)
        rejected(spec)
    items = ss.one("stack")
    ss.content(items)["layers"][0]["items"] = ["x"] * 7
    rejected(items)


@pytest.mark.req("REQ-137")
def test_market_map_text_only():
    content = ss.content(ss.one("market_map"))
    prs = A.deck_for("market_map")
    assert not [s for s in A.everything(prs.slides[0].shapes) if s.shape_type == 13], "no picture"
    tiles = [s for s in A.starting(prs, "MarketMap_") if s.shape_type == 6 and s.name.count("_") == 1]
    assert len(tiles) == len(content["categories"]) and len(tiles) <= 12
    for tile, cat in zip(tiles, content["categories"]):
        pills = [s for s in tile.shapes if "_Player" in s.name]
        assert [A.text(p) for p in pills] == cat["players"], "players as text pills"
        frame = A.box([s for s in tile.shapes if s.name.endswith("_Tile")][0])
        for pill in pills:
            x, y, w, h = A.box(pill)
            assert frame[0] - 0.01 <= x and x + w <= frame[0] + frame[2] + 0.01, f"{A.text(pill)} inside its tile"
            assert frame[1] - 0.01 <= y and y + h <= frame[1] + frame[3] + 0.01
        boxes = [A.box(p) for p in pills]
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                assert not (a[0] < b[0] + b[2] - 0.01 and b[0] < a[0] + a[2] - 0.01 and
                            a[1] < b[1] + b[3] - 0.01 and b[1] < a[1] + a[3] - 0.01), "pills do not overlap"
    boxes = [A.box(t) for t in tiles]
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            assert not (a[0] < b[0] + b[2] - 0.01 and b[0] < a[0] + a[2] - 0.01 and
                        a[1] < b[1] + b[3] - 0.01 and b[1] < a[1] + a[3] - 0.01), "tiles do not overlap"
    for n in (13,):
        spec = ss.one("market_map")
        ss.content(spec)["categories"] = resized(ss.content(spec)["categories"], n)
        rejected(spec)


def _funnel_tops(prs, n):
    tops = []
    for i in range(1, n + 1):
        geom = A.named(prs, f"Funnel_Stage{i}_Shape")._element.find(".//{%s}custGeom" % A.NS["a"])
        points = [(int(p.get("x")), int(p.get("y"))) for p in geom.iter("{%s}pt" % A.NS["a"])]
        top = [p for p in points if p[1] == 0]
        tops.append(abs(top[1][0] - top[0][0]))
    return tops


@pytest.mark.req("REQ-138")
def test_funnel_square_root_widths():
    stages = ss.content(ss.one("funnel"))["stages"]
    prs = A.deck_for("funnel")
    tops = _funnel_tops(prs, len(stages))
    for i, stage in enumerate(stages):
        assert tops[i] / tops[0] == pytest.approx(math.sqrt(stage["value"] / stages[0]["value"]), abs=0.01), stage["label"]
    # a stage far below the old 8% width floor (0.64% of the top stage in value) follows the same rule
    def low(c):
        c["stages"][-1]["value"] = c["stages"][0]["value"] * 0.004
    prs_low = A.deck_for("funnel", low)
    stages_low = ss.content(A.spec_for("funnel", low))["stages"]
    tops_low = _funnel_tops(prs_low, len(stages_low))
    share = tops_low[-1] / tops_low[0]
    assert share == pytest.approx(math.sqrt(0.004), abs=0.002)
    assert share < 0.08, "drawn below the old floor"
    ys = [A.box(A.named(prs, f"Funnel_Stage{i}"))[1] for i in range(1, len(stages) + 1)]
    assert ys == sorted(ys), "top to bottom"
    for n in (2, 8):
        spec = ss.one("funnel")
        ss.content(spec)["stages"] = resized(ss.content(spec)["stages"], n)
        rejected(spec)


@pytest.mark.req("REQ-139")
def test_eras_axis():
    content = ss.content(ss.one("eras"))
    prs = A.deck_for("eras")
    axis = A.box(A.named(prs, "Eras_Axis"))
    span = content["end"] - content["start"]
    for era in content["eras"]:
        name = "Eras_" + "".join(w for w in era["label"].title().split() if w.isalnum())
        left, _, width, _ = A.box(A.named(prs, name))
        assert left == pytest.approx(axis[0] + (era["start"] - content["start"]) / span * axis[2], abs=0.08), era["label"]
        assert width == pytest.approx((era["end"] - era["start"]) / span * axis[2], abs=0.1), era["label"]
    for i, tick in enumerate(content["ticks"], 1):
        x = A.box(A.named(prs, f"Eras_Tick{i}"))[0]
        assert x == pytest.approx(axis[0] + (tick - content["start"]) / span * axis[2], abs=0.03)
    assert len(content["eras"]) <= 6 and len(content["milestones"]) <= 6
    for edit in (lambda c: c["eras"][0].update(end=c["end"] + 1), lambda c: c["eras"][0].update(start=c["start"] - 1),
                 lambda c: c["milestones"][0].update(at=c["end"] + 5)):
        spec = ss.one("eras")
        edit(ss.content(spec))
        rejected(spec)


@pytest.mark.req("REQ-140")
def test_comparison_marks():
    content = ss.content(ss.one("comparison"))
    prs = A.deck_for("comparison")
    t = table(prs, "Comparison")
    group = A.named(prs, "Comparison_Marks")
    marks = {s.name.rsplit("_", 1)[1]: s for s in group.shapes}
    kinds: dict[str, set[str]] = {}
    for r, feature in enumerate(content["features"], 1):
        for c, value in enumerate(feature["values"], 1):
            if value in ("yes", "no", "partial"):
                kinds.setdefault(value, set()).add(A.xml_text(marks[f"R{r}C{c}"]._element))
                assert t.cell(r, c).text == "" or t.cell(r, c).text.strip() == "", "a mark, not text"
            else:
                assert f"R{r}C{c}" not in marks and t.cell(r, c).text == value, "other values print as text"
    assert set(kinds) == {"yes", "no", "partial"}
    assert all(len(v) == 1 for v in kinds.values()), "the same mark each time"
    assert len({next(iter(v)) for v in kinds.values()}) == 3, "three different marks"

    def with_text(c):
        c["features"][0]["values"][0] = "EUR 4"
    texts = A.deck_for("comparison", with_text)
    assert table(texts, "Comparison").cell(1, 1).text == "EUR 4"
    # the highlight option's column is tinted
    fills = cell_fills(t)
    column = content["options"].index(content["highlight"]) + 1
    others = {fills[r][c] for r in range(len(fills)) for c in range(1, len(content["options"]) + 1) if c != column}
    assert any(fills[r][column] not in others for r in range(len(fills)))
    for edit in (lambda c: c.update(highlight="Nobody"), lambda c: c.update(options=c["options"] * 2),
                 lambda c: c.update(features=c["features"] * 4)):
        spec = ss.one("comparison")
        edit(ss.content(spec))
        rejected(spec)


@pytest.mark.req("REQ-141")
def test_product_frame_image(tmp_path):
    content = ss.content(ss.one("product_frame"))
    prs = A.deck_for("product_frame")
    pic = A.named(prs, "Image_Screenshot")
    assert pic.shape_type == 13
    with Image.open(Path(ss.EXAMPLES) / content["image"]) as im:
        iw, ih = im.size
    shown_w = iw * (1 - pic.crop_left - pic.crop_right)
    shown_h = ih * (1 - pic.crop_top - pic.crop_bottom)
    frame = A.box(pic)
    assert shown_w / shown_h == pytest.approx(frame[2] / frame[3], rel=0.01), "cropped, not stretched"
    for side in (pic.crop_left, pic.crop_right, pic.crop_top, pic.crop_bottom):
        assert side >= 0
    phone = A.deck_for("product_frame", lambda c: c.update(frame="phone"))
    ppic = A.named(phone, "Image_Screenshot")
    assert A.box(ppic)[2] / A.box(ppic)[3] < frame[2] / frame[3], "a phone frame is taller than wide"
    assert A.box(ppic) != frame
    # a path relative to the spec file; a missing image is rejected
    gone = ss.one("product_frame")
    ss.content(gone)["image"] = "assets/missing.png"
    assert any("missing.png" in f for f in rejected(gone))
    assert len(content["callouts"]) <= 6


@pytest.mark.req("REQ-142")
def test_big_number_type():
    content = ss.content(ss.one("big_number"))
    for density, size in (("pre-read", 96), ("live", 120)):
        prs = A.deck_for("big_number", density=density)
        value = A.named(prs, "BigNumber_Value")
        run = value.text_frame.paragraphs[0].runs[0]
        assert value.text_frame.text == content["value"]
        assert run.font.name == "Arial" and run.font.bold is True and run.font.size.pt == size, density
        for key, name in (("kicker", "Kicker"), ("label", "Label"), ("context", "Context")):
            assert content[key] in A.text(A.named(prs, f"BigNumber_{name}"))
    assert not FRAME & set(A.top_names(A.deck_for("big_number"))) - {"Source"}


@pytest.mark.req("REQ-143")
def test_quote_slide():
    content = ss.content(ss.one("quote"))
    prs = A.deck_for("quote")
    text = A.named(prs, "Quote_Text")
    assert content["text"] in text.text_frame.text
    assert {r.font.name for p in text.text_frame.paragraphs for r in p.runs} == {"Georgia"}
    who = A.text(A.named(prs, "Quote_Attribution"))
    assert content["who"] in who and content["role"] in who
    assert not FRAME & set(A.top_names(prs))


@pytest.mark.req("REQ-144")
def test_opener_slide():
    content = ss.content(ss.one("opener"))
    prs = A.deck_for("opener")
    assert A.text(A.named(prs, "Opener_Number")).lstrip("0") == str(content["number"])
    assert A.text(A.named(prs, "Opener_Title")) == content["title"]
    assert A.text(A.named(prs, "Opener_Subtitle")) == content["subtitle"]
    assert not FRAME & set(A.top_names(prs))
