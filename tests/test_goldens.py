"""Characterisation tests: the imported code's output, recorded before any refactor.

Goldens were generated from the imported code unchanged (session 2.3).
Do not update one without a reason logged in docs/DEVIATIONS.md.
"""
from __future__ import annotations

import time

import pytest
from syrupy.extensions.single_file import SingleFileSnapshotExtension, WriteMode

import golden_support as gs


class GoldenExtension(SingleFileSnapshotExtension):
    _write_mode = WriteMode.TEXT
    file_extension = "golden.txt"


@pytest.fixture
def golden(snapshot):
    return snapshot.use_extension(GoldenExtension)


@pytest.mark.req("REQ-093")
@pytest.mark.parametrize("archetype", gs.archetypes())
def test_goldens(archetype, golden):
    assert gs.render_golden(archetype) == golden


@pytest.mark.req("REQ-093")
def test_there_are_44_goldens():
    assert len(gs.archetypes()) == 44


@pytest.mark.req("REQ-094")
@pytest.mark.parametrize("archetype", gs.archetypes())
def test_build_twice_same_normalised_form(archetype):
    _, _, spec = gs.sample(archetype)
    assert gs.normalise(gs.build_raw(spec)) == gs.normalise(gs.build_raw(spec))


@pytest.mark.req("REQ-095")
def test_normalisation_is_minimal():
    """Two raw builds, a clock tick apart, differ only in the three named places."""
    _, _, spec = gs.sample("chart_takeaway")
    first = gs.build_raw(spec)
    time.sleep(1.1)
    second = gs.build_raw(spec)
    import io
    import re
    import zipfile

    def raw_parts(kit):
        with zipfile.ZipFile(io.BytesIO(kit)) as z:
            return {n: z.read(n) for n in z.namelist()}

    a, b = raw_parts(first), raw_parts(second)
    assert a.keys() == b.keys()
    differing = {n for n in a if a[n] != b[n]}
    assert differing, "clock tick produced no difference; the test would prove nothing"
    allowed = re.compile(r"^(docProps/core\.xml|ppt/slides/slide\d+\.xml|ppt/embeddings/.*\.xlsx)$")
    assert {n for n in differing if not allowed.match(n)} == set()
    na, nb = gs.normalise(first), gs.normalise(second)
    assert na == nb


@pytest.mark.req("REQ-093")
def test_font_patch_guard_fails_loudly(monkeypatch):
    """If the measurement seam moves, the goldens must stop, not drift (DEV-009)."""
    monkeypatch.delattr(gs.fit, "_font")
    _, _, spec = gs.sample("waterfall")
    with pytest.raises(RuntimeError, match="DEV-009"):
        gs.build_raw(spec)


@pytest.mark.req("REQ-093")
def test_font_patch_guard_detects_bypass(monkeypatch):
    monkeypatch.setattr(gs.fit, "text_width_in", lambda text, size, bold=False, family="Arial": 1.0)
    _, _, spec = gs.sample("waterfall")
    with pytest.raises(RuntimeError, match="DEV-009"):
        gs.build_raw(spec)
