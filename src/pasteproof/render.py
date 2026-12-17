#!/usr/bin/env python3
"""Render a .pptx to PNG images (one per slide) via LibreOffice, plus an
optional contact sheet. LibreOffice approximates PowerPoint: use it to catch
overflow, overlap and alignment defects, not to judge exact chart layout.

usage: python render.py deck.pptx [--out DIR] [--dpi 110] [--sheet]
prints the absolute paths of the images it wrote
"""
from __future__ import annotations

import argparse
import glob
import os
import shutil
import subprocess
import sys
import tempfile


class MissingProgram(RuntimeError):
    """A program that rendering needs is not installed. The command line turns this into exit code 3 (REQ-007)."""

    def __init__(self, program: str, hint: str):
        super().__init__(f"{program} not found. {hint}")
        self.program = program


SOFFICE_NAMES = ("soffice", "libreoffice")
SOFFICE_FALLBACKS = ("/Applications/LibreOffice.app/Contents/MacOS/soffice",
                     "C:/Program Files/LibreOffice/program/soffice.exe")


def find_soffice() -> str | None:
    for c in SOFFICE_NAMES + SOFFICE_FALLBACKS:
        p = shutil.which(c) or (c if os.path.isabs(c) and os.path.exists(c) else None)
        if p:
            return p
    return None


def render(pptx: str, out: str, dpi: int = 110, sheet: bool = False) -> list[str]:
    soffice = find_soffice()
    if not soffice:
        raise MissingProgram("LibreOffice", "Install it (macOS: brew install --cask libreoffice) or skip visual QA.")
    if not shutil.which("pdftoppm"):
        raise MissingProgram("pdftoppm", "Install poppler (macOS: brew install poppler).")
    os.makedirs(out, exist_ok=True)
    base = os.path.splitext(os.path.basename(pptx))[0]
    profile = tempfile.mkdtemp(prefix="lo_profile_")
    try:
        subprocess.run([soffice, f"-env:UserInstallation=file://{profile}", "--headless", "--norestore",
                        "--convert-to", "pdf", "--outdir", out, pptx],
                       check=True, timeout=240, capture_output=True)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    pdf = os.path.join(out, base + ".pdf")
    for old in glob.glob(os.path.join(out, f"{base}-*.png")):
        os.remove(old)
    subprocess.run(["pdftoppm", "-png", "-r", str(dpi), pdf, os.path.join(out, base)], check=True, timeout=240)
    imgs = sorted(glob.glob(os.path.join(out, f"{base}-*.png")),
                  key=lambda p: int(p.rsplit("-", 1)[1].split(".")[0]))
    paths = [os.path.abspath(p) for p in imgs]
    if sheet and paths:
        from PIL import Image, ImageDraw
        thumbs = [Image.open(p) for p in paths]
        tw = 640
        th = int(thumbs[0].height * tw / thumbs[0].width)
        cols = 3
        rows = (len(thumbs) + cols - 1) // cols
        canvas = Image.new("RGB", (cols * (tw + 16) + 16, rows * (th + 40) + 16), "white")
        d = ImageDraw.Draw(canvas)
        for i, im in enumerate(thumbs):
            x = 16 + (i % cols) * (tw + 16)
            y = 16 + (i // cols) * (th + 40)
            canvas.paste(im.resize((tw, th)), (x, y + 24))
            d.rectangle([x, y + 24, x + tw - 1, y + 24 + th - 1], outline="#999999")
            d.text((x, y + 4), f"Slide {i + 1}", fill="black")
        sp = os.path.abspath(os.path.join(out, f"{base}-sheet.png"))
        canvas.save(sp)
        paths.append(sp)
    return paths


def render_many(pptxs: list[str], out: str, dpi: int = 110) -> dict[str, list[str]]:
    """Render several files with one LibreOffice start. Returns, per input path, its slide pictures in order.

    One process for all files is what keeps the render job short (REQ-098). File base names must be unique.
    """
    soffice = find_soffice()
    if not soffice:
        raise MissingProgram("LibreOffice", "Install it (macOS: brew install --cask libreoffice) or skip visual QA.")
    if not shutil.which("pdftoppm"):
        raise MissingProgram("pdftoppm", "Install poppler (macOS: brew install poppler).")
    bases = [os.path.splitext(os.path.basename(p))[0] for p in pptxs]
    if len(set(bases)) != len(bases):
        raise ValueError("file base names must be unique")
    os.makedirs(out, exist_ok=True)
    profile = tempfile.mkdtemp(prefix="lo_profile_")
    try:
        subprocess.run([soffice, f"-env:UserInstallation=file://{profile}", "--headless", "--norestore",
                        "--convert-to", "pdf", "--outdir", out, *pptxs],
                       check=True, timeout=900, capture_output=True)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    result: dict[str, list[str]] = {}
    for path, base in zip(pptxs, bases):
        pdf = os.path.join(out, base + ".pdf")
        subprocess.run(["pdftoppm", "-png", "-r", str(dpi), pdf, os.path.join(out, base)], check=True, timeout=240)
        imgs = glob.glob(os.path.join(out, f"{base}-*.png"))
        result[path] = [os.path.abspath(p) for p in sorted(imgs, key=lambda p: int(p.rsplit("-", 1)[1].split(".")[0]))]
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx")
    ap.add_argument("--out", default="render")
    ap.add_argument("--dpi", type=int, default=110)
    ap.add_argument("--sheet", action="store_true")
    a = ap.parse_args()
    for p in render(a.pptx, a.out, a.dpi, a.sheet):
        print(p)
