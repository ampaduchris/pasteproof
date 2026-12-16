"""Chart geometry and the annotation layer.

Native charts place their plot area wherever the renderer likes. To draw
annotations (CAGR arrows, difference arrows, bands, reference lines, callouts,
end-of-line labels) as native shapes on top of a chart, every annotated chart
gets a fixed inner plot area (manual layout) and fixed axis limits. The
mapping from data to slide inches is then deterministic in PowerPoint and in
LibreOffice. Annotations sit in the chart's group, so they move and scale with it.

Annotations do not update if someone edits the chart data afterwards.
"""
from __future__ import annotations

import math

from lxml import etree
from pptx.oxml.ns import qn

from . import fit, prims
from .prims import sub
from .style import Style


def nice_max(v: float) -> float:
    if v <= 0:
        return 1.0
    exp = 10 ** math.floor(math.log10(v))
    for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if m * exp >= v:
            return m * exp
    return 10 * exp


def set_manual_layout(chart, fx, fy, fw, fh):
    """Fix the inner plot area as fractions of the chart frame."""
    pa = chart._chartSpace.find(qn("c:chart")).find(qn("c:plotArea"))
    old = pa.find(qn("c:layout"))
    if old is not None:
        pa.remove(old)
    lay = etree.Element(qn("c:layout"))
    ml = sub(lay, "c:manualLayout")
    sub(ml, "c:layoutTarget", val="inner")
    sub(ml, "c:xMode", val="edge")
    sub(ml, "c:yMode", val="edge")
    sub(ml, "c:x", val=f"{fx:.5f}")
    sub(ml, "c:y", val=f"{fy:.5f}")
    sub(ml, "c:w", val=f"{fw:.5f}")
    sub(ml, "c:h", val=f"{fh:.5f}")
    pa.insert(0, lay)


def set_cross_between(chart, mode="between"):
    for va in chart._chartSpace.iter(qn("c:valAx")):
        cb = va.find(qn("c:crossBetween"))
        if cb is not None:
            cb.set("val", mode)


class Geometry:
    """Maps data to slide inches for a category chart with a fixed plot area."""

    def __init__(self, kind, cats, series, px, py, pw, ph, vmin, vmax, gap_width=60, horizontal=False,
                 stacked=False):
        self.kind, self.cats, self.series = kind, cats, series
        self.px, self.py, self.pw, self.ph = px, py, pw, ph
        self.vmin, self.vmax = vmin, vmax
        self.gap = gap_width / 100.0
        self.horizontal, self.stacked = horizontal, stacked
        self.n = len(cats)

    # category axis -----------------------------------------------------
    def idx(self, cat):
        if isinstance(cat, int):
            return cat
        try:
            return self.cats.index(str(cat))
        except ValueError:
            raise ValueError(f"annotation: unknown category {cat!r}; categories are {self.cats}")

    def cat_center(self, cat):
        i = self.idx(cat)
        slot = (self.ph if self.horizontal else self.pw) / self.n
        if self.horizontal:  # first category drawn at the top
            return self.py + (i + 0.5) * slot
        return self.px + (i + 0.5) * slot

    def bar_width(self):
        slot = (self.ph if self.horizontal else self.pw) / self.n
        k = 1 if (self.stacked or self.kind == "line") else len(self.series)
        return slot / (k + self.gap)

    def bar_center(self, cat, s=0):
        if self.stacked or self.kind == "line" or len(self.series) == 1:
            return self.cat_center(cat)
        i = self.idx(cat)
        slot = (self.ph if self.horizontal else self.pw) / self.n
        bw = self.bar_width()
        start = (self.py if self.horizontal else self.px) + i * slot + self.gap * bw / 2
        return start + (s + 0.5) * bw

    # value axis --------------------------------------------------------
    def val(self, v):
        f = (float(v) - self.vmin) / (self.vmax - self.vmin)
        if self.horizontal:
            return self.px + f * self.pw
        return self.py + self.ph - f * self.ph

    def value(self, cat, s=0):
        i = self.idx(cat)
        if self.stacked:
            return sum(float(se["values"][i] or 0) for se in self.series)
        return float(self.series[s]["values"][i])

    def top(self, cat, s=0):
        """Slide y (column/line) of the data point's top."""
        return self.val(self.value(cat, s))


def _pill(container, S, name, cx, cy, text, *, color="accent", fill="white", size=None, bold=True):
    size = size or S.size["label"]
    w = fit.text_width_in(text, size, bold) * 1.06 + 0.3
    h = size * 1.25 / 72 + 0.1
    return prims.box(container, S, name, cx - w / 2, cy - h / 2, w, h, shape="rounded", adj={"adj": 50000},
                     fill=fill, line=S.c(color), line_w=1.0, paras=text, size=size, color=color, bold=bold,
                     inset=(0.06, 0.02, 0.06, 0.02))


def _label_clearance(S):
    return S.size["chart"] * 1.5 / 72 + 0.06  # room for a data label above a bar


def draw(container, S: Style, name, geom: Geometry, anns: list, chart_el=None):
    for k, a in enumerate(anns, 1):
        t = a.get("type")
        nm = f"{name}_{t.title().replace('_', '')}{k}"
        if t == "cagr":
            _cagr(container, S, nm, geom, a)
        elif t == "delta":
            _delta(container, S, nm, geom, a)
        elif t == "band":
            _band(container, S, nm, geom, a, chart_el)
        elif t == "ref_line":
            _ref_line(container, S, nm, geom, a)
        elif t == "callout":
            _callout(container, S, nm, geom, a)
        else:
            raise ValueError(f"unknown annotation type {t!r}: cagr | delta | band | ref_line | callout")


def _need_vertical(geom, t):
    if geom.horizontal:
        raise ValueError(f"annotation {t!r} needs a column or line chart, not a bar chart")


def _cagr(container, S, nm, geom, a):
    _need_vertical(geom, "cagr")
    s = a.get("series", 0)
    i0, i1 = geom.idx(a["from"]), geom.idx(a["to"])
    v0, v1 = geom.value(i0, s), geom.value(i1, s)
    periods = a.get("periods", i1 - i0)
    if a.get("label"):
        label = a["label"]
    else:
        rate = (v1 / v0) ** (1 / periods) - 1 if v0 > 0 and periods else 0
        sign = "+" if rate >= 0 else "–"
        label = f"CAGR {sign}{abs(rate) * 100:.{a.get('decimals', 1)}f}%"
    x0, x1 = geom.bar_center(i0, s), geom.bar_center(i1, s)
    clear = _label_clearance(S)
    y0, y1 = geom.top(i0, s) - clear, geom.top(i1, s) - clear
    peak = min(geom.top(i, s) for i in range(i0, i1 + 1)) - clear
    yl = peak - 0.32
    g = prims.group(container, nm)
    col = a.get("color", "grey_dark")
    w = 1.0
    prims.line(g.shapes, S, f"{nm}_Up", x0, y0, x0, yl, color=col, width=w)
    prims.line(g.shapes, S, f"{nm}_Across", x0, yl, x1, yl, color=col, width=w)
    prims.line(g.shapes, S, f"{nm}_Down", x1, yl, x1, y1, color=col, width=w, tail="triangle")
    _pill(g.shapes, S, f"{nm}_Label", (x0 + x1) / 2, yl, label, color=a.get("label_color", "accent"))


def _delta(container, S, nm, geom, a):
    """Level-difference arrow between two data points, drawn at the right of the second."""
    _need_vertical(geom, "delta")
    s = a.get("series", 0)
    i0, i1 = geom.idx(a["from"]), geom.idx(a["to"])
    v0, v1 = geom.value(i0, s), geom.value(i1, s)
    if a.get("label"):
        label = a["label"]
    else:
        fmt = a.get("format", "pct" if v0 else "abs")
        d = v1 - v0
        sign = "+" if d >= 0 else "–"
        label = f"{sign}{abs(d / v0) * 100:.0f}%" if fmt == "pct" else f"{sign}{abs(d):,.{a.get('decimals', 1)}f}"
    bw = geom.bar_width() if geom.kind != "line" else 0.1
    ya, yb = geom.top(i0, s), geom.top(i1, s)
    g = prims.group(container, nm)
    col = a.get("color", "grey_dark")
    right0 = geom.bar_center(i0, s) + bw / 2
    left1, right1 = geom.bar_center(i1, s) - bw / 2, geom.bar_center(i1, s) + bw / 2
    lw = fit.text_width_in(label, S.size["label"], True) + 0.1
    if i1 == i0 + 1 and left1 - right0 > lw + 0.3:
        # adjacent: arrow in the gap, level lines never cross a bar
        xr = right0 + 0.15
        prims.line(g.shapes, S, f"{nm}_From", right0, ya, xr + 0.08, ya, color=col, width=S.hair, dash="dash")
        prims.line(g.shapes, S, f"{nm}_To", xr - 0.08, yb, left1, yb, color=col, width=S.hair, dash="dash")
    else:
        xr = right1 + 0.12
        prims.line(g.shapes, S, f"{nm}_From", right0, ya, xr + 0.08, ya, color=col, width=S.hair, dash="dash")
        prims.line(g.shapes, S, f"{nm}_To", right1, yb, xr + 0.08, yb, color=col, width=S.hair, dash="dash")
    prims.line(g.shapes, S, f"{nm}_Arrow", xr, ya, xr, yb, color=a.get("label_color", "accent"), width=1.25,
               tail="triangle")
    prims.textbox(g.shapes, S, f"{nm}_Label", xr + 0.1, (ya + yb) / 2 - 0.12, lw, 0.24, label,
                  size=S.size["label"], color=a.get("label_color", "accent"), bold=True, anchor="ctr")


def _band(container, S, nm, geom, a, chart_el):
    i0, i1 = geom.idx(a["from"]), geom.idx(a["to"])
    slot = (geom.ph if geom.horizontal else geom.pw) / geom.n
    g = prims.group(container, nm)
    fill = a.get("fill", "accent_tint")
    if geom.horizontal:
        y0 = geom.py + i0 * slot
        prims.box(g.shapes, S, f"{nm}_Area", geom.px - 0.05, y0, geom.pw + 0.1, (i1 - i0 + 1) * slot, fill=fill,
                  line=None)
    else:
        x0 = geom.px + i0 * slot
        prims.box(g.shapes, S, f"{nm}_Area", x0, geom.py - 0.3, (i1 - i0 + 1) * slot, geom.ph + 0.3, fill=fill,
                  line=None)
        if a.get("label"):
            prims.textbox(g.shapes, S, f"{nm}_Label", x0 + 0.06, geom.py - 0.28, (i1 - i0 + 1) * slot - 0.12, 0.24,
                          a["label"], size=S.size["label"], color=a.get("label_color", "accent"), bold=True)
    if chart_el is not None:  # behind the chart
        chart_el.addprevious(g._element)


def _ref_line(container, S, nm, geom, a):
    v = float(a["value"])
    g = prims.group(container, nm)
    col = a.get("color", "grey_dark")
    label = a.get("label", "")
    if geom.horizontal:
        x = geom.val(v)
        prims.line(g.shapes, S, f"{nm}_Line", x, geom.py - 0.1, x, geom.py + geom.ph, color=col, width=1.0,
                   dash="dash")
        if label:
            lw = fit.text_width_in(label, S.size["label"], True) + 0.12
            prims.textbox(g.shapes, S, f"{nm}_Label", x - lw / 2, geom.py - 0.34, lw, 0.22, label,
                          size=S.size["label"], color=col, bold=True, align="c")
    else:
        y = geom.val(v)
        prims.line(g.shapes, S, f"{nm}_Line", geom.px, y, geom.px + geom.pw + 0.08, y, color=col, width=1.0,
                   dash="dash")
        if label:  # outside the plot, right of the line end (space reserved by the chart)
            lw = min(1.6, fit.text_width_in(label, S.size["label"], True) + 0.12)
            need = prims.measure_paras(S, label, lw, size=S.size["label"], bold=True)
            prims.textbox(g.shapes, S, f"{nm}_Label", geom.px + geom.pw + 0.12, y - need / 2, lw, need + 0.02, label,
                          size=S.size["label"], color=col, bold=True, anchor="ctr")


def _callout(container, S, nm, geom, a):
    _need_vertical(geom, "callout")
    s = a.get("series", 0)
    i = geom.idx(a["category"])
    x = geom.bar_center(i, s)
    y = geom.top(i, s) - _label_clearance(S)
    text = a["text"]
    slot = geom.pw / geom.n
    width = min(a.get("width", 2.2), slot * 0.92)
    need = prims.measure_paras(S, text, width, size=S.size["label"])
    ty = y - 0.22 - need
    g = prims.group(container, nm)
    prims.line(g.shapes, S, f"{nm}_Leader", x, y - 0.02, x, ty + need + 0.03, color="grey_dark", width=S.hair)
    prims.textbox(g.shapes, S, f"{nm}_Text", x - width / 2, ty, width, need + 0.02, text, size=S.size["label"],
                  color=a.get("color", "ink"), align="c", anchor="b")


def spread(ys, min_gap):
    """Push label y-centres apart so none are closer than min_gap; keeps order."""
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    out = list(ys)
    for _ in range(50):
        moved = False
        for a, b in zip(order, order[1:]):
            if out[b] - out[a] < min_gap - 1e-6:
                d = (min_gap - (out[b] - out[a])) / 2
                out[a] -= d
                out[b] += d
                moved = True
        if not moved:
            break
    return out


def end_labels(container, S, name, geom: Geometry, colors, *, show_value=True, nfmt="{:,.0f}"):
    """Series name (and last value) at the right end of each line, in the series colour."""
    ys, texts = [], []
    last = geom.n - 1
    for s, se in enumerate(geom.series):
        v = se["values"][last]
        ys.append(geom.val(v))
        texts.append(f"{se['name']}" + (f"  {nfmt.format(v)}" if show_value else ""))
    lh = S.size["label"] * 1.3 / 72
    ys = spread(ys, lh + 0.02)
    g = prims.group(container, f"{name}_EndLabels")
    x = geom.cat_center(last) + 0.14
    for s, (y, t) in enumerate(zip(ys, texts)):
        w = fit.text_width_in(t, S.size["label"], True) + 0.12
        col = colors[s]
        if col.upper() in (S.c("data_grey"), S.c("grey_light"), S.c("sky"), S.c("grey_soft")):
            col = S.c("grey_mid")  # light series colours fail text contrast
        prims.textbox(g.shapes, S, f"{name}_EndLabel{s + 1}", x, y - lh / 2, w, lh, t, size=S.size["label"],
                      color=col, bold=True, anchor="ctr")
    return g
