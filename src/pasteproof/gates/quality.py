#!/usr/bin/env python3
"""Gate 3: visual quality checks for a built deck (spec section 10).

Checks (all WARN level; they are judgement calls, not file defects):
  QT  wording that reads as machine-written (the wording lint, `pasteproof.wording`)
  QC  text contrast below WCAG (Web Content Accessibility Guidelines) 4.5:1, or 3:1 for large text
  QB  chart colours that become indistinguishable with red-green colour blindness (deuteranopia)
  QA  alignment near misses: component edges 0.01 to 0.08 in apart (looks like an error)
  QW  content area more than 65% covered (needs --render; LibreOffice required). Not applied to a slide
      whose content is a filled chart: a `Mekko_` group, or a chart group with filled `_Area` bands (REQ-083)

usage: python quality_check.py deck.pptx [--render] [--json]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import zipfile

from lxml import etree

from .. import wording
from . import transfer as tc

CONTENT = (0.55, 1.68, 12.233, 4.94)  # x, y, w, h in inches
ALIGN_MIN_EMU, ALIGN_MAX_EMU = 9144, 73152  # 0.01 and 0.08 inch, both included (REQ-082)


def lum(hexv):
    r, g, b = (int(hexv[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def deuteranopia(hexv):
    """Machado et al. (2009) severity 1.0 simulation in linear RGB."""
    lin = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    r, g, b = (lin(int(hexv[i:i + 2], 16) / 255) for i in (0, 2, 4))
    m = ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881))
    out = [max(0.0, min(1.0, m[k][0] * r + m[k][1] * g + m[k][2] * b)) for k in range(3)]
    srgb = lambda c: 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055  # noqa: E731
    return tuple(srgb(c) * 255 for c in out)


def dist(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def rgb(hexv):
    return tuple(int(hexv[i:i + 2], 16) for i in (0, 2, 4))


def fill_of(el):
    sp = el.find(tc.q("p:spPr"))
    if sp is None:
        return None
    sf = sp.find(tc.q("a:solidFill"))
    if sf is not None and sf.find(tc.q("a:srgbClr")) is not None:
        return sf.find(tc.q("a:srgbClr")).get("val").upper()
    return None


def slide_bg(root):
    bg = root.find(".//" + tc.q("p:bg"))
    if bg is not None:
        c = bg.find(".//" + tc.q("a:srgbClr"))
        if c is not None:
            return c.get("val").upper()
    return "FFFFFF"


def filled_chart_slides(path) -> set[int]:
    """Slide numbers (from 1) whose content is a filled chart, which covers the content area by design (REQ-083).

    A filled chart is a top-level group named `Mekko_...` (a marimekko), or a top-level group with at least three
    descendants whose names end `_Area` (the filled bands of an S-curve).
    """
    out = set()
    with zipfile.ZipFile(path) as z:
        for sn, part in enumerate(tc.slide_order(z), 1):
            root = etree.fromstring(z.read(part))
            tree = root.find(tc.q("p:cSld") + "/" + tc.q("p:spTree"))
            for g in tree.findall(tc.q("p:grpSp")):
                if tc.shape_name(g).startswith("Mekko_"):
                    out.add(sn)
                areas = [e for e in g.iter() if e.tag in (tc.q("p:sp"), tc.q("p:grpSp"))
                         and tc.shape_name(e).endswith("_Area")]
                if len(areas) >= 3:
                    out.add(sn)
    return out


def check(path, render=False):
    rep = tc.Report()
    with zipfile.ZipFile(path) as z:
        slides = tc.slide_order(z)
        for sn, part in enumerate(slides, 1):
            root = etree.fromstring(z.read(part))
            tree = root.find(tc.q("p:cSld") + "/" + tc.q("p:spTree"))
            bg = slide_bg(root)
            filled = []   # (box, colour) in z-order
            tops = []
            text = []
            for el, box, top, parent in tc.walk(tree):
                nm = tc.shape_name(el)
                f = fill_of(el)
                if box and f:
                    filled.append((box, f, el))
                if parent is None and box and nm not in ("Background", "PageNo", "Source", "Tracker", "Title",
                                                          "Sticker"):
                    tops.append((nm, box))
                txb = el.find(tc.q("p:txBody"))
                if txb is None or not box:
                    continue
                cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
                under = f
                if under is None:
                    for b2, f2, e2 in reversed(filled):
                        if e2 is el:
                            continue
                        if b2[0] <= cx <= b2[0] + b2[2] and b2[1] <= cy <= b2[1] + b2[3]:
                            under = f2
                            break
                under = under or bg
                for r in txb.iter(tc.q("a:rPr")):
                    t = r.getparent().find(tc.q("a:t"))
                    if t is None or not (t.text or "").strip():
                        continue
                    c = r.find(tc.q("a:solidFill") + "/" + tc.q("a:srgbClr"))
                    if c is None:
                        continue
                    size = int(r.get("sz", "1800")) / 100
                    large = size >= 18 or (size >= 14 and r.get("b") == "1")
                    ratio = contrast(c.get("val").upper(), under)
                    need = 3.0 if large else 4.5
                    if ratio < need:
                        rep.add("WARN", sn, nm, "QC", f"text '{t.text.strip()[:30]}' contrast {ratio:.1f}:1 "
                                                      f"(needs {need}:1) on {under}")
                        break
                text.append(" ".join((t.text or "") for t in txb.iter(tc.q("a:t"))))
            # table cells: text against the cell fill
            for gf in tree.iter(tc.q("p:graphicFrame")):
                nm = tc.shape_name(gf)
                for cell in gf.iter(tc.q("a:tc")):
                    tcpr = cell.find(tc.q("a:tcPr"))
                    cf = tcpr.find(tc.q("a:solidFill") + "/" + tc.q("a:srgbClr")) if tcpr is not None else None
                    under = cf.get("val").upper() if cf is not None else bg
                    for r in cell.iter(tc.q("a:rPr")):
                        t = r.getparent().find(tc.q("a:t"))
                        c = r.find(tc.q("a:solidFill") + "/" + tc.q("a:srgbClr"))
                        if t is None or c is None or not (t.text or "").strip():
                            continue
                        size = int(r.get("sz", "1800")) / 100
                        need = 3.0 if (size >= 18 or (size >= 14 and r.get("b") == "1")) else 4.5
                        ratio = contrast(c.get("val").upper(), under)
                        if ratio < need:
                            rep.add("WARN", sn, nm, "QC", f"cell text '{t.text.strip()[:30]}' contrast {ratio:.1f}:1 "
                                                          f"(needs {need}:1) on {under}")
                        text.append(t.text or "")
            low = " ".join(text).lower()
            hits = wording.find_phrases(low)
            if hits:
                rep.add("WARN", sn, "text", "QT", "machine-sounding wording: " + ", ".join(hits))
            # alignment near misses between top-level components
            for edge, label in ((0, "left"), (1, "top")):
                vals = [(n, b[edge]) for n, b in tops]
                for i in range(len(vals)):
                    for j in range(i + 1, len(vals)):
                        d = abs(vals[i][1] - vals[j][1])
                        if ALIGN_MIN_EMU <= round(d * tc.EMU) <= ALIGN_MAX_EMU:
                            rep.add("WARN", sn, f"{vals[i][0]} / {vals[j][0]}", "QA",
                                    f"{label} edges {d:.2f} in apart: align them or separate clearly")
            # chart colours under deuteranopia
            rels = tc.rels_of(z, part)
            for el in tree.iter(tc.q("c:chart")):
                cpart = rels.get(el.get(tc.q("r:id")))
                if not cpart:
                    continue
                croot = etree.fromstring(z.read(cpart))
                cols = []
                for ser in croot.iter(tc.q("c:ser")):
                    sp = ser.find(tc.q("c:spPr"))
                    for c in (sp.iter(tc.q("a:srgbClr")) if sp is not None else []):
                        cols.append(c.get("val").upper())
                        break
                    for dpt in ser.findall(tc.q("c:dPt")):
                        c = dpt.find(".//" + tc.q("a:srgbClr"))
                        if c is not None:
                            cols.append(c.get("val").upper())
                cols = sorted(set(cols))
                for i in range(len(cols)):
                    for j in range(i + 1, len(cols)):
                        a, b = cols[i], cols[j]
                        if dist(rgb(a), rgb(b)) > 60 and dist(deuteranopia(a), deuteranopia(b)) < 30:
                            rep.add("WARN", sn, "chart", "QB", f"{a} and {b} look alike with red-green colour "
                                                               f"blindness; add labels or change one")
    if render:
        from PIL import Image
        from ..render import render as do_render
        out = os.path.join(os.path.dirname(os.path.abspath(path)), "_qc_render")
        exempt = filled_chart_slides(path)
        for sn, img in enumerate(do_render(path, out, dpi=40), 1):
            im = Image.open(img).convert("RGB")
            W, H = im.size
            sx, sy = W / 13.333, H / 7.5
            box = tuple(int(v) for v in (CONTENT[0] * sx, CONTENT[1] * sy, (CONTENT[0] + CONTENT[2]) * sx,
                                         (CONTENT[1] + CONTENT[3]) * sy))
            crop = im.crop(box)
            bgpx = crop.getpixel((1, crop.size[1] - 2))
            px = crop.get_flattened_data() if hasattr(crop, "get_flattened_data") else crop.getdata()
            ink = sum(1 for p in px if dist(p, bgpx) > 18) / (crop.size[0] * crop.size[1])
            if ink > 0.65 and sn not in exempt:
                rep.add("WARN", sn, "content area", "QW", f"{ink * 100:.0f}% of the content area is covered; "
                                                         f"aim for 65% or less")
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx")
    ap.add_argument("--render", action="store_true", help="also measure whitespace (needs LibreOffice)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rep = check(a.pptx, a.render)
    if a.json:
        print(json.dumps(rep.items, indent=1))
        return
    if not rep.items:
        print("QUALITY CHECK PASSED: no findings")
    for it in sorted(rep.items, key=lambda d: (d["slide"], d["code"])):
        print(f"WARN  [{it['code']}] slide {it['slide']} | {it['shape']}: {it['msg']}")
    print(f"\n{len(rep.items)} quality findings")


if __name__ == "__main__":
    main()
