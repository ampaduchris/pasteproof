#!/usr/bin/env python3
"""Transfer simulation: proves elements do not depend on the file they live in.

Makes a copy of the deck whose theme, master text styles and default text
style are deliberately hostile (magenta/lime theme colours, Courier New theme
fonts, 40pt default text with bullets), renders both decks, and diffs every
slide pixel by pixel. A slide that changes would also change when its elements
are pasted into a blank PowerPoint file.

usage: python theme_swap_test.py deck.pptx [--out DIR]
exit code 1 if any slide differs by more than 0.2% of pixels
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from render import render  # noqa: E402

HOSTILE = {"dk1": "FF00FF", "lt1": "FFFF00", "dk2": "00FF00", "lt2": "00FFFF", "accent1": "FF0000",
           "accent2": "00FF00", "accent3": "0000FF", "accent4": "FF00FF", "accent5": "FF8800", "accent6": "8800FF",
           "hlink": "FF0000", "folHlink": "00FF00"}


def hostile_copy(src: str, dst: str):
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        for it in zin.infolist():
            data = zin.read(it.filename)
            name = it.filename
            if re.match(r"ppt/theme/theme\d+\.xml$", name):
                s = data.decode("utf-8")
                for slot, val in HOSTILE.items():
                    s = re.sub(rf"(<a:{slot}>)(.*?)(</a:{slot}>)", rf'\1<a:srgbClr val="{val}"/>\3', s, flags=re.S)
                s = re.sub(r'(<a:(?:major|minor)Font>\s*<a:latin typeface=")[^"]*"', r'\1Courier New"', s)
                data = s.encode("utf-8")
            elif re.match(r"ppt/slideMasters/slideMaster\d+\.xml$", name) or name == "ppt/presentation.xml":
                s = data.decode("utf-8")
                s = re.sub(r'(<a:defRPr[^>]*?)\ssz="\d+"', r"\1", s)
                s = s.replace("<a:defRPr", '<a:defRPr sz="4000"')
                data = s.encode("utf-8")
            zout.writestr(it, data)


def diff(a: str, b: str) -> float:
    from PIL import Image, ImageChops
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    if ia.size != ib.size:
        return 1.0
    d = ImageChops.difference(ia, ib).convert("L").point(lambda v: 255 if v > 24 else 0)
    return sum(1 for v in (d.get_flattened_data() if hasattr(d, "get_flattened_data") else d.getdata()) if v) / (ia.size[0] * ia.size[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx")
    ap.add_argument("--out", default="theme_swap")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    base = os.path.splitext(os.path.basename(a.pptx))[0]
    hostile = os.path.join(a.out, base + "_hostile.pptx")
    hostile_copy(a.pptx, hostile)
    orig = [p for p in render(a.pptx, os.path.join(a.out, "orig"), dpi=60)]
    host = [p for p in render(hostile, os.path.join(a.out, "hostile"), dpi=60)]
    bad = 0
    for i, (p, q) in enumerate(zip(orig, host), 1):
        share = diff(p, q)
        flag = "CHANGED" if share > 0.002 else "same"
        if share > 0.002:
            bad += 1
        print(f"slide {i:>2}: {flag:7} ({share * 100:.2f}% of pixels differ)")
    print(f"\n{len(orig) - bad} of {len(orig)} slides unaffected by a hostile destination theme")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
