#!/usr/bin/env python3
"""Transfer-safety validator for .pptx files.

Fails a deck when any element would change appearance, lose content or carry
generator traces once copied into a blank PowerPoint file. Works on any deck,
not only decks built by this skill.

usage: python transfer_check.py deck.pptx [--json] [--strict]
exit code 1 on any ERROR (with --strict, also on WARN)
"""
from __future__ import annotations

import argparse
import json
import os
import posixpath
import re
import sys
import zipfile

from lxml import etree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from deckkit import fit  # noqa: E402

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
    "cp": "http://schemas.openxmlformats.org/package/2006/metadata/core-properties",
    "dc": "http://purl.org/dc/elements/1.1/",
}
EMU = 914400.0
DEFAULT_NAME = re.compile(r"^(TextBox|Text Box|Rectangle|Shape|Text|Group|Chart|Table|Connector|Straight Connector|"
                          r"Elbow Connector|Picture|Oval|Freeform|Content Placeholder|Title|Graphic|Isosceles Triangle|"
                          r"Rounded Rectangle|Chevron|Pentagon|Arrow|Line)\s?\d+$")
GENERATOR_TRACES = ("pptxgenjs", "python-pptx", "steve canny", "aspose", "openpyxl", "xlsxwriter", "docx4j")
SLIDE_W_EMU, SLIDE_H_EMU = 12192000, 6858000


def q(tag):
    pre, local = tag.split(":")
    return f"{{{NS[pre]}}}{local}"


class Report:
    def __init__(self):
        self.items = []

    def add(self, level, slide, shape, code, msg):
        self.items.append(dict(level=level, slide=slide, shape=shape, code=code, msg=msg))

    def errors(self):
        return [i for i in self.items if i["level"] == "ERROR"]

    def warns(self):
        return [i for i in self.items if i["level"] == "WARN"]


def rels_of(z, part):
    d, f = posixpath.split(part)
    rp = posixpath.join(d, "_rels", f + ".rels")
    out = {}
    if rp in z.namelist():
        root = etree.fromstring(z.read(rp))
        for r in root.findall(q("rel:Relationship")):
            tgt = r.get("Target")
            if r.get("TargetMode") == "External":
                continue
            out[r.get("Id")] = posixpath.normpath(posixpath.join(d, tgt))
    return out


def slide_order(z):
    pres = etree.fromstring(z.read("ppt/presentation.xml"))
    rels = rels_of(z, "ppt/presentation.xml")
    ids = pres.find(q("p:sldIdLst"))
    return [rels[s.get(q("r:id"))] for s in ids] if ids is not None else []


def shape_name(el):
    nv = el.find(".//" + q("p:cNvPr"))
    return nv.get("name", "") if nv is not None else ""


def xfrm_of(el):
    tag = etree.QName(el).localname
    if tag == "grpSp":
        xf = el.find(q("p:grpSpPr") + "/" + q("a:xfrm"))
    elif tag == "graphicFrame":
        xf = el.find(q("p:xfrm"))
    else:
        xf = el.find(q("p:spPr") + "/" + q("a:xfrm"))
    if xf is None:
        return None
    off, ext = xf.find(q("a:off")), xf.find(q("a:ext"))
    if off is None or ext is None:
        return None
    res = dict(x=int(off.get("x")), y=int(off.get("y")), cx=int(ext.get("cx")), cy=int(ext.get("cy")))
    cho, che = xf.find(q("a:chOff")), xf.find(q("a:chExt"))
    if cho is not None and che is not None:
        res.update(chx=int(cho.get("x")), chy=int(cho.get("y")), chcx=int(che.get("cx")), chcy=int(che.get("cy")))
    return res


def walk(container, tf=(0.0, 0.0, 1.0, 1.0), parent=None, top=None):
    """Yield (element, abs_box_inches, top_level_name, parent_group_el)."""
    ox, oy, sx, sy = tf
    for el in container:
        tag = etree.QName(el).localname
        if tag not in ("sp", "grpSp", "graphicFrame", "cxnSp", "pic", "contentPart"):
            continue
        xf = xfrm_of(el)
        box = None
        if xf:
            box = ((ox + xf["x"] * sx) / EMU, (oy + xf["y"] * sy) / EMU, xf["cx"] * sx / EMU, xf["cy"] * sy / EMU)
        tname = top or shape_name(el)
        yield el, box, tname, parent
        if tag == "grpSp" and xf and "chcx" in xf:
            nsx = sx * (xf["cx"] / xf["chcx"] if xf["chcx"] else 1)
            nsy = sy * (xf["cy"] / xf["chcy"] if xf["chcy"] else 1)
            nox = ox + xf["x"] * sx - xf["chx"] * nsx
            noy = oy + xf["y"] * sy - xf["chy"] * nsy
            yield from walk(el, (nox, noy, nsx, nsy), el, tname)


def para_measure(p):
    pPr = p.find(q("a:pPr"))
    marL = int(pPr.get("marL", "0")) / EMU if pPr is not None else 0.0
    ls, sb, sa = 1.0, 0.0, 0.0
    if pPr is not None:
        el = pPr.find(q("a:lnSpc") + "/" + q("a:spcPct"))
        if el is not None:
            ls = int(el.get("val")) / 100000
        el = pPr.find(q("a:spcBef") + "/" + q("a:spcPts"))
        if el is not None:
            sb = int(el.get("val")) / 100
        el = pPr.find(q("a:spcAft") + "/" + q("a:spcPts"))
        if el is not None:
            sa = int(el.get("val")) / 100
    segs, size = [], None
    for r in p:
        ln = etree.QName(r).localname
        if ln in ("r", "fld"):
            rPr = r.find(q("a:rPr"))
            t = r.find(q("a:t"))
            sz = int(rPr.get("sz")) / 100 if rPr is not None and rPr.get("sz") else 18.0
            size = max(size or 0, sz)
            segs.append((t.text or "" if t is not None else "", rPr is not None and rPr.get("b") == "1"))
        elif ln == "br":
            segs.append(("\n", False))
    if size is None:
        e = p.find(q("a:endParaRPr"))
        size = int(e.get("sz")) / 100 if e is not None and e.get("sz") else 18.0
    return dict(segments=segs, size=size, line_spacing=ls, space_before=sb, space_after=sa, indent_in=marL)


def text_need(txBody, width_in):
    paras = []
    for p in txBody.findall(q("a:p")):
        m = para_measure(p)
        # split hard line breaks into separate measure paragraphs
        if any(s[0] == "\n" for s in m["segments"]):
            cur = []
            for s in m["segments"]:
                if s[0] == "\n":
                    paras.append(dict(m, segments=cur, space_after=0)); cur = []
                else:
                    cur.append(s)
            paras.append(dict(m, segments=cur))
        else:
            paras.append(m)
    return fit.block_height_in(paras, width_in)


def insets(bodyPr):
    g = lambda k, d: int(bodyPr.get(k, d)) / EMU  # noqa: E731
    return g("lIns", 91440), g("tIns", 45720), g("rIns", 91440), g("bIns", 45720)


def check_text_props(txBody, rep, sn, nm, fonts):
    for rPr in txBody.iter(q("a:rPr")):
        missing = []
        if not rPr.get("sz"):
            missing.append("size")
        fill = rPr.find(q("a:solidFill"))
        if fill is None or fill.find(q("a:srgbClr")) is None:
            missing.append("colour")
        lat = rPr.find(q("a:latin"))
        if lat is None:
            missing.append("font")
        else:
            fonts.add(lat.get("typeface"))
        if missing:
            rep.add("ERROR", sn, nm, "R1", f"text run without explicit {', '.join(missing)}: takes the destination file's default")
            return
    for tag in ("a:r", "a:fld"):
        for r in txBody.iter(q(tag)):
            if r.find(q("a:rPr")) is None:
                rep.add("ERROR", sn, nm, "R1", "text run with no formatting at all: takes the destination file's default")
                return
    for p in txBody.findall(q("a:p")):
        pPr = p.find(q("a:pPr"))
        if pPr is None or not any(pPr.find(q(t)) is not None for t in ("a:buNone", "a:buChar", "a:buAutoNum", "a:buBlip")):
            rep.add("WARN", sn, nm, "P1", "paragraph without explicit bullet state: may gain/lose bullets after paste")
            return
        if pPr.find(q("a:lnSpc")) is None or pPr.find(q("a:spcAft")) is None:
            rep.add("WARN", sn, nm, "P2", "paragraph without explicit line/paragraph spacing: spacing follows destination")
            return


def check_slide(z, part, sn, rep, fonts, charts_seen):
    root = etree.fromstring(z.read(part))
    rels = rels_of(z, part)
    tree = root.find(q("p:cSld") + "/" + q("p:spTree"))
    names = {}
    tops = []
    for el, box, tname, parent in walk(tree):
        tag = etree.QName(el).localname
        nm = shape_name(el)
        if parent is None:
            tops.append((nm, box, el))
        # names
        if not nm or DEFAULT_NAME.match(nm):
            rep.add("ERROR", sn, nm or "(unnamed)", "N1", "generic or empty shape name: name it by role (Selection Pane shows it)")
        names[nm] = names.get(nm, 0) + 1
        # placeholders
        if el.find(".//" + q("p:nvPr") + "/" + q("p:ph")) is not None:
            rep.add("ERROR", sn, nm, "PH", "placeholder: formatting comes from the layout and is lost or re-skinned on paste")
        # theme links
        if el.find(q("p:style")) is not None:
            rep.add("ERROR", sn, nm, "ST", "<p:style> theme reference: unset line/fill/effects re-colour from the destination theme")
        if tag != "grpSp":
            for sc in el.iter(q("a:schemeClr")):
                rep.add("ERROR", sn, nm, "TC", f"theme colour '{sc.get('val')}': turns into the destination theme's colour")
                break
            for t in el.iter():
                tf = t.get("typeface")
                if tf and tf.startswith("+m"):
                    rep.add("ERROR", sn, nm, "TF", f"theme font '{tf}': turns into the destination theme's font (Aptos in a blank file)")
                    break
        # pictures
        if tag == "pic" and not re.match(r"^(Photo|Logo|Image)_", nm):
            rep.add("WARN", sn, nm, "IMG", "raster/vector picture: not recolourable or editable as shapes; name Photo_/Logo_ if intentional")
        # text bodies
        txBody = el.find(q("p:txBody"))
        if txBody is not None:
            bodyPr = txBody.find(q("a:bodyPr"))
            if bodyPr is not None:
                if bodyPr.find(q("a:normAutofit")) is not None or bodyPr.find(q("a:spAutoFit")) is not None:
                    rep.add("ERROR", sn, nm, "AF", "autofit on: text shrinks or box resizes differently on another machine")
                elif bodyPr.find(q("a:noAutofit")) is None:
                    rep.add("WARN", sn, nm, "AF", "autofit not explicitly off")
            check_text_props(txBody, rep, sn, nm, fonts)
            has_text = any((t.text or "").strip() for t in txBody.iter(q("a:t")))
            if box and has_text and bodyPr is not None:
                l, t_, r_, b_ = insets(bodyPr)
                vert = bodyPr.get("vert") in ("vert", "vert270", "eaVert")
                w, h = (box[3], box[2]) if vert else (box[2], box[3])
                geom = el.find(".//" + q("a:prstGeom"))
                avail = (w - l - r_) * (0.7 if geom is not None and geom.get("prst") == "ellipse" else 1.0)
                need = text_need(txBody, avail)
                have = h - t_ - b_
                for p in txBody.findall(q("a:p")):
                    pm = para_measure(p)
                    for txt, b in pm["segments"]:
                        for word in txt.split():
                            if fit.text_width_in(word, pm["size"], b) > avail - pm["indent_in"] + 0.01:
                                rep.add("WARN", sn, nm, "MW", f"'{word}' is wider than its box and will break mid-word")
                                break
                if need > have + 0.04:
                    rep.add("ERROR", sn, nm, "OF", f"text overflow: needs {need:.2f} in, box holds {have:.2f} in "
                                                  f"(cut ~{int(100 * (need - have) / need)}% of words or enlarge)")
        # tables
        tbl = el.find(".//" + q("a:tbl"))
        if tbl is not None:
            if parent is not None:
                rep.add("ERROR", sn, nm, "TG", "table inside a group: PowerPoint cannot group tables reliably")
            if tbl.find(q("a:tblPr") + "/" + q("a:tableStyleId")) is not None:
                rep.add("ERROR", sn, nm, "TS", "table style attached: header/banding colours re-skin from destination theme")
            bad_fill = bad_ln = 0
            for tc in tbl.iter(q("a:tc")):
                tcPr = tc.find(q("a:tcPr"))
                if tcPr is None or not any(tcPr.find(q(f)) is not None for f in ("a:noFill", "a:solidFill", "a:gradFill", "a:pattFill")):
                    bad_fill += 1
                if tcPr is None or any(tcPr.find(q(b)) is None for b in ("a:lnL", "a:lnR", "a:lnT", "a:lnB")):
                    bad_ln += 1
                txb = tc.find(q("a:txBody"))
                if txb is not None:
                    check_text_props(txb, rep, sn, nm, fonts)
            if bad_fill:
                rep.add("ERROR", sn, nm, "TF2", f"{bad_fill} table cells without explicit fill")
            if bad_ln:
                rep.add("WARN", sn, nm, "TB", f"{bad_ln} table cells without all four borders explicit")
            # estimated real height (rows grow to fit text)
            if box:
                cols = [int(g.get("w")) / EMU for g in tbl.find(q("a:tblGrid"))]
                total = 0.0
                for tr in tbl.findall(q("a:tr")):
                    rh = int(tr.get("h")) / EMU
                    for ci, tc in enumerate(tr.findall(q("a:tc"))):
                        txb = tc.find(q("a:txBody"))
                        tcPr = tc.find(q("a:tcPr"))
                        if txb is None or ci >= len(cols):
                            continue
                        ml = int(tcPr.get("marL", 91440)) / EMU if tcPr is not None else 0.1
                        mr = int(tcPr.get("marR", 91440)) / EMU if tcPr is not None else 0.1
                        mt = int(tcPr.get("marT", 45720)) / EMU if tcPr is not None else 0.05
                        mb = int(tcPr.get("marB", 45720)) / EMU if tcPr is not None else 0.05
                        rh = max(rh, text_need(txb, cols[ci] - ml - mr) + mt + mb)
                    total += rh
                bottom = box[1] + total
                if bottom > 7.5:
                    rep.add("ERROR", sn, nm, "TO", f"table runs off the slide: estimated bottom {bottom:.2f} in")
                elif bottom > 6.72:
                    rep.add("WARN", sn, nm, "TO", f"table reaches the footer zone: estimated bottom {bottom:.2f} in")
        # bounds
        if box and parent is None:
            x, y, w, h = box
            if x < -0.01 or y < -0.01 or x + w > 13.343 or y + h > 7.51:
                rep.add("ERROR", sn, nm, "OB", f"outside the slide ({x:.2f},{y:.2f},{w:.2f},{h:.2f} in)")
            elif not re.search(r"Bleed|Background", nm) and (x < 0.3 or x + w > 13.033 or y < 0.2):
                rep.add("WARN", sn, nm, "MG", "closer than 0.3 in to the slide edge")
        # charts
        gd = el.find(".//" + q("c:chart"))
        if gd is not None:
            rid = gd.get(q("r:id"))
            cpart = rels.get(rid)
            if cpart:
                charts_seen.append((sn, nm, cpart))
    for nm, cnt in names.items():
        if cnt > 1 and nm:
            rep.add("WARN", sn, nm, "N2", f"name used {cnt} times on this slide")
    # overlaps between top-level components
    def related(a, b):
        return a.startswith(b + "_") or b.startswith(a + "_")
    for i in range(len(tops)):
        for j in range(i + 1, len(tops)):
            (na, ba, _), (nb, bb, _) = tops[i], tops[j]
            if not ba or not bb or related(na, nb) or "Background" in (na, nb):
                continue
            ix = min(ba[0] + ba[2], bb[0] + bb[2]) - max(ba[0], bb[0])
            iy = min(ba[1] + ba[3], bb[1] + bb[3]) - max(ba[1], bb[1])
            if ix > 0.02 and iy > 0.02:
                rep.add("WARN", sn, f"{na} / {nb}", "OV", f"components overlap by {ix:.2f} x {iy:.2f} in")


def check_chart(z, sn, nm, cpart, rep, author_expected):
    root = etree.fromstring(z.read(cpart))
    if root.find(".//" + q("a:schemeClr")) is not None:
        rep.add("ERROR", sn, nm, "CT", "chart uses theme colours: series/labels re-colour on paste")
    if any((t.get("typeface") or "").startswith("+m") for t in root.iter()):
        rep.add("ERROR", sn, nm, "CF", "chart uses theme fonts: text turns Aptos on paste")
    txPr = root.find(q("c:txPr"))
    if txPr is None or txPr.find(".//" + q("a:latin")) is None:
        rep.add("WARN", sn, nm, "CF2", "chart has no explicit base font")
    for ser in root.iter(q("c:ser")):
        spPr = ser.find(q("c:spPr"))
        has = spPr is not None and any(spPr.find(q(t)) is not None for t in ("a:solidFill", "a:noFill", "a:ln"))
        has_pts = ser.find(q("c:dPt")) is not None
        if not has and not has_pts:
            rep.add("WARN", sn, nm, "CS", "chart series without explicit colour: picks up destination chart style")
            break
    # embedded workbook travels with the chart
    for rid, tgt in rels_of(z, cpart).items():
        if tgt.endswith(".xlsx") and tgt in z.namelist():
            import io
            try:
                wb = zipfile.ZipFile(io.BytesIO(z.read(tgt)))
                core = wb.read("docProps/core.xml").decode("utf-8", "ignore") if "docProps/core.xml" in wb.namelist() else ""
            except Exception:
                core = ""
            low = core.lower()
            for tr in GENERATOR_TRACES:
                if tr in low:
                    rep.add("ERROR", sn, nm, "WB", f"embedded chart workbook carries '{tr}' in its properties (travels with the chart)")
                    break
            m = re.search(r"<dc:creator>(.*?)</dc:creator>", core)
            if author_expected and (not m or m.group(1) != author_expected):
                rep.add("WARN", sn, nm, "WB2", f"embedded workbook author is '{m.group(1) if m else ''}', expected '{author_expected}'")


def check(path, author=None):
    rep = Report()
    fonts = set()
    charts_seen = []
    with zipfile.ZipFile(path) as z:
        pres = etree.fromstring(z.read("ppt/presentation.xml"))
        sz = pres.find(q("p:sldSz"))
        if sz is not None and (int(sz.get("cx")) != SLIDE_W_EMU or int(sz.get("cy")) != SLIDE_H_EMU):
            rep.add("ERROR", 0, "deck", "SZ", f"slide size {int(sz.get('cx')) / EMU:.3f} x {int(sz.get('cy')) / EMU:.3f} in; "
                                              "a blank PowerPoint file is 13.333 x 7.5 in, so pasted elements would shift")
        for i, part in enumerate(slide_order(z), start=1):
            check_slide(z, part, i, rep, fonts, charts_seen)
        for sn, nm, cpart in charts_seen:
            check_chart(z, sn, nm, cpart, rep, author)
        core = z.read("docProps/core.xml").decode("utf-8", "ignore").lower() if "docProps/core.xml" in z.namelist() else ""
        for tr in GENERATOR_TRACES:
            if tr in core:
                rep.add("WARN", 0, "deck", "MD", f"file properties mention '{tr}' (stays with this file, not with copied elements)")
    odd = sorted(f for f in fonts if f and f not in ("Arial", "Georgia"))
    if odd:
        rep.add("WARN", 0, "deck", "FN", f"fonts outside the house pair (Arial, Georgia) in use: {', '.join(odd)}")
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    ap.add_argument("--author", help="expected author in embedded workbooks")
    a = ap.parse_args()
    rep = check(a.pptx, a.author)
    if a.json:
        print(json.dumps(rep.items, indent=1))
    else:
        if not rep.items:
            print("TRANSFER CHECK PASSED: no issues")
        for it in sorted(rep.items, key=lambda d: (d["slide"], d["level"] != "ERROR", d["code"])):
            where = f"slide {it['slide']}" if it["slide"] else "deck"
            print(f"{it['level']:5} [{it['code']}] {where} | {it['shape']}: {it['msg']}")
        print(f"\n{len(rep.errors())} errors, {len(rep.warns())} warnings")
    bad = rep.errors() or (a.strict and rep.warns())
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
