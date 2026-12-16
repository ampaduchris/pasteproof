"""Text measurement: estimates how many lines a paragraph wraps to and how tall
a text block renders, using real Arial metrics (or the metric-compatible
Liberation Sans). Used by builders to size table rows and by the validator to
catch overflow before anyone opens PowerPoint.

Estimates err on the tall side (line height 1.2 x font size).
"""
from __future__ import annotations

import functools
import os
import re
import subprocess

LINE_FACTOR = 1.2  # PowerPoint single spacing for Arial is ~1.15 em; 1.2 keeps a safety margin

_HERE = os.path.dirname(os.path.abspath(__file__))
_GELASIO = os.path.join(_HERE, "..", "..", "assets", "fonts", "Gelasio-Variable.ttf")

_CANDIDATES = {
    ("Arial", False): [
        "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf", "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/msttcorefonts/Arial.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf",
    ],
    ("Arial", True): [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/msttcorefonts/Arial_Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf",
    ],
    # Gelasio is metric-compatible with Georgia; bundled, so measurement works everywhere
    ("Georgia", False): ["/System/Library/Fonts/Supplemental/Georgia.ttf", "C:/Windows/Fonts/georgia.ttf", _GELASIO],
    ("Georgia", True): ["/System/Library/Fonts/Supplemental/Georgia Bold.ttf", "C:/Windows/Fonts/georgiab.ttf"],
}
_BOLD_FALLBACK = 1.07  # width factor when only a regular face is available


@functools.lru_cache(maxsize=None)
def _font_path(bold: bool, family: str = "Arial"):
    fam = "Georgia" if family.lower().startswith("georgia") else "Arial"
    for p in _CANDIDATES.get((fam, bold), []):
        if os.path.exists(p):
            return p, 1.0
    if bold:
        p, _ = _font_path(False, fam)
        if p:
            return p, _BOLD_FALLBACK
    try:
        out = subprocess.run(["fc-match", "-f", "%{file}", fam + (":bold" if bold else "")],
                             capture_output=True, text=True, timeout=5).stdout.strip()
        if out and os.path.exists(out):
            return out, 1.0
    except Exception:
        pass
    return None, 1.0


@functools.lru_cache(maxsize=None)
def _font(bold: bool, size_pt: float, family: str = "Arial"):
    path, factor = _font_path(bold, family)
    if not path:
        return None, 1.0
    from PIL import ImageFont
    return ImageFont.truetype(path, int(round(size_pt * 10))), factor


def text_width_in(text: str, size_pt: float, bold: bool = False, family: str = "Arial") -> float:
    """Rendered width of a single-line string in inches."""
    f, factor = _font(bold, size_pt, family)
    if f is None:
        return len(text) * size_pt * (0.56 if bold else 0.52) / 72.0
    return f.getlength(text) * factor / 10.0 / 72.0


_TOKEN = re.compile(r"\S+|\s+")


def wrap_lines(segments: list[tuple[str, bool]], size_pt: float, width_in: float, family: str = "Arial") -> int:
    """Number of lines a paragraph made of (text, bold) segments wraps to."""
    if width_in <= 0:
        return 99
    words: list[tuple[str, bool]] = []
    for text, bold in segments:
        for tok in _TOKEN.findall(text):
            words.append((tok, bold))
    if not words:
        return 1
    lines = 1
    cur = 0.0
    for tok, bold in words:
        w = text_width_in(tok, size_pt, bold, family)
        if tok.isspace():
            cur += w
            continue
        if cur > 0 and cur + w > width_in + 1e-6:
            lines += 1
            cur = w
            # a single token longer than the line wraps by characters
            while cur > width_in:
                lines += 1
                cur -= width_in
        else:
            cur += w
    return lines


def paragraph_height_in(segments, size_pt, width_in, line_spacing=1.0, family="Arial") -> float:
    n = wrap_lines(segments, size_pt, width_in, family)
    return n * size_pt * LINE_FACTOR * line_spacing / 72.0


def block_height_in(paragraphs: list[dict], width_in: float) -> float:
    """paragraphs: dicts with keys segments, size, line_spacing, space_before,
    space_after (points), indent_in (left indent incl. bullet)."""
    total = 0.0
    for i, p in enumerate(paragraphs):
        w = width_in - p.get("indent_in", 0.0)
        total += paragraph_height_in(p["segments"], p["size"], w, p.get("line_spacing", 1.0), p.get("font", "Arial"))
        if i > 0:
            total += p.get("space_before", 0) / 72.0
        if i < len(paragraphs) - 1:
            total += p.get("space_after", 0) / 72.0
    return total


def strip_markup(text: str) -> list[tuple[str, bool]]:
    """Split '**bold**' and '{{accent}}' markup into (text, bold) segments."""
    segs = []
    for part in re.split(r"(\*\*.+?\*\*|\{\{.+?\}\})", text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            segs.append((part[2:-2], True))
        elif part.startswith("{{") and part.endswith("}}"):
            segs.append((part[2:-2], True))
        else:
            segs.append((part, False))
    return segs
