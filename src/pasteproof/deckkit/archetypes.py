"""Slide archetypes. Each builder draws the content area of one slide from a
'content' dict. The slide frame (tracker, title, sticker, source, page number)
is drawn by Deck.new_slide before the builder runs.

Packaging rule: every logical component is one named group (or one shape),
so a single click copies it. Native tables cannot be grouped in PowerPoint;
their overlays (Harvey balls) are a separate named group aligned to the table.
"""
from __future__ import annotations

import math
import re

from . import charts, fit, prims, tables
from .style import HEAT, HEAT_TEXT, SLIDE_W

UP, DOWN = "▲", "▼"


def _slug(s, n=22):
    s = re.sub(r"[^A-Za-z0-9]+", " ", str(s)).title().replace(" ", "")
    return s[:n] or "Item"


def _area(S):
    G = S.grid
    return G.ml, G.content_y, G.content_w, G.content_h


def _chart_header(container, S, name, x, y, w, title, unit=None):
    text = f"**{title}**" + (f", {unit}" if unit else "")
    return prims.textbox(container, S, name, x, y, w, 0.3, text, size=S.size["body"], color="ink")


def _panel(container, S, name, x, y, w, h, title, points, *, fill="grey_bg", head_color="navy", bullets=True):
    paras = []
    if title:
        paras.append(dict(text=title, bold=True, color=head_color, size=S.size["header"],
                          space_after=round(S.size["body"] * 0.7)))
    for p in points or []:
        d = p if isinstance(p, dict) else {"text": p}
        paras.append(dict(dict(bullet=bullets), **d))
    if fill is None:
        # editorial style (MBB/FT): no box, a hairline rule on top
        g = prims.group(container, name)
        prims.line(g.shapes, S, f"{name}_Rule", x, y, x + w, y, color="grey_900", width=0.75)
        prims.textbox(g.shapes, S, f"{name}_Text", x, y + 0.14, w, h - 0.14, paras, size=S.size["body"], color="ink")
        return g
    return prims.box(container, S, name, x, y, w, h, fill=fill, line=None, paras=paras, anchor="t", align="l",
                     inset=(0.18, 0.16, 0.18, 0.12), size=S.size["body"], color="ink", card=True)


def _panel_need(S, w, title, points, bullets=True):
    paras = []
    if title:
        paras.append(dict(text=title, bold=True, size=S.size["header"], space_after=round(S.size["body"] * 0.7)))
    for p in points or []:
        d = p if isinstance(p, dict) else {"text": p}
        paras.append(dict(dict(bullet=bullets), **d))
    return prims.measure_paras(S, paras, w, inset=(0.18, 0.16, 0.18, 0.12))


def _harvey_legend(container, S, name, x, y, labels=None, d=0.16):
    labels = labels or ["None", "Limited", "Partial", "Strong", "Full"]
    g = prims.group(container, name)
    cx = x
    for i, lab in enumerate(labels):
        prims.harvey(g.shapes, S, f"{name}_Ball{i}", cx + d / 2, y + d / 2, d, i)
        w = fit.text_width_in(lab, S.size["label"]) + 0.12
        prims.textbox(g.shapes, S, f"{name}_Label{i}", cx + d + 0.06, y - 0.01, w, d + 0.04, lab,
                      size=S.size["label"], color="grey_dark", anchor="ctr")
        cx += d + 0.06 + w + 0.22
    return g


def _harvey_overlay(container, S, name, col_lefts, col_widths, tops, heights, matrix, row_offset=1):
    """Draw Harvey balls centred in table cells. matrix[r][c] = level or None."""
    g = prims.group(container, name)
    for r, row in enumerate(matrix):
        for c, lvl in enumerate(row):
            if lvl is None:
                continue
            h = heights[r + row_offset]
            d = min(0.24, h - 0.1)
            cx = col_lefts[c] + col_widths[c] / 2
            cy = tops[r + row_offset] + h / 2
            prims.harvey(g.shapes, S, f"{name}_R{r + 1}C{c + 1}", cx, cy, d, lvl)
    return g


def _bottom_of(tops, heights):
    return tops[-1] + heights[-1]


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# ====================================================================== core 12

def exec_summary(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    if "scr" in c:
        scr = c["scr"]
        items = [dict(label=k.title(), text=scr[k]) for k in ("situation", "complication", "resolution") if k in scr]
        label_w = 1.9
    else:
        items = c["items"]
        label_w = 0.55
    g = prims.group(sh, "ExecSummary")
    text_w = W - label_w
    heads, needs = [], []
    for it in items:
        paras = []
        if it.get("headline"):
            paras.append(dict(text=it["headline"], bold=True, color="navy", size=S.size["header"],
                              space_after=4))
        sup = it.get("text") or it.get("points") or []
        if isinstance(sup, str):
            paras.append(dict(text=sup, color="ink"))
        else:
            paras += [dict(text=p, bullet=True, color="ink") for p in sup]
        heads.append(paras)
        needs.append(prims.measure_paras(S, paras, text_w))
    n = len(items)
    gap = max(0.2, min(0.85, (H - sum(needs)) / max(1, n)))
    y = y0
    for i, (it, paras, need) in enumerate(zip(items, heads, needs)):
        rg = prims.group(g.shapes, f"ExecSummary_Row{i + 1}")
        if "label" in it:
            prims.textbox(rg.shapes, S, f"ExecSummary_Label{i + 1}", x0, y, label_w - 0.2, 0.3, it["label"],
                          size=S.size["header"], color="accent", bold=True)
        else:
            prims.badge(rg.shapes, S, f"ExecSummary_Num{i + 1}", x0, y, 0.34, i + 1)
        prims.textbox(rg.shapes, S, f"ExecSummary_Text{i + 1}", x0 + label_w, y, text_w, need + 0.05, paras)
        y += need + gap
        if i < n - 1:
            prims.line(g.shapes, S, f"ExecSummary_Rule{i + 1}", x0, y - gap / 2, x0 + W, y - gap / 2,
                       color="grey_light", width=S.hair)


def chart_takeaway(deck, slide, c, *, chart_spec=None):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    spec = chart_spec or c["chart"]
    takeaways = c.get("takeaways")
    panel_w = c.get("panel_width", 3.9) if takeaways else 0
    cw = W - panel_w - (0.35 if takeaways else 0)
    name = "Chart_" + _slug(c.get("chart_title", "Main"))
    g = prims.group(sh, name)
    top = y0
    if c.get("chart_title"):
        _chart_header(g.shapes, S, f"{name}_Header", x0, y0, cw, c["chart_title"], c.get("unit"))
        top = y0 + 0.4
    charts.add_chart(g.shapes, S, f"{name}_Plot", x0, top, cw, y0 + H - top, spec)
    if takeaways:
        _panel(sh, S, "Takeaways", x0 + cw + 0.35, y0, panel_w, H, c.get("takeaway_title"),
               takeaways, fill=None if c.get("takeaway_style", "rule") == "rule" else "grey_bg")


def waterfall(deck, slide, c):
    spec = dict(kind="waterfall", steps=c["steps"], label_format=c.get("label_format", "{:,.1f}"),
                axis_min=c.get("axis_min"))
    chart_takeaway(deck, slide, c, chart_spec=spec)


def two_by_two(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    takeaways = c.get("takeaways")
    avail_w = W - (4.25 if takeaways else 0)
    axis_pad = 0.55
    mh = H - 0.5
    mw = min(avail_w - axis_pad - 0.2, mh * 2.0)
    mx, my = x0 + axis_pad, y0
    g = prims.group(sh, "Matrix")
    qg = prims.group(g.shapes, "Matrix_Quadrants")
    quads = c.get("quadrants", [{}, {}, {}, {}])  # TL, TR, BL, BR
    gap = 0.05
    qw, qh = (mw - gap) / 2, (mh - gap) / 2
    pos = [(mx, my), (mx + qw + gap, my), (mx, my + qh + gap), (mx + qw + gap, my + qh + gap)]
    for i, (q, (qx, qy)) in enumerate(zip(quads, pos)):
        fill = "accent_tint" if q.get("highlight") else "grey_bg"
        paras = []
        if q.get("title"):
            paras.append(dict(text=q["title"], bold=True, color="accent" if q.get("highlight") else "grey_dark",
                              size=S.size["label"] + 1, space_after=2))
        if q.get("text"):
            paras.append(dict(text=q["text"], color="grey_dark", size=S.size["label"]))
        prims.box(qg.shapes, S, f"Matrix_Q{i + 1}", qx, qy, qw, qh, fill=fill, line=None, paras=paras or "",
                  anchor="t", align="l" if i % 2 == 0 else "r", inset=(0.12, 0.1, 0.12, 0.1))
    ax = prims.group(g.shapes, "Matrix_Axes")
    xa, ya = c["x_axis"], c["y_axis"]
    prims.line(ax.shapes, S, "Matrix_XAxis", mx, my + mh + 0.08, mx + mw, my + mh + 0.08, color="grey_dark",
               width=1.0, tail="triangle")
    prims.line(ax.shapes, S, "Matrix_YAxis", mx - 0.08, my + mh, mx - 0.08, my, color="grey_dark",
               width=1.0, tail="triangle")
    prims.textbox(ax.shapes, S, "Matrix_XLabel", mx, my + mh + 0.14, mw, 0.25,
                  f"**{xa['label']}**", size=S.size["label"], color="grey_dark", align="c")
    if xa.get("low"):
        prims.textbox(ax.shapes, S, "Matrix_XLow", mx, my + mh + 0.14, 1.6, 0.25, xa["low"],
                      size=S.size["label"], color="grey_mid")
    if xa.get("high"):
        prims.textbox(ax.shapes, S, "Matrix_XHigh", mx + mw - 1.6, my + mh + 0.14, 1.6, 0.25, xa["high"],
                      size=S.size["label"], color="grey_mid", align="r")
    prims.textbox(ax.shapes, S, "Matrix_YLabel", mx - 0.5, my, 0.3, mh, f"**{ya['label']}**",
                  size=S.size["label"], color="grey_dark", align="c", anchor="ctr", vert="vert270")
    if ya.get("high"):
        prims.textbox(ax.shapes, S, "Matrix_YHigh", mx - 0.5, my, 0.3, 1.6, ya["high"], size=S.size["label"],
                      color="grey_mid", align="r", vert="vert270")
    if ya.get("low"):
        prims.textbox(ax.shapes, S, "Matrix_YLow", mx - 0.5, my + mh - 1.6, 0.3, 1.6, ya["low"],
                      size=S.size["label"], color="grey_mid", align="l", vert="vert270")
    items = c.get("items", [])
    if items:
        ig = prims.group(g.shapes, "Matrix_Items")
        d = 0.2
        for i, it in enumerate(items):
            px = mx + float(it["x"]) * mw
            py = my + (1 - float(it["y"])) * mh
            col = "accent" if it.get("highlight") else "navy"
            prims.box(ig.shapes, S, f"Matrix_Dot{i + 1}", px - d / 2, py - d / 2, d, d, shape="ellipse",
                      fill=col, line="white", line_w=1.0)
            lw = min(2.2, fit.text_width_in(it["label"], S.size["label"], it.get("highlight", False)) + 0.1)
            lx = px + d / 2 + 0.06
            if lx + lw > mx + mw:
                lx = px - d / 2 - 0.06 - lw
                al = "r"
            else:
                al = "l"
            prims.textbox(ig.shapes, S, f"Matrix_DotLabel{i + 1}", lx, py - 0.12, lw, 0.24, it["label"],
                          size=S.size["label"], color=col, bold=bool(it.get("highlight")), align=al,
                          anchor="ctr")
    if takeaways:
        _panel(sh, S, "Takeaways", x0 + W - 3.9, y0, 3.9, H, c.get("takeaway_title"), takeaways, fill=None)


def issue_tree(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    root = c["root"]
    kids = c["children"]
    depth = 3 if any(k.get("children") for k in kids) else 2
    gapx = 0.45
    fr = [0.22, 0.32, 0.46] if depth == 3 else [0.34, 0.66]
    usable = W - gapx * (depth - 1)
    widths = [usable * f for f in fr]
    xs = [x0]
    for w in widths[:-1]:
        xs.append(xs[-1] + w + gapx)
    slots = sum(max(1, len(k.get("children", []))) for k in kids) if depth == 3 else len(kids)
    slot_h = H / slots
    bh = min(0.7, slot_h - 0.1)
    size = S.size["label"] + (1 if depth == 2 else 0)
    g = prims.group(sh, "IssueTree")
    leaf_centres = []
    l1_boxes, l2_boxes = [], []
    cur = y0
    for i, k in enumerate(kids):
        n = max(1, len(k.get("children", []))) if depth == 3 else 1
        span_top = cur
        cur += n * slot_h
        centre = (span_top + cur) / 2
        b1 = prims.box(g.shapes, S, f"IssueTree_L1_{i + 1}", xs[1], centre - bh / 2, widths[1], bh,
                       fill="navy_tint", line=None, paras=k["text"], size=size, color="navy", bold=True,
                       align="l", inset=(0.12, 0.04, 0.1, 0.04))
        l1_boxes.append(b1)
        if depth == 3:
            for j, kk in enumerate(k.get("children", [])):
                cy = span_top + (j + 0.5) * slot_h
                b2 = prims.box(g.shapes, S, f"IssueTree_L2_{i + 1}_{j + 1}", xs[2], cy - bh / 2, widths[2], bh,
                               fill="white", line="grey_light", paras=kk["text"] if isinstance(kk, dict) else kk,
                               size=size, color="ink", align="l", inset=(0.12, 0.04, 0.1, 0.04))
                l2_boxes.append((b1, b2, i, j))
    rh = min(1.6, H * 0.4)
    rb = prims.box(g.shapes, S, "IssueTree_Root", xs[0], y0 + H / 2 - rh / 2, widths[0], rh, fill="navy",
                   line=None, paras=root, size=S.size["body"], color="white", bold=True, align="l",
                   inset=(0.15, 0.08, 0.12, 0.08))
    for i, b1 in enumerate(l1_boxes):
        prims.connect(g.shapes, S, f"IssueTree_Link_R_{i + 1}", rb, 3, b1, 1, color="grey_mid")
    for b1, b2, i, j in l2_boxes:
        prims.connect(g.shapes, S, f"IssueTree_Link_{i + 1}_{j + 1}", b1, 3, b2, 1, color="grey_mid")


def roadmap(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    periods = c["periods"]
    rows = c["rows"]
    lab_w = c.get("label_width", 2.5)
    tx0 = x0 + lab_w
    tw = W - lab_w
    pw = tw / len(periods)
    head_h = 0.34
    row_h = min(0.9, (H - head_h - 0.1) / len(rows))
    bar_h = min(0.3, row_h - 0.2)
    g = prims.group(sh, "Roadmap")
    hg = prims.group(g.shapes, "Roadmap_Timeline")
    for i, p in enumerate(periods):
        prims.box(hg.shapes, S, f"Roadmap_Period{i + 1}", tx0 + i * pw + 0.02, y0, pw - 0.04, head_h,
                  fill="grey_bg", line=None, paras=p, size=S.size["label"], color="grey_dark", bold=True,
                  inset=(0.04, 0.02, 0.04, 0.02))
    body_top = y0 + head_h + 0.06
    body_bot = body_top + row_h * len(rows)
    for i in range(1, len(periods)):
        prims.line(hg.shapes, S, f"Roadmap_Grid{i}", tx0 + i * pw, body_top, tx0 + i * pw, body_bot,
                   color="grey_light", width=S.hair, dash="dash")
    # today marker drawn first so bars sit on top of it
    if c.get("today") is not None:
        tx = tx0 + float(c["today"]) * pw
        tg = prims.group(g.shapes, "Roadmap_Today")
        prims.line(tg.shapes, S, "Roadmap_TodayLine", tx, body_top - 0.04, tx, body_bot, color="red",
                   width=1.25, dash="dash")
        prims.textbox(tg.shapes, S, "Roadmap_TodayLabel", tx - 0.5, body_bot + 0.03, 1.0, 0.22, "Today",
                      size=S.size["label"] - 1, color="red", bold=True, align="c")
    for r, row in enumerate(rows):
        ry = body_top + r * row_h
        rg = prims.group(g.shapes, f"Roadmap_Row{r + 1}")
        prims.textbox(rg.shapes, S, f"Roadmap_Row{r + 1}_Label", x0, ry, lab_w - 0.15, row_h, row["workstream"],
                      size=S.size["label"] + 1, color="navy", bold=True, anchor="ctr")
        prims.line(rg.shapes, S, f"Roadmap_Row{r + 1}_Rule", x0, ry + row_h, x0 + W, ry + row_h,
                   color="grey_light", width=S.hair)
        for b, bar in enumerate(row.get("bars", [])):
            bx = tx0 + float(bar["start"]) * pw + 0.04
            bw = (float(bar["end"]) - float(bar["start"])) * pw - 0.08
            by = ry + (row_h - bar_h) / 2
            col = bar.get("color", row.get("color", "navy"))
            label = bar.get("label", "")
            fits = fit.text_width_in(label, S.size["label"]) + 0.16 <= bw
            prims.box(rg.shapes, S, f"Roadmap_Row{r + 1}_Bar{b + 1}", bx, by, bw, bar_h, shape="rounded",
                      fill=col, line=None, adj={"adj": 25000}, paras=label if fits else "",
                      size=S.size["label"], color="white" if col not in ("sky", "grey_light", "grey_bg") else "ink",
                      align="l", inset=(0.08, 0, 0.06, 0))
            if label and not fits:
                lw = fit.text_width_in(label, S.size["label"]) + 0.1
                prims.textbox(rg.shapes, S, f"Roadmap_Row{r + 1}_Bar{b + 1}_Label", bx + bw + 0.06, by, lw,
                              bar_h, label, size=S.size["label"], color="ink", anchor="ctr")
        for m, ms in enumerate(row.get("milestones", [])):
            mxp = tx0 + float(ms["at"]) * pw
            d = 0.22
            my = ry + (row_h - d) / 2
            prims.box(rg.shapes, S, f"Roadmap_Row{r + 1}_Milestone{m + 1}", mxp - d / 2, my, d, d,
                      shape="diamond", fill="accent", line="white", line_w=0.75)
            if ms.get("label"):
                lw = fit.text_width_in(ms["label"], S.size["label"] - 1) + 0.12
                prims.textbox(rg.shapes, S, f"Roadmap_Row{r + 1}_Milestone{m + 1}_Label", mxp - lw / 2,
                              ry + (row_h - bar_h) / 2 - 0.23, lw, 0.2, ms["label"], size=S.size["label"] - 1,
                              color="accent", bold=True, align="c", anchor="b")


def tracker(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    crit = c["columns"]
    rows = c["rows"]
    has_comment = any(r.get("comment") for r in rows)
    lab_w = c.get("label_width", 2.8)
    crit_w = c.get("criteria_width", 1.25)
    widths = [lab_w] + [crit_w] * len(crit)
    if has_comment:
        widths.append(max(1.8, W - sum(widths)))
    head = [""] + [dict(text=h, align="c") for h in crit] + ([c.get("comment_header", "Comment")] if has_comment else [])
    body = []
    for r in rows:
        line = [r["label"]] + ["" for _ in crit] + ([dict(text=r.get("comment", ""), color="grey_dark")] if has_comment else [])
        body.append(line)
    gf, tops, heights = tables.add_table(sh, S, "HarveyTracker", x0, y0, widths, [head] + body,
                                         min_row_h=c.get("row_height", 0.42), fill_to=H - 0.5)
    lefts = [x0 + sum(widths[:i]) for i in range(len(widths))]
    matrix = [[None] + list(r["scores"]) + ([None] if has_comment else []) for r in rows]
    _harvey_overlay(sh, S, "HarveyTracker_HarveyBalls", lefts, widths, tops, heights, matrix)
    if c.get("legend", True):
        _harvey_legend(sh, S, "HarveyTracker_Legend", x0, _bottom_of(tops, heights) + 0.18, c.get("legend_labels"))


def process(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    steps = c["steps"]
    n = len(steps)
    ch = 0.72
    adj = 38000
    depth = ch * adj / 100000
    gap = 0.07
    w = (W + (n - 1) * (depth - gap)) / n
    g = prims.group(sh, "Process")
    for i, st in enumerate(steps):
        x = x0 + i * (w - depth + gap)
        sg = prims.group(g.shapes, f"Process_Step{i + 1}")
        col = "accent" if st.get("highlight") else c.get("color", "navy")
        title = f"{i + 1}  {st['title']}" if c.get("numbered", True) else st["title"]
        shape = "pentagon" if i == 0 else "chevron"
        left_in = 0.14 if i == 0 else depth + 0.06
        prims.box(sg.shapes, S, f"Process_Step{i + 1}_Head", x, y0, w, ch, shape=shape, fill=col, line=None,
                  adj={"adj": adj}, paras=title, size=S.size["header"], color="white", bold=True, align="l",
                  inset=(left_in, 0.03, depth + 0.02, 0.03))
        tx = x + (0.0 if i == 0 else depth * 0.5)
        tw = w - depth * (0.5 if i == 0 else 1.0) - 0.05
        pts = st.get("points") or st.get("text") or []
        prims.textbox(sg.shapes, S, f"Process_Step{i + 1}_Body", tx + 0.05, y0 + ch + 0.25, tw - 0.1,
                      H - ch - 0.25, [dict(text=p, bullet=True) for p in (pts if isinstance(pts, list) else [pts])],
                      size=S.size["body"], color="ink")


def options(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    crit = c["criteria"]
    opts = c["options"]
    lab_w = c.get("label_width", 3.0)
    ow = (W - lab_w) / len(opts)
    widths = [lab_w] + [ow] * len(opts)
    harvey_mode = all(_is_num(s) for o in opts for s in o["scores"])
    head = [""]
    for o in opts:
        rec = o.get("recommended")
        paras = [dict(text=o["name"], space_after=0)]
        if rec and c.get("tag_recommended", True):
            paras.append(dict(text="Recommended", bold=False, size=S.size["label"] - 1))
        head.append(dict(paras=paras, align="c", fill="accent" if rec else None, color="white" if rec else "navy"))
    rows = []
    for ci, cr in enumerate(crit):
        r = [cr]
        for o in opts:
            v = o["scores"][ci]
            cell = dict(text="" if harvey_mode else str(v), align="c")
            if o.get("recommended"):
                cell["fill"] = "accent_tint"
            r.append(cell)
        rows.append(r)
    if c.get("verdict"):
        r = [dict(text=c.get("verdict_label", "Verdict"), bold=True, color="navy")]
        for o in opts:
            r.append(dict(text=o.get("verdict", ""), align="c", bold=True,
                          color="accent" if o.get("recommended") else "ink",
                          fill="accent_tint" if o.get("recommended") else None))
        rows.append(r)
    gf, tops, heights = tables.add_table(sh, S, "Options", x0, y0, widths, [head] + rows,
                                         min_row_h=c.get("row_height", 0.44),
                                         fill_to=H - (0.5 if harvey_mode else 0))
    if harvey_mode:
        lefts = [x0 + sum(widths[:i]) for i in range(len(widths))]
        matrix = [[None] + [o["scores"][ci] for o in opts] for ci in range(len(crit))]
        _harvey_overlay(sh, S, "Options_HarveyBalls", lefts, widths, tops, heights, matrix)
        if c.get("legend", True):
            _harvey_legend(sh, S, "Options_Legend", x0, _bottom_of(tops, heights) + 0.18, c.get("legend_labels"))


def before_after(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    arrow_w = 0.55
    pw = (W - arrow_w - 0.4) / 2
    g = prims.group(sh, "BeforeAfter")
    b, a = c["before"], c["after"]
    ph = min(H, max(2.6, max(_panel_need(S, pw, b.get("title", "Today"), b["points"]),
                            _panel_need(S, pw, a.get("title", "Target"), a["points"])) + 0.35))
    _panel(g.shapes, S, "BeforeAfter_Before", x0, y0, pw, ph, b.get("title", "Today"), b["points"],
           fill="grey_bg", head_color="grey_dark")
    prims.box(g.shapes, S, "BeforeAfter_Arrow", x0 + pw + 0.2, y0 + ph / 2 - 0.4, arrow_w, 0.8,
              shape="right_arrow", fill="accent", line=None)
    _panel(g.shapes, S, "BeforeAfter_After", x0 + pw + arrow_w + 0.4, y0, pw, ph, a.get("title", "Target"),
           a["points"], fill="navy_tint", head_color="navy")


def kpi_tiles(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    tiles = c["tiles"]
    n = len(tiles)
    gap = 0.25
    tw = (W - gap * (n - 1)) / n
    has_comm = bool(c.get("commentary"))
    iw = tw - 0.36
    lab_h = S.size["body"] * 1.25 / 72 + 0.04
    val_h = S.size["kpi"] * 1.2 / 72
    del_h = S.size["body"] * 1.25 / 72 + 0.04
    notes_h = max([prims.measure_paras(S, t["note"], iw, size=S.size["small"]) for t in tiles if t.get("note")] or [0])
    any_delta = any(t.get("delta") for t in tiles)
    # all tiles share one height and one internal grid, so values and deltas align across tiles
    th = 0.16 + lab_h + 0.08 + val_h + 0.08 + (del_h + 0.06 if any_delta else 0) + (notes_h + 0.06 if notes_h else 0) + 0.18
    th = max(th, 1.8)
    g = prims.group(sh, "KPITiles")
    for i, t in enumerate(tiles):
        tx = x0 + i * (tw + gap)
        tg = prims.group(g.shapes, f"KPI_{i + 1}")
        prims.box(tg.shapes, S, f"KPI_{i + 1}_Bg", tx, y0, tw, th, fill="grey_bg", line=None, card=True)
        y = y0 + 0.16
        prims.textbox(tg.shapes, S, f"KPI_{i + 1}_Label", tx + 0.18, y, iw, lab_h, t["label"],
                      size=S.size["body"], color="grey_dark", bold=True)
        y += lab_h + 0.08
        prims.textbox(tg.shapes, S, f"KPI_{i + 1}_Value", tx + 0.18, y, iw, val_h, t["value"],
                      size=S.size["kpi"], color="navy", bold=True, anchor="ctr")
        y += val_h + 0.08
        if any_delta:
            if t.get("delta"):
                arrow = UP if t.get("delta_dir", "up") == "up" else DOWN
                good = t.get("good")
                col = "green" if good is True else ("red" if good is False else "grey_dark")
                prims.textbox(tg.shapes, S, f"KPI_{i + 1}_Delta", tx + 0.18, y, iw, del_h,
                              f"{arrow} {t['delta']}", size=S.size["body"], color=col, bold=True)
            y += del_h + 0.06
        if t.get("note"):
            prims.textbox(tg.shapes, S, f"KPI_{i + 1}_Note", tx + 0.18, y, iw, notes_h + 0.04,
                          t["note"], size=S.size["small"], color="grey_dark")
    if has_comm:
        cy = y0 + th + 0.3
        _panel(sh, S, "Commentary", x0, cy, W, y0 + H - cy, c.get("commentary_title", "What drives the numbers"),
               c["commentary"], fill="white")


def org_chart(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    root = c["root"]
    kids = root.get("children", [])
    n = max(1, len(kids))
    g = prims.group(sh, "OrgChart")
    bw1 = min(2.25, (W - 0.2 * (n - 1)) / n)
    gap1 = (W - bw1 * n) / max(1, n - 1) if n > 1 else 0
    rw, rh = 2.6, 0.7
    rx = x0 + W / 2 - rw / 2

    def label(node):
        out = [dict(text=node["name"], bold=True, space_after=1)]
        if node.get("role"):
            out.append(dict(text=node["role"], size=S.size["label"] - 1))
        return out

    prims.box(g.shapes, S, "OrgChart_Root", rx, y0, rw, rh, fill="navy", line=None, paras=label(root),
              size=S.size["label"], color="white")
    l1y = y0 + rh + 0.55
    bus = y0 + rh + 0.27
    lg = prims.group(g.shapes, "OrgChart_Lines")
    prims.line(lg.shapes, S, "OrgChart_RootDrop", x0 + W / 2, y0 + rh, x0 + W / 2, bus, color="grey_mid")
    centres = [x0 + i * (bw1 + gap1) + bw1 / 2 for i in range(n)] if n > 1 else [x0 + W / 2]
    if n > 1:
        prims.line(lg.shapes, S, "OrgChart_Bus", centres[0], bus, centres[-1], bus, color="grey_mid")
    h1 = 0.62
    for i, k in enumerate(kids):
        cx = centres[i]
        bx = cx - bw1 / 2
        prims.line(lg.shapes, S, f"OrgChart_Drop{i + 1}", cx, bus, cx, l1y, color="grey_mid")
        kg = prims.group(g.shapes, f"OrgChart_Unit{i + 1}")
        prims.box(kg.shapes, S, f"OrgChart_Unit{i + 1}_Head", bx, l1y, bw1, h1, fill="navy_tint", line=None,
                  paras=label(k), size=S.size["label"], color="navy")
        subs = k.get("children", [])
        if subs:
            h2, g2 = 0.48, 0.1
            spine_x = bx + 0.14
            last_mid = None
            for j, s2 in enumerate(subs):
                sy = l1y + h1 + 0.15 + j * (h2 + g2)
                prims.box(kg.shapes, S, f"OrgChart_Unit{i + 1}_Sub{j + 1}", bx + 0.3, sy, bw1 - 0.3, h2,
                          fill="white", line="grey_light", paras=label(s2), size=S.size["label"] - 1,
                          color="ink", align="l", inset=(0.08, 0.02, 0.06, 0.02))
                mid = sy + h2 / 2
                prims.line(kg.shapes, S, f"OrgChart_Unit{i + 1}_Tick{j + 1}", spine_x, mid, bx + 0.3, mid,
                           color="grey_mid")
                last_mid = mid
            prims.line(kg.shapes, S, f"OrgChart_Unit{i + 1}_Spine", spine_x, l1y + h1, spine_x, last_mid,
                       color="grey_mid")


def columns(deck, slide, c):
    """2-4 text columns, each with a header and bullets (pillars, workstreams, principles)."""
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    cols = c["columns"]
    n = len(cols)
    gap = 0.3
    cw = (W - gap * (n - 1)) / n
    g = prims.group(sh, "Columns")
    for i, col in enumerate(cols):
        cx = x0 + i * (cw + gap)
        cg = prims.group(g.shapes, f"Columns_{i + 1}")
        prims.box(cg.shapes, S, f"Columns_{i + 1}_Head", cx, y0, cw, 0.62, fill="navy" if not col.get("highlight") else "accent",
                  line=None, paras=col["header"], size=S.size["header"], color="white", bold=True, align="l",
                  inset=(0.15, 0.04, 0.12, 0.04))
        pts = col.get("points", [])
        prims.textbox(cg.shapes, S, f"Columns_{i + 1}_Body", cx + 0.05, y0 + 0.82, cw - 0.1, H - 0.82,
                      [dict(text=p, bullet=True) for p in pts], size=S.size["body"], color="ink")


# ====================================================================== PE operations pack

def value_bridge(deck, slide, c):
    start = c["start"]
    steps = [dict(label=start["label"], value=start["value"], total=True)]
    run = float(start["value"])
    for lv in c["levers"]:
        steps.append(dict(label=lv["label"], value=lv["value"], color=lv.get("color")))
        run += float(lv["value"])
    end = c.get("end", {})
    steps.append(dict(label=end.get("label", "Target"), value=end.get("value", round(run, 6)), total=True,
                      color=end.get("color", "accent")))
    for s in steps:
        if s.get("color") is None:
            s.pop("color", None)
    cc = dict(c)
    cc["steps"] = steps
    waterfall(deck, slide, cc)


def hundred_day_plan(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    phases = c.get("phases", ["Days 1–30", "Days 31–60", "Days 61–100"])
    lab_w = c.get("label_width", 2.2)
    pw = (W - lab_w) / len(phases)
    head = [""] + [dict(text=p, fill="navy", color="white") for p in phases]
    rows = []
    for ws in c["workstreams"]:
        r = [ws["name"]]
        for cell in ws["cells"]:
            items = cell if isinstance(cell, list) else [cell]
            r.append(dict(paras=[dict(text=t, bullet=True) for t in items]))
        rows.append(r)
    tables.add_table(slide.shapes, S, "HundredDayPlan", x0, y0, [lab_w] + [pw] * len(phases), [head] + rows,
                     head_rule="navy", valign="t", min_row_h=0.5, fill_to=H, max_row_h=1.3)


def _rag_cell(S, status, label=None):
    s = (status or "").strip()
    amber = s[:1].upper() == "A"
    return dict(text=label if label is not None else s, fill=prims.rag_color(S, s), color="ink" if amber else "white",
                bold=True, align="c", anchor="ctr")


def tsa_map(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    cols = ["Function", "Services covered", "Provider", "Duration", "Exit plan", "Status"]
    widths = [1.9, 3.3, 1.5, 1.1, 3.25, 1.18]
    scale = W / sum(widths)
    widths = [w * scale for w in widths]
    rows = [cols]
    for r in c["rows"]:
        rows.append([r["function"], dict(text=r.get("services", ""), color="ink"), r.get("provider", ""),
                     dict(text=str(r.get("duration", "")), align="c"), r.get("exit_plan", ""),
                     _rag_cell(S, r.get("status", ""), r.get("status_label"))])
    tables.add_table(slide.shapes, S, "TSAMap", x0, y0, widths, rows, fill_to=H)


def pricing_ladder(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    tiers = c["tiers"]
    n = len(tiers)
    gap = 0.25
    cw = (W - gap * (n - 1)) / n
    step = 0.32
    # The header block must hold its own text at the deck's type size (live density is larger).
    base_h = 1.25
    for t in tiers:
        hp = [dict(text=t["name"], bold=True, size=S.size["header"], space_after=4),
              dict(text=t["price"], bold=True, size=S.size["kpi"] - 10, space_after=0)]
        if t.get("unit"):
            hp.append(dict(text=t["unit"], size=S.size["small"]))
        base_h = max(base_h, prims.measure_paras(S, hp, cw - 0.3) + 0.24 + 0.05)
    top_h = base_h + step * (n - 1)
    shades = ["sky", "blue", "navy", "navy", "navy"]
    g = prims.group(sh, "PricingLadder")
    for i, t in enumerate(tiers):
        bh = base_h + step * i
        bx = x0 + i * (cw + gap)
        by = y0 + 0.3 + (top_h - bh)
        tg = prims.group(g.shapes, f"Tier_{_slug(t['name'])}")
        col = "accent" if t.get("highlight") else shades[min(i, len(shades) - 1)]
        txt_col = "ink" if col == "sky" else "white"
        paras = [dict(text=t["name"], bold=True, size=S.size["header"], space_after=4),
                 dict(text=t["price"], bold=True, size=S.size["kpi"] - 10, space_after=0)]
        if t.get("unit"):
            paras.append(dict(text=t["unit"], size=S.size["small"]))
        prims.box(tg.shapes, S, f"Tier_{_slug(t['name'])}_Block", bx, by, cw, bh, fill=col, line=None,
                  paras=paras, color=txt_col, align="l", anchor="b", inset=(0.18, 0.1, 0.12, 0.14))
        if t.get("highlight"):
            prims.textbox(tg.shapes, S, f"Tier_{_slug(t['name'])}_Tag", bx, by - 0.3, cw, 0.25,
                          t.get("tag", "Recommended"), size=S.size["label"], color="accent", bold=True)
        fy = y0 + 0.3 + top_h + 0.25
        prims.textbox(tg.shapes, S, f"Tier_{_slug(t['name'])}_Features", bx + 0.05, fy, cw - 0.1, y0 + H - fy,
                      [dict(text=f, bullet=True) for f in t.get("features", [])], size=S.size["body"], color="ink")


def segmentation(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    attrs = c["attributes"]
    segs = c["segments"]
    has_pri = any(s.get("priority") for s in segs)
    lab_w = c.get("label_width", 2.4)
    pri_w = 1.4 if has_pri else 0
    aw = (W - lab_w - pri_w) / len(attrs)
    widths = [lab_w] + [aw] * len(attrs) + ([pri_w] if has_pri else [])
    head = ["Segment"] + [dict(text=a, align="c") for a in attrs] + ([dict(text=c.get("priority_header", "Priority"), align="c")] if has_pri else [])
    rows = [head]
    for s in segs:
        r = [s["name"]]
        heat = s.get("heat") or [None] * len(attrs)
        for v, h in zip(s["values"], heat):
            cell = dict(text=str(v), align="c")
            if h:
                k = max(1, min(5, int(h))) - 1
                cell.update(fill=HEAT[k], color=HEAT_TEXT[k])
            r.append(cell)
        if has_pri:
            p = s.get("priority", "")
            hi = str(p).lower().startswith("h")
            r.append(dict(text=p, align="c", bold=True, color="white" if hi else "ink",
                          fill="accent" if hi else None))
        rows.append(r)
    gf, tops, heights = tables.add_table(slide.shapes, S, "Segmentation", x0, y0, widths, rows,
                                         min_row_h=c.get("row_height", 0.48), fill_to=H - 0.5)
    if c.get("heat_legend", True) and any(s.get("heat") for s in segs):
        _heat_legend(slide.shapes, S, "Segmentation_Legend", x0, _bottom_of(tops, heights) + 0.18,
                     c.get("heat_labels", ["Low", "", "", "", "High"]))


def _heat_legend(container, S, name, x, y, labels):
    g = prims.group(container, name)
    sw = 0.42
    for i in range(5):
        prims.box(g.shapes, S, f"{name}_Swatch{i + 1}", x + i * sw, y, sw, 0.18, fill=HEAT[i], line=None)
    prims.textbox(g.shapes, S, f"{name}_Caption", x + 5 * sw + 0.12, y - 0.02, 4.0, 0.22,
                  f"{labels[0]} → {labels[-1]}", size=S.size["label"], color="grey_dark")
    return g


# ====================================================================== advisory / consulting pack

def market_sizing(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    levels = c["levels"][:3]
    D = H - 0.1
    ratios = [1.0, 0.66, 0.36]
    fills = ["navy_tint", "sky", "navy"]
    txt = ["navy", "navy", "white"]
    cx = x0 + D / 2 + 0.2
    bottom = y0 + D
    g = prims.group(sh, "MarketSizing")
    cg = prims.group(g.shapes, "MarketSizing_Circles")
    tops = []
    for i, lv in enumerate(levels):
        d = D * ratios[i]
        tops.append(bottom - d)
        prims.box(cg.shapes, S, f"MarketSizing_{_slug(lv['name'])}", cx - d / 2, bottom - d, d, d, shape="ellipse",
                  fill=fills[i], line="white", line_w=1.5)
    for i, lv in enumerate(levels):
        d = D * ratios[i]
        if i < len(levels) - 1:
            band_top = tops[i] + 0.12
            band_h = tops[i + 1] - tops[i] - 0.18
        else:
            band_top = bottom - d / 2 - 0.35
            band_h = 0.7
        prims.textbox(cg.shapes, S, f"MarketSizing_{_slug(lv['name'])}_Label", cx - 1.3, band_top, 2.6, band_h,
                      [dict(text=lv["name"], bold=True, size=S.size["body"], space_after=0),
                       dict(text=lv["value"], bold=True, size=S.size["header"] + 6)],
                      color=txt[i], align="c", anchor="ctr")
    dx = x0 + D + 0.75
    dw = x0 + W - dx
    dg = prims.group(g.shapes, "MarketSizing_Definitions")
    rowh = D / len(levels)
    for i, lv in enumerate(levels):
        ry = y0 + i * rowh
        prims.box(dg.shapes, S, f"MarketSizing_Def{i + 1}_Swatch", dx, ry + 0.08, 0.22, 0.22, fill=fills[i],
                  line="grey_light" if fills[i] == "navy_tint" else None)
        prims.textbox(dg.shapes, S, f"MarketSizing_Def{i + 1}_Text", dx + 0.4, ry, dw - 0.4, rowh - 0.15,
                      [dict(text=f"{lv['name']}: {lv.get('long_name', '')}".rstrip(": "), bold=True, color="navy",
                            size=S.size["header"], space_after=3),
                       dict(text=lv.get("description", ""), color="ink")])


def benchmark(deck, slide, c):
    items = list(c["items"])
    if c.get("sort", "desc") == "desc":
        items.sort(key=lambda d: -float(d["value"]))
    elif c.get("sort") == "asc":
        items.sort(key=lambda d: float(d["value"]))
    hl = c.get("highlight")
    hls = hl if isinstance(hl, list) else ([hl] if hl else [])
    spec = dict(kind="bar", categories=[i["label"] for i in items],
                series=[dict(name=c.get("series_name", "Value"), values=[i["value"] for i in items], color="grey_mid")],
                highlight={h: "accent" for h in hls}, number_format=c.get("number_format", "#,##0.0"),
                gap_width=c.get("gap_width", 45))
    chart_takeaway(deck, slide, c, chart_spec=spec)


def maturity_heatmap(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    dims = c["dimensions"]
    caps = c["capabilities"]
    lab_w = c.get("label_width", 3.0)
    dw = (W - lab_w) / len(dims)
    show = c.get("show_numbers", True)
    rows = [[c.get("corner", "Capability")] + [dict(text=d, align="c") for d in dims]]
    for cap in caps:
        r = [cap["name"]]
        for v in cap["scores"]:
            k = max(1, min(5, int(round(float(v))))) - 1
            r.append(dict(text=(f"{v:g}" if _is_num(v) else str(v)) if show else "", fill=HEAT[k],
                          color=HEAT_TEXT[k], align="c", bold=True))
        rows.append(r)
    gf, tops, heights = tables.add_table(slide.shapes, S, "MaturityHeatmap", x0, y0, [lab_w] + [dw] * len(dims),
                                         rows, min_row_h=c.get("row_height", 0.46), fill_to=H - 0.5)
    scale = c.get("scale", ["Nascent", "Developing", "Defined", "Advanced", "Leading"])
    g = prims.group(slide.shapes, "MaturityHeatmap_Legend")
    y = _bottom_of(tops, heights) + 0.2
    x = x0
    for i, lab in enumerate(scale):
        prims.box(g.shapes, S, f"MaturityHeatmap_Legend_Swatch{i + 1}", x, y, 0.22, 0.2, fill=HEAT[i],
                  line="grey_light" if i == 0 else None)
        w = fit.text_width_in(f"{i + 1} {lab}", S.size["label"]) + 0.1
        prims.textbox(g.shapes, S, f"MaturityHeatmap_Legend_Label{i + 1}", x + 0.28, y - 0.02, w, 0.24,
                      f"{i + 1} {lab}", size=S.size["label"], color="grey_dark", anchor="ctr")
        x += 0.28 + w + 0.25


def raci(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    roles = c["roles"]
    acts = c["activities"]
    lab_w = c.get("label_width", 4.2)
    rw = (W - lab_w) / len(roles)
    rows = [["Activity"] + [dict(text=r, align="c") for r in roles]]
    fills = {"A": ("navy", "white"), "R": ("navy_tint", "navy"), "C": (None, "ink"), "I": (None, "grey_mid")}
    for a in acts:
        r = [a["name"]]
        for v in a["assignments"]:
            v = (v or "").strip()
            f, col = fills.get(v[:1].upper(), (None, "ink"))
            r.append(dict(text=v, align="c", bold=True, fill=f, color=col))
        rows.append(r)
    gf, tops, heights = tables.add_table(slide.shapes, S, "RACI", x0, y0, [lab_w] + [rw] * len(roles), rows,
                                         first_col_bold=False, min_row_h=0.38, fill_to=H - 0.45)
    prims.textbox(slide.shapes, S, "RACI_Legend", x0, _bottom_of(tops, heights) + 0.15, W, 0.25,
                  "**R** Responsible   **A** Accountable (one per activity)   **C** Consulted   **I** Informed",
                  size=S.size["label"], color="grey_dark")


def risk_register(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    cols = ["Risk", "Impact", "Likelihood", "Mitigation", "Owner", "Status"]
    widths = [3.3, 0.95, 1.1, 4.1, 1.45, 1.1]
    scale = W / sum(widths)
    widths = [w * scale for w in widths]
    lvl = {"H": "red", "M": "amber_text", "L": "green"}
    rows = [[dict(text=h, align="c" if h in ("Impact", "Likelihood", "Status") else "l") for h in cols]]
    for r in c["rows"]:
        im, lk = str(r.get("impact", "")), str(r.get("likelihood", ""))
        rows.append([r["risk"],
                     dict(text=im, align="c", bold=True, color=lvl.get(im[:1].upper(), "ink")),
                     dict(text=lk, align="c", bold=True, color=lvl.get(lk[:1].upper(), "ink")),
                     r.get("mitigation", ""), r.get("owner", ""),
                     _rag_cell(S, r.get("status", ""), r.get("status_label"))])
    tables.add_table(slide.shapes, S, "RiskRegister", x0, y0, widths, rows, first_col_bold=False, fill_to=H,
                     max_row_h=0.9)


def interview_synthesis(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    themes = c["themes"]
    n = len(themes)
    ncol = min(3, n)
    nrow = math.ceil(n / ncol)
    gap = 0.25
    cw = (W - gap * (ncol - 1)) / ncol
    chh = (H - gap * (nrow - 1)) / nrow
    g = prims.group(sh, "InterviewSynthesis")
    pad = 0.18
    inner = cw - 2 * pad
    blocks = []
    for t in themes:
        title_p = [dict(text=t["title"], bold=True, color="navy", size=S.size["header"])]
        quotes = []
        for q in t.get("quotes", []):
            quotes.append(dict(text="\u201C" + q["text"] + "\u201D", italic=True, color="ink", space_after=1))
            if q.get("who"):
                quotes.append(dict(text="\u2013 " + q["who"], color="grey_dark", size=S.size["label"], space_after=8))
        impl = t.get("implication")
        impl_p = [dict(text="**So what:** " + impl, color="accent", size=S.size["label"] + 1)] if impl else []
        m = re.search(r"(\d+)\s*(?:of|/)\s*(\d+)", str(t.get("share", "")))
        frac = (int(m.group(1)) / int(m.group(2))) if m and int(m.group(2)) else None
        th = prims.measure_paras(S, title_p, inner)
        qh = prims.measure_paras(S, quotes, inner) if quotes else 0
        ih = prims.measure_paras(S, impl_p, inner) if impl_p else 0
        sh_h = 0.42 if t.get("share") else 0
        blocks.append((t, title_p, quotes, impl_p, frac, th, qh, ih, sh_h))
    need = max(0.15 + b[5] + 0.08 + b[8] + 0.12 + b[6] + (b[7] + 0.25 if b[7] else 0) + 0.15 for b in blocks)
    floor = H * 0.75 if nrow == 1 else 2.0
    card_h = min(chh, max(floor, need))
    for i, (t, title_p, quotes, impl_p, frac, th, qh, ih, sh_h) in enumerate(blocks):
        cx = x0 + (i % ncol) * (cw + gap)
        cy = y0 + (i // ncol) * (card_h + gap)
        nm = f"Theme_{i + 1}"
        tg = prims.group(g.shapes, nm)
        prims.box(tg.shapes, S, f"{nm}_Card", cx, cy, cw, card_h, fill="white", line="grey_light", card=True)
        y = cy + 0.15
        prims.textbox(tg.shapes, S, f"{nm}_Title", cx + pad, y, inner, th + 0.02, title_p)
        y += th + 0.08
        if t.get("share"):
            prims.textbox(tg.shapes, S, f"{nm}_Share", cx + pad, y, inner, 0.22, t["share"],
                          size=S.size["label"], color="accent", bold=True)
            if frac is not None:
                prims.box(tg.shapes, S, f"{nm}_ShareTrack", cx + pad, y + 0.26, inner, 0.08, fill="grey_bg", line=None)
                prims.box(tg.shapes, S, f"{nm}_ShareBar", cx + pad, y + 0.26, max(0.02, inner * frac), 0.08,
                          fill="accent", line=None)
            y += sh_h
        y += 0.12
        if quotes:
            prims.textbox(tg.shapes, S, f"{nm}_Quotes", cx + pad, y, inner, qh + 0.05, quotes)
        if impl_p:
            iy = cy + card_h - 0.15 - ih
            prims.line(tg.shapes, S, f"{nm}_Rule", cx + pad, iy - 0.1, cx + cw - pad, iy - 0.1,
                       color="grey_light", width=S.hair)
            prims.textbox(tg.shapes, S, f"{nm}_Implication", cx + pad, iy, inner, ih + 0.02, impl_p)


def status_report(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    cols = ["Workstream", "Status", "Progress since last update", "Next steps", "Decisions needed"]
    widths = [2.1, 1.0, 3.3, 3.1, 2.7]
    scale = W / sum(widths)
    widths = [w * scale for w in widths]
    rows = [[dict(text=h, align="c" if h == "Status" else "l") for h in cols]]
    for r in c["rows"]:
        def bl(v):
            items = v if isinstance(v, list) else ([v] if v else [])
            return dict(paras=[dict(text=t, bullet=len(items) > 1) for t in items] or "")
        rows.append([r["workstream"], _rag_cell(S, r.get("status", ""), r.get("status_label")),
                     bl(r.get("progress")), bl(r.get("next_steps")),
                     dict(bl(r.get("decisions")), color="accent")])
    tables.add_table(slide.shapes, S, "StatusReport", x0, y0, widths, rows, valign="t", fill_to=H, max_row_h=1.1)


# ====================================================================== utility slides

def title(deck, slide, c):
    S = deck.S
    G = S.grid
    sh = slide.shapes
    main, muted = ("white", "grey_soft") if deck.dark else ("navy", "grey_dark")
    g = prims.group(sh, "TitleBlock")
    prims.textbox(g.shapes, S, "TitleBlock_Title", G.ml, 1.9, 10.5, 2.0, c["title"], size=36, color=main,
                  anchor="b", line_spacing=0.92, font=S.title_font)
    if c.get("subtitle"):
        prims.textbox(g.shapes, S, "TitleBlock_Subtitle", G.ml, 4.1, 10.5, 0.8, c["subtitle"], size=16,
                      color=muted)
    meta = " | ".join(x for x in (c.get("author"), c.get("date")) if x)
    if meta:
        prims.textbox(g.shapes, S, "TitleBlock_Meta", G.ml, 5.05, 9.5, 0.3, meta, size=11, color=muted)


def divider(deck, slide, c):
    S = deck.S
    G = S.grid
    g = prims.group(slide.shapes, "Divider")
    if c.get("number") is not None:
        prims.textbox(g.shapes, S, "Divider_Number", G.ml, 2.5, 1.6, 1.2, str(c["number"]), size=60,
                      color="accent", bold=True, anchor="ctr")
    prims.textbox(g.shapes, S, "Divider_Title", G.ml + (1.7 if c.get("number") is not None else 0), 2.5, 9.0, 1.2,
                  c["title"], size=30, color="white" if deck.dark else "navy", anchor="ctr", font=S.title_font)


def custom(deck, slide, c):
    """Escape hatch: explicit components with positions in inches.
    component types: text, box, line, chart, table, harvey, group (with 'children')."""
    S = deck.S

    def draw(container, comp):
        t = comp["type"]
        n = comp["name"]
        if t == "text":
            prims.textbox(container, S, n, comp["x"], comp["y"], comp["w"], comp["h"], comp.get("paras", comp.get("text", "")),
                          **{k: v for k, v in comp.items() if k in ("size", "color", "bold", "align", "anchor", "bullet", "fill", "line")})
        elif t == "box":
            prims.box(container, S, n, comp["x"], comp["y"], comp["w"], comp["h"],
                      **{k: v for k, v in comp.items() if k in ("shape", "fill", "line", "line_w", "paras", "size", "color", "bold", "align", "anchor")})
        elif t == "line":
            prims.line(container, S, n, comp["x1"], comp["y1"], comp["x2"], comp["y2"],
                       **{k: v for k, v in comp.items() if k in ("color", "width", "dash", "head", "tail")})
        elif t == "chart":
            charts.add_chart(container, S, n, comp["x"], comp["y"], comp["w"], comp["h"], comp["chart"])
        elif t == "table":
            tables.add_table(slide.shapes, S, n, comp["x"], comp["y"], comp["col_widths"], comp["rows"])
        elif t == "harvey":
            prims.harvey(container, S, n, comp["cx"], comp["cy"], comp.get("d", 0.24), comp["level"])
        elif t == "group":
            g = prims.group(container, n)
            for ch in comp["children"]:
                draw(g.shapes, ch)
        else:
            raise ValueError(f"custom: unknown component type {t!r}")

    for comp in c["components"]:
        draw(slide.shapes, comp)


REGISTRY = {
    # core
    "exec_summary": exec_summary, "chart_takeaway": chart_takeaway, "two_by_two": two_by_two,
    "issue_tree": issue_tree, "waterfall": waterfall, "roadmap": roadmap, "tracker": tracker,
    "process": process, "options": options, "before_after": before_after, "kpi_tiles": kpi_tiles,
    "org_chart": org_chart, "columns": columns,
    # PE operations
    "value_bridge": value_bridge, "hundred_day_plan": hundred_day_plan, "tsa_map": tsa_map,
    "pricing_ladder": pricing_ladder, "segmentation": segmentation,
    # advisory / consulting
    "market_sizing": market_sizing, "benchmark": benchmark, "maturity_heatmap": maturity_heatmap,
    "raci": raci, "risk_register": risk_register, "interview_synthesis": interview_synthesis,
    "status_report": status_report,
    # utility
    "title": title, "divider": divider, "custom": custom,
}

from .archetypes2 import FRAME_FREE2, REGISTRY2  # noqa: E402

REGISTRY.update(REGISTRY2)
FRAME_FREE = {"title", "divider"} | FRAME_FREE2
