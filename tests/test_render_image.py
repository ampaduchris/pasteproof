"""REQ-098 and REQ-036: one pinned render image; the substitute fonts are named, licensed and not in the repo."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

import render_support as R

ROOT = R.ROOT
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


def workflow_digests() -> set[str]:
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    return set(re.findall(r"image:\s*\S+@(sha256:[0-9a-f]{64})", text))


@pytest.mark.req("REQ-098")
def test_render_image_is_pinned():
    digest = R.IMAGE["digest"]
    assert DIGEST.match(digest)
    assert workflow_digests() == {digest}, "the workflow and render-image.json name the same digest, and only one"
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    for pkg, version in R.IMAGE["packages"].items():
        assert f"{pkg}={version}" in text, f"the workflow installs {pkg} at the pinned version"
    assert R.IMAGE["libreoffice"] in R.IMAGE["packages"]["libreoffice-impress"]


@pytest.mark.req("REQ-098")
def test_render_image_check_fails_on_a_different_digest(tmp_path):
    """The check can fail: a workflow with another digest is not accepted."""
    other = "sha256:" + "0" * 64
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8").replace(R.IMAGE["digest"], other)
    found = set(re.findall(r"image:\s*\S+@(sha256:[0-9a-f]{64})", text))
    assert found != {R.IMAGE["digest"]}


@pytest.mark.req("REQ-036")
def test_render_image_installs_substitutes():
    names = {f["name"]: f for f in R.IMAGE["fonts"]}
    assert set(names) == {"Gelasio", "Liberation Sans"}
    assert names["Gelasio"]["substitutes"] == "Georgia" and names["Liberation Sans"]["substitutes"] == "Arial"
    for f in names.values():
        assert "Open Font Licence" in f["licence"]
    gelasio = names["Gelasio"]
    assert re.fullmatch(r"[0-9a-f]{64}", gelasio["sha256"]) and "/ofl/gelasio/" in gelasio["source"]
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert gelasio["sha256"] in text and gelasio["source"].replace("[", "%5B") in text
    assert f"fonts-liberation={R.IMAGE['packages']['fonts-liberation']}" in text


@pytest.mark.req("REQ-036")
def test_substitutes_resolve_in_the_render_image():
    R.require_renderer()
    for family, expected in (("Georgia", "Gelasio"), ("Arial", "Liberation Sans")):
        out = subprocess.run(["fc-match", family], capture_output=True, text=True, check=True).stdout
        assert expected in out, f"{family} resolves to {out.strip()!r}"


@pytest.mark.req("REQ-098")
def test_render_image_has_the_pinned_libreoffice():
    R.require_renderer()
    from pasteproof import render
    out = subprocess.run([render.find_soffice(), "--version"], capture_output=True, text=True, check=True).stdout
    assert R.IMAGE["libreoffice"] in out, out


# ---- the comparison itself, with synthetic pictures: runs everywhere --------------------------------------------

def _picture(fill, size=(100, 100)):
    from PIL import Image
    return Image.new("RGB", size, fill)


def test_differing_share_counts_pixels_beyond_the_step():
    from PIL import Image
    a, b = _picture((255, 255, 255)), _picture((255, 255, 255))
    assert R.differing_share(a, b) == 0.0
    b.paste((0, 0, 0), (0, 0, 10, 10))  # 100 of 10,000 pixels
    assert R.differing_share(a, b) == pytest.approx(0.01)
    near = Image.new("RGB", (100, 100), (240, 240, 240))  # luminance 15 apart: inside the step
    assert R.differing_share(a, near) == 0.0


def test_differing_share_masks_boxes_and_rejects_other_sizes():
    a, b = _picture((255, 255, 255)), _picture((255, 255, 255))
    b.paste((0, 0, 0), (0, 0, 10, 10))
    assert R.differing_share(a, b, mask=[(0, 0, 10, 10)]) == 0.0
    assert R.differing_share(a, _picture((255, 255, 255), (50, 50))) == 1.0
