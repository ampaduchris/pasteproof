"""Support for the render tests (REQ-036, REQ-090 to REQ-092, REQ-097, REQ-098).

Rendering needs LibreOffice, poppler and the substitute fonts. They are installed in the pinned render image only
(`render-image.json`). Outside it the render tests skip. In the render job `PASTEPROOF_REQUIRE_RENDER=1` turns a
missing program into a failure, so that skipping cannot hide a broken image.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from pasteproof import render

ROOT = Path(__file__).resolve().parent.parent
IMAGE = json.loads((ROOT / "render-image.json").read_text(encoding="utf-8"))
VISUAL = ROOT / "tests" / "visual"
DPI = 80
PIXEL_STEP = 24        # a pixel differs when its luminance difference is more than this, out of 255
VISUAL_SHARE = 0.005   # REQ-097: at most 0.5% of pixels outside chart plot areas
TRANSFER_SHARE = 0.005  # REQ-090: at most 0.5% of the component's region


def renderer_available() -> bool:
    return bool(render.find_soffice() and shutil.which("pdftoppm"))


def require_renderer() -> None:
    if renderer_available():
        return
    if os.environ.get("PASTEPROOF_REQUIRE_RENDER") == "1":
        pytest.fail("LibreOffice or pdftoppm is missing in the render job: the image is broken")
    pytest.skip("NOT VERIFIED here: needs LibreOffice and poppler (the pinned render image)")


def out_dir(name: str) -> Path:
    """Where the received pictures go. The render job uploads this folder."""
    base = os.environ.get("PASTEPROOF_RENDER_OUT")
    if not base:
        return Path(os.environ.get("TMPDIR", "/tmp")) / "pasteproof-render" / name
    return Path(base) / name


def differing_share(a: Image.Image, b: Image.Image, mask: list[tuple[int, int, int, int]] = ()) -> float:
    """Share of pixels whose luminance differs by more than PIXEL_STEP, outside the masked boxes.

    Pictures of different sizes differ entirely. A box is (left, top, right, bottom) in pixels.
    """
    if a.size != b.size:
        return 1.0
    diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).convert("L").point(
        lambda v: 255 if v > PIXEL_STEP else 0)
    keep = Image.new("L", a.size, 255)
    for box in mask:
        keep.paste(0, box)
    diff = ImageChops.multiply(diff, keep)
    counted = keep.histogram()[255]
    if not counted:
        return 0.0
    return diff.histogram()[255] / counted


def inch_box_to_pixels(box: tuple[float, float, float, float], dpi: int = DPI, pad: int = 0):
    x, y, w, h = box
    return (max(0, int(x * dpi) - pad), max(0, int(y * dpi) - pad), int((x + w) * dpi) + 1 + pad,
            int((y + h) * dpi) + 1 + pad)
