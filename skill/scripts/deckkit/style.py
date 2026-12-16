"""House style: canvas, grid, palette, type scale, density modes.

Every value here is written into the deck as an explicit value on each element.
Nothing references the file's theme, so elements look identical after being
pasted into a blank PowerPoint file.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Canvas: PowerPoint's default widescreen size (what a blank file opens with).
SLIDE_W = 13.333
SLIDE_H = 7.5

PALETTE = {
    # base and accent: deep base + one electric accent (MBB logic), near-black text (tech logic)
    "ink": "1A1A1A",         # body text
    "navy": "0B1F3A",        # deep base: titles, primary series, emphasis panels, dark slides
    "blue": "5B7290",        # slate: second series
    "sky": "B4C3D6",         # third series, light fills
    "accent": "0B5BD3",      # electric accent: the one highlight per slide (white text passes 4.5:1)
    "accent_tint": "E7F0FD",
    "navy_tint": "E9EDF3",
    # neutral ramp, 6 steps
    "grey_900": "333333",
    "grey_dark": "595959",
    "grey_mid": "737373",
    "grey_soft": "A6A6A6",
    "grey_light": "D6D9DE",
    "grey_bg": "F3F4F6",
    "data_grey": "BCC3CC",   # strategic grey: data that is context, not message
    "white": "FFFFFF",
    # status only; luminance-separated so red/green stay distinct with red-green colour blindness
    "green": "17663F",
    "amber": "F0A202",
    "amber_text": "8A5A00",  # amber as text on white (4.5:1)
    "red": "C8373B",
}

SERIES_ORDER = ["navy", "blue", "sky", "grey_soft", "grey_light", "accent"]

# Heat scale 1..5 (light to dark), used by heatmaps and segmentation tables.
HEAT = ["F3F4F6", "DCE3EC", "B4C3D6", "5B7290", "0B1F3A"]
HEAT_TEXT = ["1A1A1A", "1A1A1A", "1A1A1A", "FFFFFF", "FFFFFF"]

DENSITY = {
    # pre-read: carries the whole narrative on paper / screen-share reading
    "pre-read": dict(title=22, tracker=10, body=12, small=10, table=10.5, table_head=10.5,
                     source=8, chart=10, kpi=36, header=13, label=10, sticker=9, page=8,
                     hero=96, quote=30, max_bullets=6, hair=0.5),
    # live: presented in the room; fewer words, larger type
    "live": dict(title=24, tracker=11, body=16, small=13, table=13, table_head=13,
                 source=9, chart=12, kpi=44, header=17, label=12, sticker=10, page=9,
                 hero=120, quote=36, max_bullets=4, hair=0.75),
}


@dataclass
class Grid:
    ml: float = 0.55               # left margin
    mr: float = 0.55               # right margin
    tracker_y: float = 0.32
    tracker_h: float = 0.22
    title_y: float = 0.58
    title_h: float = 0.92          # two lines at 22pt
    content_y: float = 1.68
    content_bottom: float = 6.62
    source_y: float = 6.74
    source_h: float = 0.5
    gutter: float = 0.3

    @property
    def content_w(self) -> float:
        return SLIDE_W - self.ml - self.mr

    @property
    def content_h(self) -> float:
        return self.content_bottom - self.content_y

    @property
    def right(self) -> float:
        return SLIDE_W - self.mr


@dataclass
class Style:
    density: str = "pre-read"
    font: str = "Arial"            # body, labels, tables, charts, all numbers
    title_font: str = "Georgia"    # action titles, dividers, quotes (old-style numerals: keep big numbers in Arial)
    lang: str = "en-GB"
    shapes: str = "square"         # square (MBB) | rounded (tech, 4pt radius on cards)
    palette: dict = field(default_factory=lambda: dict(PALETTE))
    grid: Grid = field(default_factory=Grid)

    def __post_init__(self):
        if self.density not in DENSITY:
            raise ValueError(f"density must be one of {list(DENSITY)}, got {self.density!r}")
        self.size = dict(DENSITY[self.density])
        if self.shapes not in ("square", "rounded"):
            raise ValueError("shapes must be 'square' or 'rounded'")
        self.radius = 0.0 if self.shapes == "square" else 4 / 72  # inches
        self.hair = self.size["hair"]

    def c(self, name_or_hex: str | None) -> str | None:
        """Resolve a palette key or a 6-digit hex string to hex (no '#')."""
        if name_or_hex is None:
            return None
        v = str(name_or_hex).strip().lstrip("#")
        if v in self.palette:
            return self.palette[v].upper()
        if re.fullmatch(r"[0-9A-Fa-f]{6}", v):
            return v.upper()
        raise ValueError(f"Unknown colour {name_or_hex!r}: use a palette key {sorted(self.palette)} or 6-digit hex")

    def series_colors(self, n: int) -> list[str]:
        keys = SERIES_ORDER
        return [self.c(keys[i % len(keys)]) for i in range(n)]


def make_style(deck: dict) -> Style:
    s = Style(density=deck.get("density", "pre-read"),
              font=deck.get("font", "Arial"),
              title_font=deck.get("title_font", "Georgia"),
              lang=deck.get("lang", "en-GB"),
              shapes=deck.get("shapes", "square"))
    for k, v in (deck.get("palette") or {}).items():
        hexv = str(v).strip().lstrip("#")
        if not re.fullmatch(r"[0-9A-Fa-f]{6}", hexv):
            raise ValueError(f"palette.{k} must be 6-digit hex, got {v!r}")
        s.palette[k] = hexv.upper()
    return s
