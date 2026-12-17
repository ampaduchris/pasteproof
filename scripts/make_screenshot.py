#!/usr/bin/env python3
"""Draw the placeholder product picture used by the examples: an abstract dashboard with no text.

    uv run python scripts/make_screenshot.py     write skill/examples/assets/sample-screenshot.png

Everything is drawn here with Pillow from fixed numbers, so the picture has a known origin and the same output
every time (GATE 2.7-C). It carries no text and no third-party artwork.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "skill" / "examples" / "assets" / "sample-screenshot.png"
W, H = 1600, 900
BG, PANEL, LINE = (243, 245, 248), (255, 255, 255), (214, 219, 226)
INK, MUTED, ACCENT, SIDE = (31, 41, 55), (156, 163, 175), (37, 99, 235), (23, 32, 50)
BARS = (0.42, 0.55, 0.48, 0.66, 0.6, 0.78, 0.72, 0.9)
LINE_POINTS = (0.30, 0.38, 0.35, 0.50, 0.47, 0.62, 0.70, 0.82)


def draw() -> Image.Image:
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 220, H), fill=SIDE)
    for i in range(6):
        y = 90 + i * 64
        d.rounded_rectangle((28, y, 192, y + 36), 8, fill=(46, 58, 82) if i else ACCENT)
    d.rectangle((220, 0, W, 64), fill=PANEL)
    d.line((220, 64, W, 64), fill=LINE, width=2)
    d.rounded_rectangle((250, 18, 560, 46), 14, fill=BG)
    d.ellipse((W - 74, 14, W - 34, 54), fill=MUTED)
    for i in range(3):  # three KPI tiles
        x = 250 + i * 436
        d.rounded_rectangle((x, 96, x + 404, 236), 12, fill=PANEL, outline=LINE, width=2)
        d.rounded_rectangle((x + 24, 120, x + 140, 134), 5, fill=MUTED)
        d.rounded_rectangle((x + 24, 156, x + 24 + 150 + i * 30, 204), 8, fill=INK)
        d.rounded_rectangle((x + 300, 168, x + 380, 196), 14, fill=ACCENT if i != 1 else (16, 185, 129))
    d.rounded_rectangle((250, 268, 1010, 840), 12, fill=PANEL, outline=LINE, width=2)  # bar chart
    d.rounded_rectangle((276, 292, 456, 306), 5, fill=MUTED)
    base, top, bw = 800, 340, 58
    for g in range(5):
        y = top + g * (base - top) // 4
        d.line((276, y, 984, y), fill=LINE, width=1)
    for i, v in enumerate(BARS):
        x = 292 + i * 86
        d.rounded_rectangle((x, base - int((base - top) * v), x + bw, base), 4, fill=ACCENT if i == len(BARS) - 1 else (147, 179, 242))
    d.rounded_rectangle((1042, 268, 1570, 840), 12, fill=PANEL, outline=LINE, width=2)  # line chart
    d.rounded_rectangle((1068, 292, 1230, 306), 5, fill=MUTED)
    pts = [(1070 + i * 68, 800 - int(440 * v)) for i, v in enumerate(LINE_POINTS)]
    d.line(pts, fill=INK, width=5, joint="curve")
    for p in pts:
        d.ellipse((p[0] - 7, p[1] - 7, p[0] + 7, p[1] + 7), fill=PANEL, outline=INK, width=3)
    return im


if __name__ == "__main__":
    draw().save(OUT, optimize=True)
    print(f"wrote {OUT.relative_to(ROOT)}")
