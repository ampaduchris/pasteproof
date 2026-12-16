"""Gate 2, the theme swap (REQ-070, REQ-071). REQ-072 and REQ-073 need a renderer and wait for session 2.6."""
from __future__ import annotations

import io
import zipfile

import pytest
from lxml import etree
from PIL import Image

from gate_support import base_deck_bytes, q
from pasteproof.gates import theme_swap

# The hostile values as the spec states them (section 9), written out again here and not read from the code.
SPEC_HOSTILE = {"dk1": "FF00FF", "lt1": "FFFF00", "dk2": "00FF00", "lt2": "00FFFF", "accent1": "FF0000",
                "accent2": "00FF00", "accent3": "0000FF", "accent4": "FF00FF", "accent5": "FF8800",
                "accent6": "8800FF", "hlink": "FF0000", "folHlink": "00FF00"}


def hostile(tmp_path) -> zipfile.ZipFile:
    src = tmp_path / "in.pptx"
    src.write_bytes(base_deck_bytes())
    dst = tmp_path / "hostile.pptx"
    theme_swap.hostile_copy(str(src), str(dst))
    return zipfile.ZipFile(dst)


@pytest.mark.req("REQ-070")
def test_hostile_copy_contents(tmp_path):
    z = hostile(tmp_path)
    themes = [n for n in z.namelist() if n.startswith("ppt/theme/theme") and n.endswith(".xml")]
    assert themes
    for name in themes:
        root = etree.fromstring(z.read(name))
        scheme = root.find(".//" + q("a:clrScheme"))
        slots = {etree.QName(slot).localname: slot[0].get("val") for slot in scheme}
        assert slots == SPEC_HOSTILE, name
        for kind in ("majorFont", "minorFont"):
            assert root.find(".//" + q(f"a:{kind}") + "/" + q("a:latin")).get("typeface") == "Courier New"
    checked = 0
    for name in z.namelist():
        if name == "ppt/presentation.xml" or (name.startswith("ppt/slideMasters/slideMaster") and name.endswith(".xml")):
            sizes = [e.get("sz") for e in etree.fromstring(z.read(name)).iter(q("a:defRPr"))]
            assert sizes and set(sizes) == {"4000"}, (name, sizes)
            checked += 1
    assert checked >= 2


@pytest.mark.req("REQ-070")
def test_hostile_copy_changes_only_theme_masters_and_presentation(tmp_path):
    z = hostile(tmp_path)
    original = zipfile.ZipFile(io.BytesIO(base_deck_bytes()))
    assert z.namelist() == original.namelist()
    changed = {n for n in original.namelist() if original.read(n) != z.read(n)}
    assert changed, "nothing was made hostile"
    for name in changed:
        assert name.startswith(("ppt/theme/", "ppt/slideMasters/")) or name == "ppt/presentation.xml", name


def save(tmp_path, name, colour, patch=None):
    img = Image.new("RGB", (100, 100), colour)
    if patch:
        img.paste(patch[0], patch[1])
    path = tmp_path / name
    img.save(path)
    return str(path)


@pytest.mark.req("REQ-071")
@pytest.mark.parametrize("grey_b,share", [(124, 0.0), (125, 1.0)], ids=["24-apart-is-same", "25-apart-differs"])
def test_pixel_threshold(tmp_path, grey_b, share):
    """A pixel differs when its luminance difference is more than 24 of 255."""
    a = save(tmp_path, "a.png", (100, 100, 100))
    b = save(tmp_path, "b.png", (grey_b, grey_b, grey_b))
    assert theme_swap.diff(a, b) == share


@pytest.mark.req("REQ-071")
@pytest.mark.parametrize("pixels,changed", [(19, False), (20, False), (21, True)])
def test_slide_threshold(tmp_path, pixels, changed):
    """A slide is CHANGED when more than 0.2% of its pixels differ: 20 of 10,000 is not enough, 21 is."""
    a = save(tmp_path, "a.png", "white")
    b = save(tmp_path, "b.png", "white", patch=((0, 0, 0), (0, 0, pixels, 1)))
    share = theme_swap.diff(a, b)
    assert share == pixels / 10000
    assert theme_swap.is_changed(share) is changed


@pytest.mark.req("REQ-071")
def test_pictures_of_different_sizes_differ_entirely(tmp_path):
    a = save(tmp_path, "a.png", "white")
    b = tmp_path / "b.png"
    Image.new("RGB", (101, 100), "white").save(b)
    assert theme_swap.diff(a, str(b)) == 1.0


@pytest.mark.req("REQ-071")
def test_gate_exits_1_if_any_slide_is_changed(tmp_path, monkeypatch):
    """Both renders are made at 60 dots per inch; the run reports each slide and fails on one CHANGED."""
    seen = []

    def fake(pptx, out, dpi=110, sheet=False):
        seen.append(dpi)
        patch = ((0, 0, 0), (0, 0, 30, 1)) if "hostile" in str(out) else None
        return [save(tmp_path, f"{len(seen)}-{n}.png", "white", patch) if n == 2 else
                save(tmp_path, f"{len(seen)}-{n}.png", "white") for n in (1, 2)]

    monkeypatch.setattr(theme_swap, "render", fake)
    src = tmp_path / "in.pptx"
    src.write_bytes(base_deck_bytes())
    results = theme_swap.check(str(src), str(tmp_path / "out"))
    assert seen == [60, 60]
    assert [(r["slide"], r["status"]) for r in results] == [(1, "same"), (2, "CHANGED")]
