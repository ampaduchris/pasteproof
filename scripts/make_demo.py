#!/usr/bin/env python3
"""Record the demo: a scripted terminal session, drawn frame by frame into `docs/demo.gif`.

The commands are run for real. Their output is captured and replayed as typing and printing, so the GIF shows what
the tool printed on the day it was made. Nothing in the recording is written by hand.

    uv run python scripts/make_demo.py            write docs/demo.gif
"""
from __future__ import annotations

import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "demo.gif"
SPEC = ROOT / "skill" / "examples" / "sample-deck.json"
FONTS = ("/System/Library/Fonts/Menlo.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf")
W, H, SIZE, LINE, PAD, COLS = 1000, 560, 17, 24, 22, 100
BG, FG, DIM, PROMPT, OK = (16, 24, 38), (226, 232, 240), (125, 140, 160), (96, 165, 250), (110, 231, 183)

# (what the screen shows, what runs). `{pp}` is the installed tool, `{spec}` the sample deck.
STEPS = [
    ("pasteproof build sample-deck.json -o sample-deck.pptx", "{pp} build {spec} -o sample-deck.pptx", 99),
    ("pasteproof check transfer sample-deck.pptx", "{pp} check transfer sample-deck.pptx", 99),
    ("pasteproof check quality sample-deck.pptx", "{pp} check quality sample-deck.pptx", 99),
    ("pasteproof ghost sample-deck.json | head -6", "{pp} ghost {spec} | head -6 | cut -c1-{cols}", 99),
]


def font() -> ImageFont.FreeTypeFont:
    for path in FONTS:
        if Path(path).exists():
            return ImageFont.truetype(path, SIZE)
    return ImageFont.load_default(size=SIZE)


def run(command: str, cwd: Path) -> list[str]:
    pp = f"{shlex.quote(sys.executable)} -m pasteproof.cli"
    done = subprocess.run(command.format(pp=pp, spec=shlex.quote(str(SPEC)), cols=COLS - 4), shell=True, cwd=cwd,
                          capture_output=True, text=True, timeout=300)
    lines = (done.stdout + done.stderr).splitlines()
    return [line[:COLS - 2] for line in lines]


def main() -> int:
    f = font()
    frames: list[tuple[Image.Image, int]] = []
    screen: list[tuple[str, tuple[int, int, int]]] = []

    def draw(prompt_line: str | None) -> Image.Image:
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, W, 34], fill=(30, 41, 59))
        for i, c in enumerate(((248, 113, 113), (251, 191, 36), (74, 222, 128))):
            d.ellipse([16 + i * 22, 11, 28 + i * 22, 23], fill=c)
        d.text((W // 2 - 80, 8), "pasteproof demo", font=f, fill=DIM)
        rows = screen[-((H - 34 - PAD) // LINE - 1):]
        y = 34 + PAD // 2
        for text, colour in rows:
            d.text((PAD, y), text, font=f, fill=colour)
            y += LINE
        if prompt_line is not None:
            d.text((PAD, y), "$ ", font=f, fill=PROMPT)
            d.text((PAD + f.getlength("$ "), y), prompt_line + "█", font=f, fill=FG)
        return img

    with tempfile.TemporaryDirectory(prefix="pasteproof_demo_") as tmp:
        work = Path(tmp)
        for shown, command, _ in STEPS:
            output = run(command, work)
            for n in range(0, len(shown) + 1, 3):
                frames.append((draw(shown[:n]), 60))
            frames.append((draw(shown), 400))
            screen.append(("$ " + shown, PROMPT))
            for i in range(0, len(output), 2):
                for line in output[i:i + 2]:
                    colour = OK if line.startswith("Gate") else FG
                    screen.append((line, colour))
                frames.append((draw(None), 120))
            frames.append((draw(""), 1500))
            screen.append(("", FG))
    frames.append((draw(""), 3000))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    first, rest = frames[0][0], [im for im, _ in frames[1:]]
    first.save(OUT, save_all=True, append_images=rest, duration=[ms for _, ms in frames], loop=0, optimize=True)
    seconds = sum(ms for _, ms in frames) / 1000
    print(f"wrote {OUT} ({len(frames)} frames, {seconds:.0f} s, {OUT.stat().st_size // 1024} KiB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
