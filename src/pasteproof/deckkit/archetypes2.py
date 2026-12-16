"""v2 archetypes: MBB chart grammar, tech diagrams, live-mode hero slides.

Same rules as archetypes.py: every component is one named group, every shape
named <Component>_<Role>, all formatting explicit.
"""
from __future__ import annotations

import math
import os

from pptx.util import Inches

from . import annot, charts, fit, prims, tables
from .archetypes import _area, _bottom_of, _chart_header, _panel, _slug
from .style import SLIDE_H, SLIDE_W


def _takeaway_split(S, c, W):
    tk = c.get("takeaways")
    pw = c.get("panel_width", 3.6) if tk else 0
    return tk, pw, W - pw - (0.4 if tk else 0)


def _takeaways(sh, S, c, x, y, w, h):
    if c.get("takeaways"):
        _panel(sh, S, "Takeaways", x, y, w, h, c.get("takeaway_title"), c["takeaways"], fill=None)


# ====================================================================== MBB chart grammar

def slope(deck, slide, c):
    """Two-period comparison: one line per item, labels at both ends."""
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    tk, pw_, cw = _takeaway_split(S, c, W)
    items = c["items"]
    nfmt = c.get("number_format", "#,##0")
    pyf = charts._py_fmt(nfmt)
    focus_any = any(i.get("focus") for i in items)
    lab_l = max(fit.text_width_in(f"{i['label']}  {pyf.format(float(i['start']))}", S.size["label"], True)
                for i in items) + 0.25
    lab_r = max(fit.text_width_in(f"{pyf.format(float(i['end']))}  {i['label']}", S.size["label"], True)
                for i in items) + 0.25
    vals = [float(v) for i in items for v in (i["start"], i["end"])]
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    name = "Slope_" + _slug(c.get("chart_title", "Main"))
    g = prims.group(sh, name)
    top = y0
    if c.get("chart_title"):
        _chart_header(g.shapes, S, f"{name}_Header", x0, y0, cw, c["chart_title"], c.get("unit"))
        top = y0 + 0.45
    series = []
    for i in items:
        col = "accent" if i.get("focus") else ("data_grey" if focus_any else "navy")
        series.append(dict(name=i["label"], values=[i["start"], i["end"]], color=col))
    spec = dict(kind="line", categories=[c.get("left_label", "Before"), c.get("right_label", "After")],
                series=series, labels=False, legend="none", number_format=nfmt, cat_axis_line=False,
                y_min=lo - span * 0.08, y_max=hi + span * 0.08, pad_l=lab_l, pad_r=lab_r)
    gf = charts.add_chart(g.shapes, S, f"{name}_Plot", x0, top, cw, y0 + H - top, spec)
    geom = gf.geom
    lh = S.size["label"] * 1.3 / 72
    for side, key, xpos in (("L", "start", geom.cat_center(0)), ("R", "end", geom.cat_center(1))):
        ys = annot.spread([geom.val(float(i[key])) for i in items], lh + 0.02)
        lg = prims.group(g.shapes, f"{name}_Labels{side}")
        for k, (i, yy) in enumerate(zip(items, ys)):
            v = pyf.format(float(i[key]))
            text = f"{i['label']}  {v}" if side == "L" else f"{v}  {i['label']}"
            w = fit.text_width_in(text, S.size["label"], True) + 0.12
            col = "accent" if i.get("focus") else ("grey_mid" if focus_any else "ink")
            bx = xpos - 0.12 - w if side == "L" else xpos + 0.12
            prims.textbox(lg.shapes, S, f"{name}_Label{side}{k + 1}", bx, yy - lh / 2, w, lh, text,
                          size=S.size["label"], color=col, bold=bool(i.get("focus")), anchor="ctr",
                          align="r" if side == "L" else "l")
    _takeaways(sh, S, c, x0 + cw + 0.4, y0, pw_, H)


def dot_plot(deck, slide, c):
    """Dumbbell: one row per item, a dot per period, line between."""
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    tk, pw_, cw = _takeaway_split(S, c, W)
    items = c["items"]
    if c.get("sort", "desc") == "desc":
        items = sorted(items, key=lambda i: -float(i["end"]))
    pyf = charts._py_fmt(c.get("number_format", "#,##0"))
    vals = [float(v) for i in items for v in (i["start"], i["end"])]
    lo = c.get("x_min", min(0.0, min(vals)))
    hi = c.get("x_max", max(vals) * 1.08)
    name = "DotPlot_" + _slug(c.get("chart_title", "Main"))
    g = prims.group(sh, name)
    top = y0
    if c.get("chart_title"):
        _chart_header(g.shapes, S, f"{name}_Header", x0, y0, cw, c["chart_title"], c.get("unit"))
        top = y0 + 0.45
    lab_w = max(fit.text_width_in(i["label"], S.size["body"]) for i in items) + 0.25
    leg_h = 0.32
    ax_x, ax_w = x0 + lab_w, cw - lab_w - 0.5
    row_top = top + leg_h
    row_h = min(0.55, (y0 + H - row_top) / len(items))
    d = min(0.2, row_h * 0.45)
    X = lambda v: ax_x + (float(v) - lo) / (hi - lo) * ax_w  # noqa: E731
    # legend
    lg = prims.group(g.shapes, f"{name}_Legend")
    lx = ax_x
    for k, (lab, col) in enumerate(((c.get("start_label", "Before"), "data_grey"), (c.get("end_label", "After"), "navy"))):
        prims.box(lg.shapes, S, f"{name}_Legend_Dot{k + 1}", lx, top + 0.06, 0.14, 0.14, shape="ellipse", fill=col)
        lw = fit.text_width_in(lab, S.size["label"]) + 0.1
        prims.textbox(lg.shapes, S, f"{name}_Legend_Label{k + 1}", lx + 0.2, top + 0.02, lw, 0.22, lab,
                      size=S.size["label"], color="grey_dark", anchor="ctr")
        lx += 0.2 + lw + 0.3
    for k, i in enumerate(items):
        ry = row_top + k * row_h
        cy = ry + row_h / 2
        rg = prims.group(g.shapes, f"{name}_Row{k + 1}")
        foc = i.get("focus")
        prims.textbox(rg.shapes, S, f"{name}_Row{k + 1}_Label", x0, ry, lab_w - 0.15, row_h, i["label"],
                      size=S.size["body"], color="accent" if foc else "ink", bold=bool(foc), anchor="ctr")
        prims.line(rg.shapes, S, f"{name}_Row{k + 1}_Guide", ax_x, cy, ax_x + ax_w, cy, color="grey_bg", width=S.hair)
        xa, xb = X(i["start"]), X(i["end"])
        prims.line(rg.shapes, S, f"{name}_Row{k + 1}_Link", min(xa, xb), cy, max(xa, xb), cy,
                   color="accent" if foc else "grey_soft", width=2.0)
        prims.box(rg.shapes, S, f"{name}_Row{k + 1}_Start", xa - d / 2, cy - d / 2, d, d, shape="ellipse",
                  fill="data_grey", line="white", line_w=0.75)
        prims.box(rg.shapes, S, f"{name}_Row{k + 1}_End", xb - d / 2, cy - d / 2, d, d, shape="ellipse",
                  fill="accent" if foc else "navy", line="white", line_w=0.75)
        vt = pyf.format(float(i["end"]))
        vw = fit.text_width_in(vt, S.size["label"], True) + 0.1
        right = xb >= xa
        vx = (xb + d / 2 + 0.06) if right else (xb - d / 2 - 0.06 - vw)
        prims.textbox(rg.shapes, S, f"{name}_Row{k + 1}_Value", vx, cy - 0.12, vw, 0.24, vt, size=S.size["label"],
                      color="accent" if foc else "ink", bold=True, anchor="ctr", align="l" if right else "r")
    _takeaways(sh, S, c, x0 + cw + 0.4, y0, pw_, H)


def marimekko(deck, slide, c):
    """Variable-width 100% stacked columns: column width = market size, height = share."""
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    tk, pw_, cw = _takeaway_split(S, c, W)
    cols = c["columns"]
    seg_names = []
    for col in cols:
        for sg in col["segments"]:
            if sg["label"] not in seg_names:
                seg_names.append(sg["label"])
    palette = c.get("colors") or ["navy", "blue", "sky", "grey_soft", "grey_light", "data_grey"]
    colour = {n: palette[k % len(palette)] for k, n in enumerate(seg_names)}
    focus = c.get("focus")
    if focus:
        colour = {n: ("accent" if n == focus else ("grey_soft" if k % 2 else "data_grey")) for k, n in enumerate(seg_names)}
    name = "Mekko_" + _slug(c.get("chart_title", "Main"))
    g = prims.group(sh, name)
    top = y0
    if c.get("chart_title"):
        _chart_header(g.shapes, S, f"{name}_Header", x0, y0, cw, c["chart_title"], c.get("unit"))
        top = y0 + 0.45
    leg_w = max(fit.text_width_in(n, S.size["label"], True) for n in seg_names) + 0.25
    plot_x, plot_w = x0, cw - leg_w
    foot = 0.5
    plot_y, plot_h = top + 0.05, y0 + H - top - foot - 0.05
    total = sum(float(col["size"]) for col in cols)
    gap = 0.03
    cx = plot_x
    pyf = charts._py_fmt(c.get("size_format", "#,##0"))
    last_mid = {}
    for k, col in enumerate(cols):
        w = plot_w * float(col["size"]) / total - gap
        cg = prims.group(g.shapes, f"{name}_Col{k + 1}")
        segs = col["segments"]
        tot = sum(float(sg["value"]) for sg in segs)
        yy = plot_y + plot_h
        for j, sg in enumerate(segs):
            share = float(sg["value"]) / tot
            hh = plot_h * share
            yy -= hh
            fill = colour[sg["label"]]
            dark = fill in ("navy", "blue", "accent")
            label = f"{share * 100:.0f}%"
            fits = hh > S.size["label"] * 1.4 / 72 and w > fit.text_width_in(label, S.size["label"]) + 0.1
            prims.box(cg.shapes, S, f"{name}_Col{k + 1}_Seg{j + 1}", cx, yy, w, hh - 0.02, fill=fill,
                      paras=label if fits else "", size=S.size["label"], color="white" if dark else "ink",
                      inset=(0.02, 0, 0.02, 0))
            if k == len(cols) - 1:
                last_mid[sg["label"]] = yy + hh / 2
        lab = [dict(text=col["label"], bold=True, space_after=0), dict(text=pyf.format(float(col["size"])),
                                                                      color="grey_dark")]
        prims.textbox(cg.shapes, S, f"{name}_Col{k + 1}_Label", cx, plot_y + plot_h + 0.06, w, foot - 0.06, lab,
                      size=S.size["label"], align="c")
        cx += w + gap
    lg = prims.group(g.shapes, f"{name}_SegmentLabels")
    lh = S.size["label"] * 1.3 / 72
    names = list(last_mid)
    ys = annot.spread([last_mid[n] for n in names], lh)
    for k, (n, yv) in enumerate(zip(names, ys)):
        prims.textbox(lg.shapes, S, f"{name}_SegmentLabel{k + 1}", plot_x + plot_w + 0.1, yv - lh / 2, leg_w - 0.1,
                      lh, n, size=S.size["label"], bold=True,
                      color=("accent" if colour[n] == "accent" else ("navy" if colour[n] in ("navy", "blue") else "grey_dark")),
                      anchor="ctr")
    _takeaways(sh, S, c, x0 + cw + 0.4, y0, pw_, H)


def bubble(deck, slide, c):
    """Native bubble (or scatter) chart with optional quadrant split and axis titles."""
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    tk, pw_, cw = _takeaway_split(S, c, W)
    name = "Bubble_" + _slug(c.get("chart_title", "Main"))
    g = prims.group(sh, name)
    top = y0
    if c.get("chart_title"):
        _chart_header(g.shapes, S, f"{name}_Header", x0, y0, cw, c["chart_title"], c.get("unit"))
        top = y0 + 0.45
    spec = dict(c.get("chart", {}))
    spec.setdefault("kind", "bubble")
    spec["points"] = c["points"]
    for k in ("x_min", "x_max", "y_min", "y_max", "x_format", "y_format"):
        if k in c:
            spec[k] = c[k]
    ytitle_w = 0.3
    gf = charts.add_xy(g.shapes, S, f"{name}_Plot", x0 + ytitle_w, top, cw - ytitle_w, y0 + H - top - 0.25, spec)
    geo = gf.geom
    if c.get("x_title"):
        prims.textbox(g.shapes, S, f"{name}_XTitle", geo["px"], y0 + H - 0.26, geo["pw"], 0.24, f"**{c['x_title']}**",
                      size=S.size["label"], color="grey_dark", align="c")
    if c.get("y_title"):
        prims.textbox(g.shapes, S, f"{name}_YTitle", x0, geo["py"], 0.28, geo["ph"], f"**{c['y_title']}**",
                      size=S.size["label"], color="grey_dark", align="c", anchor="ctr", vert="vert270")
    q = c.get("quadrants")
    if q:
        qg = prims.group(g.shapes, f"{name}_Quadrants")
        qx, _ = charts.xy_to_slide(geo, q["x"], geo["y_min"])
        _, qy = charts.xy_to_slide(geo, geo["x_min"], q["y"])
        prims.line(qg.shapes, S, f"{name}_QuadX", qx, geo["py"], qx, geo["py"] + geo["ph"], color="grey_soft",
                   width=S.hair, dash="dash")
        prims.line(qg.shapes, S, f"{name}_QuadY", geo["px"], qy, geo["px"] + geo["pw"], qy, color="grey_soft",
                   width=S.hair, dash="dash")
        labels = q.get("labels", [])  # TL, TR, BL, BR
        boxes = [(geo["px"] + 0.08, geo["py"] + 0.05, "l", "t"), (geo["px"] + geo["pw"] - 2.58, geo["py"] + 0.05, "r", "t"),
                 (geo["px"] + 0.08, geo["py"] + geo["ph"] - 0.3, "l", "b"),
                 (geo["px"] + geo["pw"] - 2.58, geo["py"] + geo["ph"] - 0.3, "r", "b")]
        for k, lab in enumerate(labels[:4]):
            if not lab:
                continue
            bx, by, al, an = boxes[k]
            hl = isinstance(lab, dict) and lab.get("highlight")
            text = lab["text"] if isinstance(lab, dict) else lab
            prims.textbox(qg.shapes, S, f"{name}_QuadLabel{k + 1}", bx, by, 2.5, 0.25, text, size=S.size["label"],
                          color="accent" if hl else "grey_mid", bold=True, align=al, anchor=an)
    _takeaways(sh, S, c, x0 + cw + 0.4, y0, pw_, H)


def small_multiples(deck, slide, c):
    """Grid of mini charts on one shared scale."""
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    panels = c["panels"]
    n = len(panels)
    ncol = c.get("columns", min(4, n))
    nrow = math.ceil(n / ncol)
    gapx, gapy = 0.35, 0.3
    pw = (W - gapx * (ncol - 1)) / ncol
    ph = (H - gapy * (nrow - 1)) / nrow
    kind = c.get("kind", "column")
    allv = [float(v) for p in panels for v in p["values"] if v is not None]
    ymax = c.get("y_max", max(allv))
    ymin = c.get("y_min", min(0.0, min(allv)))
    g = prims.group(sh, "SmallMultiples")
    for k, p in enumerate(panels):
        px = x0 + (k % ncol) * (pw + gapx)
        py = y0 + (k // ncol) * (ph + gapy)
        pg = prims.group(g.shapes, f"Multiple_{_slug(p['title'])}")
        foc = p.get("focus")
        prims.textbox(pg.shapes, S, f"Multiple_{_slug(p['title'])}_Title", px, py, pw, 0.28, p["title"],
                      size=S.size["label"] + 1, color="accent" if foc else "navy", bold=True)
        col = "accent" if foc else ("navy" if not any(q.get("focus") for q in panels) else "data_grey")
        spec = dict(kind=kind, categories=c["categories"], series=[dict(name=p["title"], values=p["values"], color=col)],
                    number_format=c.get("number_format", "#,##0"), labels=c.get("labels", kind != "line"),
                    legend="none", y_min=ymin, y_max=ymax * (1.18 if kind != "line" else 1.05), font_size=S.size["label"] - 1)
        charts.add_chart(pg.shapes, S, f"Multiple_{_slug(p['title'])}_Plot", px, py + 0.3, pw, ph - 0.3, spec)


def s_curve(deck, slide, c):
    """Adoption S-curve: smoothed native line with phase bands."""
    phases = c.get("phases", [])
    anns = []
    for k, ph in enumerate(phases):
        anns.append(dict(type="band", **{"from": ph["from"], "to": ph["to"]}, label=ph["label"],
                         fill="accent_tint" if ph.get("current") else ("grey_bg" if k % 2 == 0 else "white"),
                         label_color="accent" if ph.get("current") else "grey_dark"))
    anns += c.get("annotations", [])
    spec = dict(kind="line", categories=c["categories"], smooth=True, labels=False, legend="none",
                series=[dict(name=c.get("series_name", "Adoption"), values=c["values"], color="navy")],
                number_format=c.get("number_format", "0%"), annotations=anns, value_axis=c.get("value_axis", True),
                y_min=0)
    from .archetypes import chart_takeaway
    chart_takeaway(deck, slide, c, chart_spec=spec)


# ====================================================================== tech diagrams

def flywheel(deck, slide, c):
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    tk, pw_, cw = _takeaway_split(S, c, W)
    nodes = c["nodes"]
    n = len(nodes)
    D = min(H, cw) - 0.1
    R = D / 2 - 0.55
    cx = x0 + cw / 2
    card_w = min(2.4, R * 1.1)
    text_w = card_w - 0.22 - (0.36 if any(nd.get("icon") for nd in nodes) else 0)
    def _node_paras(nd, foc=False):
        p = [dict(text=nd["title"], bold=True, size=S.size["label"] + 1, color="white" if foc else "navy", space_after=1)]
        if nd.get("text"):
            p.append(dict(text=nd["text"], size=S.size["label"] - 1, color="white" if foc else "grey_dark"))
        return p
    card_h = max(0.58, max(prims.measure_paras(S, _node_paras(nd), text_w) for nd in nodes) + 0.24)
    cy = y0 + card_h / 2 + R  # top card flush with the content top, so it aligns with neighbours
    g = prims.group(sh, "Flywheel")
    prims.box(g.shapes, S, "Flywheel_Ring", cx - R, cy - R, 2 * R, 2 * R, shape="ellipse", fill=None,
              line="grey_light", line_w=2.25)
    hub = R * 0.9
    hub_size = S.size["body"]
    while hub_size > S.size["label"] and max(fit.text_width_in(w_, hub_size, True)
                                             for w_ in str(c.get("center", "x")).split()) > (hub - 0.1) * 0.7:
        hub_size -= 1
    prims.box(g.shapes, S, "Flywheel_Hub", cx - hub / 2, cy - hub / 2, hub, hub, shape="ellipse", fill="navy",
              paras=c.get("center", ""), size=hub_size, color="white", bold=True, inset=(0.05, 0.05, 0.05, 0.05))
    for k, nd in enumerate(nodes):
        ang = -math.pi / 2 + 2 * math.pi * k / n
        nx, ny = cx + R * math.cos(ang), cy + R * math.sin(ang)
        ng = prims.group(g.shapes, f"Flywheel_Node{k + 1}")
        foc = nd.get("highlight")
        prims.box(ng.shapes, S, f"Flywheel_Node{k + 1}_Card", nx - card_w / 2, ny - card_h / 2, card_w, card_h,
                  fill="accent" if foc else "white", line=None if foc else "grey_light", card=True)
        tx = nx - card_w / 2 + 0.12
        if nd.get("icon"):
            prims.icon(ng.shapes, S, f"Flywheel_Node{k + 1}_Icon", nd["icon"], tx, ny - card_h / 2 + 0.12, 0.26,
                       color="white" if foc else "accent")
            tx += 0.36
        paras = _node_paras(nd, foc)
        prims.textbox(ng.shapes, S, f"Flywheel_Node{k + 1}_Text", tx, ny - card_h / 2 + 0.08,
                      nx + card_w / 2 - 0.1 - tx, card_h - 0.14, paras, anchor="ctr")
        # direction arrow on the ring, midway to the next node
        am = ang + math.pi / n
        ax, ay = cx + R * math.cos(am), cy + R * math.sin(am)
        a = 0.2
        arr = prims.box(g.shapes, S, f"Flywheel_Arrow{k + 1}", ax - a / 2, ay - a / 2, a, a, shape="triangle",
                        fill="accent")
        arr.rotation = math.degrees(am) + 180  # triangle points up at 0 deg; tangent direction clockwise
    _takeaways(sh, S, c, x0 + cw + 0.4, y0, pw_, H)


def stack(deck, slide, c):
    """Layered architecture: one band per layer, components as tiles."""
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    layers = c["layers"]
    n = len(layers)
    gap = 0.12
    lh = min(1.0, (H - gap * (n - 1)) / n)
    lab_w = c.get("label_width", 2.3)
    g = prims.group(sh, "Stack")
    for k, ly in enumerate(layers):
        yy = y0 + k * (lh + gap)
        lg = prims.group(g.shapes, f"Stack_{_slug(ly['name'])}")
        foc = ly.get("highlight")
        prims.box(lg.shapes, S, f"Stack_{_slug(ly['name'])}_Band", x0, yy, W, lh,
                  fill="accent_tint" if foc else "grey_bg", card=True)
        paras = [dict(text=ly["name"], bold=True, color="accent" if foc else "navy", size=S.size["body"], space_after=1)]
        if ly.get("text"):
            paras.append(dict(text=ly["text"], size=S.size["label"], color="grey_dark"))
        tx = x0 + 0.15
        if ly.get("icon"):
            prims.icon(lg.shapes, S, f"Stack_{_slug(ly['name'])}_Icon", ly["icon"], tx, yy + lh / 2 - 0.15, 0.3,
                       color="accent" if foc else "navy")
            tx += 0.42
        prims.textbox(lg.shapes, S, f"Stack_{_slug(ly['name'])}_Label", tx, yy + 0.05, x0 + lab_w - tx, lh - 0.1,
                      paras, anchor="ctr")
        items = ly.get("items", [])
        if items:
            ix = x0 + lab_w + 0.1
            iw_total = W - lab_w - 0.25
            m = len(items)
            igap = 0.1
            iw = (iw_total - igap * (m - 1)) / m
            for j, it in enumerate(items):
                prims.box(lg.shapes, S, f"Stack_{_slug(ly['name'])}_Item{j + 1}", ix + j * (iw + igap), yy + 0.14, iw,
                          lh - 0.28, fill="white", line="accent" if foc else None, line_w=0.75, paras=it,
                          size=S.size["label"], color="ink", card=True, inset=(0.06, 0.02, 0.06, 0.02))


def market_map(deck, slide, c):
    """Categories as tiles, players as text pills (no logos: logos are third-party trademarks)."""
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    cats = c["categories"]
    n = len(cats)
    ncol = c.get("columns", 4 if n > 6 else min(3, n))
    nrow = math.ceil(n / ncol)
    gap = 0.2
    tw = (W - gap * (ncol - 1)) / ncol
    th = (H - gap * (nrow - 1)) / nrow
    size = S.size["label"]
    pill_h = size * 1.3 / 72 + 0.1
    g = prims.group(sh, "MarketMap")
    for k, cat in enumerate(cats):
        tx = x0 + (k % ncol) * (tw + gap)
        ty = y0 + (k // ncol) * (th + gap)
        cg = prims.group(g.shapes, f"MarketMap_{_slug(cat['name'])}")
        prims.box(cg.shapes, S, f"MarketMap_{_slug(cat['name'])}_Tile", tx, ty, tw, th, fill="grey_bg", card=True)
        prims.textbox(cg.shapes, S, f"MarketMap_{_slug(cat['name'])}_Title", tx + 0.14, ty + 0.1, tw - 0.28, 0.28,
                      cat["name"], size=S.size["label"] + 1, color="navy", bold=True)
        px, py = tx + 0.14, ty + 0.46
        hl = set(cat.get("highlight", []))
        for j, comp in enumerate(cat.get("players", [])):
            pw = fit.text_width_in(comp, size, comp in hl) + 0.22
            if px + pw > tx + tw - 0.14:
                px = tx + 0.14
                py += pill_h + 0.08
            if py + pill_h > ty + th - 0.06:
                break  # tile full; the validator flags nothing, so keep player lists short
            prims.box(cg.shapes, S, f"MarketMap_{_slug(cat['name'])}_Player{j + 1}", px, py, pw, pill_h,
                      shape="rounded", adj={"adj": 50000}, fill="accent" if comp in hl else "white",
                      line=None if comp in hl else "grey_light", paras=comp, size=size,
                      color="white" if comp in hl else "ink", bold=comp in hl, inset=(0.05, 0, 0.05, 0))
            px += pw + 0.08


def funnel(deck, slide, c):
    """Proportional funnel: segment widths follow the values; conversion shown between stages."""
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    tk, pw_, cw = _takeaway_split(S, c, W)
    st = c["stages"]
    n = len(st)
    pyf = charts._py_fmt(c.get("number_format", "#,##0"))
    lab_w = max(fit.text_width_in(s["label"], S.size["body"], True) for s in st) + 0.3
    val_w = 2.2
    fx, fw = x0 + lab_w, cw - lab_w - val_w
    gap = 0.06
    sh_h = (H - gap * (n - 1)) / n
    vmax = max(float(s["value"]) for s in st)
    minf = 0.08
    # square-root scale: honest ordering, but late stages stay readable next to a large top
    widths = [fw * max(minf, (float(s["value"]) / vmax) ** 0.5) for s in st]
    g = prims.group(sh, "Funnel")
    cxm = fx + fw / 2
    for k, s in enumerate(st):
        yy = y0 + k * (sh_h + gap)
        wt = widths[k]
        wb = widths[k + 1] if k + 1 < n else widths[k] * 0.85
        foc = s.get("highlight")
        sg = prims.group(g.shapes, f"Funnel_Stage{k + 1}")
        pts = [["M", (fw - wt) / 2, 0], ["L", (fw + wt) / 2, 0], ["L", (fw + wb) / 2, 1], ["L", (fw - wb) / 2, 1], ["Z"]]
        prims.freeform(sg.shapes, S, f"Funnel_Stage{k + 1}_Shape", fx, yy, fw, sh_h, [pts], fw, 1,
                       fill="accent" if foc else ("navy" if k == 0 else ("blue" if k < n - 1 else "navy")))
        prims.textbox(sg.shapes, S, f"Funnel_Stage{k + 1}_Label", x0, yy, lab_w - 0.2, sh_h, s["label"],
                      size=S.size["body"], color="accent" if foc else "navy", bold=True, anchor="ctr", align="r")
        vt = [dict(text=pyf.format(float(s["value"])), bold=True, size=S.size["header"], space_after=0)]
        if k > 0:
            conv = float(s["value"]) / float(st[k - 1]["value"]) * 100
            vt.append(dict(text=s.get("note") or f"{conv:.0f}% of previous stage", size=S.size["label"],
                           color="grey_dark"))
        elif s.get("note"):
            vt.append(dict(text=s["note"], size=S.size["label"], color="grey_dark"))
        prims.textbox(sg.shapes, S, f"Funnel_Stage{k + 1}_Value", fx + fw + 0.2, yy, val_w - 0.2, sh_h, vt,
                      color="ink", anchor="ctr")
    _takeaways(sh, S, c, x0 + cw + 0.4, y0, pw_, H)


def eras(deck, slide, c):
    """Eras timeline: proportional era blocks on a dated axis, milestones above."""
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    er = c["eras"]
    t0 = float(c.get("start", er[0]["start"]))
    t1 = float(c.get("end", er[-1]["end"]))
    X = lambda t: x0 + (float(t) - t0) / (t1 - t0) * W  # noqa: E731
    ms = c.get("milestones", [])
    band_y = y0 + (1.25 if ms else 0.2)
    band_h = 0.62
    g = prims.group(sh, "Eras")
    for k, e in enumerate(er):
        ex, ew = X(e["start"]), X(e["end"]) - X(e["start"])
        foc = e.get("highlight")
        eg = prims.group(g.shapes, f"Eras_{_slug(e['label'])}")
        fill = "accent" if foc else ("navy" if k % 2 == 0 else "blue")
        bsize = S.size["body"]
        while bsize > S.size["label"] - 1 and max(fit.text_width_in(w_, bsize, True) for w_ in e["label"].split()) > ew - 0.26:
            bsize -= 1
        prims.box(eg.shapes, S, f"Eras_{_slug(e['label'])}_Band", ex + 0.02, band_y, ew - 0.04, band_h, fill=fill,
                  paras=e["label"], size=bsize, color="white", bold=True, align="l", card=True,
                  inset=(0.12, 0.02, 0.08, 0.02))
        if e.get("text"):
            prims.textbox(eg.shapes, S, f"Eras_{_slug(e['label'])}_Text", ex + 0.02, band_y + band_h + 0.45,
                          ew - 0.14, y0 + H - band_y - band_h - 0.45,
                          [dict(text=t, bullet=True) for t in (e["text"] if isinstance(e["text"], list) else [e["text"]])],
                          size=S.size["label"] + 1, color="ink")
    ag = prims.group(g.shapes, "Eras_Axis")
    ticks = c.get("ticks") or sorted({float(e["start"]) for e in er} | {t1})
    for k, t in enumerate(ticks):
        tx = X(t)
        prims.line(ag.shapes, S, f"Eras_Tick{k + 1}", tx, band_y + band_h + 0.02, tx, band_y + band_h + 0.12,
                   color="grey_mid", width=S.hair)
        lab = f"{int(t)}" if float(t).is_integer() else f"{t}"
        lw = fit.text_width_in(lab, S.size["label"]) + 0.1
        lx = min(max(tx - lw / 2, x0), x0 + W - lw)
        prims.textbox(ag.shapes, S, f"Eras_TickLabel{k + 1}", lx, band_y + band_h + 0.13, lw, 0.22, lab,
                      size=S.size["label"], color="grey_dark", align="c")
    if ms:
        mg = prims.group(g.shapes, "Eras_Milestones")
        tiers = [y0 + 0.05, y0 + 0.5]
        tier_end = [-1e9, -1e9]
        for k, m in enumerate(sorted(ms, key=lambda m: float(m["at"]))):
            mx = X(m["at"])
            lw = max(fit.text_width_in(m["label"], S.size["label"] - 1), fit.text_width_in(str(m.get("date", "")),
                     S.size["label"] - 1, True)) + 0.15
            lx = min(max(mx - 0.05, x0), x0 + W - lw)
            t = 0 if lx > tier_end[0] + 0.1 else (1 if lx > tier_end[1] + 0.1 else (0 if tier_end[0] < tier_end[1] else 1))
            tier_end[t] = lx + lw
            ty = tiers[t]
            prims.line(mg.shapes, S, f"Eras_Milestone{k + 1}_Stem", mx, ty + 0.36, mx, band_y, color="grey_soft",
                       width=S.hair)
            prims.box(mg.shapes, S, f"Eras_Milestone{k + 1}_Dot", mx - 0.06, band_y - 0.13, 0.12, 0.12,
                      shape="ellipse", fill="accent")
            text = [dict(text=str(m.get("date", m["at"])), bold=True, color="accent", size=S.size["label"] - 1,
                         space_after=0), dict(text=m["label"], size=S.size["label"] - 1, color="ink")]
            prims.textbox(mg.shapes, S, f"Eras_Milestone{k + 1}_Label", lx, ty, lw, 0.4, text)


def comparison(deck, slide, c):
    """Feature comparison with native check / cross / partial icons; 'us' column highlighted."""
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    opts = c["options"]
    feats = c["features"]
    us = c.get("highlight", opts[0])
    lab_w = c.get("label_width", 4.0)
    ow = (W - lab_w) / len(opts)
    widths = [lab_w] + [ow] * len(opts)
    head = [""] + [dict(text=o, align="c", fill="accent" if o == us else None, color="white" if o == us else "navy")
                   for o in opts]
    rows = [head]
    marks = []
    for f in feats:
        r = [f["name"]]
        mr = []
        for o, v in zip(opts, f["values"]):
            txt = v if isinstance(v, str) and v not in ("yes", "no", "partial") else ""
            r.append(dict(text=txt, align="c", fill="accent_tint" if o == us else None))
            mr.append(None if txt else ({True: "yes", False: "no"}.get(v, v)))
        rows.append(r)
        marks.append(mr)
    gf, tops, heights = tables.add_table(sh, S, "Comparison", x0, y0, widths, rows, min_row_h=0.42,
                                         fill_to=min(H - 0.4, 0.5 + 0.62 * len(feats)), max_row_h=0.62)
    og = prims.group(sh, "Comparison_Marks")
    icons = {"yes": ("check", "accent"), "no": ("x", "grey_soft"), "partial": ("minus", "grey_dark")}
    for ri, mr in enumerate(marks):
        for ci, m in enumerate(mr):
            if not m:
                continue
            key, col = icons[m]
            d = 0.24
            cx = x0 + lab_w + ci * ow + ow / 2
            cy = tops[ri + 1] + heights[ri + 1] / 2
            prims.icon(og.shapes, S, f"Comparison_Mark_R{ri + 1}C{ci + 1}", key, cx - d / 2, cy - d / 2, d,
                       color=col if not (opts[ci] == us and m == "yes") else "accent")
    if c.get("legend", True):
        lg = prims.group(sh, "Comparison_Legend")
        lx = x0
        ly = _bottom_of(tops, heights) + 0.18
        for k, (key, lab) in enumerate((("yes", "Full"), ("partial", "Partial"), ("no", "None"))):
            ic, col = icons[key]
            prims.icon(lg.shapes, S, f"Comparison_Legend_Icon{k + 1}", ic, lx, ly, 0.18, color=col)
            lw = fit.text_width_in(lab, S.size["label"]) + 0.1
            prims.textbox(lg.shapes, S, f"Comparison_Legend_Label{k + 1}", lx + 0.24, ly - 0.02, lw, 0.22, lab,
                          size=S.size["label"], color="grey_dark", anchor="ctr")
            lx += 0.24 + lw + 0.3


def product_frame(deck, slide, c):
    """Browser or phone frame built from native shapes with a screenshot slot."""
    S = deck.S
    x0, y0, W, H = _area(S)
    sh = slide.shapes
    tk = c.get("takeaways") or c.get("callouts")
    frame = c.get("frame", "browser")
    g = prims.group(sh, "ProductFrame")
    if frame == "phone":
        fh = H
        fw = fh * 0.49
        fx = x0 + (W - (4.4 if tk else 0) - fw) / 2
        fy = y0
        prims.box(g.shapes, S, "ProductFrame_Body", fx, fy, fw, fh, shape="rounded", adj={"adj": 12000},
                  fill="grey_900", line=None)
        sx, sy, sw, shh = fx + 0.1, fy + 0.1, fw - 0.2, fh - 0.2
        notch_w = fw * 0.32
        screen_adj = {"adj": 9000}
    else:
        fw = W - (4.4 if tk else 0)
        fh = min(H, fw * 0.62)
        fx, fy = x0, y0
        prims.box(g.shapes, S, "ProductFrame_Body", fx, fy, fw, fh, fill="white", line="grey_light", line_w=1.0,
                  card=True)
        prims.box(g.shapes, S, "ProductFrame_Bar", fx, fy, fw, 0.34, fill="grey_bg", line=None)
        for k, col in enumerate(("C8373B", "F0A202", "17663F")):
            prims.box(g.shapes, S, f"ProductFrame_Dot{k + 1}", fx + 0.14 + k * 0.18, fy + 0.11, 0.12, 0.12,
                      shape="ellipse", fill=col)
        prims.box(g.shapes, S, "ProductFrame_Url", fx + 0.9, fy + 0.07, min(4.5, fw - 1.2), 0.2, shape="rounded",
                  adj={"adj": 50000}, fill="white", line=None, paras=c.get("url", ""), size=S.size["label"] - 1,
                  color="grey_mid", align="l", inset=(0.1, 0, 0.05, 0))
        sx, sy, sw, shh = fx + 0.01, fy + 0.35, fw - 0.02, fh - 0.36
        screen_adj = None
    img = c.get("image")
    if img and not os.path.isabs(img):
        img = os.path.join(getattr(deck, "base_dir", "."), img)
    if img and os.path.exists(img):
        from PIL import Image
        with Image.open(img) as im:
            iw, ih = im.size
        pic = g.shapes.add_picture(img, Inches(sx), Inches(sy), Inches(sw), Inches(shh))
        pic.name = "Image_Screenshot"
        # crop to fill the slot without distortion
        r_slot, r_img = sw / shh, iw / ih
        if r_img > r_slot:
            cut = (1 - r_slot / r_img) / 2
            pic.crop_left = pic.crop_right = cut
        else:
            pic.crop_bottom = 1 - r_img / r_slot
    else:
        prims.box(g.shapes, S, "ProductFrame_Screen", sx, sy, sw, shh, shape="rounded" if screen_adj else "rect",
                  adj=screen_adj, fill="grey_bg", line=None, paras="Screenshot", size=S.size["body"], color="grey_mid")
    if frame == "phone":
        prims.box(g.shapes, S, "ProductFrame_Notch", fx + (fw - notch_w) / 2, fy + 0.14, notch_w, 0.16,
                  shape="rounded", adj={"adj": 50000}, fill="grey_900", line=None)
    if tk:
        px = x0 + W - 4.0
        if c.get("callouts"):
            cg = prims.group(sh, "Callouts")
            yy = y0
            for k, co in enumerate(c["callouts"]):
                prims.box(cg.shapes, S, f"Callout{k + 1}_Num", px, yy, 0.3, 0.3, fill="accent", paras=str(k + 1),
                          size=S.size["label"], color="white", bold=True, inset=(0, 0, 0, 0), card=True)
                paras = [dict(text=co["title"], bold=True, color="navy", space_after=2)]
                if co.get("text"):
                    paras.append(dict(text=co["text"], color="grey_dark", size=S.size["label"] + 1))
                need = prims.measure_paras(S, paras, 3.5)
                prims.textbox(cg.shapes, S, f"Callout{k + 1}_Text", px + 0.45, yy, 3.55, need + 0.05, paras)
                yy += max(0.45, need) + 0.3
        else:
            _panel(sh, S, "Takeaways", px, y0, 4.0, H, c.get("takeaway_title"), c["takeaways"], fill=None)


# ====================================================================== live mode: hero slides

def _ink(deck):
    return ("white", "grey_soft", "sky") if deck.dark else ("navy", "grey_dark", "accent")


def big_number(deck, slide, c):
    S = deck.S
    G = S.grid
    main, muted, acc = _ink(deck)
    g = prims.group(slide.shapes, "BigNumber")
    hero = c.get("size", S.size["hero"])
    nh = hero * 1.15 / 72
    top = 1.55
    if c.get("kicker"):
        prims.textbox(g.shapes, S, "BigNumber_Kicker", G.ml, top - 0.5, 10, 0.35, c["kicker"], size=S.size["header"],
                      color=muted, bold=True)
    prims.textbox(g.shapes, S, "BigNumber_Value", G.ml - 0.04, top, G.content_w, nh, c["value"], size=hero,
                  color=c.get("color", acc), bold=True, anchor="b", line_spacing=0.9)
    prims.textbox(g.shapes, S, "BigNumber_Label", G.ml, top + nh + 0.15, 9.5, 1.2, c["label"],
                  size=S.size["title"] + 4, color=main, font=S.title_font, line_spacing=0.95)
    if c.get("context"):
        prims.textbox(g.shapes, S, "BigNumber_Context", G.ml, top + nh + 1.35, 9.5, 1.2, c["context"],
                      size=S.size["body"], color=muted)


def quote(deck, slide, c):
    S = deck.S
    G = S.grid
    main, muted, acc = _ink(deck)
    g = prims.group(slide.shapes, "Quote")
    prims.textbox(g.shapes, S, "Quote_Mark", G.ml - 0.05, 0.55, 1.5, 2.1, "“", size=150, color=acc,
                  font=S.title_font, line_spacing=0.8)
    q = S.size["quote"]
    need = prims.measure_paras(S, c["text"], 10.6, size=q, font=S.title_font, line_spacing=1.05)
    prims.textbox(g.shapes, S, "Quote_Text", G.ml + 0.9, 2.1, 10.6, need + 0.1, c["text"], size=q, color=main,
                  font=S.title_font, line_spacing=1.05)
    attr = [dict(text=c.get("who", ""), bold=True, color=main, space_after=1)]
    if c.get("role"):
        attr.append(dict(text=c["role"], color=muted))
    prims.textbox(g.shapes, S, "Quote_Attribution", G.ml + 0.9, 2.1 + need + 0.35, 8, 0.7, attr,
                  size=S.size["body"])


def opener(deck, slide, c):
    """Section opener with an oversized numeral (Arial: Georgia's numerals are old-style)."""
    S = deck.S
    G = S.grid
    main, muted, acc = _ink(deck)
    g = prims.group(slide.shapes, "Opener")
    num = c.get("number")
    if num is not None:
        prims.textbox(g.shapes, S, "Opener_Number", G.ml - 0.06, 1.2, 4, 2.0, f"{int(num):02d}" if str(num).isdigit()
                      else str(num), size=140, color=acc, bold=True, anchor="b", line_spacing=0.85)
    prims.textbox(g.shapes, S, "Opener_Title", G.ml, 3.45, 10.5, 1.3, c["title"], size=40, color=main,
                  font=S.title_font, line_spacing=0.95)
    if c.get("subtitle"):
        prims.textbox(g.shapes, S, "Opener_Subtitle", G.ml, 4.85, 10.5, 0.9, c["subtitle"], size=S.size["body"] + 2,
                      color=muted)


REGISTRY2 = {
    "slope": slope, "dot_plot": dot_plot, "marimekko": marimekko, "bubble": bubble,
    "small_multiples": small_multiples, "s_curve": s_curve,
    "flywheel": flywheel, "stack": stack, "market_map": market_map, "funnel": funnel, "eras": eras,
    "comparison": comparison, "product_frame": product_frame,
    "big_number": big_number, "quote": quote, "opener": opener,
}
FRAME_FREE2 = {"big_number", "quote", "opener"}
