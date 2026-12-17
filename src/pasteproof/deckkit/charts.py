"""Native PowerPoint charts with every visible element formatted explicitly.

Each chart keeps its embedded workbook, so Edit Data works after pasting into
another file. Supported kinds: column, bar, stacked_column, stacked_bar,
stacked100_column, stacked100_bar, line, pie, doughnut, waterfall.
"""
from __future__ import annotations

from lxml import etree
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_TICK_LABEL_POSITION, XL_TICK_MARK
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from . import annot, fit
from .prims import sub
from .style import Style

KINDS = {
    "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
    "bar": XL_CHART_TYPE.BAR_CLUSTERED,
    "stacked_column": XL_CHART_TYPE.COLUMN_STACKED,
    "stacked_bar": XL_CHART_TYPE.BAR_STACKED,
    "stacked100_column": XL_CHART_TYPE.COLUMN_STACKED_100,
    "stacked100_bar": XL_CHART_TYPE.BAR_STACKED_100,
    "line": XL_CHART_TYPE.LINE_MARKERS,
    "pie": XL_CHART_TYPE.PIE,
    "doughnut": XL_CHART_TYPE.DOUGHNUT,
}


def _rgb(hexv):
    return RGBColor.from_string(hexv)


def _font(font, S: Style, size, color, bold=False):
    font.name = S.font
    font.size = Pt(size)
    font.bold = bold
    font.italic = False
    font.color.rgb = _rgb(color)


def _no_fill_spPr(parent, before_tags=()):
    """Insert <c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr> into parent."""
    old = parent.find(qn("c:spPr"))
    if old is not None:
        parent.remove(old)
    sp = etree.Element(qn("c:spPr"))
    sub(sp, "a:noFill")
    ln = sub(sp, "a:ln")
    sub(ln, "a:noFill")
    # place before the first sibling that must follow spPr
    for i, child in enumerate(parent):
        if etree.QName(child).localname in before_tags:
            parent.insert(i, sp)
            return sp
    parent.append(sp)
    return sp


def _clean_frame(chart):
    cs = chart._chartSpace
    _no_fill_spPr(cs, before_tags=("txPr", "externalData", "printSettings", "userShapes", "extLst"))
    pa = cs.find(qn("c:chart")).find(qn("c:plotArea"))
    _no_fill_spPr(pa, before_tags=("extLst",))
    rc = cs.find(qn("c:roundedCorners"))
    if rc is None:
        rc = etree.Element(qn("c:roundedCorners"))
        # roundedCorners sits after date1904/lang, before AlternateContent/style/clrMapOvr/pivotSource/protection/chart
        ch = cs.find(qn("c:chart"))
        cs.insert(list(cs).index(ch), rc)
    rc.set("val", "0")


def _series_fill(series, hexv):
    series.format.fill.solid()
    series.format.fill.fore_color.rgb = _rgb(hexv)
    series.format.line.fill.background()


def _axis_line(axis, S, color="grey_light", width=0.75):
    axis.format.line.color.rgb = _rgb(S.c(color))
    axis.format.line.width = Pt(width)


def add_chart(container, S: Style, name, x, y, w, h, spec: dict):
    """spec keys: kind, categories, series [{name, values, color?, labels?, label_pos?, dash?}],
    number_format, labels (bool), legend (auto|top|bottom|right|none),
    focus (categories for one series, or series names: everything else turns strategic grey),
    highlight (category -> colour, single series), value_axis (bool), gap_width, y_min/y_max,
    smooth (line), end_labels (line: series names at line ends instead of a legend),
    annotations [{type: cagr|delta|band|ref_line|callout, ...}] (see annot.py)."""
    kind = spec.get("kind", "column")
    if kind == "waterfall":
        return add_waterfall(container, S, name, x, y, w, h, spec)
    cats = [str(c) for c in spec["categories"]]
    series = spec["series"]
    if kind in ("bar", "stacked_bar", "stacked100_bar"):
        # bar charts plot bottom-up; reverse so the first category is on top
        cats = cats[::-1]
        series = [dict(s, values=list(s["values"])[::-1]) for s in series]
    cd = CategoryChartData(number_format=spec.get("number_format", "#,##0"))
    cd.categories = cats
    for s in series:
        cd.add_series(s["name"], [None if v is None else float(v) for v in s["values"]])
    gf = container.add_chart(KINDS[kind], Inches(x), Inches(y), Inches(w), Inches(h), cd)
    gf.name = name
    chart = gf.chart
    size = spec.get("font_size", S.size["chart"])
    ink, grey = S.c("ink"), S.c("grey_dark")
    _font(chart.font, S, size, ink)
    chart.has_title = False
    _clean_frame(chart)
    colors = [S.c(s["color"]) if s.get("color") else c for s, c in zip(series, S.series_colors(len(series)))]
    focus = [str(f) for f in (spec.get("focus") or [])]
    if focus and len(series) > 1:  # strategic grey across series
        fc = S.c(spec.get("focus_color", "accent"))
        colors = [fc if se["name"] in focus else S.c("data_grey") for se, c in zip(series, colors)]
    elif focus and kind == "line":  # one line: context grey, the named points in the accent
        colors = [S.c("data_grey")]
    plot = chart.plots[0]
    nfmt = spec.get("number_format", "#,##0")
    labels = spec.get("labels", True)
    stacked = kind.startswith("stacked")

    if kind in ("pie", "doughnut"):
        s0 = plot.series[0]
        pcolors = spec.get("colors") or S.series_colors(len(cats))
        for i, pt in enumerate(s0.points):
            pt.format.fill.solid()
            pt.format.fill.fore_color.rgb = _rgb(S.c(pcolors[i % len(pcolors)]))
            pt.format.line.color.rgb = _rgb(S.c("white"))
            pt.format.line.width = Pt(1.5)
        if labels:
            plot.has_data_labels = True
            dl = plot.data_labels
            _font(dl.font, S, size, ink)
            dl.number_format = spec.get("number_format", "0%")
            dl.number_format_is_linked = False
            dl.show_category_name = True
            dl.show_percentage = spec.get("show_percent", True)
            dl.show_value = not spec.get("show_percent", True)
            dl.position = XL_LABEL_POSITION.OUTSIDE_END if kind == "pie" else XL_LABEL_POSITION.CENTER
            if kind == "doughnut":
                _font(dl.font, S, size, S.c("white"), bold=True)
        chart.has_legend = False
        if kind == "doughnut":
            hole = chart._chartSpace.find(".//" + qn("c:holeSize"))
            if hole is not None:
                hole.set("val", str(spec.get("hole", 60)))
        return gf

    # category charts
    sd_list = series
    for idx, (s, col) in enumerate(zip(plot.series, colors)):
        if kind == "line":
            s.format.line.color.rgb = _rgb(col)
            s.format.line.width = Pt(2.25 if (not focus or sd_list[idx]["name"] in focus) else 1.5)
            s.smooth = bool(spec.get("smooth"))
            s.marker.style = 8  # circle
            s.marker.size = 6
            s.marker.format.fill.solid()
            s.marker.format.fill.fore_color.rgb = _rgb(col)
            s.marker.format.line.color.rgb = _rgb(col)
            if sd_list[idx].get("dash"):
                s.format.line.dash_style = MSO_LINE.DASH
        else:
            _series_fill(s, col)
    if focus and len(series) == 1 and kind == "line":
        fc = _rgb(S.c(spec.get("focus_color", "accent")))
        for i, c in enumerate(cats):
            if c in focus:
                mk = plot.series[0].points[i].marker
                mk.style = 8
                mk.size = 8
                mk.format.fill.solid()
                mk.format.fill.fore_color.rgb = fc
                mk.format.line.color.rgb = fc
    hl = dict(spec.get("highlight") or {})
    if focus and len(series) == 1 and kind != "line":
        # strategic grey within one series: context grey, message in accent
        s0 = plot.series[0]
        _series_fill(s0, S.c("data_grey"))
        for c in focus:
            hl.setdefault(c, spec.get("focus_color", "accent"))
    if hl and kind not in ("line",):
        s0 = plot.series[0]
        for i, c in enumerate(cats):
            if c in hl:
                pt = s0.points[i]
                pt.format.fill.solid()
                pt.format.fill.fore_color.rgb = _rgb(S.c(hl[c]))
                pt.format.line.fill.background()
    if kind != "line":
        plot.gap_width = spec.get("gap_width", 60 if not stacked else 50)
        if stacked:
            plot.overlap = 100

    if labels:
        # labels per series: a series can opt out with "labels": false,
        # line series can sit below the line with "label_pos": "below"
        light = (S.c("sky"), S.c("grey_light"), S.c("grey_bg"), S.c("accent_tint"))
        for s, sd, col in zip(plot.series, series, colors):
            if sd.get("labels") is False:
                continue
            sdl = s.data_labels
            sdl.show_value = True
            sdl.number_format = nfmt
            sdl.number_format_is_linked = False
            if stacked:
                _font(sdl.font, S, size, ink if col.upper() in light else S.c("white"))
                sdl.position = XL_LABEL_POSITION.CENTER
            elif kind == "line":
                _font(sdl.font, S, size, col if col.upper() not in light else ink, bold=bool(sd.get("label_bold")))
                sdl.position = XL_LABEL_POSITION.BELOW if sd.get("label_pos") == "below" else XL_LABEL_POSITION.ABOVE
            else:
                _font(sdl.font, S, size, ink)
                sdl.position = XL_LABEL_POSITION.OUTSIDE_END
                if focus and len(series) == 1:
                    for i, c in enumerate(cats):
                        if c in focus:
                            pdl = s.points[i].data_label
                            pdl.position = XL_LABEL_POSITION.OUTSIDE_END
                            tf = pdl.text_frame
                            v = sd["values"][i]
                            tf.text = _fmt_value(v, nfmt)
                            _font(tf.paragraphs[0].runs[0].font, S, size, S.c(spec.get("focus_color", "accent")), bold=True)

    va, ca = chart.value_axis, chart.category_axis
    va.has_major_gridlines = False
    va.has_minor_gridlines = False
    va.visible = bool(spec.get("value_axis", False))
    _font(va.tick_labels.font, S, size, grey)
    va.tick_labels.number_format = nfmt
    va.tick_labels.number_format_is_linked = False
    va.major_tick_mark = XL_TICK_MARK.NONE
    va.format.line.fill.background()
    if spec.get("y_min") is not None:
        va.minimum_scale = spec["y_min"]
    if spec.get("y_max") is not None:
        va.maximum_scale = spec["y_max"]
    _font(ca.tick_labels.font, S, size, ink)
    ca.major_tick_mark = XL_TICK_MARK.NONE
    ca.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    if spec.get("cat_axis_line", True):
        _axis_line(ca, S)
    else:
        ca.format.line.fill.background()

    leg = spec.get("legend", "auto")
    if leg == "auto":
        leg = "top" if len(series) > 1 and not spec.get("end_labels") else "none"
    if leg == "none":
        chart.has_legend = False
    else:
        chart.has_legend = True
        chart.legend.position = {"top": XL_LEGEND_POSITION.TOP, "bottom": XL_LEGEND_POSITION.BOTTOM,
                                 "right": XL_LEGEND_POSITION.RIGHT}[leg]
        chart.legend.include_in_layout = False
        _font(chart.legend.font, S, size, ink)

    # fixed plot area + axis limits -> deterministic geometry for annotations
    horizontal = kind in ("bar", "stacked_bar", "stacked100_bar")
    if kind.startswith("stacked100"):
        vmin, dmax = 0.0, 1.0
    elif stacked:
        tots = [sum(float(se["values"][i] or 0) for se in series) for i in range(len(cats))]
        vmin, dmax = min(0.0, min(tots)), max(tots)
    else:
        vals = [float(v) for se in series for v in se["values"] if v is not None]
        vmin, dmax = min(0.0, min(vals)), max(vals)
    if spec.get("y_min") is not None:
        vmin = float(spec["y_min"])
    anns = spec.get("annotations") or []
    lab_h = size * 1.25 / 72
    clear = (lab_h + 0.06) if (labels and not stacked) else 0.05
    pad_t = (0.34 if leg == "top" else 0.04) + (0.62 if any(a.get("type") == "cagr" for a in anns) else 0)
    pad_t += 0.3 if any(a.get("type") in ("band", "callout") for a in anns) else 0
    pad_r = 0.05
    if spec.get("end_labels") and kind == "line":
        last = len(cats) - 1
        pad_r = max(fit.text_width_in(f"{se['name']}  {_fmt_value(se['values'][last], nfmt)}", S.size["label"], True)
                    for se in series) + 0.3
    if any(a.get("type") == "delta" for a in anns):
        pad_r = max(pad_r, 0.95)
    refs = [a for a in anns if a.get("type") == "ref_line" and a.get("label")]
    if refs and kind not in ("bar", "stacked_bar", "stacked100_bar"):
        pad_r = max(pad_r, min(1.6, max(fit.text_width_in(a["label"], S.size["label"], True) for a in refs) + 0.12) + 0.2)
    pad_l_override, pad_r_override = spec.get("pad_l"), spec.get("pad_r")
    if pad_r_override is not None:
        pad_r = pad_r_override
    if horizontal:
        maxlab = max(fit.text_width_in(c, size) for c in cats)
        pad_l = min(w * 0.4, maxlab + 0.15)
        pad_b = 0.05
        vlab = max(fit.text_width_in(_fmt_value(v, nfmt), size) for se in series for v in se["values"] if v is not None)
        pad_r = max(pad_r, (vlab + 0.12) if (labels and not stacked) else 0.05)
        pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
        vmax = spec.get("y_max") or (dmax if stacked or not labels else dmax)
    else:
        pad_l = pad_l_override if pad_l_override is not None else (0.55 if spec.get("value_axis") else 0.05)
        slot = (w - pad_l - pad_r) / len(cats)
        lines = max(fit.wrap_lines([(c, False)], size, slot * 0.92) for c in cats)
        pad_b = lines * size * 1.2 / 72 + 0.12
        pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
        if spec.get("y_max") is not None:
            vmax = float(spec["y_max"])
        elif kind.startswith("stacked100"):
            vmax = 1.0
        else:
            # headroom so the tallest label stays inside the frame
            vmax = vmin + (dmax - vmin) / max(0.5, 1 - clear / ph)
    if spec.get("value_axis") and spec.get("y_max") is None and not kind.startswith("stacked100"):
        vmax = annot.nice_max(vmax)
    va.minimum_scale = vmin
    va.maximum_scale = vmax
    annot.set_manual_layout(chart, pad_l / w, pad_t / h, pw / w, ph / h)
    if kind == "line":
        annot.set_cross_between(chart, "between")
    geom = annot.Geometry(kind, cats, series, x + pad_l, y + pad_t, pw, ph, vmin, vmax,
                          gap_width=spec.get("gap_width", 60 if not stacked else 50), horizontal=horizontal,
                          stacked=stacked)
    gf.geom = geom
    if spec.get("end_labels") and kind == "line":
        annot.end_labels(container, S, name, geom, colors, show_value=spec.get("end_values", True),
                         nfmt=_py_fmt(nfmt))
    if anns:
        annot.draw(container, S, name, geom, anns, chart_el=gf._element)
    return gf


def _py_fmt(nfmt):
    if "%" in nfmt:
        d = nfmt.split(".")[1].count("0") if "." in nfmt else 0
        return "{:." + str(d) + "%}"
    d = nfmt.split(".")[1].count("0") if "." in nfmt else 0
    return "{:,." + str(d) + "f}"


def _fmt_value(v, nfmt):
    if v is None:
        return ""
    return _py_fmt(nfmt).format(float(v))


def add_waterfall(container, S: Style, name, x, y, w, h, spec: dict):
    """Waterfall as a native stacked column: invisible base + coloured step + invisible label carrier.
    spec: steps [{label, value, total?: bool, color?}], number_format, decimals.
    Running total must stay >= 0."""
    steps = spec["steps"]
    cats, base, step, carrier, label_txt, colors = [], [], [], [], [], []
    running = 0.0
    vals = []
    for st in steps:
        v = float(st["value"])
        if st.get("total"):
            b, height = 0.0, v
            running = v
            vals.append(v)
        else:
            before, after = running, running + v
            b, height = min(before, after), abs(v)
            running = after
            vals.append(max(before, after))
        if b < 0:
            raise ValueError("waterfall: running total went below zero; not supported")
        cats.append(str(st["label"]))
        base.append(b)
        step.append(height)
    vmax = max(vals) if vals else 1.0
    axis_min = spec.get("axis_min") or 0.0
    pad = (vmax - axis_min) * 0.09
    fmt = spec.get("label_format", "{:,.1f}")
    for st in steps:
        v = float(st["value"])
        if st.get("total"):
            label_txt.append(fmt.format(v))
            colors.append(S.c(st.get("color", "navy")))
        else:
            sign = "+" if v >= 0 else "–"
            label_txt.append(sign + fmt.format(abs(v)))
            colors.append(S.c(st.get("color", "blue" if v >= 0 else "red")))
        carrier.append(pad)
    cd = CategoryChartData(number_format="General")
    cd.categories = cats
    cd.add_series("Base", base)
    cd.add_series(spec.get("series_name", "Value"), step)
    cd.add_series("Label", carrier)
    gf = container.add_chart(XL_CHART_TYPE.COLUMN_STACKED, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    gf.name = name
    chart = gf.chart
    size = spec.get("font_size", S.size["chart"])
    ink = S.c("ink")
    _font(chart.font, S, size, ink)
    chart.has_title = False
    chart.has_legend = False
    _clean_frame(chart)
    plot = chart.plots[0]
    plot.gap_width = spec.get("gap_width", 40)
    plot.overlap = 100
    s_base, s_step, s_lab = plot.series
    for s in (s_base, s_lab):
        s.format.fill.background()
        s.format.line.fill.background()
    for i, pt in enumerate(s_step.points):
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = _rgb(colors[i])
        pt.format.line.fill.background()
    for i, pt in enumerate(s_lab.points):
        dl = pt.data_label
        dl.position = XL_LABEL_POSITION.INSIDE_BASE
        tf = dl.text_frame
        tf.text = label_txt[i]
        r = tf.paragraphs[0].runs[0]
        _font(r.font, S, size, ink, bold=bool(steps[i].get("total")))
    va, ca = chart.value_axis, chart.category_axis
    va.visible = False
    va.has_major_gridlines = False
    va.minimum_scale = axis_min
    _font(va.tick_labels.font, S, size, S.c("grey_dark"))
    va.format.line.fill.background()
    ca.major_tick_mark = XL_TICK_MARK.NONE
    _font(ca.tick_labels.font, S, size, ink)
    _axis_line(ca, S)
    return gf


def add_xy(container, S: Style, name, x, y, w, h, spec: dict):
    """Native scatter or bubble chart with fixed axes and plot area.
    spec: kind scatter|bubble, points [{label, x, y, size?, focus?}], x_min/x_max/y_min/y_max,
    x_format/y_format, bubble_scale (default 60), labels (default True).
    Returns the graphic frame with .geom (px, py, pw, ph, x_min, x_max, y_min, y_max)."""
    from pptx.chart.data import BubbleChartData, XyChartData
    kind = spec.get("kind", "bubble")
    pts = spec["points"]
    xs = [float(p["x"]) for p in pts]
    ys = [float(p["y"]) for p in pts]
    pad = lambda lo, hi: (hi - lo) * 0.08 or 1.0  # noqa: E731
    x_min = spec.get("x_min", min(xs) - pad(min(xs), max(xs)))
    x_max = spec.get("x_max", max(xs) + pad(min(xs), max(xs)))
    y_min = spec.get("y_min", min(ys) - pad(min(ys), max(ys)))
    y_max = spec.get("y_max", max(ys) + pad(min(ys), max(ys)))
    if kind == "bubble":
        cd = BubbleChartData()
        se = cd.add_series(spec.get("series_name", "Items"))
        for p in pts:
            se.add_data_point(float(p["x"]), float(p["y"]), float(p.get("size", 1)))
        ctype = XL_CHART_TYPE.BUBBLE
    else:
        cd = XyChartData()
        se = cd.add_series(spec.get("series_name", "Items"))
        for p in pts:
            se.add_data_point(float(p["x"]), float(p["y"]))
        ctype = XL_CHART_TYPE.XY_SCATTER
    gf = container.add_chart(ctype, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    gf.name = name
    chart = gf.chart
    size = spec.get("font_size", S.size["chart"])
    ink, grey = S.c("ink"), S.c("grey_dark")
    _font(chart.font, S, size, ink)
    chart.has_title = False
    chart.has_legend = False
    _clean_frame(chart)
    plot = chart.plots[0]
    if kind == "bubble":
        bs = chart._chartSpace.find(".//" + qn("c:bubbleScale"))
        if bs is None:
            bc = chart._chartSpace.find(".//" + qn("c:bubbleChart"))
            bs = etree.SubElement(bc, qn("c:bubbleScale"))
            # schema order: bubbleScale before showNegBubbles/sizeRepresents/axId
            ax = bc.find(qn("c:axId"))
            if ax is not None:
                ax.addprevious(bs)
        bs.set("val", str(spec.get("bubble_scale", 60)))
    s0 = plot.series[0]
    if kind == "scatter":
        s0.format.line.fill.background()
        s0.marker.style = 8
        s0.marker.size = 9
    focus_any = any(p.get("focus") for p in pts)
    for i, p in enumerate(pts):
        col = S.c(p.get("color") or ("accent" if p.get("focus") else ("data_grey" if focus_any else "navy")))
        pt = s0.points[i]
        if kind == "bubble":
            pt.format.fill.solid()
            pt.format.fill.fore_color.rgb = _rgb(col)
            pt.format.line.color.rgb = _rgb(S.c("white"))
            pt.format.line.width = Pt(1)
        else:
            pt.marker.format.fill.solid()
            pt.marker.format.fill.fore_color.rgb = _rgb(col)
            pt.marker.format.line.color.rgb = _rgb(col)
        if spec.get("labels", True) and p.get("label"):
            dl = pt.data_label
            dl.position = XL_LABEL_POSITION.RIGHT if kind == "scatter" else XL_LABEL_POSITION.CENTER
            if kind == "bubble":
                dl.position = XL_LABEL_POSITION.RIGHT
            tf = dl.text_frame
            tf.text = str(p["label"])
            _font(tf.paragraphs[0].runs[0].font, S, size, S.c("accent") if p.get("focus") else ink,
                  bold=bool(p.get("focus")))
    va, ca = chart.value_axis, chart.category_axis  # category_axis is the X value axis here
    for ax, lo, hi, fmt in ((ca, x_min, x_max, spec.get("x_format", "#,##0")),
                            (va, y_min, y_max, spec.get("y_format", "#,##0"))):
        ax.minimum_scale = lo
        ax.maximum_scale = hi
        ax.has_major_gridlines = False
        ax.has_minor_gridlines = False
        ax.major_tick_mark = XL_TICK_MARK.OUTSIDE
        ax.tick_label_position = XL_TICK_LABEL_POSITION.LOW
        _font(ax.tick_labels.font, S, size, grey)
        ax.tick_labels.number_format = fmt
        ax.tick_labels.number_format_is_linked = False
        _axis_line(ax, S, "grey_soft")
        if spec.get("major_unit"):
            ax.major_unit = spec["major_unit"]
    pad_l, pad_b, pad_t, pad_r = 0.6, 0.4, 0.15, 0.25
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    annot.set_manual_layout(chart, pad_l / w, pad_t / h, pw / w, ph / h)
    gf.geom = dict(px=x + pad_l, py=y + pad_t, pw=pw, ph=ph, x_min=x_min, x_max=x_max, y_min=y_min, y_max=y_max)
    return gf


def xy_to_slide(geom, vx, vy):
    gx = geom["px"] + (float(vx) - geom["x_min"]) / (geom["x_max"] - geom["x_min"]) * geom["pw"]
    gy = geom["py"] + geom["ph"] - (float(vy) - geom["y_min"]) / (geom["y_max"] - geom["y_min"]) * geom["ph"]
    return gx, gy
