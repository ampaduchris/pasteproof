#!/usr/bin/env python3
"""Build the gallery page: one rendered picture per archetype, from the sample deck (REQ-154).

    uv run pasteproof build skill/examples/sample-deck.json -o /tmp/gallery/sample-deck.pptx
    uv run pasteproof render /tmp/gallery/sample-deck.pptx --out /tmp/gallery/render --dpi 110
    uv run python scripts/make_gallery.py --pictures /tmp/gallery/render --out site

`--pictures` is the folder `pasteproof render` wrote. Its pictures are named `<deck>-<n>.png`, one per slide, in the
order of the sample deck. The page lands in `--out/index.html` with the pictures in `--out/img/<archetype>.png`.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "skill" / "examples" / "sample-deck.json"
REPO = "https://github.com/ampaduchris/pasteproof"
PAGE = Path(__file__).with_name("gallery_page.html")


def slide_pictures(folder: Path) -> list[Path]:
    """The pictures of one rendered deck, in slide order."""
    found = [p for p in folder.glob("*.png") if re.search(r"-(\d+)\.png$", p.name)]
    return sorted(found, key=lambda p: int(re.search(r"-(\d+)\.png$", p.name).group(1)))


def build(pictures: list[Path], out: Path, sample: Path = SAMPLE) -> list[str]:
    """Copy the pictures into `out/img` named by archetype and write `out/index.html`. Returns the archetype names."""
    spec = json.loads(sample.read_text(encoding="utf-8"))
    slides = spec["slides"]
    if len(pictures) != len(slides):
        raise SystemExit(f"{len(pictures)} pictures for {len(slides)} slides: render the sample deck whole")
    img = out / "img"
    img.mkdir(parents=True, exist_ok=True)
    cards, names = [], []
    for slide, picture in zip(slides, pictures):
        name = slide["archetype"]
        names.append(name)
        shutil.copyfile(picture, img / f"{name}.png")
        label = html.escape(name.replace("_", " "))
        title = slide.get("title") or slide.get("content", {}).get("title") or ""
        cards.append(
            f'<figure id="{name}"><a href="img/{name}.png"><img src="img/{name}.png" loading="lazy" '
            f'alt="The {label} archetype: {html.escape(title)}"></a>'
            f"<figcaption><code>{name}</code></figcaption></figure>"
        )
    page = PAGE.read_text(encoding="utf-8").replace("{{COUNT}}", str(len(names))).replace("{{REPO}}", REPO)
    (out / "index.html").write_text(page.replace("{{CARDS}}", "\n".join(cards)), encoding="utf-8")
    return names


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pictures", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    names = build(slide_pictures(a.pictures), a.out)
    print(f"wrote {a.out / 'index.html'} with {len(names)} pictures")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
