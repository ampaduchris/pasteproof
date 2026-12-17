"""REQ-097: each archetype's sample slide, rendered in the pinned image, differs from its committed picture in at
most 0.5% of pixels outside chart frames. Run in the render job; skipped where there is no renderer.

Regenerate the committed pictures only in the render image: `PASTEPROOF_UPDATE_VISUAL=1`.
"""
from __future__ import annotations

import copy
import os
import tempfile
from pathlib import Path

import pytest
from PIL import Image
from pptx import Presentation

import golden_support as gs
import render_support as R
import transfer_support as T
from pasteproof import build as build_module, render

ARCHETYPES = gs.archetypes()
UPDATE = os.environ.get("PASTEPROOF_UPDATE_VISUAL") == "1"


def _build_real(spec: dict, path: Path) -> None:
    """The real build, with the real fonts of the render image (the goldens use the font-free estimate, DEV-009)."""
    build_module.build(copy.deepcopy(spec), str(path))


@pytest.fixture(scope="module")
def rendered(tmp_path_factory):
    """All 44 sample slides rendered with one LibreOffice start."""
    R.require_renderer()
    work = tmp_path_factory.mktemp("visual")
    files = []
    for name in ARCHETYPES:
        _, _, spec = gs.sample(name)
        path = work / f"{name}.pptx"
        _build_real(spec, path)
        files.append(str(path))
    pictures = render.render_many(files, str(R.out_dir("visual-received")), dpi=R.DPI)
    return {Path(p).stem: imgs for p, imgs in pictures.items()}, work


def chart_frames(pptx: Path) -> list[tuple[int, int, int, int]]:
    """Pixel boxes of every chart frame on the slide. The plot area is not separable in the file, so the frame is
    masked (DEV-016); the chart itself is compared by structure (REQ-091)."""
    prs = Presentation(str(pptx))
    boxes = []
    for shape in T.walk_shapes(prs.slides[0].shapes):
        if shape.has_chart if hasattr(shape, "has_chart") else False:
            boxes.append(R.inch_box_to_pixels((shape.left / T.EMU, shape.top / T.EMU, shape.width / T.EMU,
                                               shape.height / T.EMU)))
    return boxes


@pytest.mark.req("REQ-097")
@pytest.mark.parametrize("archetype", ARCHETYPES)
def test_visual_regression(archetype, rendered):
    pictures, work = rendered
    assert len(pictures[archetype]) == 1, "a sample slide renders to one picture"
    received = Image.open(pictures[archetype][0]).convert("RGB")
    baseline = R.VISUAL / f"{archetype}.png"
    if UPDATE:
        R.VISUAL.mkdir(parents=True, exist_ok=True)
        received.save(baseline, optimize=True)
        return
    assert baseline.exists(), f"no committed picture for {archetype}: generate it in the render image"
    share = R.differing_share(Image.open(baseline).convert("RGB"), received, chart_frames(work / f"{archetype}.pptx"))
    assert share <= R.VISUAL_SHARE, f"{archetype}: {share:.3%} of pixels differ, the limit is {R.VISUAL_SHARE:.1%}"


@pytest.mark.req("REQ-097")
def test_visual_regression_detects_a_moved_shape(rendered, tmp_path):
    """The check can fail: the same slide with its title moved a third of an inch is more than 0.5% different."""
    pictures, work = rendered
    archetype = "exec_summary"
    moved = tmp_path / "moved.pptx"
    prs = Presentation(str(work / f"{archetype}.pptx"))
    for shape in prs.slides[0].shapes:
        if shape.name == "Title":
            shape.top = shape.top + int(0.35 * T.EMU)
    prs.save(str(moved))
    out = render.render_many([str(moved)], str(tmp_path / "out"), dpi=R.DPI)[str(moved)]
    share = R.differing_share(Image.open(pictures[archetype][0]).convert("RGB"), Image.open(out[0]).convert("RGB"))
    assert share > R.VISUAL_SHARE, f"a moved title changed only {share:.3%} of pixels: the limit is too loose"
