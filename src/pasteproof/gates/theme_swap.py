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

from ..render import render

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


PIXEL_STEP = 24        # a pixel differs when its luminance difference is more than this, out of 255 (REQ-071)
CHANGED_SHARE = 0.002  # a slide is CHANGED when more than this share of its pixels differ (REQ-071)
DPI = 60


def diff(a: str, b: str) -> float:
    """The share of pixels that differ between two pictures. Pictures of different sizes differ entirely."""
    from PIL import Image, ImageChops
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    if ia.size != ib.size:
        return 1.0
    d = ImageChops.difference(ia, ib).convert("L").point(lambda v: 255 if v > PIXEL_STEP else 0)
    return sum(1 for v in (d.get_flattened_data() if hasattr(d, "get_flattened_data") else d.getdata()) if v) / (ia.size[0] * ia.size[1])


def is_changed(share: float) -> bool:
    return share > CHANGED_SHARE


def check(pptx: str, out: str) -> list[dict]:
    """Render the file and its hostile copy at 60 dots per inch and compare slide by slide.

    Returns one dict per slide: slide number, share of pixels that differ, status `CHANGED` or `same`.
    """
    os.makedirs(out, exist_ok=True)
    base = os.path.splitext(os.path.basename(pptx))[0]
    hostile = os.path.join(out, base + "_hostile.pptx")
    hostile_copy(pptx, hostile)
    orig = render(pptx, os.path.join(out, "orig"), dpi=DPI)
    host = render(hostile, os.path.join(out, "hostile"), dpi=DPI)
    results = []
    for i, (p, q) in enumerate(zip(orig, host), 1):
        share = diff(p, q)
        results.append(dict(slide=i, share=share, status="CHANGED" if is_changed(share) else "same"))
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx")
    ap.add_argument("--out", default="theme_swap")
    a = ap.parse_args()
    results = check(a.pptx, a.out)
    for r in results:
        print(f"slide {r['slide']:>2}: {r['status']:7} ({r['share'] * 100:.2f}% of pixels differ)")
    bad = sum(1 for r in results if r["status"] == "CHANGED")
    print(f"\n{len(results) - bad} of {len(results)} slides unaffected by a hostile destination theme")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
