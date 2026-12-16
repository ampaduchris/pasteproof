#!/usr/bin/env python3
"""Convert Lucide SVG icons (24 x 24, stroked) into compact path data for
native PowerPoint freeform shapes (src/pasteproof/deckkit/icons.json).

usage: python build_icons.py path/to/lucide-static/icons [out.json]
needs: pip install svgelements
Every SVG element (path, circle, ellipse, rect, line, polyline, polygon) becomes
one or more subpaths of M / L / C / Z commands; arcs become cubic curves.
"""
from __future__ import annotations

import json
import os
import sys

from svgelements import (SVG, Arc, Close, CubicBezier, Line, Move, Path, QuadraticBezier, Shape)


def r(v):
    return round(float(v), 2)


def convert(svg_path):
    svg = SVG.parse(svg_path)
    subpaths = []
    for el in svg.elements():
        if not isinstance(el, Shape):
            continue
        p = Path(el)
        p.approximate_arcs_with_cubics()
        cur = None
        for seg in p.segments():
            if isinstance(seg, Move):
                cur = [["M", r(seg.end.x), r(seg.end.y)]]
                subpaths.append(cur)
            elif cur is None:
                continue
            elif isinstance(seg, Line):
                cur.append(["L", r(seg.end.x), r(seg.end.y)])
            elif isinstance(seg, CubicBezier):
                cur.append(["C", r(seg.control1.x), r(seg.control1.y), r(seg.control2.x), r(seg.control2.y),
                            r(seg.end.x), r(seg.end.y)])
            elif isinstance(seg, QuadraticBezier):
                s, c, e = seg.start, seg.control, seg.end
                c1 = (s.x + 2 / 3 * (c.x - s.x), s.y + 2 / 3 * (c.y - s.y))
                c2 = (e.x + 2 / 3 * (c.x - e.x), e.y + 2 / 3 * (c.y - e.y))
                cur.append(["C", r(c1[0]), r(c1[1]), r(c2[0]), r(c2[1]), r(e.x), r(e.y)])
            elif isinstance(seg, Close):
                cur.append(["Z"])
            elif isinstance(seg, Arc):  # should not remain after approximation
                cur.append(["L", r(seg.end.x), r(seg.end.y)])
    return [sp for sp in subpaths if len(sp) > 1]


def main():
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(__file__), "..", "src", "pasteproof", "deckkit", "icons.json")
    icons = {}
    for f in sorted(os.listdir(src)):
        if f.endswith(".svg"):
            try:
                icons[f[:-4]] = convert(os.path.join(src, f))
            except Exception as e:  # skip anything unparseable
                print("skip", f, e)
    with open(out, "w") as fh:
        json.dump({"source": "Lucide (lucide.dev), ISC licence", "viewbox": 24, "stroke": 2, "icons": icons}, fh,
                  separators=(",", ":"))
    print(f"{len(icons)} icons -> {out} ({os.path.getsize(out) // 1024} KB)")


if __name__ == "__main__":
    main()
