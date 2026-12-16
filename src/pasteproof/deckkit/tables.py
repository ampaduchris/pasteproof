"""Native tables with every cell formatted explicitly.

No table style is attached (table styles resolve against the theme and would
re-colour on paste). Every cell carries its own fill, four borders, margins,
anchor and fully formatted text. Row heights are pre-computed from text
measurement so the table's real height is known at build time.
"""
from __future__ import annotations

from lxml import etree
from pptx.oxml.ns import qn
from pptx.util import Inches

from . import prims
from .prims import emu, sub
from .style import Style

CELL_MARGIN = (0.06, 0.04, 0.06, 0.04)  # l, t, r, b inches


def _ln(tcPr, tag, S, color, width_pt):
    el = sub(tcPr, tag)
    if color:
        el.set("w", str(int(round(width_pt * 12700))))
        el.set("cap", "flat")
        el.set("cmpd", "sng")
        el.set("algn", "ctr")
        sf = sub(el, "a:solidFill")
        sub(sf, "a:srgbClr", val=S.c(color))
        sub(el, "a:prstDash", val="solid")
        sub(el, "a:round")
        sub(el, "a:headEnd", type="none", w="med", len="med")
        sub(el, "a:tailEnd", type="none", w="med", len="med")
    else:
        el.set("w", "0")
        sub(el, "a:noFill")


def norm_cell(c) -> dict:
    if c is None:
        return {"text": ""}
    if isinstance(c, (str, int, float)):
        return {"text": str(c)}
    return dict(c)


def add_table(slide_shapes, S: Style, name, x, y, col_widths, rows, *, header=True, size=None,
              head_size=None, head_fill=None, head_color="navy", head_rule="navy", row_rule="grey_light",
              zebra=None, min_row_h=0.32, head_h=None, first_col_bold=True, valign="ctr",
              fill_to=None, max_row_h=0.7):
    """rows: list of rows; each cell is str or dict(text, fill, color, bold, align, size, bullets).
    Returns (graphic_frame, row_tops, row_heights)."""
    size = size or S.size["table"]
    head_size = head_size or S.size["table_head"]
    nrows, ncols = len(rows), len(col_widths)
    for r in rows:
        if len(r) != ncols:
            raise ValueError(f"table {name}: row has {len(r)} cells, expected {ncols}")
    # pre-compute row heights
    heights = []
    for ri, r in enumerate(rows):
        is_head = header and ri == 0
        hmax = head_h if (is_head and head_h) else min_row_h
        for ci, c in enumerate(r):
            cd = norm_cell(c)
            sz = cd.get("size", head_size if is_head else size)
            paras = cd.get("paras") or cd.get("text", "")
            bold = cd.get("bold", is_head or (first_col_bold and ci == 0))
            need = prims.measure_paras(S, paras, col_widths[ci], size=sz, bold=bold,
                                       bullet=cd.get("bullet", False), space_after=round(sz * 0.3),
                                       inset=CELL_MARGIN)
            hmax = max(hmax, need + 0.03)
        heights.append(round(hmax, 3))
    # optionally grow body rows (evenly, capped) so the table fills the space it was given
    if fill_to and sum(heights) < fill_to:
        body = list(range(1 if header else 0, nrows))
        extra = fill_to - sum(heights)
        for _ in range(4):
            room = [i for i in body if heights[i] < max_row_h - 1e-6]
            if not room or extra <= 1e-3:
                break
            share = extra / len(room)
            for i in room:
                add = min(share, max_row_h - heights[i])
                heights[i] = round(heights[i] + add, 3)
                extra -= add
    total_h = sum(heights)
    gf = slide_shapes.add_table(nrows, ncols, Inches(x), Inches(y), Inches(sum(col_widths)), Inches(total_h))
    gf.name = name
    tbl = gf.table
    # strip table style -> no theme-linked formatting
    tblPr = tbl._tbl.tblPr
    for k in list(tblPr.attrib):
        del tblPr.attrib[k]
    tblPr.set("firstRow", "0")
    tblPr.set("bandRow", "0")
    sid = tblPr.find(qn("a:tableStyleId"))
    if sid is not None:
        tblPr.remove(sid)
    for ci, w in enumerate(col_widths):
        tbl.columns[ci].width = Inches(w)
    tops, acc = [], y
    for ri, h in enumerate(heights):
        tbl.rows[ri].height = Inches(h)
        tops.append(acc)
        acc += h
    for ri, r in enumerate(rows):
        is_head = header and ri == 0
        for ci, c in enumerate(r):
            cd = norm_cell(c)
            cell = tbl.cell(ri, ci)
            sz = cd.get("size", head_size if is_head else size)
            default_color = head_color if is_head else "ink"
            bold = cd.get("bold", is_head or (first_col_bold and ci == 0))
            align = cd.get("align", "l" if ci == 0 else ("c" if cd.get("center") else "l"))
            paras = cd.get("paras") or cd.get("text", "")
            prims.write_text(cell, S, paras, size=sz, color=cd.get("color", default_color), bold=bold,
                             align=align, anchor=cd.get("anchor", "b" if is_head else valign),
                             inset=CELL_MARGIN, space_after=round(sz * 0.3), bullet=cd.get("bullet", False))
            # write tcPr from scratch
            tc = cell._tc
            old = tc.find(qn("a:tcPr"))
            if old is not None:
                tc.remove(old)
            tcPr = sub(tc, "a:tcPr", marL=emu(CELL_MARGIN[0]), marR=emu(CELL_MARGIN[2]),
                       marT=emu(CELL_MARGIN[1]), marB=emu(CELL_MARGIN[3]),
                       anchor={"t": "t", "ctr": "ctr", "m": "ctr", "b": "b"}[cd.get("anchor", "b" if is_head else valign)])
            top_rule = None
            bottom_rule = row_rule
            if is_head:
                bottom_rule = head_rule
            if header and ri == 1:
                top_rule = head_rule
            if ri == nrows - 1:
                bottom_rule = cd.get("bottom_rule", row_rule)
            _ln(tcPr, "a:lnL", S, None, 0)
            _ln(tcPr, "a:lnR", S, None, 0)
            _ln(tcPr, "a:lnT", S, top_rule, 1.0 if top_rule == head_rule else 0.5)
            _ln(tcPr, "a:lnB", S, bottom_rule, 1.0 if bottom_rule == head_rule else 0.5)
            fill = cd.get("fill")
            if fill is None and is_head and head_fill:
                fill = head_fill
            if fill is None and zebra and not is_head and ri % 2 == 0:
                fill = zebra
            if fill:
                sf = sub(tcPr, "a:solidFill")
                sub(sf, "a:srgbClr", val=S.c(fill))
            else:
                sub(tcPr, "a:noFill")
    return gf, tops, heights
