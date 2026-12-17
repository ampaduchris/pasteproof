"""REQ-072, REQ-085, REQ-154 on the sample deck, rendered. Runs in the render job; skipped where there is no renderer."""
from __future__ import annotations

import importlib.util
import sys

import pytest

import render_support as R
from gate_support import build_real_sample
from pasteproof import render
from pasteproof.deckkit.archetypes import REGISTRY
from pasteproof.gates import quality, theme_swap


@pytest.fixture(scope="module")
def sample(tmp_path_factory):
    R.require_renderer()
    work = tmp_path_factory.mktemp("sample")
    path = work / "sample-deck.pptx"
    build_real_sample(path)
    return path, work


@pytest.mark.req("REQ-072")
def test_sample_deck_passes_gate_2(sample):
    path, work = sample
    results = theme_swap.check(str(path), str(work / "swap"))
    assert len(results) == 44
    assert [r for r in results if r["status"] == "CHANGED"] == []


@pytest.mark.req("REQ-085")
@pytest.mark.xfail(strict=True, reason="DEV-020: marimekko and s_curve fill more than 65% of the content area")
def test_sample_deck_passes_gate_3(sample):
    path, _ = sample
    items = quality.check(str(path), render=True).items
    assert items == [], [(i["slide"], i["code"], i["msg"]) for i in items]


@pytest.mark.req("REQ-085")
def test_sample_deck_gate_3_findings_are_the_two_logged(sample):
    """What REQ-085 allows today: the two filled-chart slides report `QW`, and nothing else is reported (DEV-020)."""
    path, _ = sample
    items = quality.check(str(path), render=True).items
    names = [i["code"] + ":" + str(i["slide"]) for i in items]
    assert names == ["QW:20", "QW:34"], names  # slide 20 is marimekko, slide 34 is s_curve in the sample deck order


@pytest.mark.req("REQ-154")
def test_gallery_from_a_fresh_render(sample):
    path, work = sample
    pictures = render.render(str(path), str(R.out_dir("gallery-render")), dpi=110)
    spec = importlib.util.spec_from_file_location("make_gallery", R.ROOT / "scripts" / "make_gallery.py")
    gallery = importlib.util.module_from_spec(spec)
    sys.modules["make_gallery"] = gallery
    spec.loader.exec_module(gallery)
    from pathlib import Path
    out = R.out_dir("gallery-site")
    names = gallery.build([Path(p) for p in pictures], out)
    assert sorted(names) == sorted(REGISTRY)
    assert len(list((out / "img").glob("*.png"))) == 44
